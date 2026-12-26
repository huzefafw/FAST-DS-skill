"""Checks against the official worked examples and made-up people. Run: python -m unittest discover tests"""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "fast-ds-helper"
sys.path.insert(0, str(ROOT / "scripts"))
from build import recalculate  # noqa: E402
from fastds_calc import CaseError, calculate  # noqa: E402
from fastds_report import build as report  # noqa: E402
from fastds_text import headline, money  # noqa: E402
from fastds_workbook import build as workbook  # noqa: E402

YES = {"resident_in_relevant_years": "yes", "proceeds_of_crime_case": "no", "black_money_assessment_done": "no",
       "black_money_penalty_done": "no", "form2_already_accepted": "no"}


def case(assets=(), income=(), **more):
    return {"as_of": "2026-12-20", "checks": dict(YES), "assets": list(assets), "income": list(income), **more}


def asset(i, **k):
    return {"id": i, "description": f"Asset {i}", "type": "other", "country": "UK", "currency": "INR", "acquired": "2018-05-01",
            "cost": 0, "valuer_value": 0, "source": "taxed", "schedule_fa": "missed", **k}


def bank(i, deposits, **k):
    a = asset(i, **{"type": "bank_account", "deposits": deposits, **k})
    a.pop("valuer_value"), a.pop("cost")
    return a


def inc(i, amount, **k):
    return {"id": i, "description": f"Income {i}", "when": "2020-21", "currency": "INR", "amount": amount, "treatment": "fast_ds", **k}


class OfficialExamples(unittest.TestCase):
    def test_rule4_illustration1(self):
        r = calculate(case([bank("A", 6000000, source="untaxed")], [inc("I", 2000000)]))
        self.assertEqual(r["payable"]["total"], 4800000)
        self.assertEqual(r["status"], "fits")

    def test_rule4_illustration2_flat_fee(self):
        r = calculate(case([asset("P", type="immovable_property", cost=20000000, valuer_value=30000000, source="non_resident", acquired="2015-06-01")]))
        self.assertEqual((r["part_c"]["4(iv)"], r["payable"]["total"]), (30000000, 100000))

    def test_rule4_illustration3_over(self):
        r = calculate(case([asset("M", valuer_value=25000000), asset("S", valuer_value=40000000)]))
        self.assertEqual((r["verdict5"], r["status"]), ("over", "over"))

    def test_faq80_indexed_gift(self):
        a = asset("G", type="immovable_property", currency="USD", cost=40000, acquired="2017-09-01")
        a.pop("valuer_value")
        # The FAQ rounds the dollar value first and prints Rs 52,89,472.
        self.assertAlmostEqual(calculate(case([a]))["part_c"]["4(v)"], 5289472, delta=60)

    def test_faq92_before_2001(self):
        a = asset("O", currency="USD", cost=1000, value_2001=2000, acquired="1995-01-10")
        a.pop("valuer_value")
        self.assertAlmostEqual(calculate(case([a]))["assets"][0]["value_fc"], 7600)

    def test_rule3_3_reinvestment(self):
        r = calculate(case([bank("B", 7000000, reinvested=3000000), asset("H2", type="immovable_property", valuer_value=5000000)]))
        self.assertEqual(r["part_c"]["4(vi)"], 9000000)


class MadeUpPeople(unittest.TestCase):
    def test_result_depends_on_reading(self):
        held = asset("H", valuer_value=43000000)
        sold = asset("S", cost=5000000, sold_on="2021-01-05", sale_price=9000000)
        new = asset("N", valuer_value=8000000, schedule_fa="reported")
        r = calculate(case([held, sold, new]))
        self.assertEqual([v for _, v, _ in r["five"]], [43000000, 52000000, 51000000, 60000000])
        self.assertEqual(r["status"], "depends")
        r = calculate(case([held, sold, new], include_sold=False))
        self.assertEqual((r["part_c"]["4(vi)"], r["status"]), (43000000, "depends"))

    def test_loss_is_not_set_off_in_main_figure(self):
        r = calculate(case(income=[inc("G", 900000), inc("L", -400000)]))
        self.assertEqual(r["part_c"]["4(iii)"], 900000)
        self.assertEqual(r["one"][-1][1], 500000)

    def test_mixed_money_moves_whole_asset(self):
        r = calculate(case([asset("X", valuer_value=2000000, source="mixed", schedule_fa="reported")]))
        self.assertEqual((r["part_c"]["4(i)"], r["payable"]["total"]), (2000000, 1200000))

    def test_joint_pounds(self):
        a = bank("J", 10000, currency="GBP", share_pct=50)
        with self.assertRaises(CaseError):
            calculate(case([a]))
        r = calculate(case([a], rates={"GBP": {"rate": 120.0, "source": "made up for this test"}}))
        self.assertAlmostEqual(r["part_c"]["4(v)"], 600000)

    def test_quoted_uses_higher_of_cost_and_average(self):
        a = asset("Q", type="quoted_share", quantity=10, cost=2000, day_low=140, day_high=160)
        a.pop("valuer_value")
        self.assertEqual(calculate(case([a]))["part_c"]["4(v)"], 2000)
        self.assertEqual(calculate(case([{**a, "cost": 900}]))["part_c"]["4(v)"], 1500)

    def test_window_closed(self):
        r = calculate(case([asset("A", valuer_value=100)], as_of="2027-01-02"))
        self.assertEqual((r["status"], r["dates"]), ("closed", {}))
        self.assertIn("closed on 31 December 2026", headline(r))
        r = calculate(case([asset("A", valuer_value=100)], as_of="2027-02-10", form1_filed_on="2026-12-30", form2_received_on="2027-01-20"))
        self.assertEqual((r["window"], str(r["dates"]["pay_by"]), str(r["dates"]["pay_outer"])), ("filed", "2027-03-31", "2027-05-31"))

    def test_extension_needs_a_source(self):
        with self.assertRaises(CaseError):
            calculate(case([asset("A")], last_date_form1="2027-03-31"))

    def test_gates(self):
        c = case([asset("A", valuer_value=100)])
        c["checks"]["proceeds_of_crime_case"] = "yes"
        self.assertEqual(calculate(c)["status"], "blocked")
        c["checks"]["proceeds_of_crime_case"] = "unknown"
        self.assertEqual(calculate(c)["status"], "incomplete")
        self.assertEqual(calculate(case([asset("A", valuer_value=100, source="unknown")]))["status"], "incomplete")
        self.assertEqual(calculate(case([asset("A", valuer_value=100, schedule_fa="reported")]))["status"], "nothing")

    def test_private_numbers_are_refused(self):
        for text in ("ABCDE1234F", "1234 5678 9012"):
            with self.assertRaises(CaseError):
                calculate(case([asset("A", description=text)]))

    def test_small_years(self):
        y = [{"fy": "2018-19", "status": "missed", "peak_inr_without_property": 2000000}, {"fy": "2019-20", "status": "missed", "peak_inr_without_property": 2000001}]
        self.assertEqual(calculate(case([asset("A", valuer_value=5)], schedule_fa_years=y))["exposure"]["years"], 1000000)

    def test_indian_grouping(self):
        self.assertEqual([money(x) for x in (0, 999, 1000, 100000, 12345678, -250000)], ["0", "999", "1,000", "1,00,000", "1,23,45,678", "-2,50,000"])


class Files(unittest.TestCase):
    def test_report_and_workbook_agree(self):
        example = json.loads((ROOT / "assets/example_case.json").read_text())
        hard = copy.deepcopy(example)
        hard["assets"] += [asset("=1+1", description="=cmd & <b>odd</b> name", valuer_value=60000000), bank("U", 500, source="unknown", type="broker_cash"),
                           {k: v for k, v in asset("I", currency="USD", cost=40000, acquired="2017-09-01").items() if k != "valuer_value"}]
        hard["income"] += [inc("L", -100, when="2020-21"), inc("R", 5000, treatment="return")]
        empty_income = case([asset("A", valuer_value=100)])
        only_income = case(income=[inc("I", 100)])
        closed = {**example, "as_of": "2027-02-01"}
        for c in (example, hard, empty_income, only_income, closed):
            r = calculate(c)
            with tempfile.TemporaryDirectory() as t:
                report(r, Path(t, "r.pdf"))
                workbook(r, Path(t, "w.xlsx"))
                got = recalculate(Path(t, "w.xlsx"))
            if got:
                for a, b in zip(got, (r["part_c"]["4(iii)"], r["part_c"]["4(vi)"], r["payable"]["total"])):
                    self.assertAlmostEqual(a, b, delta=2)


if __name__ == "__main__":
    unittest.main()
