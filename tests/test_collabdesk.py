import unittest

from collabdesk.analytics import stats
from collabdesk.db import DB
from collabdesk.documents import invoice_html, invoice_totals, mediakit_html, upi_link
from collabdesk.rates import estimate_rate, rate_card


class TestRates(unittest.TestCase):
    def test_estimate(self):
        r = estimate_rate(100000, 50000, 4.0, "tech", "integration_60s")
        self.assertEqual(r["fair"], 37500)
        self.assertLess(r["low"], r["fair"])
        self.assertGreater(r["high"], r["fair"])

    def test_fallback_views_and_engagement(self):
        r = estimate_rate(100000, 0, 8.0, "finance", "dedicated_video")
        self.assertIn("est.", r["basis"])
        self.assertGreater(r["fair"], 0)

    def test_bad_deliverable(self):
        with self.assertRaises(ValueError):
            estimate_rate(1, 1, 1, "tech", "nope")

    def test_rate_card_all(self):
        self.assertEqual(len(rate_card({"followers": 1000})), 6)


class TestDocuments(unittest.TestCase):
    def test_gst_intra(self):
        t = invoice_totals(100000, 18, intra_state=True)
        self.assertEqual((t["cgst"], t["sgst"], t["total"]), (9000, 9000, 118000))

    def test_gst_inter(self):
        t = invoice_totals(100000, 18, intra_state=False)
        self.assertEqual((t["igst"], t["total"]), (18000, 118000))

    def test_upi(self):
        self.assertTrue(upi_link("a@upi", "A B", 100).startswith("upi://pay?pa=a%40upi"))


class TestFlow(unittest.TestCase):
    def setUp(self):
        self.db = DB(":memory:")
        self.db.set_profile(name="Creator", handle="@c", niche="tech",
                            followers=100000, avg_views=50000,
                            engagement_rate=4.0, upi_id="c@upi")

    def test_deal_to_paid(self):
        b = self.db.add_brand("Brand")
        d = self.db.add_deal(b, "Integration", 50000)
        dv = self.db.add_deliverable(d, "integration_60s", due="2020-01-01")
        self.assertEqual(len(stats(self.db)["overdue_deliverables"]), 1)
        self.db.complete_deliverable(dv, "https://example.com/v")
        inv = self.db.create_invoice(d)
        self.assertEqual(self.db.deal(d)["stage"], "invoiced")
        self.assertEqual(stats(self.db)["unpaid_total"], 50000)
        self.db.mark_paid(inv["id"])
        s = stats(self.db)
        self.assertEqual(s["paid_total"], 50000)
        self.assertEqual(s["win_rate_pct"], 100.0)

    def test_html_escapes(self):
        b = self.db.add_brand("<script>x</script>")
        d = self.db.add_deal(b, "Deal <b>", 1000)
        inv = self.db.create_invoice(d)
        html = invoice_html(self.db.profile(), self.db.deal(d), inv)
        self.assertNotIn("<script>x</script>", html)
        self.assertIn("INV-", html)
        self.assertIn("Rate card", mediakit_html(self.db.profile(),
                                                 rate_card(self.db.profile())))

    def test_bad_stage(self):
        b = self.db.add_brand("B")
        with self.assertRaises(ValueError):
            self.db.add_deal(b, "x", stage="nope")


if __name__ == "__main__":
    unittest.main()
