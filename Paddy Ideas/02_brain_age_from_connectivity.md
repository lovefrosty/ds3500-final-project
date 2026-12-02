# Proposal

## Brain age prediction and its relationship to cognitive performance

### Objective

- Train a model that predicts chronological age from brain structure and connectivity in two
  cohorts spanning the adult lifespan.
- Establish whether the prediction error — the brain age gap — is associated with cognitive
  performance beyond what chronological age already explains.
- Determine whether the gap is stable across repeated measurement, and characterise the
  populations in which the measure fails.

### Why this question

- Chronological age is the single strongest predictor of cognitive performance across
  adulthood, which means an imaging measure is only informative if it accounts for variation
  that age itself does not. That is a specific, testable claim rather than a general
  demonstration of predictive skill.
- Structural and connectivity measures change with age in a sufficiently regular way that age
  can be predicted from them. Age is therefore a useful benchmark for establishing whether an
  imaging feature set carries usable individual-level information at all.
- The residual from such a model has been proposed as an index of individual differences in
  brain ageing, with reported associations to cognition and to later health outcomes in other
  cohorts. Whether it behaves that way in these two samples is open, and the answer is not
  determined by the published work.
- If the association holds, the gap is a low-cost individual-level measure that refines risk
  assessment beyond age alone. If it does not, the result constrains what structural and
  connectivity measures can support, which is of equal value to the field.
- The failure cases are substantively informative. Children, the oldest-old and clinical
  samples each test a different assumption in the model, and their behaviour is part of the
  result rather than a limitation of it.

### What stage 1 and stage 2 are

- **Stage 1 is the prediction.** A model is trained to estimate age from brain structure and
  connectivity, and its accuracy is reported against stated baselines.
- **Stage 2 is what we are trying to understand about the data.** The error from stage 1 is
  taken as the quantity of interest, and tested for association with cognitive performance
  once chronological age is accounted for.
- Stage 1 is a vehicle rather than the contribution. The project's claim concerns what the
  residual means, not how accurately age can be recovered.

### Definitions

- **Chronological age** is the participant's actual age, and is the stage 1 target.
- The **brain age gap** is predicted age minus chronological age, so a positive value
  indicates a brain that appears older than the person.
- An **edge** is a single value summarising connectivity between two brain regions. A
  standard 268-region parcellation yields 268 × 267 / 2 = 35,778 edges, which is the source of
  the dimensionality throughout this proposal.

### Datasets

- **Cam-CAN** comprises approximately 700 community-dwelling adults aged 18 to 88, with
  structural, diffusion and resting-state MRI, MEG, and a broad cognitive battery. It was
  designed for the study of healthy ageing, so it contains no children and no clinical group,
  and its cognitive measures support more than one defensible stage 2 outcome.
- **NKI-Rockland** comprises approximately 1,000 participants aged 6 to 85 with structural,
  diffusion and resting-state MRI and a deep phenotyping protocol that includes clinical and
  developmental measures. It is a community sample in which psychiatric and developmental
  variation is present by design.
- The trade is between a clean healthy-ageing sample and a wider lifespan sample. Cam-CAN
  supports a single age model across its full range; NKI-Rockland extends into childhood,
  which broadens the question but requires the model to accommodate a developmental
  discontinuity, and its clinical variables require reading before use.
- Both cohorts are available free of charge following registration, and both satisfy the
  age-range requirement set out in C2.

### Cohorts considered and not proposed

- The Human Connectome Project offers 1,200 participants, but its open release reports age in
  coarse bands rather than years, which prevents its use as a regression target, and its
  participants span 22 to 35.
- UK Biobank provides very large scale but a 45–82 age range, which is narrower than the
  question requires, together with an approval process measured in months.
- The Healthy Brain Network is large but restricted to ages 5 to 21, which excludes the adult
  range in which the cognitive question is best posed.
- The OpenNeuro dataset already held in the project repository, ds004182, contains 51
  participants aged 18 to 37. It is appropriate for testing code and insufficient for the
  analysis.

### Features

- **Structural measures** from FreeSurfer output: regional cortical and subcortical volumes,
  cortical thickness, and surface area. Total intracranial volume is retained as a
  normalising covariate rather than as a predictor.
- **Connectivity measures** from a parcellated connectome: one value per region pair, giving
  35,778 edges under a 268-region parcellation, optionally separated into structural and
  functional matrices.
- Both families are distributed as preprocessed derivatives in both cohorts. Recomputing them
  from raw images would consume the project's available time before any analysis began.

### Constraints

**C1. Age must be available in years.** Banded or categorised age cannot serve as a regression
target. This is the specific reason the Human Connectome Project is excluded, and it is a data
access fact rather than an analytical preference.

**C2. The age range must span at least forty years.** Stage 2 requires genuine variation in age
for the residual to reflect individual differences rather than measurement error. In a sample
spanning 22 to 35, the gap would carry almost no signal, and no modelling choice would change
that.

**C3. Reliability requires repeated scans.** Establishing that the gap is stable rather than
noisy depends on participants measured twice. Repeat-visit coverage has not yet been confirmed
in either cohort; if it proves insufficient, reliability is reported as a limitation of the
study rather than as a result.

**C4. Features greatly outnumber participants.** Approximately 35,800 edges are available
against roughly 700 participants. Regularisation is therefore required, feature selection must
occur inside the cross-validation loop, and a separate model cannot be fitted to each age band.

### Method

- Ridge regression for stage 1, applied to the structural and connectivity features together.
  It is the established approach for this task, it is interpretable, and with this ratio of
  features to participants a more flexible model would overfit before it demonstrated
  anything.
- Ridge rather than a more flexible alternative, for three reasons. The features are numerous
  and highly correlated, which is precisely the case where an L2 penalty is appropriate; a
  linear model returns coefficients that can be summarised by region, which matters for
  reporting; and with roughly 700 participants against 35,778 edges, anything with more
  capacity would fit the training data and generalise worse. Elastic net is the natural
  variant if the correlation structure suggests feature selection is needed, and one
  gradient-boosted model on a reduced feature set will be run as a check on the same folds
  rather than as a candidate.
- A separate model for stage 2, predicting cognitive performance from chronological age and
  from the gap. The claim under test is that the coefficient on the gap differs from zero
  once age is included.
- Three baselines are required. Predicting the mean age for all participants establishes what
  stage 1 must beat; predicting cognition from age alone establishes what stage 2 must beat;
  and a model using only age, sex and head size establishes how much of any result is
  attributable to demographics.
- Stage 1 is evaluated on mean absolute error in years with a confidence interval, in
  preference to R², which is flattered by narrow age ranges. Stage 2 is evaluated on whether
  the gap adds explanatory power to age, reported with an interval. Reliability, where it can
  be estimated, is the correlation between sessions for the same participant.

### Analysis by age band

- Fitting a separate model to each decade is not feasible at approximately 100 participants per
  band against 35,778 features. The band-level analysis therefore operates on the residuals
  rather than on the data.
- A single age model is fitted across the full range, and the gap is computed for every
  participant. Participants are then grouped by age band for description: mean gap per band
  with interval, spread of the gap per band, and the relationship between gap and cognition
  within each band.
- This design supports description of trends across the lifespan while keeping the model
  fitted on the full sample. It does not support inference about individual bands at the
  precision a per-band model would imply, and the report will say so.

### Evaluation and edge cases

- Head motion is the principal confound in this literature: it correlates with age and with
  clinical status, and it inflates apparent predictive accuracy. Motion measures are included
  as covariates and as a sensitivity analysis.
- Scanner and protocol differences are tested directly, by attempting to predict acquisition
  site from the features. If site is recoverable, the model is reading the equipment.
- Children, the oldest-old and clinical participants are reported separately, since each tests
  a different assumption of the model and each is where the published brain age literature
  tends to fail.
- Participants with extreme gaps are examined individually. The tails are where any real
  effect will be concentrated, and aggregate statistics can conceal them.

### Work plan

- **Data and validation.** Registration, download, extraction of derivatives, merging phenotype
  with connectivity, the participant-level split, and a written record of every decision
  including exclusions and missing covariates.
- **Structure.** The morphometry feature block and its ridge model, scored on the shared folds.
- **Connectivity.** The edge matrices, the thresholding decision, and the ridge model on those
  features, scored on the same folds.
- **Stage 2.** The gap, the cognition model, the age-band analysis and the edge-case work.
- **Reliability and reporting.** The repeat-session analysis where available, calibration of
  the gap, and the report. This role merges with the previous one in a team of four.
- The structural and connectivity work must share folds with each other and with the
  baselines. Comparisons across different splits would not be interpretable.

### Decisions required

1. Confirm Cam-CAN or NKI-Rockland as the primary cohort.
2. Decide whether the analysis uses structural features, connectivity features, or both, which
   approximately doubles the feature count and the preprocessing.
3. Select the cognitive outcome for stage 2 before modelling begins, given that the two cohorts
   offer different batteries.
4. Confirm that the gap, rather than the age model, is the project's deliverable.
