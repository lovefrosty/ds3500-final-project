# Proposal

## Predicting the onset of sovereign debt crises from macroeconomic indicators

### Objective

- Test whether a set of macroeconomic and financial indicators can predict the onset of a
  sovereign external debt crisis one year ahead.
- Identify which indicators carry information beyond a country's own history of defaulting,
  and which add nothing once the others are present.
- Deliver a calibrated probability model, an out-of-sample evaluation against a stated
  baseline, and a written assessment of which indicators earn their place.

### Why this question

- Sovereign default is a recurring event rather than an accident. In the dataset described
  below, 53 of 70 countries have defaulted at least once, 19 have defaulted five times or
  more, and a new episode begins in roughly 1.4% of country-years.
- The cost falls on the defaulting country: access to international credit is lost or
  repriced, and the adjustment that follows lands on domestic spending. A one-year advance
  signal is of value to lenders, to the IMF, and to finance ministries.
- Work in this area has largely established correlates in-sample. Fewer studies test whether
  those correlates forecast out of sample against a baseline that already knows the country's
  default history, which is the gap this project addresses.

### What is being predicted

- An **external default** is a government failing to meet payments to foreign creditors, or
  restructuring those obligations on terms worse than originally agreed. It is a dated event
  recorded in the source dataset, not an inferred condition.
- The target is the **onset** of an episode, meaning the first year of a new default, rather
  than the years in which a country remains in default. Several countries in these data spend
  a decade or more in default at a time, and identifying "still in default" is not a forecast.
- All indicators are measured in year *t−1* and the outcome in year *t*. An indicator recorded
  in the same year as a default describes the same event twice and cannot serve as a
  predictor.

### Preliminary signal

- Among country-years with a currency crisis, 4.4% were followed by the start of a default
  the next year, against 1.1% of country-years without one. About a quarter of the 208
  default episodes in the data were preceded by a year with a currency crisis.
- This figure is exploratory. It was computed before the analysis plan was fixed, it uses the
  full sample including the years to be held out, and it will be labelled as exploratory in
  the report.
- It establishes that the question is worth pursuing. It does not establish that the
  relationship holds out of sample.

### Datasets

- The primary source is the crisis chronology published with Reinhart and Rogoff, *This Time
  Is Different* (Princeton, 2009), maintained and distributed by Harvard Business School.
- Coverage is 70 countries from 1800 to 2016, giving 15,190 country-years, within which there
  are 208 external default episodes across 53 countries.
- Countries spend approximately 13% of their years in default. The median episode lasts five
  years and the longest in the file runs to 69.
- Twenty-seven columns overstate the contents, since most are source notes, currency names and
  provenance text. The usable fields are two continuous series and six binary indicators.
- The continuous series are the exchange rate against the dollar and the annual inflation
  rate. The binary indicators are currency crisis, inflation crisis, banking crisis, systemic
  crisis, domestic default, and gold standard membership.
- The file contains no debt, no GDP, no reserves and no growth rate. Those indicators must be
  joined from the external sources listed below.
- Missingness is structural rather than random. The exchange rate is available for about 30%
  of country-years before 1870 and 99% after 1946, and inflation follows the same pattern.
- Three issues require handling before any modelling: the inflation series includes
  hyperinflation episodes large enough to dominate a fit and must be capped or ranked; two
  rows carry free text in the default column where a binary value belongs; and years since
  last default is blank for countries that have never defaulted, which is a category rather
  than a missing value.
- **Debt-to-GDP, source one.** The book's own debt series is published separately as four
  spreadsheets on Carmen Reinhart's site, one sheet per country, covering the same 70
  countries as the crisis file. Matching the country universe is a substantial advantage; the
  cost is a document-like format with header blocks and variable column positions that will
  take about a day to parse and validate.
- **Debt-to-GDP, source two.** The IMF Historical Public Debt Database provides gross
  government debt as a share of GDP for 187 countries from 1800 to 2015 in a single panel. It
  is far easier to load, but its country universe differs from the crisis file and it carries
  no inflation or currency, so it serves as a cross-check rather than a replacement.
- **Macroeconomic indicators.** The World Bank's World Development Indicators supply GDP
  growth, reserves, the current account and terms of trade. Free, documented, and joined on
  country and year.
- **Credit rating.** The *Institutional Investor* sovereign credit rating, a 0–100 score
  compiled from surveys of lenders and economists, is distributed with the book's data files.
  Coverage begins in 1979, which drives C4.

### Indicators to be tested

- **Currency.** Exchange rate level, annual depreciation, and the currency-crisis indicator.
  The hypothesis is that rapid depreciation precedes default by signalling a loss of external
  credibility.
- **Inflation.** The annual inflation rate and the inflation-crisis indicator. A competing
  hypothesis is tested alongside it: that high inflation is sometimes a substitute for
  default, used to erode the real value of domestic obligations, in which case the
  relationship would run in the opposite direction.
- **Debt burden.** Gross government debt as a share of GDP. This is the indicator the question
  is nominally about, so it is treated as its own block rather than as a control variable.
- **Growth and external position.** GDP growth, the current account balance as a share of
  GDP, and reserves in months of import cover. These describe capacity to service obligations
  rather than willingness to.
- **Crisis history.** Current default status, the number of prior episodes, and years since
  the last one. This block doubles as the baseline that the other blocks must beat.
- **Market assessment.** The credit rating described above. It is the only indicator here
  reflecting a market judgement rather than an observed quantity, and its coverage is
  restricted, as set out under C4.

### Constraints

**C1. The outcome is an onset, not a state.** Predicting whether a country is in default would
largely reproduce its own history, since episodes last for years. Onset is the only outcome
that constitutes a forecast.

**C2. All indicators are lagged one year.** This is what separates prediction from
description. It is also easy to violate by accident, because the crisis indicators for year
*t* sit in the same row as the outcome for year *t*.

**C3. The sample window must be fixed before modelling, and it determines how much evidence
exists.** Because the continuous indicators are available for only part of the sample, the
window sets the number of events:

| window | country-years | countries | default onsets |
|---|---|---|---|
| full history | 8,051 | 70 | 123 |
| from 1871 | 7,021 | 70 | 111 |
| from 1914 | 5,720 | 70 | 101 |
| from 1946 | 4,401 | 70 | 74 |
| from 1979 | 2,517 | 70 | 53 |

A logistic model supports roughly ten events per parameter, which with six indicator blocks is
the binding limit on model size. The recommendation is to begin in 1914, which retains all 70
countries and 101 events while excluding the period when only 26 countries have both
continuous series.

**C4. The credit rating cannot enter the main model.** Ratings begin in 1979, leaving 53
onsets, or about five per parameter. It is better used in a separate study of the 1979–2008
window, asking whether market assessment adds information to observed fundamentals.

**C5. The data join must be documented.** Four sources with different country coding, vintages
and gaps will produce disagreements that have to be resolved. Every mapping, dropped row and
filled value is to be recorded, so that the table can be rebuilt from the note alone.

### Method

- A logistic regression with regularisation, fitted in stages and reported at each stage. The
  outcome is binary and the deliverable is a calibrated probability, which is the reason a
  linear model is excluded.
- Logistic regression rather than a more flexible alternative, for three reasons. It produces
  a probability that can be calibrated and thresholded; its coefficients are reportable as
  effects, which is what the indicator comparison rests on; and with 101 events a regularised
  linear model sits in the range where estimates stay stable. A probit would give very similar
  answers. A tree ensemble would fit the training data but with this few events would overfit,
  and would return neither interpretable coefficients nor trustworthy calibration.
- The model is fitted to country-years, which makes it a discrete-time hazard model: it
  estimates the probability of an event in each year given that the country has not yet had
  one. That specification extends directly to the duration question below, which is why the
  two analyses share a design.
- As a check rather than a candidate, one gradient-boosted model will be fitted on the same
  folds. It replaces the logistic model only if it beats it out of sample and remains
  calibrated; the purpose of running it is to confirm that the linear form is not discarding
  signal.
- Stage 0 is the base rate, assigning every country-year the same probability. Stage 1 is the
  country's own historical onset rate, which is the substantive baseline.
- Stages 2 to 6 add one indicator block at a time. Stage 7 combines them within the parameter
  budget implied by C3.
- The headline result is the comparison between stage 1 and the block models. If no block
  improves on the country's own history, that is the finding and will be reported as such.

### Evaluation

- **PR-AUC** as the primary measure, because the positive class is 1.4% of observations.
  Accuracy would be dominated by the negative class: a model that predicts no defaults is
  98.6% accurate and has no value.
- **Calibration**, reported as a curve and a Brier score, because the output is a probability
  that would be acted upon. A model can order cases correctly and still be badly calibrated,
  and ranking alone is not enough to make a decision with.
- **Confidence intervals clustered by country**, because 101 events come from 70 countries
  that contribute many observations each. Treating those observations as independent would
  understate the uncertainty and make small differences between blocks look significant.
- **A time-based split with an embargo.** Earlier decades train and later decades test, with a
  gap at the boundary. A random split would place the same episode on both sides of the
  evaluation, and the embargo stops an episode that straddles the boundary from doing so.
- **A pre-registered falsifier.** If the combined model's interval overlaps the country-history
  baseline, the indicator hypothesis fails.

### Duration as a secondary question

- A second question can be asked of the same data: among episodes that begin, how long does the
  country stay in default? This is secondary to the main prediction and does not change the
  headline deliverable.
- It matters because the cost of a default scales with its length, and length is not
  approximately constant. Of the 208 episodes, 34% end within two years, 37% run ten years or
  more, and the longest reaches 69.
- It also tests the main result. If the indicators capture capacity to service debt, they
  should predict duration as well as onset. If they predict only onset, that suggests they are
  picking up the timing of stress rather than its severity — which is itself a reason the most
  important indicators behave the way they do.
- Duration cannot be modelled by regressing spell length, because a spell still running when a
  country's series ends is right-censored. Only three of the 208 episodes are censored, but
  they are among the longest, and discarding them would bias the estimate downwards.
- The appropriate model is a discrete-time hazard on spell-years, which is the same
  specification as the main model, or a Cox model with country clustering. Reported outputs
  would be median duration, hazard ratios for the indicator blocks, and the number of censored
  spells alongside the total.

### Work plan

- **Data and validation.** Builds the panel, defines onset and spell boundaries, lags the
  indicators, joins the four sources, reconciles debt-to-GDP across the two sources, fixes the
  window and writes the split. Delivers the panel, the split file, the validation note and the
  baseline scores; all other work depends on this.
- **Currency.** Owns the exchange rate variables and the currency-crisis indicator, and tests
  whether the continuous measure outperforms the indicator.
- **Inflation.** Owns the inflation variables and the inflation-crisis indicator, including the
  substitution hypothesis.
- **Debt and macro.** Owns debt-to-GDP, growth, reserves and the current account, together with
  the separate credit-rating study.
- **Comparison and reporting.** Owns the stage-by-stage table, the calibration plots, the
  intervals, the duration analysis and the report. This role merges with the previous one in a
  team of four.
- Every role after the first uses the same panel, the same split and the same scoring code.
  Without that, the block comparisons are not comparable and the project loses its purpose.

### Decisions required

1. Confirm onset as the outcome, rather than time spent in default.
2. Confirm the sample window, with 1914 recommended.
3. Choose debt-to-GDP from the book's spreadsheets or from the IMF, and whether both are used
   as a cross-check.
4. Decide whether country fixed effects are included, given that 70 countries and 101 events
   may leave them absorbing rather than explaining the signal.
5. Confirm whether the duration analysis is included as a secondary result.
