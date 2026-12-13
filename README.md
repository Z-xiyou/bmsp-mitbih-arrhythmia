# Beat-Level Arrhythmia Detection on MIT-BIH ECG

This repository contains the reproducible code and experimental results for a
Biomedical Signal Processing course project. The project studies whether
interpretable beat-level features can separate normal from abnormal heartbeats
when training and testing are separated by subject.

## Research question

After 0.5–40 Hz filtering, record-wise robust normalization, beat segmentation,
and interpretable feature extraction, how well does a class-imbalance-aware
classifier distinguish normal from abnormal MIT-BIH heartbeats when the test
subjects were not seen during training?

## Dataset

The MIT-BIH Arrhythmia Database is available from PhysioNet:

<https://physionet.org/content/mitdb/1.0.0/>

The project uses all 48 half-hour two-lead records. The directory supplied to
`--data-dir` must contain `RECORDS`, `.hea`, `.dat`, and `.atr` files directly.
Original ECG files are not redistributed in this repository.

Beat annotations are mapped to standard AAMI superclasses:

| AAMI group | MIT-BIH symbols | Binary label |
|---|---|---|
| N | `N`, `L`, `R`, `e`, `j` | Normal |
| S | `a`, `J`, `A`, `S` | Abnormal |
| V | `V`, `E` | Abnormal |
| F | `F` | Abnormal |
| Q | `/`, `f`, `Q` | Abnormal |

Rhythm, signal-quality, and non-beat markers are excluded. Records 201 and 202
are treated as two recordings from the same subject; all other records are
treated as one subject each.

## Processing pipeline

1. Load both ECG leads and cardiologist annotations with WFDB.
2. Apply a fourth-order 0.5–40 Hz zero-phase Butterworth band-pass filter.
3. Normalize each lead with its record-level median and median absolute
   deviation. This removes amplitude and offset differences between patients
   without using labels.
4. Segment each annotated beat from 0.35 s before to 0.55 s after its reference
   annotation.
5. Extract 60 engineered features (67 table columns including metadata):
   - amplitude, dispersion, skewness, kurtosis, energy, derivative energy, and
     zero-crossing features from each lead;
   - band power and relative power in 0.5–5, 5–15, and 15–40 Hz bands;
   - four-level Daubechies-4 wavelet energies;
   - spectral entropy;
   - previous/next RR intervals, local RR mean and variability, and RR ratios.
6. Split data by subject into 32 training, 7 validation, and 8 test subjects.
7. Compare a majority baseline, unweighted logistic regression, balanced
   logistic regression, and random forest with random oversampling.
8. Select the model using validation macro-F1, select the abnormal-probability
   threshold using validation data only, refit on training plus validation, and
   evaluate once on the held-out test subjects.
9. Separately evaluate an energy-based Pan-Tompkins-inspired R-peak detector
   against the reference annotations.

## Setup

Python 3.12 was used for the reported run.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Run

The path below matches the local downloaded archive used for the reported run.
Replace it with the folder containing `RECORDS` on another machine.

```powershell
.\.venv\Scripts\python.exe scripts\run_pipeline.py `
  --data-dir "mitdb-1.0.0\mit-bih-arrhythmia-database-1.0.0"
```

For a quick smoke test:

```powershell
.\.venv\Scripts\python.exe scripts\run_pipeline.py `
  --data-dir "mitdb-1.0.0\mit-bih-arrhythmia-database-1.0.0" `
  --max-records 12 `
  --results-dir "results\smoke" `
  --figures-dir "figures\smoke" `
  --skip-peak-evaluation
```

Run the unit tests with:

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## Results

The full pipeline extracted 109,343 labelled beats. The subject-isolated test
partition contained 18,473 beats from 8 subjects.

The selected classifier was a random forest trained with random oversampling.
The abnormal-probability threshold selected on validation data was 0.395.

| Metric | Validation | Subject-isolated test |
|---|---:|---:|
| Macro-F1 | 0.940 | 0.692 |
| Balanced accuracy | 0.916 | 0.915 |
| Abnormal precision | 0.987 | 0.302 |
| Abnormal recall | 0.835 | 0.972 |
| Abnormal F1 | 0.904 | 0.461 |
| ROC-AUC | 0.978 | 0.963 |
| PR-AUC | 0.962 | 0.640 |

The energy-based R-peak detector achieved mean sensitivity 0.906, mean positive
predictive value 0.996, and mean F1 0.946 across the 48 records using a 100 ms
matching tolerance.

## Interpretation and limitations

- Record-wise robust normalization improved the held-out ROC-AUC and PR-AUC,
  indicating better separation of abnormal beats, but the validation-selected
  threshold transferred to a much more conservative abnormal prevalence in the
  test subjects.
- The high test recall and low test precision show that the model tends to flag
  unusual normal morphologies as abnormal across unseen patients. Subject-level
  morphology variation remains a major source of false positives.
- The binary target groups supraventricular, ventricular, fusion, and paced
  beats together. These abnormalities have different mechanisms and may warrant
  separate classes in future work.
- Features use complete offline beat windows. The pipeline is not a causal
  real-time monitor.
- Random oversampling is applied only to training data. Validation data are
  used for model and threshold selection; test labels are used only for the
  final evaluation.

## Output files

The pipeline writes:

- `feature_table.csv.gz`: one feature row per annotated beat.
- `metrics_validation.csv`: validation comparison of all models.
- `metrics_test.csv`: final held-out metrics.
- `test_metrics_by_record.csv`: test metrics for each recording.
- `threshold_selection.csv`: validation threshold search.
- `r_peak_evaluation.csv`: R-peak performance by record.
- `feature_importance.csv`: random-forest feature importance.
- `figures/`: signal, class distribution, model comparison, confusion matrix,
  ROC/PR curves, threshold selection, and feature-importance plots.

