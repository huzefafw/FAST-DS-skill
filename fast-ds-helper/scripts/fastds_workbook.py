"""Working Excel with live formulas. Change a yellow cell and the totals follow."""
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as L

from fastds_calc import CHECKS, FA_STATUS, SCHEME, SOURCES, TREATMENTS, TYPES
from fastds_text import DISCLAIMER, VERDICT, day, facts, headline, questions

INR = '[>=10000000]##\\,##\\,##\\,##0;[>=100000]##\\,##\\,##0;#,##0'
FC = "#,##0.00"
HEAD = PatternFill("solid", fgColor="1F3A4D")
INPUT = PatternFill("solid", fgColor="FFF6D6")
TOTAL = PatternFill("solid", fgColor="E8EEF2")
LINE = Border(bottom=Side(style="thin", color="C9D3DA"))


class Text(str):
    """Text from the case file. It is stored as text even if it starts like a formula."""


def font(**k):
    return Font(name="Calibri", **k)


def sheet(wb, title, heading, widths, note=None):
    ws = wb.create_sheet(title)
    ws.sheet_view.showGridLines = False
    ws["A1"] = heading
    ws["A1"].font = font(bold=True, size=14, color="1F3A4D")
    if note:
        ws["A2"] = note
        ws["A2"].font = font(italic=True, color="555555")
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[L(i)].width = w
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    return ws


def header(ws, row, names):
    for i, n in enumerate(names, 1):
        c = ws.cell(row, i, n)
        c.font, c.fill = font(bold=True, color="FFFFFF"), HEAD
        c.alignment = Alignment(wrap_text=True, vertical="center")


def put(ws, row, values, formats=None, bold=False, inputs=()):
    for i, v in enumerate(values, 1):
        c = ws.cell(row, i, v or None if isinstance(v, str) else v)
        words = isinstance(v, str) and (isinstance(v, Text) or not v.startswith("="))
        if isinstance(v, Text) and v:
            c.data_type = "s"
        c.font, c.border = font(), LINE
        c.alignment = Alignment(wrap_text=words, vertical="top", horizontal="left" if words else None, indent=1 if words and i > 1 else 0)
        if formats and formats.get(i):
            c.number_format = formats[i]
        if bold:
            c.font, c.fill = font(bold=True), TOTAL
        if i in inputs and v is not None:
            c.fill = INPUT


def text(v):
    return Text(v or "")


def align_headers(wb):
    """Put a heading on the right when the column under it holds numbers."""
    for ws in wb:
        for row in ws.iter_rows():
            for c in row:
                if c.fill == HEAD:
                    right = ws.cell(c.row + 1, c.column).number_format != "General"
                    c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="right" if right else "left", indent=0 if right or c.column == 1 else 1)


def build(r, path):
    wb = Workbook()
    wb.remove(wb.active)
    wb.properties.creator = wb.properties.lastModifiedBy = "FAST-DS helper"
    label = r["case"].get("label") or "Client"

    s = sheet(wb, "Summary", f"FAST-DS working: {label}", [54, 24, 46], f"Prepared on {day(r['as_of'])}. Yellow cells on other sheets are inputs.")

    inp = sheet(wb, "Inputs", "Rates and limits", [46, 20, 70])
    header(inp, 3, ["Item", "Value", "Source"])
    rows = [("Limit for the 60% part (Rs)", SCHEME["limit_untaxed_inr"], "Section 133, Row 1; Rule 5(1)", INR),
            ("Limit for the flat-fee part (Rs)", SCHEME["limit_unreported_inr"], "Section 133, Row 2; Rule 5(1)", INR),
            ("Rate for the 60% part", SCHEME["rate_untaxed"], "30% tax plus an equal amount. Section 133", "0%"),
            ("Flat fee (Rs)", SCHEME["flat_fee_inr"], "Section 133; one fee for all assets and years, FAQs 82 and 83", INR),
            ("Inflation index for 2025-26", SCHEME["cii_valuation_year_faq"], "Used in FAQs 80 and 92. The published index is 376", "0")]
    for i, (a, b, c, f) in enumerate(rows, 4):
        put(inp, i, [a, b, c], {2: f}, inputs=(2,))
    header(inp, 11, ["Currency", "Rs per unit, 31 March 2026", "Source"])
    used, rate_ref = {}, {}
    for x in r["assets"] + r["income"]:
        used.setdefault(x["currency"], x["rate"])
    for i, (cur, rate) in enumerate(sorted(used.items()), 12):
        given = r["case"].get("rates", {}).get(cur, {})
        src = given.get("source") or (SCHEME["usd_inr_source"] if cur == "USD" else "Rupees")
        put(inp, i, [cur, rate, src], {2: "0.0000"}, inputs=(2,))
        rate_ref[cur] = f"Inputs!$B${i}"

    a = sheet(wb, "Assets", "Foreign assets and their scheme value",
              [9, 34, 22, 14, 10, 12, 16, 16, 10, 16, 9, 17, 11, 17, 26, 28, 9, 11, 46],
              "Cost and values are in the asset's own currency until the rupee column.")
    header(a, 4, ["ID", "Asset", "Type", "Country", "Currency", "Year acquired", "Cost, or net deposits", "Market, valued or sale amount",
                  "Index factor", "Less: put into a new asset", "Share", "Value", "Rs per unit", "Value (Rs)", "Source of money",
                  "Schedule FA", "Form 1 row", "In draft Form 1?", "How valued"])
    fmt = {7: FC, 8: FC, 9: "0.0000", 10: FC, 11: "0%", 12: FC, 13: "0.0000", 14: INR}
    first = n = 5
    for x in r["assets"]:
        g = f"G{n}*I{n}" if x["basis"] == "indexed" else f"MAX(G{n},H{n})" if x["basis"] == "higher" else f"G{n}"
        idx = x["index"]
        if x["basis"] == "indexed":
            idx = f"=Inputs!$B$8/{SCHEME['cii_valuation_year_faq'] / x['index']:.0f}" if x["index"] != 1 else 1
        put(a, n, [text(x["id"]), text(x["description"]), TYPES[x["type"]][0] + (" (sold)" if x["sold"] else ""), text(x.get("country")),
                   x["currency"], x["acquired_fy"], x["cost"], x["second"] if x["basis"] == "higher" else None, idx, x["less"], x["share"],
                   f"=MAX({g}-J{n},0)*K{n}", "=" + rate_ref[x["currency"]], f"=L{n}*M{n}", SOURCES[x["source"]][0],
                   FA_STATUS[x["schedule_fa"]], x["row"] or "Not known", "Yes" if x["declared"] else "No", x["note"]],
            fmt, inputs=(7, 8, 10, 11, 17, 18))
        n += 1
    a_last = max(n - 1, first)
    if r["assets"]:
        put(a, n, ["", "Total of all listed assets"] + [None] * 11 + [f"=SUM(N{first}:N{a_last})"], fmt, bold=True)
    a.freeze_panes = "C5"

    w = sheet(wb, "Income", "Foreign income", [9, 38, 16, 10, 16, 16, 16, 16, 9, 16, 11, 17, 12, 17, 32],
              "Amounts are before foreign tax. FAQ 87 allows no foreign tax credit inside the scheme.")
    header(w, 4, ["ID", "Income", "Financial year", "Currency", "Sale proceeds", "Cost", "Amount or gain", "Less: put into a declared asset", "Share",
                  "Net amount", "Rs per unit", "Value (Rs)", "Rate of its own date", "Value at that rate (Rs)", "What happens to it"])
    f2 = {5: FC, 6: FC, 7: FC, 8: FC, 9: "0%", 10: FC, 11: "0.0000", 12: INR, 13: "0.0000", 14: INR}
    n = 5
    for x in r["income"]:
        sale = x.get("amount") is None
        old = 1 if x["currency"] == "INR" else x.get("historic_rate")
        put(w, n, [text(x["id"]), text(x["description"]), x["fy"], x["currency"], x["proceeds"] if sale else None, x["cost"] if sale else None,
                   f"=E{n}-F{n}" if sale else x["amount"], x.get("invested_in_declared_asset") or 0, x["share"],
                   f"=IF(G{n}>0,MAX(G{n}-H{n},0),G{n})*I{n}", "=" + rate_ref[x["currency"]], f"=J{n}*K{n}", old,
                   f'=IF(M{n}="","",J{n}*M{n})', TREATMENTS[x["treatment"]]], f2, inputs=(5, 6, 8, 9, 13, 15) + (() if sale else (7,)))
        n += 1
    w_last = max(n - 1, 5)
    w.freeze_panes = "C5"

    f = sheet(wb, "Form 1 figures", "Draft figures for Form 1, Parts C and D", [12, 62, 22, 52],
              "Check every row with the CA before typing it into the portal.")
    header(f, 4, ["Row", "What it is", "Rs", "Note"])

    def sumrow(code):
        return f'=ROUND(SUMIFS(Assets!$N$5:$N${a_last},Assets!$Q$5:$Q${a_last},"{code}",Assets!$R$5:$R${a_last},"Yes"),0)'
    body = [("4(i)", "Undisclosed assets outside India", sumrow("1(a)"), "Untaxed, unexplained or partly untaxed money"),
            ("4(ii)", "Undisclosed foreign income", f'=ROUND(SUMIFS(Income!$L$5:$L${w_last},Income!$O$5:$O${w_last},"{TREATMENTS["fast_ds"]}",Income!$L$5:$L${w_last},">0"),0)',
             "Losses are not set off"),
            ("4(iii)", "Total of 4(i) and 4(ii)", "=C5+C6", '=IF(C7>Inputs!B4,"OVER the limit","Within the limit")'),
            ("4(iv)", "Assets from foreign income while non-resident", sumrow("2(a)"), ""),
            ("4(v)", "Assets from income taxed in India", sumrow("2(b)"), ""),
            ("4(vi)", "Total of 4(iv) and 4(v)", "=C8+C9", '=IF(C10>Inputs!B5,"OVER the limit","Within the limit")'),
            ("5", "60% of row 4(iii)", "=ROUND(C7*Inputs!B6,0)", ""),
            ("6", "Flat fee", "=IF(C10>0,Inputs!B7,0)", "Nil or Rs 1 lakh"),
            ("7", "Total payable", "=C11+C12", "Before any late-payment interest")]
    for i, b in enumerate(body, 5):
        put(f, i, list(b), {3: INR}, bold=b[0] in ("4(iii)", "4(vi)", "7"))

    t = sheet(wb, "Limit tests", "Do the figures fit the limits?", [52, 22, 22, 22, 44],
              "Each reading is one way a tax officer or CA could read the rules.")
    n = 4
    for title, rows, lim in (("60% part, limit Rs 1 crore", r["one"], "Inputs!$B$4"), ("Flat-fee part, limit Rs 5 crore", r["five"], "Inputs!$B$5")):
        header(t, n, [title, "Rs", "Room left (Rs)", "Within the limit?", "Based on"])
        n += 1
        if not rows:
            put(t, n, ["Not used in this case"])
            n += 1
        for name, v, why in rows:
            put(t, n, [name, round(v), f"={lim}-B{n}", f'=IF(B{n}<={lim},"Yes","No")', why], {2: INR, 3: INR})
            n += 1
        n += 1
    t.cell(n, 1, "The amounts in column B are fixed results. Run the tool again after changing an input.").font = font(italic=True, color="555555")

    d = sheet(wb, "Dates and exposure", "Dates, and the exposure without the scheme", [52, 24, 60])
    n = 3
    if r["dates"]:
        header(d, n, ["Step", "Date", "Note"])
        x = r["dates"]
        for name, v, note in (("Form 1 filed" if r["window"] == "filed" else "Form 1, if filed on the report date", x["form1"], f"Last date {day(r['last_date'])}"),
                              ("Form 2 order due by", x["form2_by"], "One month from the end of the month of filing"),
                              ("Pay by", x["pay_by"], "Two months from the end of the month Form 2 is received" + ("" if x["form2_received"] else ", if it comes in that month")),
                              ("Last date with 1% a month interest", x["pay_outer"], "After this the declaration is void")):
            n += 1
            put(d, n, [name, v, note], {2: "d mmm yyyy"})
        n += 2
    header(d, n, ["Highest exposure without the scheme", "Rs", "Note"])
    put(d, n + 1, ["Tax and penalty on untaxed income and assets", round(r["exposure"]["income_and_assets"]), "Up to 120%. FAQ 66"], {2: INR})
    put(d, n + 2, ["Schedule FA penalty, all years listed below", round(r["exposure"]["years"]), "Up to Rs 10 lakh a year. It is discretionary"], {2: INR})
    n += 4
    if r["years"]:
        header(d, n, ["Financial year", "Highest value, without property (Rs)", "Schedule FA and penalty exposure"])
        for y in r["years"]:
            n += 1
            word = {"missed": "Missed", "zero_values": "Zero or wrong values", "reported": "Reported", "not_due": "Not due"}[y["status"]]
            tail = "within the Rs 20 lakh relief" if y["small"] else f"up to Rs {y['exposure'] // 100000} lakh" if y["exposure"] else "none"
            put(d, n, [y["fy"], y.get("peak_inr_without_property"), f"{word}: {tail}"], {2: INR})

    q = sheet(wb, "Questions for CA", "Questions for the CA", [6, 62, 90, 40])
    header(q, 3, ["No.", "Question", "Why it is open", "CA's answer"])
    for i, (a1, b1) in enumerate(questions(r), 1):
        put(q, i + 3, [i, a1, b1, ""])

    k = sheet(wb, "Documents", "Papers to collect", [70, 60, 16])
    header(k, 3, ["Paper", "Why", "Ready?"])
    for i, (a1, b1) in enumerate(r["documents"], 4):
        put(k, i, [a1, b1, ""])

    z = sheet(wb, "Answers and sources", "Answers given, and sources", [74, 90])
    header(z, 3, ["Check", "Answer"])
    n = 4
    for key, name in CHECKS.items():
        put(z, n, [name, r["answers"][key].capitalize()])
        n += 1
    n += 1
    header(z, n, ["Source", "Link"])
    for src in SCHEME["sources"]:
        n += 1
        put(z, n, [src["title"], src["url"]])
        z.cell(n, 2).hyperlink = src["url"]
    z.cell(n + 2, 1, DISCLAIMER).alignment = Alignment(wrap_text=True, vertical="top")

    s["A4"] = headline(r)
    s["A4"].font = font(bold=True, size=12)
    s["A4"].alignment = Alignment(wrap_text=True, vertical="top")
    s.merge_cells("A4:C4")
    s.row_dimensions[4].height = 50
    header(s, 6, ["Figure", "Rs", "Result"])
    put(s, 7, ["60% part, row 4(iii). Limit Rs 1 crore", "='Form 1 figures'!C7", VERDICT[r["verdict1"]]], {2: INR})
    put(s, 8, ["Flat-fee part, row 4(vi). Limit Rs 5 crore", "='Form 1 figures'!C10", VERDICT[r["verdict5"]]], {2: INR})
    if r["window"] != "closed":
        put(s, 9, ["Estimated total payable, row 7", "='Form 1 figures'!C13", "Only if the scheme is open to this person"], {2: INR}, bold=True)
    n = 11
    for line in facts(r) + [f"Missing: {m}" for m in r["missing"]] + r["blockers"] + ["", DISCLAIMER]:
        s.cell(n, 1, line).alignment = Alignment(wrap_text=True, vertical="top")
        s.merge_cells(start_row=n, start_column=1, end_row=n, end_column=3)
        s.row_dimensions[n].height = 15 * (1 + len(line) // 115)
        n += 1
    align_headers(wb)
    wb.save(path)
