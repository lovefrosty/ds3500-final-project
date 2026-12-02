# Idea 1 — Can currency and inflation predict a sovereign debt crisis?

**Status:** proposal for discussion, no code written
**Owner:** Paddy
**Proposed model:** logistic regression with regularisation

---

## In one paragraph, in plain English

A sovereign debt crisis is when a government cannot pay its foreign creditors — it
misses a payment, or forces lenders to accept worse terms than originally agreed.
Countries do this repeatedly: Turkey, Venezuela, Ecuador and Uruguay have each done it
nine times since 1800. This project asks whether two observable conditions — how a
country's currency is behaving, and how high its inflation is — can predict, **a year in
advance**, that the country is about to enter another one of these episodes. We have 70
countries and two centuries of data. The interesting result is not whether a model can be
fitted; it is whether these signals beat the much simpler prediction that a country which
keeps defaulting will keep defaulting.

Three terms need defining before anything else, because most of the design follows from
them.

**Sovereign external default** — a government defaults on debt owed to foreign creditors,
either by missing a payment or by restructuring. It is a specific, dated event, coded in
the dataset.

**Onset** — the year an episode *starts*. Not "is in default." Argentina was in default
continuously for much of the 1980s; counting every one of those years would mean
predicting a state that has already been running for a decade. We predict starts only.

**Lag** — every predictor is measured in year *t−1*, the outcome in year *t*.

---

## The question

> For each country and year, using only information available at the end of the previous
> year, how likely is this country to **begin** a new sovereign external default episode
> this year — and do currency conditions and inflation add anything over the country's own
> default history?

## Why this is not circular

The obvious objection: currency crises and debt crises happen at the same time, so
predicting one from the other is just relabelling the same event. That objection is
correct if both are measured in the same year.

The fix is the one-year lag. Measured that way it is a forecast, and the lift survives:

```
P(default begins this year | currency crisis last year)    = 4.4%
P(default begins this year | no currency crisis last year) = 1.1%
```

A four-fold difference, and 25.5% of all 208 historical episodes were preceded by a year
with a currency crisis.

**This number is exploratory.** It was computed before we agreed a spec, on the whole
sample including the years we will later hold out. It is labelled `exploratory: true` in
the write-up. Nobody should present it as a model result. It only tells us the question
is not dead.

---

## The core dataset: the crisis file

Reinhart and Rogoff, *This Time Is Different: Eight Centuries of Financial Folly*
(Princeton, 2009). The crisis chronology is maintained by Harvard Business School:

- https://www.hbs.edu/behavioral-finance-and-financial-stability/data/Pages/global.aspx
- File `20160923_global_crisis_data.xlsx`, 1.6 MB
- Vintage **2016** — nothing after 2016 is in it
- 70 countries, years 1800–2016, **15,190 country-years**, 27 columns

What is in it, counted from the file:

| quantity | value |
|---|---|
| external default episode starts | 208 |
| countries that ever default | 53 of 70 |
| with 2 or more episodes | 42 |
| with 5 or more | 19 |
| share of country-years spent in default | 12.9% |
| per-year onset rate | 1.4% |
| median spell length | 5 years (longest 69) |

Most repeat defaulters: Turkey, Venezuela, Ecuador and Uruguay (9 each), then Chile,
Mexico and Peru (8 each).

### The column inventory, which is smaller than 27 suggests

Most of the 27 columns are source notes, currency names and provenance text. The usable
variables are:

| what it is | column | type | non-null rows |
|---|---|---|---|
| currency crisis | `Currency Crises` | 0/1 (a few coded 2) | 15,190 |
| exchange rate | `exch_usd` | currency per USD | 10,386 |
| inflation crisis | `Inflation Crises` | 0/1 | 14,820 |
| inflation rate | `Inflation, Annual percentages…` | % per year | 9,633 |
| banking crisis | `Banking Crisis` | 0/1 | 14,615 |
| domestic default | `Domestic_Debt_In_Default` | 0/1 | 14,478 |
| gold standard | `Gold Standard` | 0/1 | 11,280 |
| systemic crisis | `Systemic Crisis` | 0/1 | 15,119 |

Two continuous series, six dummies. That is the whole factor set the file offers, and it
is why the next section exists.

---

## The variables we still need, and where they come from

The crisis file has no debt levels, no GDP, no reserves. If the question is about
sovereign *debt*, we need debt. Four sources between them cover what the question needs,
and no single one is sufficient — the IMF database is cleaner and easier, but it does not
carry inflation or currency, so it cannot be the only input.

**1. Reinhart–Rogoff debt-to-GDP (the book's own files)**
`carmenreinhart.com/debt-to-gdp-ratios/` — four workbooks (files 7, 18, 19, 20), one sheet
per country, the same 70-country universe as the crisis file. Coverage examples printed in
the files themselves: Argentina 1824–2010, Netherlands 1814–2010, Thailand 1913–2010,
France 1880–2010, Germany 1880–2010 with gaps.
*Why it matters:* same country universe, so no country-name matching problem.
*Cost:* the format is genuinely ugly — a header block of about eleven rows, one sheet per
country, column positions that move between countries. Expect a day of careful work.

**2. IMF Historical Public Debt Database**
Gross government debt as a share of GDP, 187 countries, 1800–2015, one tidy panel.
*Why it matters:* clean, one download, extends to 2015.
*Cost:* different country universe and different country codes, so it needs a mapping
table — and it lacks inflation, currency and GDP growth, so it is a supplement, not a
replacement.

**3. World Bank World Development Indicators (WDI)**
Country-year panel, free API and bulk download. The indicators we want:

```
external debt stocks, total        % of GNI
total reserves                     months of imports
GDP growth                         annual %
current account balance            % of GDP
terms of trade                     index
central government debt            % of GDP   (patchy — many gaps)
```

**4. Institutional Investor credit rating (IIR)** — its own section below.

The join across four sources will be messy: different country coding, different vintages,
different gaps, and no shared key. That is acceptable and expected. What is not acceptable
is a join whose decisions are invisible. Document every mapping, every dropped row, and
every imputation, so a reader can rebuild the table from the note alone.

---

## How much data we actually have

Countries are not the constraint — **events** are. All 70 countries have at least one year
of both continuous series. What changes with the window is how many onsets survive:

| window | country-years with both series | countries | onset events | onset rate |
|---|---|---|---|---|
| full history | 8,051 | 70 | 123 | 1.5% |
| 1871 onward | 7,021 | 70 | 111 | 1.6% |
| 1914 onward | 5,720 | 70 | 101 | 1.8% |
| 1946 onward | 4,401 | 70 | 74 | 1.7% |
| 1979 onward | 2,517 | 70 | 53 | 2.1% |

Coverage by era, which drives the totals:

| era | country-years | with both series | countries | onsets |
|---|---|---|---|---|
| 1800–1870 | 4,970 | 20.7% | 26 | 12 |
| 1871–1913 | 3,010 | 43.2% | 37 | 10 |
| 1914–1945 | 2,240 | 58.9% | 59 | 27 |
| 1946–1990 | 3,150 | 83.7% | 70 | 55 |
| 1991–2016 | 1,820 | 96.9% | 70 | 19 |

**Recommendation: start at 1914.** That gives 5,720 country-years, 101 events and all 70
countries, and drops the thin early nineteenth century where only 26 countries have both
series and the 12 onsets are spread across 70 years.

The event count is the reason to care. A logistic model with about ten parameters wants
roughly ten events per parameter. 101 events gives ten. 74 events (1946 onward) gives
seven, which is too thin once country or era effects are added. That is the difference
between a model we can defend and one we cannot.

---

## The credit rating (IIR), which becomes a separate study

*Institutional Investor* publishes a sovereign creditworthiness score from 0 to 100 based
on surveys of economists and lenders. It appears throughout the book: Figure 14.6 plots the
rating against banking crises, Figure 17.1 and Table 17.2 track rating changes for 66
countries from 1979 to 2008. The ratings ship with the book's data files on Rogoff's
Harvard page and carmenreinhart.com (the Harvard page blocks scripted downloads, so use a
browser).

The catch is coverage. **The ratings start in 1979**, which cuts the sample to 2,517
country-years and 53 onsets — about five events per parameter. Putting IIR into the main
model would halve the events and force us to drop country effects.

So treat it as a smaller, separate study:

> On the 1979–2008 window, does the market's credit rating add anything to currency and
> inflation, which are observed fundamentals?

That is 53 events against three or four parameters — defensible — and it answers a sharper
question than throwing everything into one regression: does the market know something the
fundamentals do not? Report it as a secondary result with the restriction stated openly.

---

## What the modelling table looks like

One row per country-year. First rows, mostly empty for a country whose data starts late —
worth seeing, because the missingness is structural rather than accidental:

```
country    year  ext_default  ext_onset  currency_crisis_lag1  log_inflation_lag1  inflation_crisis_lag1  banking_crisis_lag1  gold_standard_lag1  fx_change_lag1  years_since_default
Algeria    1800          0.0          0                   NaN                 NaN                    NaN                  NaN                 NaN             NaN                  NaN
Algeria    1801          0.0          0                   0.0                 NaN                    0.0                  0.0                 0.0             NaN                  NaN
Algeria    1802          0.0          0                   0.0                 NaN                    0.0                  0.0                 0.0             NaN                  NaN
Algeria    1803          0.0          0                   0.0                 NaN                    0.0                  0.0                 0.0             NaN                  NaN
Algeria    1804          0.0          0                   0.0                 NaN                    0.0                  0.0                 0.0             NaN                  NaN
Algeria    1805          0.0          0                   0.0                 NaN                    0.0                  0.0                 0.0             NaN                  NaN
```

A real episode, Argentina 1985–1993 — what the positive class looks like. In default every
year, so no new onset, with inflation crisis running throughout:

```
country    year  ext_default  ext_onset  currency_crisis_lag1  log_inflation_lag1  inflation_crisis_lag1  banking_crisis_lag1  gold_standard_lag1  fx_change_lag1  years_since_default
Argentina  1985          1.0          0                   0.0            6.442117                    1.0                  0.0                 0.0        2.039134                  3.0
Argentina  1986          1.0          0                   0.0            6.512016                    1.0                  0.0                 0.0        1.498914                  4.0
Argentina  1987          1.0          0                   0.0            4.511848                    1.0                  0.0                 0.0        0.451076                  5.0
Argentina  1988          1.0          0                   0.0            4.885337                    1.0                  0.0                 0.0        1.255943                  6.0
Argentina  1989          1.0          0                   0.0            5.840508                    1.0                  0.0                 0.0        1.217017                  7.0
Argentina  1990          1.0          0                   0.0            8.032833                    1.0                  1.0                 0.0        4.541549                  8.0
Argentina  1991          1.0          0                   0.0            7.747149                    1.0                  1.0                 0.0        1.384952                  9.0
Argentina  1992          1.0          0                   1.0            5.151394                    1.0                  0.0                 0.0        0.581197                 10.0
Argentina  1993          1.0          0                   1.0            3.254243                    1.0                  0.0                 0.0       -0.000250                 11.0
```

Summary statistics for the modelled columns:

```
                         count    mean     std     min    25%     50%    75%       max
ext_default            14532.0   0.129   0.335   0.000  0.000   0.000  0.000     1.000
ext_onset              15190.0   0.014   0.116   0.000  0.000   0.000  0.000     1.000
currency_crisis_lag1   15120.0   0.079   0.270   0.000  0.000   0.000  0.000     1.000
log_inflation_lag1      7631.0   1.889   1.530  -6.001  1.148   1.854  2.601    62.133
inflation_crisis_lag1  14754.0   0.078   0.268   0.000  0.000   0.000  0.000     1.000
banking_crisis_lag1    14615.0   0.055   0.228   0.000  0.000   0.000  0.000     1.000
gold_standard_lag1     11229.0   0.161   0.368   0.000  0.000   0.000  0.000     1.000
fx_change_lag1          9901.0   0.035   0.619 -18.468 -0.007   0.000  0.036    29.985
years_since_default     6535.0  31.959  36.334   0.000  8.000  21.000 42.000   214.000
```

Three things in that table need fixing before anyone models, and they are the validation
owner's first jobs:

- `log_inflation_lag1` still reaches 62 — hyperinflation (Germany 1923, Hungary 1946).
  Needs a cap or a rank transform, not just a logarithm.
- `years_since_default` is missing for 8,655 rows because those countries have never
  defaulted. That is not unknown data, it is a meaningful category, and it needs encoding
  rather than dropping.
- Two rows of the default column contain free text instead of 0/1, and must be cleaned.

---

## The model

**Logistic regression with regularisation (L2, or elastic net).**

Not linear regression. The outcome is binary, and a linear model would produce
probabilities below zero and above one. Since we want a probability we can calibrate and
threshold, the model has to be one that produces one.

The structure is a ladder, where each rung is a separate claim:

| rung | contains | what it tells us |
|---|---|---|
| 0 | base rate only | what you get by guessing |
| 1 | the country's own historical onset rate | the real baseline |
| 2 | currency block alone | does currency carry signal |
| 3 | inflation block alone | does inflation |
| 4 | both blocks | do they add to each other |
| 5 | both + debt/GDP + GDP growth + reserves | do the added variables earn their place |
| 6 | all of it + country and era effects | how much is just "which country this is" |

**If rung 4 does not beat rung 1, that is the finding.** Given how persistent defaults are,
and how few events we have, a null is entirely plausible and completely legitimate. We
should say so in advance, which is what the falsifier below is for.

---

## How we judge it

- **PR-AUC** (average precision), not accuracy. A model that predicts "never defaults" is
  98.6% accurate and worthless.
- **Brier score and a calibration curve** — we are shipping a probability, so calibration
  is part of the result.
- **Bootstrap confidence intervals, clustered by country**, on every comparison.
- **A time split with an embargo**: train on earlier decades, test on later ones, and leave
  a gap at the boundary so an episode straddling the cut cannot leak across.

---

## The rigour checklist

- [ ] Every predictor lagged one year. No same-year variables.
- [ ] Target is onset, not in-default.
- [ ] Clean the two text rows in the default column.
- [ ] Fix the hyperinflation tail.
- [ ] Encode "never defaulted" as its own category, not missing.
- [ ] Write the era restriction down before modelling, and keep it fixed.
- [ ] Split by time with an embargo; group by country in cross-validation.
- [ ] Pre-register the falsifier, dated, before the first run:
      *"if the full model's PR-AUC confidence interval overlaps the country-history
      baseline, the factor hypothesis fails."*
- [ ] Disclose any peek at held-out years.

---

## Roles

Five roles, with the first gating the rest. There is a dedicated validation owner because
four data sources have to become one table: if that step is invisible, every later number
is unfalsifiable. Whoever owns it owns the definitions, the join and the audit trail, and
writes down every judgement call.

| role | owns | deliverable |
|---|---|---|
| **1 — Data and validation** | Build the panel. Define onset. Lag everything. Join the four sources. Reconciling debt/GDP between two sources. Choose and freeze the era window. Write the split. Document every mapping, drop and imputation. | One `panel.csv`, one split file, one validation note, baseline scores. **Everything else waits on this.** |
| **2 — Currency** | Exchange rate level, log change, and the currency-crisis dummy. Whether the continuous rate beats the dummy. | Scores on the shared harness, same folds |
| **3 — Inflation** | Inflation rate (capped or ranked), inflation-crisis dummy, and whether inflation substitutes for defaulting rather than preceding it | Same table |
| **4 — Debt and macro** | Debt/GDP from both sources and their reconciliation; GDP growth, reserves, current account; plus the IIR secondary study | Same table, plus the 1979–2008 IIR result |
| **5 — Comparison and write-up** | The ladder table, calibration plots, confidence intervals, the report | The headline result |

With four people, roles 4 and 5 merge. The important part: roles 2, 3 and 4 all use role
1's panel, split and harness. Otherwise they produce three numbers on three different
samples and the comparison that is the point of the project is void.

---

## What the report should be able to say

In one page, at the end:

- how many countries and events, over what years, and why those years
- what the country-history baseline achieves
- whether currency adds, whether inflation adds, whether both do
- whether the added macro variables — debt/GDP especially — earn their place
- whether the market rating adds to the fundamentals on the shorter window
- where the model fails: which countries and decades it gets wrong

---

## Open questions for the team

1. **Onset or in-default?** Recommend onset; it is the only version that is a forecast.
2. **Start at 1914 or keep the full history?** Recommend 1914: 101 events and all 70
   countries. The full history buys 22 more events at the cost of a period where only 26
   countries have both series.
3. **Debt/GDP from Reinhart–Rogoff or the IMF?** Recommend the book's files as primary
   (same country universe) and the IMF as a cross-check — but the book's files are a day of
   parsing and the IMF is a five-minute download. Team call.
4. **Do we include country fixed effects?** 70 countries and 101 events makes that
   expensive. Probably era effects only, but someone should test both and report both.
