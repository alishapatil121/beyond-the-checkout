"""Plotly visuals adapted from the Colab prototype."""

import plotly.express as px
import plotly.graph_objects as go

from analytics import STATE_NAMES

BLUE = "#4B6B88"
ROSE = "#C9787B"
PEACH = "#F6C89F"
NAVY = "#1B2A44"
GRID = "#E8DEE6"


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
        color_discrete_map={"On time": BLUE, "Late": ROSE},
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
        marker_color=ROSE if by_rate else BLUE,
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
        marker=dict(colors=[BLUE, ROSE, PEACH], line=dict(color="#FFFFFF", width=2)),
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
