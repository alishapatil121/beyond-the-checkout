"""Category rankings for order volume and late deliveries."""

from textwrap import wrap

import plotly.express as px

from charts import DELAY_RUST, GRID, VOLUME_BLUE, style_chart


def category_chart(counts, late_counts=None):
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
