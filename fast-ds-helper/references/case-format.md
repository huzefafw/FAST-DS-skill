# case.json

Money is in the item's own currency unless a name ends in `_inr`. Dates are `YYYY-MM-DD`. Years are `2019-20`.

## Top level

| Field | Needed | Meaning |
|---|---|---|
| `label` | no | Name to print. A nickname is fine |
| `as_of` | yes | Today's date |
| `checks` | yes | `yes`, `no` or `unknown` for: `resident_in_relevant_years`, `proceeds_of_crime_case`, `black_money_assessment_done`, `black_money_penalty_done`, `form2_already_accepted` |
| `rates` | for currencies other than USD and INR | `{"GBP": {"rate": 0, "source": "RBI reference rate, 30 March 2026"}}` |
| `include_sold` | no | `false` leaves sold assets out of the draft figures. The default is `true` |
| `form1_filed_on`, `form2_received_on` | no | After filing |
| `last_date_form1`, `last_date_source` | no | Only for an official extension |

## assets

Every asset: `id`, `description`, `type`, `country`, `currency`, `acquired` (date or year), `source`, `schedule_fa`. Optional: `share_pct` (default 100) and `reinvested` (sale money put into a new asset, Rule 3(3)).

Give full amounts for a joint asset. The script applies `share_pct`.

| `type` | Also give |
|---|---|
| `quoted_share` | `quantity`, `cost` (whole lot), `day_low`, `day_high` for one share |
| `bank_account`, `broker_cash` | `deposits` (total since opening), `redeposits` |
| `immovable_property`, `jewellery`, `art`, `unquoted_equity`, `unquoted_other`, `other` | `cost`, and `valuer_value` if there is a valuation. If bought before April 2001, `value_2001` |
| `partnership` | `cost`, and `valuer_value` as the member's share of net assets |

Sold on or before 31 March 2026: add `sold_on` and `sale_price` with `cost`. Add `fmv_on_transfer` if it was given away or sold too cheaply.

`source`: `taxed`, `non_resident`, `untaxed`, `mixed`, `unknown`

`schedule_fa`: `missed`, `zero_values`, `listed_later`, `reported`, `first_due_later`. For an asset missed in some years and right in others, choose the worst true answer.

## income

`id`, `description`, `when` (date or year), `currency`, `treatment` (`fast_ds`, `return`, `already_taxed`), and either `amount` or both `proceeds` and `cost`. A loss is a negative amount. Optional: `historic_rate` (rupees per unit on its own date), `share_pct`, `invested_in_declared_asset`.

Give `historic_rate` for every item where you can. The report then shows how much the exchange-rate question matters.

Do not list the same money twice: a sale's gain goes in `income`, and the sold asset goes in `assets`.

## schedule_fa_years

`{"fy": "2019-20", "status": "missed", "peak_inr_without_property": 1900000, "had_property": "no"}`

`status`: `missed`, `zero_values`, `reported`, `not_due`
