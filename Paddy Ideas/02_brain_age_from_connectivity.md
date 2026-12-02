# Idea 2 — Brain age from structure and connectivity, and whether the gap means anything

**Status:** proposal for discussion, no code written
**Owner:** Paddy
**Data:** not downloaded yet — two candidate cohorts, team decides
**Proposed model:** ridge regression for age, then a second model for cognition

---

## In one paragraph, in plain English

Your brain changes shape and wiring as you age, and those changes are measurable from an
MRI scan. It turns out you can train a model to guess a person's age from their brain
alone. For most people the guess is close to their real age. The interesting cases are the
people it gets badly wrong: a 60-year-old whose scan looks 75. That difference is called
the **brain age gap**, and the question is whether the gap tracks something real — does a
brain that looks older than the person actually perform worse on memory and reasoning
tests, after you account for how old they really are? And is the gap stable, or is it just
measurement noise? This proposal covers both the model that produces the gap and the
second question about whether it means anything.

Three terms, defined because the rest follows from them.

**Chronological age** — how old the person actually is. The Stage 1 target.

**Brain age gap** — predicted age minus true age. Positive means the brain looks older than
the person.

**Connectivity edge** — a single number summarising how strongly two brain regions are
connected. A parcellation with 268 regions yields 268 × 267 / 2 = **35,778 edges**, which
is why this is a high-dimensional problem.

---

## The question, in two stages

**Stage 1 — the first model.** Given a person's brain structure (regional volumes,
cortical thickness) and their connectivity, predict their chronological age.

**Stage 2 — the interesting part.** Take the residual and ask:

- Does the gap predict cognitive performance **beyond chronological age**?
- Is the gap **reliable** — does the same person get a similar gap from a second scan?
- Where does it break? Children, the oldest-old, clinical groups, people who moved during
  the scan.

Stage 1 alone is a well-known benchmark and not very interesting. Stage 2 is the research
question.

---

## Three constraints that decide the dataset

**1. Age must be available in years, not bands.** The HCP 1200 Subjects reference manual
lists "age by year" as a restricted data element — the open-access release gives age in
coarse bands. You cannot regress on binned age, so HCP cannot be the primary dataset for
Stage 1, however easy it is to obtain.

**2. The age range has to be wide.** This is your constraint and it is the right one: you
need roughly forty years minimum to bucket by age and look at trends. A dataset spanning
18–35 leaves almost nothing to explain, and no modelling choice repairs that.

For scale, a real sample already on disk from a different OpenNeuro study (ds004182, 51
adults):

```
count    51.0
mean     25.3
std       5.2
min      18.0
25%      21.0
median   24.0
75%      28.5
max      37.0
```

Nineteen years of range, standard deviation of five. Any gap computed here would be
dominated by measurement error. That is the argument for a different cohort, in one table.

**3. Reliability needs repeat scans.** Most cohorts scan each person once. If we want to
say the gap is reliable rather than noisy, we need a subset with two sessions — or we state
plainly that we could not test it and treat it as a limitation.

---

## The two candidates, both viable

Both satisfy the forty-year range. They are not interchangeable, and the difference changes
how the analysis runs. This is a team decision, not a technical one.

### Option A — Cam-CAN (Cambridge Centre for Ageing and Neuroscience)

| | |
|---|---|
| participants | ~700 |
| ages | 18–88 (70-year span) |
| data | MRI (T1, T2, diffusion, resting-state), MEG, and a broad cognitive battery |
| access | free registration and data use agreement |
| sample | community-based healthy adults; no children |

**What it is good at.** The cleanest healthy-ageing curve available. No children means no
developmental discontinuity, so a single age model is appropriate across the whole range.
The cognitive battery is deep and well documented, which makes Stage 2 much easier: there
are several defensible cognitive outcomes rather than one forced choice. MEG is a bonus if
anyone wants a second modality.

**What it costs you.** No children, so you cannot look at development. The bulk of the
sample sits in middle and older age, so the youngest decade has fewer people. Retest
coverage is limited, so the reliability question becomes a stated limitation rather than a
result.

### Option B — NKI-Rockland (Nathan Kline Institute Rockland Sample)

| | |
|---|---|
| participants | ~1,000 |
| ages | 6–85 (79-year span) |
| data | MRI (structural, resting-state, diffusion), deep phenotyping including clinical measures |
| access | free registration |
| sample | community sample, deliberately enriched for psychiatric and developmental variation |

**What it is good at.** The widest span, including children, so you can ask how the gap
behaves across development and adulthood in one dataset. It is also more heterogeneous:
clinical and developmental variation is present by design, which means the edge cases you
want to discuss in the report are actually in the sample rather than hypothetical. More
participants per bucket across the range.

**What it costs you.** The heterogeneity cuts both ways — a single age model has to cope
with children and adults, and brain-age models trained across a developmental boundary
behave differently at each end. The sample is not a clean healthy-ageing curve, so any
statement about "normal ageing" needs care. Definitions of the clinical variables take
reading before use.

### The comparison that matters

| | Cam-CAN | NKI-Rockland |
|---|---|---|
| span | 70 years | 79 years |
| children included | no | yes, from 6 |
| sample character | healthy ageing | community, clinically enriched |
| per-decade bucket size | ~100 | ~125 |
| clean age curve | yes | harder — developmental break |
| edge cases in sample | few | many, by design |
| reliability testing | weak | depends on repeat-visit coverage — confirm |

**How each changes the analysis.** With Cam-CAN the story is "healthy ageing, and does the
gap track cognition in older adults," and a single model across 18–88 is defensible. With
NKI-Rockland the story becomes "the gap across the lifespan, including development," which
is a more interesting question but requires either a spline or separate fits for the
developmental and adult ranges, and it demands more care with the clinical variables.

My read: Cam-CAN is the lower-risk choice and gives the cleanest result; NKI-Rockland is the
more interesting dataset and the better answer if someone wants the lifespan question. Both
are workable. The team should pick based on whether we want a clean ageing story or a
lifespan story.

### Considered and set aside

| dataset | why not |
|---|---|
| HCP young adult | age restricted to bands; 22–35 is too narrow for a gap |
| HCP Lifespan (A + D) | ~2,500 and 5–100+, genuinely large and wide — but an NDA application stands between us and the data |
| UK Biobank | 37-year range (45–82), fails the forty-year test, and months of approval |
| Healthy Brain Network | 5,000+ but ages 5–21, no adult range |
| ds004182 (on disk) | 51 people, 19-year span — the pipeline exists but the sample is too small |

---

## Features

Both families come as preprocessed derivatives in both cohorts. That is the reason not to
touch raw images: preprocessing 700 subjects from scratch is a week of compute before any
science happens.

**Structure** — from FreeSurfer output:
- regional volumes, cortical and subcortical
- cortical thickness and surface area per region
- total intracranial volume (a normaliser, not a predictor)

**Connectivity** — from a parcellated connectome:
- one number per pair of regions: 35,778 edges for a 268-node parcellation
- optionally split into structural (diffusion) and functional (resting-state)

So roughly 35,800 features for ~700 people. This is the p ≫ n problem, and it is why the
model has to be regularised and why any feature selection must happen inside the
cross-validation loop rather than before it.

---

## What the tables look like

**Phenotype table.** Real head of a participants file from a similar OpenNeuro study
(ds004182) — every cohort in this family has this shape, with more columns:

```
participant_id          age  sex
sub-control002           28  m
sub-control003           29  f
sub-experimental004      26  m
sub-experimental005      20  f
```

**Modelling table (schema — values pending download).** One row per participant per
session. Neither cohort is downloaded, so this is the shape and the expected row count, not
real values:

```
subject_id  session   age    sex  n_edges  mean_thickness  cognition_composite
...         ...       ...    ...  35778    ...             ...
```

Expected rows: ~700 for Cam-CAN (one session each) or ~1,000 for NKI-Rockland, plus
whatever repeat sessions exist for the reliability analysis.

To be explicit: the first table is real data from a different study, used here only to show
the format. The second is a schema. Nobody should quote a value from it until the data is
down and the build script is committed.

---

## Proposed model

**Stage 1 — age.** Ridge regression on connectivity and morphometry features. Linear
because it is interpretable, because it is the published standard for this task, and
because with p ≫ n anything more flexible overfits before it earns its keep.

```
age ~ ridge(structure features + connectivity edges)
```

**Stage 2 — cognition.** A separate model, because it answers a different question:

```
cognition ~ age + brain_age_gap
```

The claim being tested is that the coefficient on the gap is not zero once age is in the
model. If it is zero, the gap is a curiosity and we say so.

**Baselines, which are not optional:**
- Stage 1: predict the sample mean age for everyone
- Stage 2: predict cognition from age alone
- Both: age + sex + total intracranial volume only, no brain features — to show what
  demographics alone buys

---

## Bucketing, and how to do it without wasting the data

You want to bucket by age and look at trends. The temptation is to fit a separate model per
bucket, which with ~100 people per decade and 35,778 features will not work.

The version that does work:

1. Fit **one** age model across the whole range, with age continuous.
2. Compute the gap for every person.
3. **Bucket the residuals**, not the data: average gap and its interval per ten-year band,
   and — separately — the relationship between gap and cognition per band.
4. Report where the gap's spread widens, where it is biased (systems overpredict young and
   underpredict old, typically), and where the cognition relationship changes.

That gives the age-trend story with ~100 people per band instead of fitting 35,778
parameters to 100 rows. With NKI-Rockland's ~125 per band it is slightly better; with HCP
Lifespan's ~350 it would support per-band models.

---

## Metrics

- **MAE** for age, in years, with a bootstrap interval. Not R², which flatters narrow
  samples.
- **The gap's distribution** — mean, spread, and whether it is symmetric. An asymmetric or
  heteroscedastic gap breaks the Stage 2 model.
- **ICC** (or a correlation across sessions) for reliability, if repeat scans exist.
- **Nested cross-validation**: feature selection and tuning inside the training fold only.
  This is where brain-age projects usually go wrong.
- Split by **subject**. If a cohort includes siblings or twins, split by **family** — a
  subject-level split leaks family similarity across train and test.

---

## Edge cases worth writing up

These are the part of the report that earns marks, not the headline MAE:

- **Children and adolescents** — a model trained mostly on adults extrapolates badly, and
  in a developmental sample this is a third of the data (NKI-Rockland especially)
- **The oldest-old** — prediction saturates and the gap shrinks artificially
- **Clinical groups** — if present, the gap may be measuring illness rather than age
- **Head motion** — the classic confound, correlated with age and with diagnosis
- **Scanner and protocol** — check whether the model can predict which scanner was used
- **Extreme gaps** — inspect the tails by hand; the interesting people are out there

---

## Roles

Five roles; the first is validation and it gates the rest, because a dataset that is joined
or filtered wrongly makes every later number unfalsifiable.

| role | owns | deliverable |
|---|---|---|
| **1 — Data and validation** | Registration, download, derivative extraction, phenotype merge, subject/family split, and a written note on every decision (dropped subjects, missing covariates, motion exclusions) | One table, one split file, one validation note | 
| **2 — Structure** | Morphometry block: volumes, thickness, area; ridge model | Scores on the shared harness |
| **3 — Connectivity** | Edge matrices, thresholding choice, ridge model | Scores on the shared harness |
| **4 — Stage 2** | Gap computation, cognition model, bucketed analysis, edge cases | The actual findings |
| **5 — Reliability and write-up** | Repeat-session analysis (ICC), calibration of the gap, the report | The reliability result and the narrative |

With four people, roles 4 and 5 merge. Roles 2 and 3 must use the same folds as each other
and as the baseline, or the comparison is meaningless.

---

## Open questions for the team

1. **Cam-CAN or NKI-Rockland?** Cam-CAN for the cleaner ageing story, NKI for the lifespan
   span and built-in edge cases. This is the decision that determines the rest.
2. **Structural only, functional only, or both?** Both roughly doubles the feature count and
   the preprocessing.
3. **Which cognitive outcome?** Cam-CAN has several defensible ones; NKI-Rockland's
   battery is different. Picking one changes the Stage 2 result, so choose before modelling.
4. **Is the deliverable the age model or the gap?** The gap. The age model is the vehicle.
5. **How do we handle reliability if there are no repeat scans?** Either find a subset with
   repeats, or state it as a limitation and bound what we can claim.
