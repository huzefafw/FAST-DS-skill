# Questions to ask

Ask in this order. Stop early if a gate is failed, and explain why.

## Round 1: can the scheme apply?

| Ask | Why | Field |
|---|---|---|
| Are you resident in India for tax now? If not, were you resident in the year the income arose or the asset was bought? | FAQs 6 to 8 | `checks.resident_in_relevant_years` |
| Have you had any notice, search or assessment about foreign assets? Is any of it finished? | A finished Black Money Act assessment or penalty case shuts out those years or assets. A pending one does not. | `checks.black_money_assessment_done`, `checks.black_money_penalty_done` |
| Is there a money-laundering (PMLA) case on any of this money? | Section 140 | `checks.proceeds_of_crime_case` |
| Have you already filed a FAST-DS Form 1? Has Form 2 come? | A Form 1 can be replaced only until Form 2 is issued. FAQ 84 | `checks.form2_already_accepted`, `form1_filed_on`, `form2_received_on` |

A tax message or email is not a finished assessment. Ask what the paper says.

## Round 2: what do you own abroad?

Ask about each type, since people forget old ones: employer shares (RSU, ESPP, options), other shares and funds, bank accounts, cash in brokerage accounts, retirement accounts, property, insurance or loans, a stake in a company, crypto, and accounts where they are only a joint holder or signatory.

For each, ask: country, currency, when acquired, cost, whether held on 31 March 2026, who else owns it and in what share, and which papers they have.

- **Employer shares:** use one lot per vesting or purchase date. Cost is usually the value taxed as salary. For ESPP, ask whether the discount was taxed as salary, because that sets the cost.
- **Bank accounts:** the scheme counts all deposits since opening, not the balance. Ask for the total, less money that came back from the same account.
- **Crypto and retirement accounts:** no FAQ found covers them. Record them as `other` and tell the CA.

Then ask what was **sold or closed** before 31 March 2026: date, sale price, cost, and where the money went.

## Round 3: where did the money come from?

For each asset, ask which is true:

- It was taxed in India (salary with Form 16 or 12BA, or shown in a return): `taxed`
- It was earned abroad while non-resident: `non_resident`
- It was never taxed or cannot be explained: `untaxed`
- Part of it was untaxed, for example dividends reinvested into more shares: `mixed`
- Not sure: `unknown`

Ask directly: "Were dividends reinvested automatically?" Many plans do this. Keep reinvested lots as separate entries.

## Round 4: what did the returns say?

For each financial year since the first asset, ask whether a return was filed and what Schedule FA showed. Schedule FA follows the calendar year that ends inside the financial year, so shares received in January to March are first due one return later. Those are `first_due_later`, not missed.

Also ask for the highest total value in each year, without property. Years at or below Rs 20 lakh may already be free of the Rs 10 lakh penalty.

## Round 5: foreign income

For each year: dividends, interest, gains on sales, rent. Use amounts before foreign tax. For each, ask whether India taxed it:

- Not taxed, to go in Form 1: `fast_ds`
- Will be put right in an updated or revised return: `return`
- Already taxed: `already_taxed`

Do not choose `return` for the person. Ask their CA which years can still be corrected that way.

Income of a year in which the person was non-resident is usually not taxable in India. Leave it out and tell the CA.

## Before running

Read back a short summary: assets, sources, years missed, untaxed income. Ask "Is anything missing or wrong?" One forgotten account can change the result.
