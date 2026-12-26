"""CA report as a PDF."""
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from fastds_calc import CHECKS, FA_STATUS, SCHEME, SOURCES, TREATMENTS, TYPES
from fastds_text import DISCLAIMER, VERDICT, day, facts, headline, money, questions, short

INK, RULE, TINT = colors.HexColor("#1F3A4D"), colors.HexColor("#C9D3DA"), colors.HexColor("#EEF3F6")


def fonts():
    """DejaVu covers names in more scripts; Helvetica is always there."""
    for folder in ("/usr/share/fonts/truetype/dejavu", "/Library/Fonts", "C:/Windows/Fonts"):
        reg, bold = Path(folder, "DejaVuSans.ttf"), Path(folder, "DejaVuSans-Bold.ttf")
        if reg.exists() and bold.exists():
            pdfmetrics.registerFont(TTFont("Body", str(reg)))
            pdfmetrics.registerFont(TTFont("Body-Bold", str(bold)))
            return "Body", "Body-Bold", 8.4
    return "Helvetica", "Helvetica-Bold", 9.2


def build(r, path):
    reg, bold, size = fonts()
    p = ParagraphStyle("p", fontName=reg, fontSize=size, leading=size * 1.45, spaceAfter=4)
    small = ParagraphStyle("small", parent=p, fontSize=size - 1, leading=(size - 1) * 1.35, spaceAfter=0)
    num = ParagraphStyle("num", parent=small, alignment=TA_RIGHT)
    th = ParagraphStyle("th", parent=small, fontName=bold, textColor=colors.white)
    thr = ParagraphStyle("thr", parent=th, alignment=TA_RIGHT)
    h1 = ParagraphStyle("h1", fontName=bold, fontSize=16, leading=21, textColor=INK, spaceAfter=3)
    h2 = ParagraphStyle("h2", fontName=bold, fontSize=11.5, leading=15, textColor=INK, spaceBefore=11, spaceAfter=5, keepWithNext=1)
    lead = ParagraphStyle("lead", parent=p, fontName=bold, fontSize=size + 1.2, leading=(size + 1.2) * 1.45)
    label = r["case"].get("label") or "Client"
    width = A4[0] - 36 * mm

    def P(t, st=p):
        return Paragraph(escape(str(t)), st)

    def table(head, rows, widths, right=(), strong=()):
        data = [[P(h, thr if i in right else th) for i, h in enumerate(head)]]
        for n, row in enumerate(rows):
            line = []
            for i, v in enumerate(row):
                st = num if i in right else small
                if n in strong:
                    st = ParagraphStyle("b", parent=st, fontName=bold)
                line.append(P(v, st))
            data.append(line)
        tb = Table(data, colWidths=[width * w / sum(widths) for w in widths], repeatRows=1)
        style = [("BACKGROUND", (0, 0), (-1, 0), INK), ("LINEBELOW", (0, 1), (-1, -1), 0.4, RULE), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                 ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5), ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4)]
        style += [("BACKGROUND", (0, n + 1), (-1, n + 1), TINT) for n in strong]
        tb.setStyle(TableStyle(style))
        return tb

    out = [P("FAST-DS report for the chartered accountant", h1), P(f"Client: {label}. Prepared on {day(r['as_of'])}. Amounts are in rupees unless stated.")]
    box = Table([[[P(headline(r), lead)] + [P(x) for x in facts(r)]]], colWidths=[width])
    box.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), TINT), ("LINEBEFORE", (0, 0), (0, -1), 3, INK), ("LEFTPADDING", (0, 0), (-1, -1), 10), ("TOPPADDING", (0, 0), (-1, -1), 7)]))
    out += [Spacer(1, 4), box]

    out.append(P("1. The two parts of the scheme", h2))
    out.append(table(["", "60% part", "Flat-fee part"], [
        ("What it is for", "Foreign income never taxed in India, and assets bought with untaxed or unexplained money", "Assets bought from taxed income, or while non-resident, that Schedule FA missed"),
        ("Limit", "Rs 1 crore, assets and income together", "Rs 5 crore of assets"),
        ("Cost", "60%", "Rs 1 lakh in all"),
        ("This case", "Rs " + money(r["part_c"]["4(iii)"]), "Rs " + money(r["part_c"]["4(vi)"])),
        ("Result", VERDICT[r["verdict1"]], VERDICT[r["verdict5"]])], [16, 42, 42]))

    out.append(P("2. Can this person use the scheme?", h2))
    out.append(table(["Check", "Answer"], [(name, r["answers"][k].capitalize()) for k, name in CHECKS.items()], [84, 16]))
    out.append(Spacer(1, 4))
    for b in r["blockers"]:
        out.append(P("Possible bar: " + b))
    if r["missing"]:
        out.append(P("Still to be confirmed: " + "; ".join(r["missing"]) + "."))

    c = r["part_c"]
    out.append(P("3. Draft figures for Form 1", h2))
    if r["window"] == "closed":
        out.append(P("The window is closed, so these are for background only and no amount payable is shown."))
    rows = [("4(i)", "Undisclosed assets outside India", money(c["4(i)"])), ("4(ii)", "Undisclosed foreign income", money(c["4(ii)"])),
            ("4(iii)", "Total, limit Rs 1 crore", money(c["4(iii)"])), ("4(iv)", "Assets from income while non-resident", money(c["4(iv)"])),
            ("4(v)", "Assets from income taxed in India", money(c["4(v)"])), ("4(vi)", "Total, limit Rs 5 crore", money(c["4(vi)"]))]
    strong = [2, 5]
    if r["window"] != "closed":
        rows += [("5", "60% of row 4(iii)", money(r["payable"]["untaxed"])), ("6", "Flat fee", money(r["payable"]["fee"])), ("7", "Total payable", money(r["payable"]["total"]))]
        strong.append(8)
    out.append(table(["Row", "Item", "Rs"], rows, [10, 66, 24], right=(2,), strong=strong))
    if any(x["sold"] and x["in_scope"] for x in r["assets"]):
        out += [Spacer(1, 4), P("Assets already sold are " + ("included in" if r["include_sold"] else "left out of") + " these figures. Whether they must be declared is a question for the CA.")]
    moved = [x for x in r["income"] if x["treatment"] == "return"]
    if moved:
        out += [Spacer(1, 4), P(f"Income of {short(sum(x['value_inr'] for x in moved if x['value_inr'] > 0))} is planned for updated or revised returns. It is not in these figures, and its cost is not worked out here.")]

    out.append(P("4. How the figures compare with the limits", h2))
    out.append(P("The rules can be read in more than one way. Each line is one reading.", ParagraphStyle("keep", parent=p, keepWithNext=1)))
    for title, rows, lim in (("60% part", r["one"], SCHEME["limit_untaxed_inr"]), ("Flat-fee part", r["five"], SCHEME["limit_unreported_inr"])):
        if rows:
            out += [table([title, "Rs", f"Within {short(lim)}?", "Based on"], [(a, money(v), "Yes" if v <= lim else "No", w) for a, v, w in rows], [40, 17, 17, 26], right=(1,)), Spacer(1, 6)]

    out.append(P("5. The exposure without the scheme", h2))
    e = r["exposure"]
    out.append(P(f"On untaxed income and assets, tax and penalty can reach {short(e['income_and_assets'])}, which is 120% (FAQ 66). "
                 + (f"The Schedule FA penalty can reach {short(e['years'])} for the years listed. " if r["years"] else "The Schedule FA penalty can reach Rs 10 lakh a year; the years were not given. ")
                 + "These are upper limits. The Schedule FA penalty is discretionary, and interest and prosecution are separate matters."))
    if r["years"]:
        out.append(table(["Financial year", "Highest value, without property (Rs)", "Schedule FA", "Highest penalty"],
                         [(y["fy"], money(y["peak_inr_without_property"]) if y.get("peak_inr_without_property") is not None else "Not given",
                           {"missed": "Missed", "zero_values": "Zero or wrong values", "reported": "Reported", "not_due": "Not due"}[y["status"]],
                           "Within Rs 20 lakh relief" if y["small"] and y["status"] in ("missed", "zero_values") else short(y["exposure"]) if y["exposure"] else "None") for y in r["years"]], [18, 30, 26, 26], right=(1,)))

    out.append(P("6. Dates", h2))
    if r["dates"]:
        d = r["dates"]
        got = d["form2_received"]
        out.append(table(["Step", "Date"], [
            ("Form 1 filed" if r["window"] == "filed" else "Last date to file and verify Form 1", day(d["form1"] if r["window"] == "filed" else r["last_date"])),
            ("Form 2 order, if Form 1 is filed this month" if r["window"] == "open" else "Form 2 order due by", ("By " if not got else "Received ") + day(got or d["form2_by"])),
            ("Pay in full" + ("" if got else ", if Form 2 comes in that month"), "By " + day(d["pay_by"])),
            ("Last date, with interest of 1% a month", day(d["pay_outer"]))], [68, 32]))
        out += [Spacer(1, 4), P("If the full amount is not paid by the last date, the declaration is void. Money paid is not refunded (section 138).")]
    else:
        out.append(P(f"The last date to file Form 1 was {day(r['last_date'])}. Check the Income Tax Department's site for any later official extension."))

    out.append(P("7. Questions for the CA", h2))
    qs = questions(r)
    for i, (a, b) in enumerate(qs, 1):
        out.append(KeepTogether([P(f"{i}. {a}", ParagraphStyle("q", parent=p, fontName=bold, spaceAfter=1)), P(b)]))
    if not qs:
        out.append(P("No open rule was triggered. The CA should still check the facts and values."))

    out.append(P("8. Papers to collect", h2))
    out.append(table(["Paper", "Why"], r["documents"], [60, 40]))

    if r["assets"]:
        out.append(P("Annexure A. Assets", h2))
        out.append(table(["Asset", "Year", "How valued", "Money and Schedule FA", "Value (Rs)", "Form 1"], [
            (f"{x['description']} ({TYPES[x['type']][0].lower()}" + (f", sold {x['sold_on']}" if x["sold"] else "") + (f", {x['share']:.0%} share" if x["share"] < 1 else "") + ")", x["acquired_fy"],
             x["note"], SOURCES[x["source"]][0] + ". " + FA_STATUS[x["schedule_fa"]], money(x["value_inr"]),
             f"Table {x['row']}, Annexure {TYPES[x['type']][1]}" if x["declared"] else "Not known" if not x["row"] else "Left out") for x in r["assets"]], [26, 9, 24, 19, 13, 11], right=(4,)))
    if r["income"]:
        out.append(P("Annexure B. Income", h2))
        out.append(table(["Income", "Year", "Amount", "Rs per unit", "Value (Rs)", "What happens to it"], [
            (x["description"], x["fy"], f"{x['currency']} {x['net_fc']:,.2f}", f"{x['rate']:.4f}", money(x["value_inr"]),
             "Loss, not set off" if x["net_fc"] < 0 and x["treatment"] == "fast_ds" else TREATMENTS[x["treatment"]]) for x in r["income"]], [30, 10, 17, 11, 14, 20], right=(2, 3, 4)))
        out += [Spacer(1, 4), P("Amounts are before foreign tax, because FAQ 87 allows no foreign tax credit inside the scheme.")]

    out.append(P("Sources", h2))
    for s in SCHEME["sources"]:
        out.append(Paragraph(f'{escape(s["title"])}: <link href="{escape(s["url"])}" color="#1F5F8B">{escape(s["url"])}</link>', small))
    out += [Spacer(1, 8), P(DISCLAIMER)]

    def foot(cv, doc):
        cv.setFont(reg, 7.5)
        cv.setFillColor(colors.HexColor("#666666"))
        cv.drawString(18 * mm, 10 * mm, "FAST-DS report. Draft for a chartered accountant to check. Not tax advice.")
        cv.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {doc.page}")
    SimpleDocTemplate(str(path), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=18 * mm,
                      title="FAST-DS report for the CA", author="FAST-DS helper").build(out, onFirstPage=foot, onLaterPages=foot)
