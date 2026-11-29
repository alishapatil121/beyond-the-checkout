"""Order-level metrics ported from BeyondTheCheckout.ipynb."""

from pathlib import Path
from zipfile import ZipFile

import pandas as pd

SNAPSHOT = Path(__file__).parent / "data" / "olist_delivered.parquet"
PURCHASE = "order_purchase_timestamp"
HANDOFF = "order_delivered_carrier_date"
ESTIMATED = "order_estimated_delivery_date"
ACTUAL = "order_delivered_customer_date"
DATES = [PURCHASE, HANDOFF, ESTIMATED, ACTUAL]

STATE_NAMES = {
    "AC": "Acre", "AL": "Alagoas", "AP": "Amapá", "AM": "Amazonas",
    "BA": "Bahia", "CE": "Ceará", "DF": "Distrito Federal",
    "ES": "Espírito Santo", "GO": "Goiás", "MA": "Maranhão",
    "MT": "Mato Grosso", "MS": "Mato Grosso do Sul", "MG": "Minas Gerais",
    "PA": "Pará", "PB": "Paraíba", "PR": "Paraná", "PE": "Pernambuco",
    "PI": "Piauí", "RJ": "Rio de Janeiro", "RN": "Rio Grande do Norte",
    "RS": "Rio Grande do Sul", "RO": "Rondônia", "RR": "Roraima",
    "SC": "Santa Catarina", "SP": "São Paulo", "SE": "Sergipe", "TO": "Tocantins",
}


def build_snapshot(source):
    """Produce one delivered-order row from the original Kaggle ZIP or CSV folder."""
    source = Path(source)
    if source.is_dir():
        return assemble_orders(lambda name, columns: pd.read_csv(source / name, usecols=columns))
    with ZipFile(source) as archive:
        members = {Path(name).name: name for name in archive.namelist()}

        def read_table(name, columns):
            with archive.open(members[name]) as csv_file:
                return pd.read_csv(csv_file, usecols=columns)

        return assemble_orders(read_table)


def assemble_orders(read_table):
    orders = read_table("olist_orders_dataset.csv", ["order_id", "customer_id", "order_status", *DATES])
    delivered = orders.loc[orders["order_status"].eq("delivered")].drop(columns="order_status").copy()
    for column in DATES:
        delivered[column] = pd.to_datetime(delivered[column], errors="coerce")

    purchase, actual, estimated = delivered[PURCHASE], delivered[ACTUAL], delivered[ESTIMATED]
    delivered["delivery_days"] = (actual - purchase).dt.total_seconds() / 86400
    delivered["days_vs_estimate"] = (actual.dt.normalize() - estimated.dt.normalize()).dt.days
    # Olist estimates a calendar day. A delivery at any time that day counts as on time.
    # Exclude dates that cannot describe a valid purchase-to-delivery sequence.
    valid_dates = (
        purchase.notna() & actual.notna() & estimated.notna()
        & actual.ge(purchase) & estimated.dt.normalize().ge(purchase.dt.normalize())
    )
    delivered["valid_delivery_dates"] = valid_dates
    delivered["delivery_status"] = "Unknown"
    delivered.loc[valid_dates & delivered["days_vs_estimate"].le(0), "delivery_status"] = "On time"
    delivered.loc[valid_dates & delivered["days_vs_estimate"].gt(0), "delivery_status"] = "Late"
    delivered.loc[~valid_dates, ["delivery_days", "days_vs_estimate"]] = float("nan")

    reviews = read_table("olist_order_reviews_dataset.csv", ["order_id", "review_score"])
    # Average reviews before the join so orders with multiple reviews count once.
    order_reviews = reviews.groupby("order_id", as_index=False).agg(
        review_score=("review_score", "mean"), review_count=("review_score", "count")
    )
    analysis = delivered.merge(order_reviews, on="order_id", how="left", validate="one_to_one")
    analysis["review_count"] = analysis["review_count"].fillna(0).astype(int)

    customers = read_table("olist_customers_dataset.csv", ["customer_id", "customer_state", "customer_city"])
    analysis = analysis.merge(customers, on="customer_id", how="left", validate="many_to_one")
    analysis = analysis.drop(columns="customer_id")

    items = read_table("olist_order_items_dataset.csv", ["order_id", "product_id"])
    products = read_table("olist_products_dataset.csv", ["product_id", "product_category_name"])
    translations = read_table("product_category_name_translation.csv", [
        "product_category_name", "product_category_name_english",
    ])
    item_categories = items.merge(products, on="product_id", how="left", validate="many_to_one")
    item_categories = item_categories.merge(translations, on="product_category_name",
                                             how="left", validate="many_to_one")
    item_categories["category"] = (
        item_categories["product_category_name_english"]
        .fillna(item_categories["product_category_name"]).fillna("Unknown")
    )
    # Keep every category on an order for filtering, then merge at order level.
    order_categories = (
        item_categories.groupby("order_id")["category"].agg(lambda values: sorted(set(values)))
        .reset_index(name="category_list")
    )
    order_categories["category"] = order_categories["category_list"].map(
        lambda categories: categories[0] if len(categories) == 1 else "Multiple categories"
    )
    analysis = analysis.merge(order_categories, on="order_id", how="left", validate="one_to_one")
    analysis["category"] = analysis["category"].fillna("Unknown")
    analysis["category_list"] = analysis["category_list"].map(
        lambda categories: categories if isinstance(categories, list) else ["Unknown"]
    )
    return analysis


def filter_orders(orders, state=None, category=None, start_date=None, end_date=None):
    if state:
        orders = orders.loc[orders["customer_state"].eq(state)]
    if category:
        orders = orders.loc[orders["category_list"].map(lambda categories: category in categories)]
    if start_date is not None:
        orders = orders.loc[orders[PURCHASE].ge(pd.Timestamp(start_date).normalize())]
    if end_date is not None:
        # A midnight cutoff on the following day includes the entire end date.
        end_exclusive = pd.Timestamp(end_date).normalize() + pd.Timedelta(days=1)
        orders = orders.loc[orders[PURCHASE].lt(end_exclusive)]
    return orders


def summarize_orders(orders):
    eligible = orders.loc[orders["valid_delivery_dates"]]
    late = eligible["delivery_status"].eq("Late")
    return {
        "delivered": len(orders),
        "eligible": len(eligible),
        "late": int(late.sum()),
        "late_rate": late.mean() * 100,
        "delivery_days": eligible["delivery_days"].mean(),
        "days_late": eligible.loc[late, "days_vs_estimate"].mean(),
        "rating": eligible["review_score"].mean(),
        "reviewed": int(eligible["review_score"].count()),
    }


def state_summary(eligible):
    return (
        eligible.assign(is_late=eligible["delivery_status"].eq("Late"))
        .groupby("customer_state", as_index=False)
        .agg(orders=("order_id", "size"), late_orders=("is_late", "sum"))
        .assign(late_rate_pct=lambda states: 100 * states["late_orders"] / states["orders"])
    )


def status_label(status, days):
    if status == "Late":
        unit = "day" if days == 1 else "days"
        return f"Late · {days:.0f} {unit}"
    return status


def elapsed(start, end):
    if pd.isna(start) or pd.isna(end) or end < start:
        return "Unavailable"
    hours = (end - start).total_seconds() / 3600
    return f"{hours / 24:.1f} days" if hours >= 24 else f"{hours:.1f} hours"


def export_orders(orders):
    export = orders.drop(columns=["category_list"]).copy()
    export["product_categories"] = orders["category_list"].map(", ".join)
    export["delivery_status_label"] = [
        status_label(status, days)
        for status, days in zip(orders["delivery_status"], orders["days_vs_estimate"])
    ]
    return export.to_csv(index=False).encode("utf-8-sig")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Rebuild the bundled Olist order data.")
    parser.add_argument("source", help="Original Kaggle ZIP or folder containing the CSV files.")
    args = parser.parse_args()
    snapshot = build_snapshot(args.source)
    SNAPSHOT.parent.mkdir(parents=True, exist_ok=True)
    snapshot.to_parquet(SNAPSHOT, index=False)
    print(f"Wrote {len(snapshot):,} orders to {SNAPSHOT.name}")
