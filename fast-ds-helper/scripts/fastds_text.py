"""Wording shared by the report and the workbook, so both say the same thing."""
from fastds_calc import SCHEME


def money(v):
    """Indian grouping: 12345678 -> 1,23,45,678."""
    n = round(v)
    s, sign = str(abs(n)), "-" if n < 0 else ""
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        s = ",".join(([head] if head else []) + parts + [tail])
    return sign + s


def short(v):
    if abs(v) >= 1e7:
        return f"Rs {v / 1e7:.2f} crore".replace(".00 ", " ")
    if abs(v) >= 1e5:
        return f"Rs {v / 1e5:.2f} lakh".replace(".00 ", " ")
    return f"Rs {money(v)}"


def day(d):
    return f"{d.day} {d:%B %Y}"


VERDICT = {
    "fits": "Within the limit on every reading tested",
    "depends": "Within the limit on some readings only",
    "over": "Over the limit on every reading tested",
    "not_used": "Not used in this case",
}


def headline(r):
    s, c, p = r["status"], r["part_c"], r["payable"]
    if s == "closed":
        return (f"The filing window closed on {day(r['last_date'])}. A new Form 1 can no longer be filed. "
                "The figures below are only background for advice on other routes.")
    if s == "blocked":
        return "One of the answers may shut this person out of the scheme. A CA should confirm before any filing."
    if s == "nothing":
        return "Nothing in this case needs a FAST-DS declaration, on the answers given."
    if s == "incomplete":
        return "This is a draft. Some answers that decide the result are still missing, and they are listed in section 2."
    pay = f"The estimated amount payable is {short(p['total'])}"
    if s == "fits":
        return f"The declaration fits the scheme's limits on every reading tested. {pay}."
    if s == "depends":
        return f"Whether the declaration fits depends on points a CA must settle. If it fits, the estimated amount payable is {short(p['total'])}."
    if r["verdict1"] == "over" and r["verdict5"] in ("over", "not_used"):
        return "The declaration is over the scheme's limits on every reading tested. As it stands, it does not qualify."
    part = "60% part" if r["verdict1"] == "over" else "flat-fee part"
    return f"The {part} is over its limit on every reading tested, so it does not qualify as it stands. The other part should be checked separately with a CA."


def facts(r):
    """Two or three sentences under the headline."""
    c, out = r["part_c"], []
    if r["verdict1"] != "not_used":
        out.append(f"60% part: {short(c['4(iii)'])} against a limit of Rs 1 crore. {VERDICT[r['verdict1']]}.")
    if r["verdict5"] != "not_used":
        out.append(f"Flat-fee part: {short(c['4(vi)'])} against a limit of Rs 5 crore. {VERDICT[r['verdict5']]}.")
    if r["window"] == "open":
        out.append(f"Form 1 must be filed and verified by {day(r['last_date'])}.")
    if r["window"] == "filed":
        out.append(f"Form 1 was filed on {day(r['dates']['form1'])}. Payment dates are in section 6.")
    return out


def questions(r):
    q = [(p["question"], p["why"]) for p in r["points"]]
    if r["status"] == "closed":
        q.insert(0, ("Which routes are still open now that the scheme has closed?", "Updated or revised returns may be possible for recent years only."))
    return q


DISCLAIMER = ("This is a working paper made with an AI tool from the answers and papers given to it. It is not tax or legal advice "
              "and is not from the Income Tax Department. A chartered accountant must check the facts, the law and the figures "
              f"before anything is filed. The rules were last checked on {SCHEME['checked_on']}.")
