#!/usr/bin/env python3
"""Make the CA report and the working Excel from a case file.

    python scripts/build.py case.json --out results
    python scripts/build.py case.json --check      only check the file and print the result
"""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from fastds_calc import CaseError, calculate
from fastds_text import VERDICT, facts, headline, short


def recalculate(xlsx):
    """Store results next to the formulas, so previews show numbers. Returns {sheet: {cell: value}} or None."""
    office = shutil.which("soffice") or shutil.which("libreoffice")
    if not office:
        return None
    from openpyxl import load_workbook
    with tempfile.TemporaryDirectory() as tmp:
        try:
            subprocess.run([office, "--headless", f"-env:UserInstallation=file://{tmp}/profile", "--convert-to", "xlsx", "--outdir", tmp, str(xlsx)],
                           check=True, capture_output=True, timeout=120)
        except (subprocess.SubprocessError, OSError):
            return None
        done = Path(tmp) / xlsx.name
        if not done.exists():
            return None
        shutil.copyfile(done, xlsx)
    wb = load_workbook(xlsx, data_only=True)
    bad = [f"{ws.title}!{c.coordinate}" for ws in wb for row in ws.iter_rows() for c in row if isinstance(c.value, str) and c.value.startswith("#")]
    if bad:
        raise SystemExit("The workbook has formula errors: " + ", ".join(bad[:10]))
    return wb["Form 1 figures"]["C7"].value, wb["Form 1 figures"]["C10"].value, wb["Form 1 figures"]["C13"].value


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("case")
    ap.add_argument("--out", default="fast-ds-output")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    try:
        case = json.loads(Path(args.case).read_text(encoding="utf-8"))
        r = calculate(case)
    except json.JSONDecodeError as e:
        sys.exit(f"The case file is not valid JSON: {e}")
    except CaseError as e:
        sys.exit(f"Fix these points in the case file:\n{e}")

    print("Result:", headline(r))
    for line in facts(r):
        print(" -", line)
    for name, rows in (("60% part", r["one"]), ("Flat-fee part", r["five"])):
        for a, v, _ in rows:
            print(f"   {name}: {a}: {short(v)}")
    for m in r["missing"]:
        print("Still needed:", m)
    for b in r["blockers"]:
        print("Possible bar:", b)
    print("Questions for the CA:", ", ".join(p["id"] for p in r["points"]) or "none")
    if args.check:
        return

    from fastds_report import build as report
    from fastds_workbook import build as workbook
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    pdf, xlsx = out / "FAST-DS report for CA.pdf", out / "FAST-DS working.xlsx"
    report(r, pdf)
    workbook(r, xlsx)
    got = recalculate(xlsx)
    if got is None:
        print("Note: LibreOffice was not found or failed, so the workbook's formulas fill in when it is opened in Excel. They were not checked here.")
    else:
        want = (r["part_c"]["4(iii)"], r["part_c"]["4(vi)"], r["payable"]["total"])
        if any(abs(a - b) > 3 for a, b in zip(got, want)):
            sys.exit(f"The workbook and the report disagree: {got} against {want}. Do not hand these over.")
        print("Checked: the workbook's formulas give the same totals as the report.")
    print("Made:", pdf)
    print("Made:", xlsx)


if __name__ == "__main__":
    main()
