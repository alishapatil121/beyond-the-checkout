from datetime import datetime, timezone
from uuid import uuid4

import pandas as pd
import streamlit as st

from analytics import (
    ACTUAL, ESTIMATED, HANDOFF, PURCHASE, SNAPSHOT, STATE_NAMES,
    elapsed, export_orders, filter_orders, state_summary, status_label, summarize_orders,
)
from charts import rating_chart, state_chart

PAGE_SIZE = 25
STAGES = ["Purchase", "Before carrier handoff", "Carrier handoff", "In transit",
          "Delivery", "After delivery"]

st.set_page_config(page_title="Beyond the Checkout", page_icon="📦", layout="wide")
st.markdown(
    """
    <style>
    [data-testid="stHeader"] {background: transparent;}
    .block-container {max-width: 1370px; padding-top: 2.8rem; padding-bottom: 2rem;}
    .hero {position: relative; overflow: hidden; border-radius: 18px; padding: 2.1rem 2.45rem;
      margin-bottom: .6rem; color: #F4F7E9; background:
      radial-gradient(ellipse at 104% 10%, #35796A, transparent 53%), #123F35;}
    .hero:after {content: ""; position: absolute; top: -8rem; right: -2rem; width: 22rem; height: 22rem;
      pointer-events: none; border: 1px solid #A5CAAD55; border-radius: 50%;
      box-shadow: 0 0 0 2.5rem #A5CAAD22, 0 0 0 5rem #A5CAAD18, 0 0 0 7.5rem #A5CAAD10;}
    .hero h1, .hero p {position: relative; z-index: 1;}
    .hero h1 {color: #F4F7E9; font-family: Georgia, serif; font-weight: 500;
      letter-spacing: -.035em; font-size: clamp(2.15rem, 5vw, 3.7rem); line-height: 1.07;
      margin: .25rem 0 .45rem; padding: 0;}
    .hero p {color: #E1EEE4; max-width: 37rem; margin: 0;}
    .hero .dataset {color: #C0E0CE; letter-spacing: .11em; text-transform: uppercase;
      font-size: .72rem; font-weight: 700; margin-bottom: .65rem;}
    [data-testid="stMetricValue"] {font-variant-numeric: tabular-nums;}
    [data-testid="stMetric"] {background: white; border-color: #DBE4DB;}
    [data-testid="stCaptionContainer"] {color: #435C52;}
    @media (max-width: 650px) {.hero {padding: 1.45rem;} .hero:after {opacity: .4;}}
    </style>
    <header class="hero">
      <p class="dataset">Olist Brazil · 2016–2018</p>
      <h1>Beyond the Checkout</h1>
      <p>Delivery delays and customer ratings for Brazilian marketplace orders.</p>
    </header>
    """,
    unsafe_allow_html=True,
)


@st.cache_data
def load_orders():
    # Streamlit reruns the script on each interaction. Read the data once per app version.
    return pd.read_parquet(SNAPSHOT)


@st.cache_data(max_entries=8, show_spinner=False)
def prepare_csv(orders):
    return export_orders(orders)


def state_name(code):
    return f"{STATE_NAMES.get(code, code)} ({code})" if code else "All states"


def category_name(category):
    return category.replace("_", " ").capitalize() if category else "All categories"


def format_value(value, suffix=""):
    return "—" if pd.isna(value) else f"{value:.2f}{suffix}"


def display_time(value, date_only=False):
    if pd.isna(value):
        return "Unavailable"
    return value.strftime("%d %b %Y" if date_only else "%d %b %Y, %H:%M")


def resolve_flag(flag_id):
    # Use a unique ID because an order can have more than one follow-up.
    st.session_state.flags = [
        flag for flag in st.session_state.flags if flag["id"] != flag_id
    ]


def order_detail(row):
    st.markdown("#### Order timeline")
    label = status_label(row["delivery_status"], row["days_vs_estimate"])
    st.markdown(f"**{label}** · {state_name(row['customer_state'])}")
    st.code(row["order_id"], language=None)
    # Olist gives an estimated delivery date. Only the event timestamps show a time of day.
    timestamps = [
        ("Purchased", row[PURCHASE], False),
        ("Carrier handoff", row[HANDOFF], False),
        ("Estimated delivery", row[ESTIMATED], True),
        ("Actual delivery", row[ACTUAL], False),
    ]
    for stage, time, date_only in timestamps:
        st.markdown(f"**{stage}**  \n{display_time(time, date_only)}")
    rating = format_value(row["review_score"], " / 5")
    st.markdown(f"**Customer rating** · {rating} ({row['review_count']} "
                f"{'review' if row['review_count'] == 1 else 'reviews'})")
    left, right = st.columns(2)
    left.metric("Before handoff", elapsed(row[PURCHASE], row[HANDOFF]))
    right.metric("After handoff", elapsed(row[HANDOFF], row[ACTUAL]))
    st.caption("Before handoff measures purchase to carrier. After handoff measures carrier to customer.")
    with st.expander("Flag for follow-up"):
        with st.form(f"flag_{row['order_id']}", clear_on_submit=True):
            stage = st.selectbox("Order stage", STAGES)
            note = st.text_area("Follow-up note", max_chars=500)
            if st.form_submit_button("Save flag"):
                if note.strip():
                    # Keep demo notes in this session so visitors see only the flags they enter.
                    st.session_state.flags.append({
                        "id": uuid4().hex,
                        "Order ID": row["order_id"], "Stage": stage, "Note": note.strip(),
                        "Logged (UTC)": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"),
                    })
                    st.success("Flag added to Flagged orders.")
                else:
                    st.error("Enter a follow-up note.")


if not SNAPSHOT.is_file():
    st.error("Order data is missing. Rebuild the snapshot using the command in the README.")
    st.stop()

orders = load_orders()
if "flags" not in st.session_state:
    st.session_state.flags = []
states = sorted(orders["customer_state"].dropna().unique(), key=state_name)
categories = sorted({category for labels in orders["category_list"] for category in labels})
first_date = orders[PURCHASE].min().date()
last_date = orders[PURCHASE].max().date()

with st.container(border=True):
    a, b, c = st.columns([1, 1.2, 1.1])
    state = a.selectbox("Customer state", [None, *states], format_func=state_name, key="state")
    category = b.selectbox("Product category", [None, *categories], format_func=category_name,
                           key="category")
    dates = c.date_input("Purchase date range", (first_date, last_date),
                         min_value=first_date, max_value=last_date, key="purchase_range")

if len(dates) != 2:
    st.info("Select both a start and an end date to update the dashboard.")
    st.stop()

start, end = dates
# The full range preserves any delivered order whose purchase time is missing.
date_bounds = (None, None) if dates == (first_date, last_date) else (start, end)
filtered = filter_orders(orders, state, category, *date_bounds)
# Both charts use orders with valid dates. The delivered count also includes Unknown orders.
summary = summarize_orders(filtered)
eligible = filtered.loc[filtered["valid_delivery_dates"]]
unknown = summary["delivered"] - summary["eligible"]
overall_rate = summarize_orders(orders)["late_rate"]

st.subheader("Delivery overview")
cards = st.columns(5)
for col, label, value, help_text in zip(
    cards,
    ["Delivered orders", "Late delivery rate", "Avg. delivery time", "Avg. days late", "Avg. rating"],
    [f"{summary['delivered']:,}", format_value(summary["late_rate"], "%"),
     format_value(summary["delivery_days"], " d"), format_value(summary["days_late"], " d"),
     format_value(summary["rating"], " / 5")],
    ["All orders marked delivered", "Late orders divided by eligible delivered orders",
     "Elapsed days from purchase to customer delivery", "Calendar days past estimate among late orders",
     "Mean of eligible reviewed orders’ average scores"],
):
    col.metric(label, value, border=True, help=help_text)
st.caption(f"{summary['late']:,} late / {summary['eligible']:,} eligible · "
           f"{unknown:,} with unknown delivery status · {summary['reviewed']:,} eligible orders with ratings")

if filtered.empty:
    st.info("No delivered orders match these filters. Try a broader date range or another category.")

left, right = st.columns([1, 1.2])
with left.container(border=True):
    st.markdown("#### Ratings by delivery status")
    st.caption("Mean rating per order, on a 5-point scale.")
    figure = rating_chart(eligible)
    if figure is None:
        st.info("No eligible customer ratings for this selection.")
    else:
        st.plotly_chart(figure, theme=None, config={"displayModeBar": False})
with right.container(border=True):
    st.markdown("#### Late deliveries by state")
    mode = st.radio("State comparison", ["Late rate", "Late orders"], horizontal=True,
                    label_visibility="collapsed")
    states_for_chart = state_summary(eligible)
    figure = state_chart(states_for_chart, mode, overall_rate)
    if figure is None:
        st.info("No eligible deliveries by state for this selection.")
    else:
        st.plotly_chart(figure, theme=None, config={"displayModeBar": False})
        st.caption("Top 10 states in the selection. Hover to see order counts and the rate.")

st.subheader("Order investigation")
control, export = st.columns([3, 2], vertical_alignment="center")
late_only = control.toggle("Late only", key="late_only")
# Use the same order set for the table and CSV, including rows on other pages.
investigation = filtered.loc[filtered["delivery_status"].eq("Late")] if late_only else filtered
export.download_button("Download filtered CSV", data=lambda: prepare_csv(investigation),
                       file_name="beyond_the_checkout_orders.csv", mime="text/csv",
                       disabled=investigation.empty, on_click="ignore", key="export")
st.caption("The CSV includes every matching row across all pages.")

if investigation.empty:
    st.info("No orders to investigate with these settings.")
else:
    results, detail = st.columns([1.55, 1])
    # A new filter/page context clears the previous row selection.
    context = str((state, category, dates, late_only))
    ordered = investigation.sort_values([PURCHASE, "order_id"], ascending=[False, True])
    with results:
        pages = (len(ordered) + PAGE_SIZE - 1) // PAGE_SIZE
        first, last = st.columns([1.8, 1], vertical_alignment="center")
        first.caption(f"{len(ordered):,} matching orders. Select a row to open its timeline.")
        page = int(last.number_input(f"Page of {pages:,}", min_value=1, max_value=pages,
                                     step=1, key=f"page_{context}"))
        start_index = (page - 1) * PAGE_SIZE
        page_orders = ordered.iloc[start_index : start_index + PAGE_SIZE]
        table = pd.DataFrame({
            "Order ID": page_orders["order_id"].str.slice(0, 12),
            "State": page_orders["customer_state"],
            "Delivery": [
                status_label(status, days) for status, days in
                zip(page_orders["delivery_status"], page_orders["days_vs_estimate"])
            ],
            "Purchased": page_orders[PURCHASE],
            "Rating": page_orders["review_score"],
        })
        table_styles = {"Late": "color: #9A3C21; background-color: #FCE9DF",
                        "On time": "color: #155E54; background-color: #E3F1E9",
                        "Unknown": "color: #4E5150; background-color: #EFF0EE"}
        styled = table.style.map(lambda label: table_styles[label.split(" · ")[0]], subset=["Delivery"])
        selection = st.dataframe(
            styled, hide_index=True, height=390, width="stretch",
            column_config={
                "Purchased": st.column_config.DatetimeColumn(format="YYYY-MM-DD"),
                "Rating": st.column_config.NumberColumn(format="%.2f"),
            },
            selection_mode="single-row", on_select="rerun", key=f"orders_{context}_{page}",
        )
    with detail.container(border=True):
        if selection.selection.rows:
            # Streamlit returns a position within this page, not a DataFrame index.
            order_detail(page_orders.iloc[selection.selection.rows[0]])
        else:
            st.markdown("#### Order timeline")
            st.caption("Select an order to see purchase, carrier handoff, and delivery timestamps.")

st.subheader("Flagged orders")
st.caption("Flags are visible in this browser session and clear when the session ends.")
if st.session_state.flags:
    for flag in reversed(st.session_state.flags):
        # Keep flags that were already open when the app picked up this update.
        if "id" not in flag:
            flag["id"] = uuid4().hex
        with st.container(border=True):
            details, action = st.columns([4, 1], vertical_alignment="center")
            with details:
                st.markdown(f"**{flag['Stage']}**")
                st.caption(f"Order {flag['Order ID']} · {flag['Logged (UTC)']} UTC")
                st.text(flag["Note"])
            action.button("Resolve", key=f"resolve_{flag['id']}",
                          on_click=resolve_flag, args=(flag["id"],))
else:
    st.caption("No open flags.")

with st.expander("Data and definitions"):
    st.markdown(
        "One row per order marked delivered. Late means delivery occurred after the estimated "
        "calendar date. Missing or inconsistent purchase, estimate, or actual delivery dates "
        "produce an Unknown status and are excluded from delivery metrics and rating comparisons. "
        "Multiple reviews are averaged per order. Category filters match any item category on an order."
    )
    st.markdown(
        "[Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) "
        "· [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)"
    )
