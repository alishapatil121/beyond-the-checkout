# Beyond the Checkout

Which states had the most late deliveries, and how did customers rate those orders? I built this dashboard for BADM 609 to answer those questions with Brazilian marketplace orders from Olist (2016–2018). The original analysis was in Google Colab. This version uses Streamlit for filtering, Plotly for charts, and pandas to prepare the order data.

## Run locally

Use Python 3.12. Download or clone this repository, open a terminal in the project folder, and run:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m streamlit run app.py
```

On macOS or Linux, use `python3.12 -m venv .venv` and replace `.venv\Scripts\python.exe` with `.venv/bin/python`. Open the local URL Streamlit prints, usually `http://localhost:8501`.

The app reads the included `data/olist_delivered.parquet`. It runs without a Colab session, Google Drive mount, Kaggle account, or data download.

## Deploy on Streamlit Community Cloud

1. Put the contents of this project folder at the root of a GitHub repository, including `.streamlit/config.toml` and `data/olist_delivered.parquet`.
2. In [Streamlit Community Cloud](https://share.streamlit.io/), create an app from the GitHub repository and select its branch and `app.py` as the entry point. Use Python 3.12 in Advanced settings.
3. Deploy, then open the generated `streamlit.app` URL and repeat the demo checks below. For a public portfolio link, verify the URL in a signed-out browser window.

[Streamlit deployment instructions](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)

## Class demo

1. Start with all states, categories, and dates. Show **96,478 delivered orders** and a **6.77% late delivery rate**. The rate is 6,534 late orders divided by 96,470 eligible orders.
2. Select **Alagoas (AL)**. Show **21.41%**, or **85 late orders out of 397**. Compare the on-time and late customer ratings.
3. Turn on **Late only** and select a row. Walk through the timeline, then point out the elapsed time before and after carrier handoff. A long gap before handoff suggests looking at order processing and dispatch. A long gap after handoff suggests checking transit and delivery events.
4. Under **Flag for follow-up**, choose a stage such as **In transit**, enter a note such as “Check for gaps in carrier tracking events,” and save. The flag appears under **Flagged orders** and lasts for the browser session.
5. With **Late only** still enabled, download the CSV. The file contains all 85 matching orders across every table page.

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
