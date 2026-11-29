import io
import unittest

import pandas as pd

from analytics import PURCHASE, SNAPSHOT, elapsed, export_orders, filter_orders, summarize_orders


class OlistAnalysisTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.orders = pd.read_parquet(SNAPSHOT)

    def test_overall_demo_baseline(self):
        summary = summarize_orders(self.orders)
        self.assertTrue(self.orders["order_id"].is_unique)
        self.assertEqual(summary["delivered"], 96_478)
        self.assertEqual(summary["eligible"], 96_470)
        self.assertEqual(summary["late"], 6_534)
        self.assertAlmostEqual(summary["late_rate"], 6.77, places=2)

    def test_alagoas_baseline_and_csv(self):
        orders = filter_orders(self.orders, state="AL")
        summary = summarize_orders(orders)
        self.assertEqual(summary["delivered"], 397)
        self.assertEqual(summary["late"], 85)
        self.assertAlmostEqual(summary["late_rate"], 21.41, places=2)
        late = orders.loc[orders["delivery_status"].eq("Late")]
        exported = pd.read_csv(io.BytesIO(export_orders(late)))
        self.assertEqual(len(exported), 85)
        self.assertTrue(exported["delivery_status_label"].str.startswith("Late · ").all())

    def test_category_filter_keeps_multi_category_order_once(self):
        row = self.orders.loc[self.orders["category"].eq("Multiple categories")].iloc[0]
        for category in row["category_list"]:
            filtered = filter_orders(self.orders, category=category)
            self.assertEqual(filtered["order_id"].eq(row["order_id"]).sum(), 1)

    def test_end_date_includes_purchases_after_midnight(self):
        row = self.orders.loc[self.orders[PURCHASE].dt.hour.gt(0)].iloc[0]
        date = row[PURCHASE].date()
        orders = filter_orders(self.orders, start_date=date, end_date=date)
        self.assertTrue(orders["order_id"].eq(row["order_id"]).any())
        self.assertTrue(orders[PURCHASE].dt.date.eq(date).all())

    def test_unavailable_or_inconsistent_handoff_intervals(self):
        start = pd.Timestamp("2018-01-01 10:00")
        self.assertEqual(elapsed(start, pd.NaT), "Unavailable")
        self.assertEqual(elapsed(start, start - pd.Timedelta(hours=1)), "Unavailable")
        self.assertEqual(elapsed(start, start + pd.Timedelta(hours=12)), "12.0 hours")


if __name__ == "__main__":
    unittest.main()
