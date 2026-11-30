"""Plotly visuals adapted from the Colab prototype."""

from textwrap import wrap

import plotly.express as px
import plotly.graph_objects as go

from analytics import STATE_NAMES

BLUE = "#28637D"
TEAL = "#23746F"
RUST = "#AC502B"
AMBER = "#DE9736"

VOLUME_BLUE = ["#5E91AB", "#28637D", "#173E59"]
VOLUME_TEAL = ["#6DAF9E", "#398B7F", "#16665C"]
DELAY_RUST = ["#D78F68", RUST, "#8E3C22"]
NAVY = "#112D3F"
GRID = "#E1D8C9"


def style_chart(fig):
    fig.update_layout(
        template="plotly_white", height=335, showlegend=False,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=8, r=20, t=25, b=10), font=dict(color=NAVY, size=13),
        bargap=0.43,
    )
    return fig


def rating_chart(eligible):
    ratings = eligible.groupby("delivery_status", as_index=False).agg(
        average_rating=("review_score", "mean"),
        reviewed_orders=("review_score", "count"),
    )
    ratings = ratings.loc[ratings["reviewed_orders"].gt(0)]
    if ratings.empty:
        return None
    fig = px.bar(
        ratings, x="delivery_status", y="average_rating", color="delivery_status",
        text="average_rating", category_orders={"delivery_status": ["On time", "Late"]},
        color_discrete_map={"On time": TEAL, "Late": RUST},
        custom_data=["reviewed_orders"],
    )
    fig.update_traces(
        texttemplate="%{y:.2f}", textposition="outside", cliponaxis=False,
        hovertemplate="%{x}<br>Average rating %{y:.2f} / 5<br>%{customdata[0]:,} reviewed orders<extra></extra>",
    )
    fig.update_xaxes(title=None)
    fig.update_yaxes(title="Average rating / 5", range=[0, 5.35], dtick=1, gridcolor=GRID)
    return style_chart(fig)


def state_chart(states, mode, overall_rate):
    by_rate = mode == "Late rate"
    metric = "late_rate_pct" if by_rate else "late_orders"
    top = states.nlargest(10, metric).sort_values(metric).copy()
    if top.empty:
        return None
    top["state_name"] = top["customer_state"].map(STATE_NAMES).fillna(top["customer_state"])
    fig = px.bar(top, x=metric, y="customer_state", orientation="h", text=metric,
                 custom_data=["state_name", "orders", "late_orders", "late_rate_pct"])
    fig.update_traces(
        marker=dict(color=top[metric], colorscale=DELAY_RUST, cmin=0,
                    cmax=max(float(top[metric].max()), 1), showscale=False),
        texttemplate="%{x:.2f}%" if by_rate else "%{x:,}", textposition="outside",
        cliponaxis=False,
        hovertemplate=("%{customdata[0]}<br>%{customdata[2]:,} late / %{customdata[1]:,} eligible"
                       "<br>Late rate %{customdata[3]:.2f}%<extra></extra>"),
    )
    if by_rate:
        # Use the unfiltered rate so the reference stays fixed when a state is selected.
        fig.add_vline(x=overall_rate, line_dash="dot", line_color=BLUE,
                      annotation_text=f"All orders {overall_rate:.2f}%", annotation_position="top right",
                      annotation_font_color=BLUE, annotation_yshift=12)
    reference = overall_rate if by_rate else 0
    fig.update_xaxes(title=mode, range=[0, max(top[metric].max(), reference, 1) * 1.30],
                     gridcolor=GRID, ticksuffix="%" if by_rate else None)
    fig.update_yaxes(title=None, type="category", automargin=True)
    return style_chart(fig)


def delivery_status_chart(summary):
    if not summary["delivered"]:
        return None

    # The donut shows every delivered order. The late-rate metric uses only eligible orders.
    labels = ["On time", "Late", "Unknown"]
    counts = [summary["eligible"] - summary["late"], summary["late"],
              summary["delivered"] - summary["eligible"]]
    fig = go.Figure(go.Pie(
        labels=labels, values=counts, hole=0.66, sort=False, textinfo="none",
        marker=dict(colors=[TEAL, RUST, AMBER], line=dict(color="#FFFAF1", width=2)),
        hovertemplate="%{label}<br>%{value:,} orders · %{percent:.2%}<extra></extra>",
    ))
    style_chart(fig)
    fig.update_layout(
        showlegend=True,
        legend=dict(orientation="h", x=0.5, xanchor="center", y=-0.12, yanchor="top",
                    itemclick=False, itemdoubleclick=False),
        margin=dict(l=8, r=8, t=12, b=28),
    )
    fig.add_annotation(x=0.5, y=0.5, xref="paper", yref="paper", showarrow=False,
                       text=f"<b>{summary['delivered']:,}</b><br>Delivered",
                       font=dict(size=16, color=NAVY))
    return fig


def order_count_chart(counts, late_counts=None):
    ranking = counts.rename("Orders").to_frame()
    by_rate = late_counts is not None
    ranking["Value"] = ranking["Orders"]
    if by_rate:
        ranking["Late orders"] = late_counts
        ranking["Value"] = 100 * ranking["Late orders"] / ranking["Orders"]
    labels = ranking.sort_values("Value", ascending=False, kind="stable").rename_axis("Group").reset_index()
    custom_data = ["Late orders", "Orders"] if by_rate else None
    fig = px.bar(labels, x="Value", y="Group", orientation="h", text="Value", custom_data=custom_data)
    # Wrap the displayed ticks while keeping the full category name in the hover text.
    wrapped = [wrap(label, width=18) for label in labels["Group"]]
    row_height = max(46, 16 * max(map(len, wrapped)) + 6)
    style_chart(fig)
    fig.update_layout(
        height=max(290, row_height * len(labels) + 44), margin=dict(l=5, r=45, t=8, b=35),
    )
    fig.update_yaxes(
        autorange="reversed", title=None, automargin=True, tickmode="array",
        tickvals=labels["Group"], ticktext=["<br>".join(lines) for lines in wrapped],
    )
    maximum = max(float(labels["Value"].max()), 1)
    fig.update_xaxes(
        gridcolor=GRID, title=None, range=[0, maximum * 1.19],
        ticksuffix="%" if by_rate else None,
    )
    hover = ("%{y}<br>%{x:.2f}% late<br>%{customdata[0]:,} late / "
             "%{customdata[1]:,} eligible orders<extra></extra>") if by_rate else (
                 "%{y}<br>%{x:,} orders<extra></extra>"
             )
    fig.update_traces(
        marker=dict(color=labels["Value"], colorscale=DELAY_RUST if by_rate else VOLUME_BLUE,
                    cmin=0, cmax=maximum, showscale=False),
        texttemplate="%{x:.2f}%" if by_rate else "%{x:,}", textposition="outside",
        cliponaxis=False, hovertemplate=hover,
    )
    return fig


def monthly_orders_chart(counts):
    fig = go.Figure(go.Bar(
        x=counts.index.to_timestamp(), y=counts.to_numpy(),
        marker=dict(color=counts.to_numpy(), colorscale=VOLUME_TEAL, cmin=0,
                    cmax=max(float(counts.max()), 1), showscale=False),
        hovertemplate="%{x|%B %Y}<br>%{y:,} delivered orders<extra></extra>",
    ))
    style_chart(fig)
    fig.update_layout(height=260, margin=dict(l=8, r=16, t=12, b=30))
    fig.update_xaxes(
        tickformat="%b\n%Y", dtick="M2" if len(counts) > 15 else "M1", showgrid=False,
    )
    fig.update_yaxes(gridcolor=GRID, rangemode="tozero", tickformat=",d")
    return fig
