# Beyond the Checkout

A Streamlit dashboard for investigating delivery delays and customer ratings in Olist’s Brazilian marketplace orders (2016–2018). Filter by state, product category, and purchase date to compare delivery performance or open an order to see its delivery timeline.

[Open the live dashboard](https://beyond-the-checkout.streamlit.app/)

## Example: Investigating late orders in Alagoas

Select **Alagoas (AL)** in the state filter. The late rate rises from **6.77%** overall to **21.41%** in Alagoas (85 of 397 orders).

In **Order investigation**, turn on **Late only** and open the first row. The order arrived five days late and spent 10.2 days before carrier handoff and 19.2 days after. The timeline gives you a starting point for checking dispatch records or carrier tracking.

Use **Flag for follow-up** to save a note against a delivery stage for the current session. Click **Resolve** beside a flag to remove it. **Download filtered CSV** exports all 85 late orders across every page.

## Run locally

Use Python 3.12. Download or clone this repository, open a terminal in the project folder, and run:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m streamlit run app.py
```

On macOS or Linux, use `python3.12 -m venv .venv` and replace `.venv\Scripts\python.exe` with `.venv/bin/python`. Open the local URL Streamlit prints, usually `http://localhost:8501`.

The order data is included in `data/olist_delivered.parquet`.

For a hosted copy, use this repository’s `main` branch and `app.py` as the entry point in [Streamlit Community Cloud](https://share.streamlit.io/).

## Findings

| Scope | Delivered | Eligible | Late | Late rate |
| --- | ---: | ---: | ---: | ---: |
| All states | 96,478 | 96,470 | 6,534 | 6.77% |
| Alagoas (AL) | 397 | 397 | 85 | 21.41% |
| São Paulo (SP) | 40,501 | 40,494 | 1,820 | 4.49% |

Alagoas had the highest late rate. São Paulo had the most late orders because it handled a much higher order volume. A team looking to reduce the total number of delays could start in São Paulo, while a team investigating where the promise was missed most often could start in Alagoas.

Orders delivered on time averaged **4.29/5** (89,443 rated orders), while late orders averaged **2.27/5** (6,381 rated orders). The ratings alone cannot tell us what caused a low score. The order timeline shows whether to start by checking dispatch or what happened after the carrier received the order.

## Data and methodology

The source is the [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), published on Kaggle. The bundled order-level extract is an adaptation under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). It omits raw review text, customer identifiers, and fields outside the dashboard.

- Start with orders marked `delivered`. Orders with missing purchase, actual, or estimated dates, actual delivery before purchase, or an estimated date before the purchase calendar date have an **Unknown** status. They count as delivered but are excluded from delivery performance and rating summaries.
- An order is late if the actual delivery calendar date is after the estimated calendar date. Delivery time is elapsed days from purchase to actual delivery. Average days late uses late orders only.
- Average multiple review scores per order before comparing groups. Orders without reviews are excluded from rating averages.
- The category filter matches any category on an order. A multi-category order appears once. The date filter includes the entire final day.
- State comparisons use the current dashboard filters and show the ten highest values for the chosen measure. The rate chart marks the overall late rate from the complete dataset. Hover over a bar to see its denominator.
- **Late only** applies to the order table and CSV. The overview and charts continue to describe the full state, category, and date selection.

To regenerate the snapshot from the original Kaggle ZIP or a folder of extracted CSVs:

```bash
python analytics.py path/to/olist.zip
python -m unittest discover -s tests
```
