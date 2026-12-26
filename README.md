# FAST-DS helper: a skill for Claude

This skill helps an Indian taxpayer prepare for a meeting with a chartered accountant (CA) about **FAST-DS**, the Foreign Assets of Small Taxpayers Disclosure Scheme, 2026. It asks questions about foreign shares, accounts, property and income, then makes:

- a **CA report** in PDF, with draft Form 1 figures, both limit tests, dates and questions for the CA
- a **working Excel** with formulas, so the CA can follow and change the figures

See [example files](examples/) for a made-up person.

> **Form 1 closes on 31 December 2026** unless the government extends it. After that date the skill says so and only helps with payment dates for a Form 1 already filed, or with background for a CA.

**This is not tax advice.** It is not made or approved by the Income Tax Department or by Anthropic. Several rules are unclear, and the report lists them. A CA must check everything before you file.

## Install

1. Download [`fast-ds-helper.zip`](dist/fast-ds-helper.zip). Do not unzip it.
2. In Claude, turn on code execution and file creation under **Settings > Capabilities**.
3. Open **Plugins** in the sidebar, choose **Add**, then **Upload plugin**, and pick the ZIP. If your sidebar shows **Customize** instead, go to **Customize > Skills > + > Create skill > Upload a skill**.
4. Start a new chat and type: *Help me check whether FAST-DS fits my foreign shares.*

In Claude Code, copy the `fast-ds-helper` folder into `~/.claude/skills/`.

## Your privacy

The skill's scripts run where Claude runs and send nothing anywhere. What you type or upload goes to Claude as in any chat. You do not need to give your PAN, Aadhaar, passport or account numbers. Hide them in statements before you upload.

## What it does not do

It does not file Form 1, work out the cost of updated or revised returns, or handle notices and prosecution.

## For contributors

- Limits, dates and rates: `fast-ds-helper/assets/scheme.json`
- Points no official text settles: `fast-ds-helper/assets/open_points.json`
- Tests, including the official worked examples: `python -m unittest discover tests` (needs `openpyxl` and `reportlab`)

Please give an official source with any change to a rule. Never post real tax papers in an issue. After a change, rebuild the ZIP: `zip -r dist/fast-ds-helper.zip fast-ds-helper -x '*__pycache__*'`

Rules last checked on 26 December 2026. Licence: MIT.
