# Patient-Robust MIT-BIH Arrhythmia Detection

This repository contains a reproducible Biomedical Signal Processing course
project on the MIT-BIH Arrhythmia Database. The project investigates how
patient-level normalization, beat-template similarity, record-relative
features, and grouped cross-validation affect normal-versus-abnormal heartbeat
classification across unseen patients.

Public repository:
<https://github.com/Z-xiyou/bmsp-mitbih-arrhythmia.git>

## Research question

Can interpretable ECG features distinguish normal from abnormal heartbeats
while controlling false alarms across different patients, without allowing the
same patient to appear in both training and evaluation?

## Dataset

The MIT-BIH Arrhythmia Database is available from PhysioNet:

<https://physionet.org/content/mitdb/1.0.0/>

The project uses all 48 half-hour two-lead records from 47 subjects. The
directory supplied to `--data-dir` must directly contain `RECORDS`, `.hea`,
`.dat`, and `.atr` files. Original ECG files are not redistributed here.

Beat annotations are mapped to AAMI-style superclasses:

| AAMI group | MIT-BIH symbols | Binary label |
|---|---|---|
| N | `N`, `L`, `R`, `e`, `j` | Normal |
| S | `a`, `J`, `A`, `S` | Abnormal |
| V | `V`, `E` | Abnormal |
| F | `F` | Abnormal |
| Q | `/`, `f`, `Q` | Abnormal |

Rhythm, signal-quality, and non-beat markers are excluded. Records 201 and 202
are treated as two recordings from the same subject.

## Processing pipeline

1. Load both ECG leads and reference beat annotations with WFDB.
2. Apply a fourth-order 0.5-40 Hz zero-phase Butterworth band-pass filter.
3. Normalize each lead using its own recording-level median and median absolute
   deviation.
4. Cut each annotated beat from 0.35 s before to 0.55 s after its anchor,
   giving 324 samples per lead at 360 Hz.
5. Extract 66 absolute features:
   - 28 waveform statistics across two leads;
   - 14 spectral power and relative band-power features;
   - 10 Daubechies-4 wavelet-energy features;
   - 2 spectral-entropy features;
   - 6 RR-interval context features;
   - 6 beat-template similarity features: correlation, RMSE, and MAE.
6. Compute 66 record-relative features. Each feature is centered by its
   within-recording median and scaled by `1.4826 * MAD`. This is an offline,
   unlabeled, within-recording transformation.
7. Use the combined 132 features in a candidate comparison: majority baseline,
   balanced logistic regression, histogram gradient boosting, balanced
   extremely randomized trees, and unweighted extremely randomized trees.
8. Evaluate every candidate with nested stratified grouped five-fold
   cross-validation. Each outer fold uses four inner patient-grouped folds to
   select an abnormal-probability threshold by macro-F1; the outer fold is used
   only for scoring.
9. Select the model by cross-validated macro-F1, then refit the selected model
   on all beats for deployment. The per-fold thresholds and pooled threshold
   are saved for inspection.
10. Evaluate an auxiliary energy-based R-peak detector against reference
    annotations.

## Setup

Python 3.12 was used for the reported run.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Run

The path below matches the downloaded archive used for the reported run.

```powershell
.\.venv\Scripts\python.exe scripts\run_pipeline.py `
  --data-dir "mitdb-1.0.0\mit-bih-arrhythmia-database-1.0.0"
```

The experiment writes results to `results/` and figures to `figures/`. A full
run includes feature extraction and nested grouped cross-validation for five
candidate models.

Run the unit tests with:

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## Results

The dataset contains 109,443 mapped beats: 90,586 normal and 18,857 abnormal.
The selected model is an unweighted extremely randomized forest using all 132
raw and record-relative features.

Primary results are from nested stratified grouped cross-validation. Each outer
fold uses a threshold selected only from its inner folds.

| Metric | Nested grouped CV |
|---|---:|
| Accuracy | 0.901 |
| Balanced accuracy | 0.795 |
| Macro-F1 | 0.814 |
| Abnormal precision | 0.752 |
| Abnormal recall | 0.632 |
| Abnormal F1 | 0.687 |
| F0.5 | 0.725 |
| Specificity | 0.957 |
| False-positive rate | 4.34% |
| ROC-AUC | 0.903 |
| PR-AUC | 0.780 |

Confusion counts are 11,926 true positive, 3,927 false positive, 6,931 false
negative, and 86,659 true negative beats.

When a single pooled out-of-fold threshold of 0.435 is used, the operating point
has abnormal precision 0.794, abnormal recall 0.612, false-positive rate 3.31%,
and macro-F1 0.818. This pooled operating point is slightly optimistic because
the threshold and pooled predictions use the same out-of-fold predictions.

### Model comparison

| Model | Macro-F1 | Abnormal precision | Abnormal recall | False-positive rate |
|---|---:|---:|---:|---:|
| Extremely randomized trees, unweighted | **0.814** | **0.752** | 0.632 | **4.34%** |
| Extremely randomized trees, balanced | 0.814 | 0.745 | **0.638** | 4.54% |
| Histogram gradient boosting | 0.788 | 0.648 | 0.648 | 7.32% |
| Balanced logistic regression | 0.745 | 0.619 | 0.532 | 6.83% |
| Majority baseline | 0.453 | 0.000 | 0.000 | 0.00% |

The auxiliary R-peak detector achieved mean sensitivity 0.906, mean positive
predictive value 0.996, and mean F1 0.946 across 48 records using a 100 ms
matching tolerance.

## Interpretation

- The revised pipeline substantially reduces normal-beat false alarms relative
  to the initial random-oversampling baseline. Abnormal precision is 0.752 and
  the normal false-positive rate is 4.34%.
- The gain comes with a lower abnormal recall than an aggressive screening
  threshold: 63.2% of abnormal beats are detected under the nested-CV operating
  points. This is an explicit precision-recall trade-off.
- Performance still varies across patients. Fold-level macro-F1 ranges from
  0.669 to 0.948, and difficult recordings remain concentrated sources of
  false positives or missed beats.
- Record-relative and template features require the full recording to compute
  recording-level statistics. The method is therefore an offline batch
  analysis rather than a strictly causal real-time detector.
- The binary target merges supraventricular, ventricular, fusion, and paced
  beats. Future work can evaluate AAMI multiclass prediction, patient-specific
  calibration, and external ECG cohorts.

## Repository structure

```text
scripts/run_pipeline.py                    End-to-end entry point
src/mitbih_arrhythmia/dataset.py           WFDB discovery and loading
src/mitbih_arrhythmia/features.py          Filtering, segmentation, features
src/mitbih_arrhythmia/modeling.py          Nested grouped CV and metrics
src/mitbih_arrhythmia/visualization.py     Signal and cohort figures
tests/test_labels.py                       Annotation mapping checks
tests/test_features.py                     Feature engineering checks
report/                                   Word and PDF deliverables
results/                                  Metrics and cross-validation outputs
figures/                                  Generated figures
```

## Generated outputs

- `metrics_cv_models.csv`: nested-CV comparison of all candidate models.
- `selected_fold_metrics.csv`: outer-fold results for the selected model.
- `cv_metrics_by_record.csv`: record-level precision, recall, specificity, and errors.
- `summary.json`: complete machine-readable experiment summary.
- `feature_importance.csv`: final extremely randomized-tree feature ranking.
- `threshold_selection.csv`: pooled out-of-fold threshold analysis.
- `r_peak_evaluation.csv`: R-peak performance by recording.
- `cv_predictions.csv`: out-of-fold probabilities and predictions, ignored by Git.

## References

1. Moody, G. B., and R. G. Mark. 2001. The impact of the MIT-BIH Arrhythmia Database. *IEEE Engineering in Medicine and Biology Magazine* 20 (3): 45-50.
2. Goldberger, A. L., et al. 2000. PhysioBank, PhysioToolkit, and PhysioNet. *Circulation* 101 (23): e215-e220.
3. Pan, J., and W. J. Tompkins. 1985. A Real-Time QRS Detection Algorithm. *IEEE Transactions on Biomedical Engineering* 32 (3): 230-236.
4. Geurts, P., E. Ernst, and L. Wehenkel. 2006. Extremely Randomized Trees. *Machine Learning* 63: 3-42.

