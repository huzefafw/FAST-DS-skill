"""FAST-DS calculations. Reads a case dict, returns a result dict. No files, no network."""
import calendar
import json
import re
from datetime import date
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / "assets"
SCHEME = json.loads((ASSETS / "scheme.json").read_text(encoding="utf-8"))
OPEN_POINTS = json.loads((ASSETS / "open_points.json").read_text(encoding="utf-8"))

TYPES = {
    "quoted_share": ("Quoted shares or securities", "A5(a)"),
    "bank_account": ("Bank account", "A1"),
    "broker_cash": ("Cash in a brokerage account", "A1 or A6, ask the CA"),
    "immovable_property": ("Immovable property", "A2"),
    "jewellery": ("Bullion or jewellery", "A3"),
    "art": ("Artistic work", "A4"),
    "unquoted_equity": ("Unquoted equity shares", "A5(b)"),
    "unquoted_other": ("Other unquoted securities", "A5(c)"),
    "partnership": ("Interest in a firm, AOP or LLP", "A6"),
    "other": ("Other asset", "A6"),
}
DEPOSIT_TYPES = ("bank_account", "broker_cash")
SOURCES = {
    "taxed": ("Income already taxed in India", "2(b)"),
    "non_resident": ("Foreign income while non-resident", "2(a)"),
    "untaxed": ("Untaxed or unexplained money", "1(a)"),
    "mixed": ("Partly untaxed money", "1(a)"),
    "unknown": ("Not known yet", None),
}
FA_STATUS = {
    "missed": "Missing from Schedule FA",
    "zero_values": "Listed with zero or wrong values",
    "listed_later": "Missed at first, listed in a later return",
    "reported": "Reported on time",
    "first_due_later": "First due in a later return",
}
IN_SCOPE = ("missed", "zero_values", "listed_later")
TREATMENTS = {
    "fast_ds": "Declare in Form 1",
    "return": "Put right in an updated or revised return",
    "already_taxed": "Already taxed in India",
}
ANSWERS = ("yes", "no", "unknown")
CHECKS = {
    "resident_in_relevant_years": "Resident in India now, or in the year the income arose or the asset was acquired",
    "proceeds_of_crime_case": "A money-laundering (PMLA) case is open on any of this money",
    "black_money_assessment_done": "A Black Money Act assessment is complete for any of these years",
    "black_money_penalty_done": "A Black Money Act penalty case on these assets is complete",
    "form2_already_accepted": "Form 2 has already been issued on an earlier Form 1",
}


class CaseError(Exception):
    """The case file has problems. str() lists them all, one per line."""


def fy_of(text):
    """'2019-05-04' or '2019-20' -> '2019-20'."""
    if re.fullmatch(r"\d{4}-\d{2}", text) and (int(text[:4]) + 1) % 100 == int(text[5:]):
        return text
    d = date.fromisoformat(text)
    y = d.year if d.month >= 4 else d.year - 1
    return f"{y}-{(y + 1) % 100:02d}"


def month_end(d, months):
    m = d.month - 1 + months
    y, m = d.year + m // 12, m % 12 + 1
    return date(y, m, calendar.monthrange(y, m)[1])


def _number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def validate(case):
    errs = []

    def scan(v, where):
        if isinstance(v, dict):
            for k, x in v.items():
                scan(x, f"{where}.{k}" if where else k)
        elif isinstance(v, list):
            for i, x in enumerate(v):
                scan(x, f"{where}[{i}]")
        elif isinstance(v, (str, int)) and not isinstance(v, bool):
            s = str(v)
            if re.search(r"\b[A-Z]{5}\d{4}[A-Z]\b", s, re.I):
                errs.append(f"{where}: looks like a PAN. Remove it; the report does not need it.")
            if isinstance(v, str) and re.search(r"\b\d{4}[ -]?\d{4}[ -]?\d{4}\b", s):
                errs.append(f"{where}: looks like an Aadhaar number. Remove it.")
    scan(case, "")

    def day(v, where, needed=True):
        if v in (None, ""):
            if needed:
                errs.append(f"{where}: a date is needed (YYYY-MM-DD).")
            return
        try:
            date.fromisoformat(v)
        except (TypeError, ValueError):
            errs.append(f"{where}: '{v}' is not a date in the form YYYY-MM-DD.")

    def year(v, where):
        try:
            fy_of(v)
        except (TypeError, ValueError):
            errs.append(f"{where}: '{v}' is not a date or a financial year such as 2019-20.")

    def num(row, key, where, needed=False, signed=False):
        v = row.get(key)
        if v is None:
            if needed:
                errs.append(f"{where}: '{key}' is needed.")
        elif not _number(v):
            errs.append(f"{where}: '{key}' must be a plain number, not '{v}'.")
        elif v < 0 and not signed:
            errs.append(f"{where}: '{key}' cannot be negative.")

    def choice(v, allowed, where):
        if v not in allowed:
            errs.append(f"{where}: '{v}' is not one of {', '.join(allowed)}.")

    day(case.get("as_of"), "as_of")
    for k in ("form1_filed_on", "form2_received_on", "last_date_form1"):
        day(case.get(k), k, needed=False)
    if case.get("last_date_form1") and not case.get("last_date_source"):
        errs.append("last_date_form1: give last_date_source, the official notification that changed the date.")
    for k in CHECKS:
        choice(case.get("checks", {}).get(k, "unknown"), ANSWERS, f"checks.{k}")

    rates = {"INR": 1.0, "USD": SCHEME["usd_inr"]}
    for cur, r in case.get("rates", {}).items():
        if not isinstance(r, dict) or not _number(r.get("rate")) or r["rate"] <= 0 or not r.get("source"):
            errs.append(f"rates.{cur}: give a rate above zero and its source.")
        else:
            rates[cur] = r["rate"]

    seen = set()

    def common(row, where):
        i = row.get("id")
        if not i:
            errs.append(f"{where}: 'id' is needed.")
        elif i in seen:
            errs.append(f"{where}: id '{i}' is used twice.")
        seen.add(i)
        if row.get("currency") not in rates:
            errs.append(f"{where}: no 31 March 2026 rate for currency '{row.get('currency')}'. Add it under rates.")
        num(row, "share_pct", where)
        if _number(row.get("share_pct")) and row["share_pct"] > 100:
            errs.append(f"{where}: 'share_pct' cannot be above 100.")

    assets, income = case.get("assets", []), case.get("income", [])
    if not assets and not income:
        errs.append("The case has no assets and no income.")
    for n, a in enumerate(assets):
        w = f"assets[{n}] ({a.get('id', '?')})"
        common(a, w)
        choice(a.get("type"), TYPES, f"{w} type")
        choice(a.get("source"), SOURCES, f"{w} source")
        choice(a.get("schedule_fa"), FA_STATUS, f"{w} schedule_fa")
        year(a.get("acquired"), f"{w} acquired")
        for k in ("quantity", "cost", "day_low", "day_high", "valuer_value", "value_2001", "deposits",
                  "redeposits", "sale_price", "fmv_on_transfer", "reinvested"):
            num(a, k, w)
        t, sold = a.get("type"), a.get("sold_on")
        if t in DEPOSIT_TYPES:
            num(a, "deposits", w, needed=True)
            if sold:
                errs.append(f"{w}: Rule 3(2) does not cover accounts. Leave out sold_on.")
            if (a.get("redeposits") or 0) > (a.get("deposits") or 0):
                errs.append(f"{w}: 'redeposits' is more than 'deposits'.")
        else:
            num(a, "cost", w, needed=True)
        if sold:
            day(sold, f"{w} sold_on")
            num(a, "sale_price", w, needed=True)
            try:
                if date.fromisoformat(sold) > date.fromisoformat(SCHEME["valuation_date"]):
                    errs.append(f"{w}: sold after 31 March 2026, so it was still held on that day. Leave out sold_on.")
            except (TypeError, ValueError):
                pass
        elif t == "quoted_share":
            for k in ("quantity", "day_low", "day_high"):
                num(a, k, w, needed=True)
            if _number(a.get("day_low")) and _number(a.get("day_high")) and a["day_low"] > a["day_high"]:
                errs.append(f"{w}: 'day_low' is above 'day_high'.")
        elif t == "partnership":
            num(a, "valuer_value", w, needed=True)
    for n, r in enumerate(income):
        w = f"income[{n}] ({r.get('id', '?')})"
        common(r, w)
        choice(r.get("treatment"), TREATMENTS, f"{w} treatment")
        year(r.get("when"), f"{w} when")
        num(r, "historic_rate", w)
        num(r, "invested_in_declared_asset", w)
        if r.get("amount") is None:
            num(r, "proceeds", w, needed=True)
            num(r, "cost", w, needed=True)
        else:
            num(r, "amount", w, signed=True)
    for n, y in enumerate(case.get("schedule_fa_years", [])):
        w = f"schedule_fa_years[{n}]"
        year(y.get("fy"), w)
        choice(y.get("status"), ("missed", "zero_values", "reported", "not_due"), f"{w} status")
        num(y, "peak_inr_without_property", w)
        choice(y.get("had_property", "no"), ANSWERS, f"{w} had_property")
    if errs:
        raise CaseError("\n".join(dict.fromkeys(errs)))
    return rates


def value_asset(a, rates):
    """Rule 3 value. Returns the pieces so the workbook can rebuild it as a formula."""
    t = a["type"]
    cost = float(a.get("cost") or 0)
    second, index = 0.0, 1.0
    acquired = fy_of(a["acquired"])
    if t in DEPOSIT_TYPES:
        basis = "deposits"
        cost = float(a["deposits"]) - float(a.get("redeposits") or 0)
        note = "All deposits since opening, less money put back from the same account. Rule 3(1)(e)"
    elif a.get("sold_on"):
        basis, second = "higher", float(a["sale_price"])
        note = "Higher of cost and sale price. Rule 3(2)"
        if a.get("fmv_on_transfer") is not None:
            second = float(a["fmv_on_transfer"])
            note = "Higher of cost and value on the transfer date, as the price was not full. Rule 3(2) proviso"
    elif t == "quoted_share":
        basis, second = "higher", a["quantity"] * (a["day_low"] + a["day_high"]) / 2
        note = "Higher of cost and the average of the day's high and low. Rule 3(1)(c)(i)"
    elif a.get("valuer_value") is not None:
        basis, second = "higher", float(a["valuer_value"])
        note = "Higher of cost and the valued amount. Rule 3(1)"
        if t == "partnership":
            basis, cost, second = "deposits", float(a["valuer_value"]), 0.0
            note = "Member's share of net assets. Rule 3(1)(f)"
    else:
        basis = "indexed"
        if acquired < "2001-02":
            cost, acquired_index = max(cost, float(a.get("value_2001") or 0)), 100
        else:
            acquired_index = SCHEME["cii"].get(acquired, SCHEME["cii_valuation_year_faq"])
        if acquired >= "2025-26":
            acquired_index = SCHEME["cii_valuation_year_faq"]
        index = SCHEME["cii_valuation_year_faq"] / acquired_index
        note = "No valuation, so cost raised by the inflation index. Proviso to Rule 3(1)"
    gross = cost * index if basis == "indexed" else max(cost, second) if basis == "higher" else cost
    less = float(a.get("reinvested") or 0)
    share = float(a.get("share_pct", 100)) / 100
    value = max(gross - less, 0) * share
    return dict(basis=basis, cost=cost, second=second, index=index, less=less, share=share,
                value_fc=value, rate=rates[a["currency"]], value_inr=value * rates[a["currency"]], note=note)


def calculate(case):
    rates = validate(case)
    as_of = date.fromisoformat(case["as_of"])
    last = date.fromisoformat(case.get("last_date_form1") or SCHEME["last_date_form1"])
    filed = date.fromisoformat(case["form1_filed_on"]) if case.get("form1_filed_on") else None
    include_sold = case.get("include_sold", True)

    assets = []
    for a in case.get("assets", []):
        v = value_asset(a, rates)
        row = SOURCES[a["source"]][1]
        untaxed = row == "1(a)"
        sold = bool(a.get("sold_on"))
        in_scope = untaxed or a["schedule_fa"] in IN_SCOPE
        declared = bool(row) and in_scope and (include_sold or not sold)
        assets.append({**a, **v, "row": row, "sold": sold, "in_scope": in_scope, "declared": declared,
                       "acquired_fy": fy_of(a["acquired"])})

    income = []
    for r in case.get("income", []):
        share = float(r.get("share_pct", 100)) / 100
        amt = float(r["amount"]) if r.get("amount") is not None else float(r["proceeds"]) - float(r["cost"])
        net = (max(amt - float(r.get("invested_in_declared_asset") or 0), 0) if amt > 0 else amt) * share
        rate, old = rates[r["currency"]], r.get("historic_rate")
        if r["currency"] == "INR":
            old = 1.0
        income.append({**r, "fy": fy_of(r["when"]), "amount_fc": amt, "share": share, "net_fc": net, "rate": rate,
                       "value_inr": net * rate, "old_inr": net * old if old else None})

    def total(rows, key="value_inr"):
        return sum(x[key] for x in rows)

    a1 = [x for x in assets if x["declared"] and x["row"] == "1(a)"]
    a2a = [x for x in assets if x["declared"] and x["row"] == "2(a)"]
    a2b = [x for x in assets if x["declared"] and x["row"] == "2(b)"]
    fd = [x for x in income if x["treatment"] == "fast_ds"]
    gains = [x for x in fd if x["net_fc"] > 0]
    unresolved = [x for x in assets if not x["row"] and x["in_scope"]]
    c = {"4(i)": total(a1), "4(ii)": total(gains), "4(iv)": total(a2a), "4(v)": total(a2b)}
    c["4(iii)"] = c["4(i)"] + c["4(ii)"]
    c["4(vi)"] = c["4(iv)"] + c["4(v)"]

    # Rs 5 crore readings. Untaxed assets sit in the other part, so they only enter the "every asset" readings.
    part2 = [x for x in assets if x["row"] in ("2(a)", "2(b)") and x["in_scope"]]
    held = [x for x in assets if not x["sold"]]
    five = []
    if part2:
        five.append(("Missed assets still held", total([x for x in part2 if not x["sold"]]), "Rule 5(1), FAQs 54 and 59"))
        if any(x["sold"] for x in part2):
            five.append(("Missed assets, held and sold", total(part2), "Rule 5(1) with Rule 3(2)"))
        if len(held) > len([x for x in part2 if not x["sold"]]):
            five.append(("Every foreign asset still held", total(held), "Strict reading of FAQs 16 and 20"))
        if any(x["sold"] for x in assets) and len(assets) > len(part2):
            five.append(("Every foreign asset, held and sold", total(assets), "Strictest reading"))
    one = []
    if c["4(iii)"] > 0 or fd:
        one.append(("Main figure: valuation-date rate, no loss set off", c["4(iii)"], "FAQ 55, section 133"))
        if gains and all(x["old_inr"] is not None for x in gains) and any(x["rate"] != x.get("historic_rate") for x in gains if x["currency"] != "INR"):
            one.append(("Income at the rate of its own date", c["4(i)"] + total(gains, "old_inr"), "Usual income-tax method"))
        if any(x["net_fc"] < 0 for x in fd):
            by = {}
            for x in fd:
                by[x["fy"]] = by.get(x["fy"], 0) + x["value_inr"]
            one.append(("Losses set off within the same year", c["4(i)"] + sum(max(v, 0) for v in by.values()), "No FAST-DS rule found for this"))
        moved = [x for x in income if x["treatment"] == "return" and x["net_fc"] > 0]
        if moved:
            one.append(("If income moved to returns still counts", c["4(iii)"] + total(moved), "Not settled by any rule found"))
        if not include_sold:
            s = [x for x in assets if x["row"] == "1(a)" and x["sold"]]
            if s:
                one.append(("With sold untaxed assets added", c["4(iii)"] + total(s), "Rule 3(2)"))

    def verdict(rows, limit):
        if not rows:
            return "not_used"
        ok = [v <= limit for _, v, _ in rows]
        return "fits" if all(ok) else "over" if not any(ok) else "depends"

    v5 = verdict(five, SCHEME["limit_unreported_inr"])
    v1 = verdict(one, SCHEME["limit_untaxed_inr"])

    ans = {k: case.get("checks", {}).get(k, "unknown") for k in CHECKS}
    blockers, missing = [], []
    for k, good in (("resident_in_relevant_years", "yes"), ("proceeds_of_crime_case", "no"),
                    ("black_money_assessment_done", "no"), ("black_money_penalty_done", "no"),
                    ("form2_already_accepted", "no")):
        if ans[k] == "unknown":
            missing.append(f"Yes or no: {CHECKS[k][0].lower() + CHECKS[k][1:]}")
        elif ans[k] != good:
            blockers.append({"resident_in_relevant_years": "Not resident in India in the relevant years, so the scheme is not open (FAQs 6 to 8).",
                             "proceeds_of_crime_case": "Section 140 shuts out money covered by an open PMLA case.",
                             "black_money_assessment_done": "Section 140 shuts out years with a completed Black Money Act assessment. Other years may still qualify.",
                             "black_money_penalty_done": "FAQ 65 shuts out assets with a completed Black Money Act penalty case. Other assets may still qualify.",
                             "form2_already_accepted": "After Form 2 accepts a Form 1, no further Form 1 can be filed (FAQ 84)."}[k])
    for x in unresolved:
        missing.append(f"Source of money for: {x['description']}")

    window = "filed" if filed else "open" if as_of <= last else "closed"
    if filed and filed > last:
        window = "closed"
    payable_a = round(c["4(iii)"]) * SCHEME["rate_untaxed"]
    payable_b = SCHEME["flat_fee_inr"] if a2a or a2b else 0

    dates = {}
    if window != "closed":
        f = filed or as_of
        got = date.fromisoformat(case["form2_received_on"]) if case.get("form2_received_on") else None
        base = got or month_end(f, 1)
        dates = {"form1": f, "form2_by": month_end(f, 1), "form2_received": got,
                 "pay_by": month_end(base, 2), "pay_outer": month_end(base, 4)}

    years = []
    for y in case.get("schedule_fa_years", []):
        peak = y.get("peak_inr_without_property")
        small = y.get("had_property", "no") == "no" and peak is not None and peak <= SCHEME["small_asset_threshold_inr"]
        bad = y["status"] in ("missed", "zero_values")
        years.append({**y, "fy": fy_of(y["fy"]), "small": small,
                      "exposure": SCHEME["bma_penalty_per_year_inr"] if bad and not small else 0})
    exposure = {"income_and_assets": c["4(iii)"] * SCHEME["bma_income_rate"], "years": sum(y["exposure"] for y in years)}

    hit = {
        "sold_assets": any(x["sold"] and x["in_scope"] for x in assets),
        "limit_test": v5 in ("depends", "over") or any(not x["in_scope"] for x in assets) and bool(part2),
        "listed_later": any(x["schedule_fa"] == "listed_later" for x in assets),
        "zero_values": any(x["schedule_fa"] == "zero_values" for x in assets) or any(y["status"] == "zero_values" for y in years),
        "income_rate": any(x["currency"] != "INR" for x in fd),
        "losses": any(x["net_fc"] < 0 for x in fd),
        "other_returns": any(x["treatment"] == "return" for x in income),
        "mixed_source": any(x["source"] in ("mixed", "unknown") for x in assets),
        "broker_cash": any(x["type"] == "broker_cash" for x in assets),
        "reinvested": any(x["less"] for x in assets),
        "cii": any(x["basis"] == "indexed" for x in assets),
        "small_assets": any(y["small"] for y in years) or (bool(part2) and not years),
        "payment_clock": window != "closed" and (payable_a or payable_b),
    }
    points = [p for p in OPEN_POINTS if hit[p["id"]]]

    if window == "closed":
        status = "closed"
    elif blockers:
        status = "blocked"
    elif not (a1 or a2a or a2b or gains) and not unresolved:
        status = "nothing"
    elif missing:
        status = "incomplete"
    elif "over" in (v1, v5):
        status = "over"
    elif "depends" in (v1, v5):
        status = "depends"
    else:
        status = "fits"
    return dict(case=case, as_of=as_of, last_date=last, window=window, status=status, assets=assets, income=income,
                part_c=c, five=five, one=one, verdict5=v5, verdict1=v1, blockers=blockers, missing=missing,
                payable=dict(untaxed=payable_a, fee=payable_b, total=payable_a + payable_b), dates=dates, years=years,
                exposure=exposure, points=points, answers=ans, include_sold=include_sold, documents=documents(assets, income))


def documents(assets, income):
    d = []

    def add(name, why):
        if (name, why) not in d:
            d.append((name, why))
    add("Income-tax returns for every year covered, with Schedule FA", "Shows what was missed")
    t = {a["type"] for a in assets}
    s = {a["source"] for a in assets}
    if t & {"quoted_share", "broker_cash"}:
        add("Broker statements from opening to 31 March 2026", "Purchase dates, cost, sales and dividends")
        add("The day's high and low price on 31 March 2026", "Rule 3(1)(c) value")
    if t & set(DEPOSIT_TYPES):
        add("Account statements from the opening date", "The value is the total of deposits")
    if t & {"immovable_property", "jewellery", "art", "unquoted_equity", "unquoted_other", "other", "partnership"}:
        add("Purchase papers, and a report from a valuer recognised in that country if one is used", "Rule 3(1) value")
    if any(a["sold"] for a in assets):
        add("Sale contract notes and bank credits", "Sale price under Rule 3(2)")
    if "taxed" in s:
        add("Forms 16 and 12BA, or other proof that the money was taxed in India", "Needed for the flat-fee part")
    if "non_resident" in s:
        add("Passport pages and proof of foreign income for the non-resident years", "Needed for the flat-fee part")
    if income:
        add("Dividend, interest and sale records for each year", "Income under row 4(ii)")
    if any(a.get("share_pct", 100) < 100 for a in assets):
        add("Papers showing each joint holder's share", "FAQ 58")
    return d
