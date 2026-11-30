from datetime import datetime, timezone
from html import escape
from uuid import uuid4
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

from analytics import (
    ACTUAL, ESTIMATED, HANDOFF, PURCHASE, SNAPSHOT, STATE_NAMES,
    elapsed, export_orders, filter_orders, state_summary, status_label, summarize_orders,
)
from category_charts import category_chart
from charts import delivery_status_chart, monthly_orders_chart, rating_chart, state_chart

PAGE_SIZE = 25
STAGES = ["Purchase", "Before carrier handoff", "Carrier handoff", "In transit",
          "Delivery", "After delivery"]

st.set_page_config(page_title="Beyond the Checkout", page_icon="📦", layout="wide")
today = datetime.now(ZoneInfo("America/New_York")).date()
header_date = f"{today:%b} {today.day}, {today.year}"
st.markdown(
    """
    <style>
    [data-testid="stHeader"] {background: transparent;}
    .block-container {max-width: 1370px; padding-top: 2.8rem; padding-bottom: 2rem;}
    .hero {border-radius: 16px; padding: 1.8rem 2.2rem; margin-bottom: .45rem;
      background: linear-gradient(108deg, #112D3F 40%, #28637D);
      color: #FFFAF1; border-bottom: 4px solid #D8AE77;}
    .hero h1 {color: inherit; font-family: Georgia, serif; font-weight: 500;
      letter-spacing: -.035em; font-size: clamp(2.05rem, 4vw, 3.35rem); line-height: 1.1;
      margin: .25rem 0 .45rem; padding: 0;}
    .hero p {color: #F0F6F1; margin: 0;}
    .hero-meta {display: flex; justify-content: space-between; align-items: center;
      flex-wrap: wrap; gap: .3rem .8rem;}
    .hero .view-date {border: 1px solid #90B2BA; border-radius: 8px; padding: .3rem .65rem;
      font-size: .84rem;}
    .hero .dataset {color: #C0DDE0; letter-spacing: .1em; text-transform: uppercase;
      font-size: .75rem; font-weight: 700;}
    [data-testid="stMetricValue"] {font-variant-numeric: tabular-nums;}
    /* Keep native metrics and their help tooltips inside the tinted cards. */
    [class*="st-key-overview_"][data-testid="stVerticalBlock"] {
      min-height: 8.75rem; padding: .9rem; gap: .55rem; border-radius: 12px;
      background: var(--card-fill); border: 1px solid var(--card-edge);
    }
    .st-key-overview_delivered {--card-fill: #DFEDF0; --card-edge: #B4CCD0;}
    .st-key-overview_late_rate {--card-fill: #F8E5D9; --card-edge: #DFB39D;}
    .st-key-overview_delivery_time {--card-fill: #E1EFEB; --card-edge: #B6D1C9;}
    .st-key-overview_days_late {--card-fill: #FAEACF; --card-edge: #DFBF88;}
    .st-key-overview_rating {--card-fill: #EEE7D5; --card-edge: #D7CAAA;}
    [class*="st-key-overview_"] [aria-label$=" icon"] {
      display: inline-grid !important; place-items: center; width: 2rem; height: 2rem;
      background: #FFFAF1B8; border-radius: 8px; font-size: 1.2rem; color: #23596C;
    }
    [class*="st-key-overview_"] [data-testid="stMetricValue"] {
      font-size: clamp(1.45rem, 2.5vw, 2rem);
    }
    [data-testid="stVerticalBlockBorderWrapper"] {border-color: #DBCFBD;}
    [data-testid="stCaptionContainer"] {color: #455F69;}
    .order-timeline {list-style: none; margin: .2rem 0 0; padding: 0;}
    .order-timeline li {position: relative; padding: 0 0 .95rem 3rem;}
    .order-timeline li:last-child {padding-bottom: .25rem;}
    .order-timeline li:not(:last-child)::after {
      content: ""; position: absolute; left: 1.05rem; top: 2.2rem;
      bottom: -.12rem; border-left: 2px solid #7EA6AD;
    }
    .order-timeline {--estimate-ink: #24664E; --estimate-line: #44876B; --estimate-fill: #E4F2E9;}
    .order-timeline.is-late {--estimate-ink: #973E23; --estimate-line: #AC502B; --estimate-fill: #F8E5D9;}
    .order-timeline li:has(+ .timeline-estimate)::after,
    .order-timeline li.timeline-estimate::after {border-left: 2px dashed var(--estimate-line);}
    .timeline-icon {position: absolute; top: 0; left: 0; width: 2.2rem; height: 2.2rem;
      display: grid; place-items: center; border-radius: 50%; background: #FAEACF;
      font: 1.2rem "Material Symbols Rounded"; color: #112D3F;}
    .timeline-estimate strong {color: var(--estimate-ink);}
    .timeline-estimate .timeline-icon {background: var(--estimate-fill); color: var(--estimate-ink);}
    .timeline-date {display: block; color: #456474;}
    .timeline-duration, .order-status {display: inline-block; border-radius: 999px;
      padding: .18rem .62rem; font-size: .82rem;}
    .timeline-duration {margin-top: .35rem; background: #DFEDF0; color: #174A5D;}
    .order-timeline-meta, .timeline-rating {
      display: flex; align-items: center; justify-content: space-between;
      flex-wrap: wrap; gap: .35rem .7rem;
    }
    .order-timeline-meta {color: #456474;}
    .order-status {font-weight: 650; background: #EDE9E1; color: #455F69;}
    .order-status.late {background: #F8E5D9; color: #813D24;}
    .order-status.on-time {background: #E1EFEB; color: #174A5D;}
    .timeline-rating {border-top: 1px solid #DBCFBD; padding-top: .7rem;}
    .timeline-rating .timeline-duration {background: #FAEACF; margin: 0;}
    @media (max-width: 650px) {.hero {padding: 1.3rem;}}
    </style>
    <header class="hero">
      <div class="hero-meta">
        <p class="dataset">Data Source: Olist Brazil · 2016–2018</p>
        <time class="view-date" datetime="__ISO_DATE__">__HEADER_DATE__</time>
      </div>
      <h1>Beyond the Checkout</h1>
      <p>Explore delivery trends, delays, and customer ratings</p>
    </header>
    """.replace("__ISO_DATE__", today.isoformat()).replace("__HEADER_DATE__", header_date),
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


def reset_filters(purchase_range):
    st.session_state.state = None
    st.session_state.category = None
    st.session_state.purchase_range = purchase_range
    st.session_state.late_only = False


def show_category_breakdown(filtered, eligible, heading):
    with st.container(border=True):
        st.markdown(f"#### {heading}")
        mode = st.radio("Category comparison", ["Delivered orders", "Late rate"],
                        horizontal=True, label_visibility="collapsed", key="category_comparison")
        late_counts = None
        # The source lists each category once per order.
        if mode == "Late rate":
            # Use the same valid-date denominator as the dashboard's overall late rate.
            orders = eligible.explode("category_list")
            groups = orders["category_list"].map(category_name)
            is_late = orders["delivery_status"].eq("Late")
            totals = is_late.groupby(groups).agg(["size", "sum"])
            counts, late_counts = totals["size"], totals["sum"]
            if counts.empty:
                st.info("No orders with valid delivery dates match these filters.")
                return
            st.caption("Late orders ÷ orders with valid delivery dates. Hover for counts.")
        else:
            counts = filtered["category_list"].explode().map(category_name).value_counts()
            if counts.empty:
                st.info("No delivered orders match these filters.")
                return
            st.caption("Delivered orders · Scroll to see the full ranking.")
        with st.container(height=290, border=False):
            st.plotly_chart(
                category_chart(counts, late_counts), theme=None,
                config={"displayModeBar": False, "scrollZoom": False},
            )


def show_state_breakdown(counts, heading):
    with st.container(border=True):
        st.markdown(f"#### {heading}")
        if counts.empty:
            st.info("No delivered orders match these filters.")
            return
        st.caption("Darker cells show more delivered orders.")
        table = counts.rename_axis("State").reset_index(name="Delivered orders")
        highest_count = counts.max()

        def shade_count(count):
            lightness = 96 - 18 * count / highest_count
            return f"background-color: hsl(200, 40%, {lightness:.1f}%); color: #112D3F"

        styled = table.style.map(shade_count, subset=["Delivered orders"])
        st.dataframe(
            styled, hide_index=True, height=290,
            column_config={"Delivered orders": st.column_config.NumberColumn(format="localized")},
        )


def resolve_flag(flag_id):
    # Use a unique ID because an order can have more than one follow-up.
    st.session_state.flags = [
        flag for flag in st.session_state.flags if flag["id"] != flag_id
    ]


def order_detail(row):
    st.markdown("#### Order timeline")
    status = row["delivery_status"]
    label = status_label(status, row["days_vs_estimate"])
    status_class = status.lower().replace(" ", "-")
    st.html(
        f'<div class="order-timeline-meta"><span>{escape(state_name(row["customer_state"]))}</span>'
        f'<span class="order-status {escape(status_class)}">{escape(label)}</span></div>'
    )
    st.code(row["order_id"], language=None)

    before = elapsed(row[PURCHASE], row[HANDOFF])
    after = elapsed(row[HANDOFF], row[ACTUAL])
    events = [
        ("Purchased", "shopping_cart", row[PURCHASE], f"Time to ship · {before}"),
        ("Carrier handoff", "local_shipping", row[HANDOFF], ""),
        ("Delivered", "inventory_2", row[ACTUAL], f"Transit time · {after}"),
    ]
    estimate = row[ESTIMATED]
    estimate_index = 2
    if pd.notna(estimate) and pd.notna(row[ACTUAL]):
        estimate_index = 3
        # The estimate has day precision. Put it before the first event on a later date.
        for index, (_, _, timestamp, _) in enumerate(events):
            if pd.notna(timestamp) and timestamp.normalize() > estimate.normalize():
                estimate_index = index
                break
    events.insert(estimate_index, ("Estimated delivery", "event", estimate, ""))

    # Keep the status, timestamps, and duration text readable without the icons.
    timeline_class = "order-timeline is-late" if status == "Late" else "order-timeline"
    timeline = [f'<ol class="{timeline_class}" aria-label="Delivery milestones">']
    for stage, icon, timestamp, duration in events:
        is_estimate = stage == "Estimated delivery"
        class_name = ' class="timeline-estimate"' if is_estimate else ""
        timeline.append(
            f'<li{class_name}><span class="timeline-icon" aria-hidden="true">{icon}</span>'
            f'<strong>{stage}</strong><span class="timeline-date">'
            f'{escape(display_time(timestamp, date_only=is_estimate))}</span>'
        )
        if duration:
            timeline.append(f'<span class="timeline-duration">{escape(duration)}</span>')
        timeline.append("</li>")
    timeline.append("</ol>")
    st.html("".join(timeline))

    rating = format_value(row["review_score"], " / 5")
    review_count = row["review_count"]
    review_label = "review" if review_count == 1 else "reviews"
    st.html(
        '<div class="timeline-rating"><strong>Customer rating</strong>'
        f'<span class="timeline-duration">{escape(rating)} ({review_count} {review_label})</span></div>'
    )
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
    a, b, c, reset = st.columns([1, 1.2, 1.1, .62], vertical_alignment="bottom")
    state = a.selectbox("Customer state", [None, *states], format_func=state_name, key="state")
    category = b.selectbox("Product category", [None, *categories], format_func=category_name,
                           key="category")
    dates = c.date_input("Purchase date range", (first_date, last_date),
                         min_value=first_date, max_value=last_date, key="purchase_range")
    reset.button("Reset filters", on_click=reset_filters, args=((first_date, last_date),))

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
for col, key, icon, label, value, help_text in zip(
    cards,
    ["delivered", "late_rate", "delivery_time", "days_late", "rating"],
    ["inventory_2", "schedule", "local_shipping", "event_busy", "star"],
    ["Delivered orders", "Late delivery rate", "Avg. delivery time", "Avg. days late", "Avg. rating"],
    [f"{summary['delivered']:,}", format_value(summary["late_rate"], "%"),
     format_value(summary["delivery_days"], " d"), format_value(summary["days_late"], " d"),
     format_value(summary["rating"], " / 5")],
    ["All orders marked delivered", "Late orders divided by eligible delivered orders",
     "Elapsed days from purchase to customer delivery", "Calendar days past estimate among late orders",
     "Mean of eligible reviewed orders’ average scores"],
):
    with col.container(key=f"overview_{key}"):
        st.markdown(f":material/{icon}:")
        st.metric(label, value, help=help_text)
st.caption(f"{summary['late']:,} late / {summary['eligible']:,} eligible · "
           f"{unknown:,} with unknown delivery status · {summary['reviewed']:,} eligible orders with ratings")

if filtered.empty:
    st.info("No delivered orders match these filters. Try a broader date range or another category.")

mix, left, right = st.columns([0.9, 1, 1.35])
with mix.container(border=True):
    st.markdown("#### Delivery status")
    st.caption("Share of delivered orders in this selection.")
    figure = delivery_status_chart(summary)
    if figure is None:
        st.info("No deliveries for this selection.")
    else:
        st.plotly_chart(figure, theme=None, config={"displayModeBar": False})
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

with st.container(border=True, key="monthly_orders"):
    st.markdown("#### Orders by purchase month")
    st.caption("Delivered orders grouped by when they were placed.")
    purchase_months = filtered[PURCHASE].dropna().dt.to_period("M")
    if purchase_months.empty:
        st.info("No purchase dates for this selection.")
    else:
        # Keep quiet months visible so gaps are shown as zero orders.
        months = pd.period_range(start, end, freq="M")
        monthly_counts = purchase_months.value_counts().reindex(months, fill_value=0)
        st.plotly_chart(monthly_orders_chart(monthly_counts), theme=None,
                        config={"displayModeBar": False})

if category is None or state is None:
    with st.container(key="order_breakdown"):
        st.subheader("Order breakdown")
        if state is None and category is None:
            category_panel, state_panel = st.columns(2)
        else:
            category_panel = state_panel = st.container()

        if category is None:
            category_heading = f"Orders by category · {state_name(state)}" if state else "Orders by category"
            with category_panel:
                show_category_breakdown(filtered, eligible, category_heading)
        if state is None:
            state_counts = filtered["customer_state"].map(state_name, na_action="ignore").fillna("Unknown").value_counts()
            state_heading = f"Orders by state · {category_name(category)}" if category else "Orders by state"
            with state_panel:
                show_state_breakdown(state_counts, state_heading)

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
        table_styles = {"Late": "color: #813D24; background-color: #F8E5D9",
                        "On time": "color: #174A5D; background-color: #E1EFEB",
                        "Unknown": "color: #455F69; background-color: #EDE9E1"}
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
