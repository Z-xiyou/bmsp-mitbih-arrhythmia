"""Build the final course report and code-documentation DOCX files."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pandas as pd
from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
REPORT_DIR = ROOT / "report"
RESULTS_DIR = ROOT / "results"
FIGURES_DIR = ROOT / "figures"

STUDENT_NAME = os.environ.get("STUDENT_NAME", "Zhu Xiushan")
STUDENT_ID = os.environ.get("STUDENT_ID", "2315106042")
GITHUB_URL = os.environ.get(
    "GITHUB_REPOSITORY_URL",
    "https://github.com/Z-xiyou/bmsp-mitbih-arrhythmia.git",
)
REPORT_DATE = "December 19, 2026"


def set_cell_shading(cell, fill: str) -> None:
    properties = cell._tc.get_or_add_tcPr()
    shading = properties.find(qn("w:shd"))
    if shading is None:
        shading = OxmlElement("w:shd")
        properties.append(shading)
    shading.set(qn("w:fill"), fill)


def set_cell_borders(cell, color: str = "D9D9D9", size: str = "4") -> None:
    properties = cell._tc.get_or_add_tcPr()
    borders = properties.first_child_found_in("w:tcBorders")
    if borders is None:
        borders = OxmlElement("w:tcBorders")
        properties.append(borders)
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        element = borders.find(qn(f"w:{edge}"))
        if element is None:
            element = OxmlElement(f"w:{edge}")
            borders.append(element)
        element.set(qn("w:val"), "single")
        element.set(qn("w:sz"), size)
        element.set(qn("w:space"), "0")
        element.set(qn("w:color"), color)


def set_cell_margins(cell, top=55, start=85, bottom=55, end=85) -> None:
    properties = cell._tc.get_or_add_tcPr()
    margins = properties.first_child_found_in("w:tcMar")
    if margins is None:
        margins = OxmlElement("w:tcMar")
        properties.append(margins)
    for key, value in (
        ("top", top),
        ("start", start),
        ("bottom", bottom),
        ("end", end),
    ):
        node = margins.find(qn(f"w:{key}"))
        if node is None:
            node = OxmlElement(f"w:{key}")
            margins.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def repeat_table_header(row) -> None:
    properties = row._tr.get_or_add_trPr()
    repeat = OxmlElement("w:tblHeader")
    repeat.set(qn("w:val"), "true")
    properties.append(repeat)


def add_page_number(paragraph) -> None:
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")
    run = OxmlElement("w:r")
    text = OxmlElement("w:t")
    text.text = "1"
    run.append(text)
    field.append(run)
    paragraph._p.append(field)


def style_table(table) -> None:
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    row_count = len(table.rows)
    for row_index, row in enumerate(table.rows):
        row_properties = row._tr.get_or_add_trPr()
        cant_split = OxmlElement("w:cantSplit")
        cant_split.set(qn("w:val"), "true")
        row_properties.append(cant_split)
        if row_index == 0:
            repeat_table_header(row)
        for cell in row.cells:
            set_cell_borders(cell)
            set_cell_margins(cell)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            if row_index == 0:
                set_cell_shading(cell, "D9EAF7")
            elif row_index % 2 == 0:
                set_cell_shading(cell, "F4F7F9")
            for paragraph in cell.paragraphs:
                paragraph.paragraph_format.space_after = Pt(0)
                paragraph.paragraph_format.line_spacing = 1.0
                paragraph.paragraph_format.keep_with_next = row_index < row_count - 1
                for run in paragraph.runs:
                    run.font.name = "Times New Roman"
                    run.font.size = Pt(9.2)
                    if row_index == 0:
                        run.bold = True


def configure_document(document: Document, footer_label: str) -> None:
    section = document.sections[0]
    section.page_width = Inches(8.5)
    section.page_height = Inches(11)
    section.top_margin = Inches(1)
    section.bottom_margin = Inches(1)
    section.left_margin = Inches(1)
    section.right_margin = Inches(1)
    section.header_distance = Inches(0.45)
    section.footer_distance = Inches(0.45)

    styles = document.styles
    for style_name in (
        "Normal",
        "Title",
        "Heading 1",
        "Heading 2",
        "Caption",
        "List Bullet",
        "List Number",
    ):
        style = styles[style_name]
        style.font.name = "Times New Roman"
        style._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
        style.font.color.rgb = RGBColor(0, 0, 0)

    normal = styles["Normal"]
    normal.font.size = Pt(12)
    normal.paragraph_format.line_spacing = 1.1
    normal.paragraph_format.space_before = Pt(0)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.widow_control = True

    title = styles["Title"]
    title.font.size = Pt(18)
    title.font.bold = True
    title.paragraph_format.space_after = Pt(12)
    for border in title.element.xpath("./w:pPr/w:pBdr/w:bottom"):
        border.set(qn("w:val"), "nil")

    heading1 = styles["Heading 1"]
    heading1.font.size = Pt(15)
    heading1.font.bold = True
    heading1.paragraph_format.space_before = Pt(12)
    heading1.paragraph_format.space_after = Pt(6)
    heading1.paragraph_format.keep_with_next = True

    heading2 = styles["Heading 2"]
    heading2.font.size = Pt(12)
    heading2.font.bold = True
    heading2.paragraph_format.space_before = Pt(10)
    heading2.paragraph_format.space_after = Pt(4)
    heading2.paragraph_format.keep_with_next = True

    caption = styles["Caption"]
    caption.font.size = Pt(9.5)
    caption.font.italic = True
    caption.paragraph_format.space_before = Pt(3)
    caption.paragraph_format.space_after = Pt(10)

    header = section.header.paragraphs[0]
    header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = header.add_run(footer_label)
    run.font.name = "Times New Roman"
    run.font.size = Pt(9)
    run.font.color.rgb = RGBColor(90, 90, 90)

    add_page_number(section.footer.paragraphs[0])
    for run in section.footer.paragraphs[0].runs:
        run.font.name = "Times New Roman"
        run.font.size = Pt(9)


def body(document: Document, text: str, bold_lead: str | None = None):
    paragraph = document.add_paragraph()
    if bold_lead:
        run = paragraph.add_run(bold_lead)
        run.bold = True
    paragraph.add_run(text)
    return paragraph


def bullet(document: Document, text: str, bold_lead: str | None = None):
    paragraph = document.add_paragraph(style="List Bullet")
    if bold_lead:
        run = paragraph.add_run(bold_lead)
        run.bold = True
    paragraph.add_run(text)
    return paragraph


def add_table(document: Document, headers: list[str], rows: list[list[str]]):
    table = document.add_table(rows=1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for index, header in enumerate(headers):
        table.rows[0].cells[index].text = header
    for values in rows:
        cells = table.add_row().cells
        for index, value in enumerate(values):
            cells[index].text = str(value)
    style_table(table)
    return table


def add_figure(
    document: Document,
    filename: str,
    caption: str,
    width_inches: float,
) -> None:
    paragraph = document.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.keep_with_next = True
    paragraph.add_run().add_picture(
        str(FIGURES_DIR / filename),
        width=Inches(width_inches),
    )
    caption_paragraph = document.add_paragraph(style="Caption")
    caption_paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption_paragraph.add_run(caption)


def add_cover(
    document: Document,
    course: str,
    title: str,
    subtitle: str,
) -> None:
    for _ in range(3):
        document.add_paragraph()
    paragraph = document.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run(course)
    run.font.size = Pt(14)
    run.bold = True

    paragraph = document.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_before = Pt(28)
    paragraph.paragraph_format.space_after = Pt(12)
    run = paragraph.add_run(title)
    run.font.name = "Times New Roman"
    run.font.size = Pt(22)
    run.bold = True

    paragraph = document.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run(subtitle)
    run.font.size = Pt(13)
    run.italic = True
    run.font.color.rgb = RGBColor(70, 70, 70)

    for _ in range(6):
        document.add_paragraph()
    details = [
        ("Student", STUDENT_NAME),
        ("Student ID", STUDENT_ID),
        ("Instructor", "Dr. Duan Fang"),
        ("Institution", "Huaqiao University"),
        ("Date", REPORT_DATE),
        ("GitHub repository", GITHUB_URL),
    ]
    for label, value in details:
        paragraph = document.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = paragraph.add_run(f"{label}: ")
        run.bold = True
        value_run = paragraph.add_run(value)
        if label == "GitHub repository":
            value_run.font.size = Pt(10)
    document.add_page_break()


def pct(value: float) -> str:
    return f"{100.0 * value:.2f}%"


def f3(value: float) -> str:
    return f"{value:.3f}"


def build_course_report(summary: dict, models: pd.DataFrame) -> Path:
    document = Document()
    configure_document(document, "BMSP Fall 2026 | Course Project")
    add_cover(
        document,
        "Biomedical Signal Processing - Fall 2026",
        "Patient-Robust Beat-Level Arrhythmia Detection\non MIT-BIH ECG",
        "Patient-level normalization, template similarity, and nested grouped evaluation",
    )

    cv = summary["cross_validation"]
    pooled = summary["pooled_oof_at_deployment_threshold"]
    dataset = summary["dataset"]
    r_peak = summary["r_peak_detector"]

    document.add_paragraph("Abstract", style="Heading 1")
    body(
        document,
        "Automatic arrhythmia detection must generalize across patients whose "
        "ECG amplitude, morphology, noise, and beat-type prevalence differ. This "
        "project develops an interpretable beat-level pipeline on all 48 MIT-BIH "
        "Arrhythmia Database recordings from 47 subjects. The pipeline combines "
        "0.5-40 Hz zero-phase filtering, recording-level robust normalization, "
        "66 absolute features, 66 patient-relative features, and auxiliary R-peak "
        "analysis. Five classifiers are compared with nested stratified grouped "
        "cross-validation, in which inner patient folds select the decision "
        "threshold and outer patient folds provide the score. Unweighted extremely "
        "randomized trees achieve 0.901 accuracy, 0.814 macro-F1, 0.752 abnormal "
        "precision, 0.632 abnormal recall, a 4.34% normal false-positive rate, and "
        "0.780 PR-AUC. The results show that patient-relative and template "
        "features can substantially reduce false alarms, while preserving a clear, "
        "reportable trade-off with sensitivity.",
    )
    body(
        document,
        "Keywords: electrocardiography; MIT-BIH; arrhythmia detection; patient "
        "normalization; nested grouped cross-validation; false-positive control",
    )

    document.add_paragraph("1. Introduction", style="Heading 1")
    body(
        document,
        "Electrocardiogram morphology depends on heart axis, electrode placement, "
        "conduction, body habitus, medication, and rhythm. A classifier that relies "
        "only on absolute waveform values can mistake a patient's usual morphology "
        "for pathology. In clinical screening, such false alarms increase review "
        "burden and reduce trust, even when abnormal-beat recall is high.",
    )
    body(
        document,
        "The project therefore treats cross-patient false-positive control as a "
        "central research problem rather than optimizing accuracy alone. Normal "
        "beats form the majority class, so a trivial majority predictor already "
        "obtains high accuracy while detecting no abnormal beat. Balanced accuracy, "
        "macro-F1, abnormal precision and recall, specificity, false-positive rate, "
        "ROC-AUC, and PR-AUC are therefore reported together.",
    )
    body(document, "The project has three objectives:", bold_lead="Research aim. ")
    bullet(
        document,
        "Build a complete and reproducible WFDB-to-classification ECG pipeline.",
        "Objective 1. ",
    )
    bullet(
        document,
        "Represent each beat both in absolute terms and relative to the same "
        "patient's usual waveform, without using labels for normalization.",
        "Objective 2. ",
    )
    bullet(
        document,
        "Compare models and imbalance strategies under patient-isolated nested "
        "validation, focusing on false alarms and the precision-recall trade-off.",
        "Objective 3. ",
    )

    document.add_paragraph("2. Dataset and Task Definition", style="Heading 1")
    body(
        document,
        "The MIT-BIH Arrhythmia Database contains 48 half-hour two-lead recordings "
        "from 47 subjects, sampled at 360 Hz and annotated beat by beat by "
        "cardiologists. Records 201 and 202 are two recordings from the same "
        "subject. The public project repository is: " + GITHUB_URL,
    )
    body(
        document,
        "Beat annotations are grouped using AAMI-style superclasses. Group N is "
        "mapped to normal; S, V, F, and Q are merged into abnormal. Non-beat rhythm "
        "and signal-quality annotations are excluded before feature extraction.",
    )
    add_table(
        document,
        ["AAMI group", "MIT-BIH symbols", "Interpretation", "Project label"],
        [
            ["N", "N, L, R, e, j", "Normal or escape beats", "Normal"],
            ["S", "a, J, A, S", "Supraventricular ectopy", "Abnormal"],
            ["V", "V, E", "Ventricular ectopy", "Abnormal"],
            ["F", "F", "Fusion beat", "Abnormal"],
            ["Q", "/, f, Q", "Paced or other unclassifiable", "Abnormal"],
        ],
    )
    body(
        document,
        f"The resulting cohort contains {dataset['beats']:,} beats: "
        f"{dataset['normal']:,} normal and {dataset['abnormal']:,} abnormal. "
        "The abnormal fraction is approximately 17.2%, so class imbalance is "
        "handled through balanced alternatives, threshold analysis, and "
        "minority-sensitive metrics.",
    )

    document.add_paragraph("3. Methods", style="Heading 1")
    add_figure(
        document,
        "methodology_pipeline.png",
        "Figure 1. Patient-robust ECG processing, feature engineering, nested "
        "grouped validation, and evaluation pipeline.",
        6.3,
    )

    document.add_paragraph("3.1 Preprocessing and Beat Segmentation", style="Heading 2")
    normalization_lead = body(
        document,
        "Both leads are filtered with a fourth-order Butterworth band-pass filter "
        "from 0.5 to 40 Hz using forward-backward filtering. This reduces baseline "
        "drift and high-frequency noise without shifting QRS timing. Each lead is "
        "then normalized independently within its recording using",
    )
    normalization_lead.paragraph_format.keep_with_next = True
    body(
        document,
        "x_norm(t) = [x(t) - median(x)] / [1.4826 * MAD(x)], where MAD is the "
        "median absolute deviation. The multiplicative constant makes MAD "
        "comparable to a standard deviation under a Gaussian approximation. This "
        "step reduces differences in gain, electrode scaling, and offset.",
    )
    body(
        document,
        "Every mapped reference annotation is used as a beat anchor. A beat window "
        "extends from 0.35 s before to 0.55 s after the anchor. At 360 Hz this "
        "produces 324 samples per lead, or a tensor of shape "
        "(number of beats, 324, 2).",
    )

    document.add_paragraph("3.2 Absolute and Patient-Relative Features", style="Heading 2")
    body(
        document,
        "The feature extractor produces 66 absolute features per beat. They cover "
        "waveform statistics, spectral bands, wavelet energy, spectral entropy, "
        "beat timing, and similarity to the same recording's median beat template. "
        "The template is computed per lead without class labels.",
    )
    add_table(
        document,
        ["Feature family", "Representative quantities", "Count"],
        [
            [
                "Waveform statistics",
                "Mean, SD, min/max, peak-to-peak, RMS, energy, skewness, "
                "kurtosis, zero crossings, derivative energy",
                "28",
            ],
            [
                "Spectral power",
                "Total 0.5-40 Hz power, absolute and relative power in "
                "0.5-5, 5-15, and 15-40 Hz bands",
                "14",
            ],
            ["Wavelet energy", "Four-level Daubechies-4 detail and approximation energy", "10"],
            ["Spectral entropy", "Entropy of normalized FFT power per lead", "2"],
            [
                "RR context",
                "Previous and next RR, local mean/SD, previous RR ratio, RR difference",
                "6",
            ],
            [
                "Template similarity",
                "Correlation, RMSE, and MAE against the recording median template",
                "6",
            ],
            ["Total absolute features", "", "66"],
        ],
    )
    body(
        document,
        "To separate within-patient abnormality from between-patient variation, a "
        "patient-relative copy of every feature is generated. For feature j and "
        "beat i in recording r: z_irj = (x_irj - median_r(x_j)) / "
        "[1.4826 * MAD_r(x_j)]. These 66 record-relative features are combined "
        "with the 66 absolute features, giving 132 model inputs. Median and MAD "
        "use only the unlabeled waveform of the same recording and are intended "
        "for offline batch analysis.",
    )

    document.add_paragraph("3.3 Candidate Models and Class Imbalance", style="Heading 2")
    body(
        document,
        "Random oversampling was examined in preliminary development. It produced "
        "high abnormal recall but excessive false positives, and recorded "
        "performance varied strongly when the abnormal fraction changed between "
        "partitions. The final comparison therefore emphasizes probability "
        "ranking and operating-point control. It includes a majority baseline, "
        "balanced logistic regression, histogram gradient boosting, and balanced "
        "and unweighted extremely randomized trees.",
    )
    add_table(
        document,
        ["Candidate", "Input features", "Imbalance / model strategy"],
        [
            ["Majority baseline", "66 absolute", "Predicts the most frequent training class"],
            ["Balanced logistic regression", "66 absolute", "Linear model, balanced class weights"],
            ["Histogram gradient boosting", "132 combined", "Boosted trees, no resampling"],
            ["Extremely randomized trees, balanced", "132 combined", "Balanced subsample weights"],
            ["Extremely randomized trees, unweighted", "132 combined", "No reweighting or resampling"],
        ],
    )
    body(
        document,
        "Missing values, such as boundary RR features, are imputed by the training "
        "median. Logistic regression also applies z-score standardization. All "
        "preprocessing and model steps are contained in scikit-learn pipelines so "
        "that fitting and prediction use the same state.",
    )

    document.add_paragraph("3.4 Nested Stratified Grouped Cross-Validation", style="Heading 2")
    body(
        document,
        "A single random split can place patients with different abnormal burdens "
        "into validation and test partitions, causing threshold drift. The final "
        "protocol therefore uses stratified grouped five-fold cross-validation. "
        "All beats from one subject stay in the same fold; records 201 and 202 "
        "share one subject identifier.",
    )
    body(
        document,
        "Within each outer training partition, four stratified grouped inner folds "
        "generate out-of-fold probabilities. A dense abnormal-probability threshold "
        "grid is searched to maximize inner macro-F1, with abnormal F1 and balanced "
        "accuracy as tie-breakers. The chosen threshold is then applied to the "
        "outer fold, which was not used for fitting or threshold selection. Outer "
        "predictions are pooled only for reporting and visualization.",
    )
    body(
        document,
        "The model with the highest outer macro-F1 is selected. A final deployment "
        "model is refit on all beats. Its pooled out-of-fold threshold is also "
        "reported as an operating-point summary; because that threshold is chosen "
        "and assessed on the same out-of-fold probabilities, the per-fold nested "
        "result is treated as the primary estimate.",
    )

    document.add_paragraph("3.5 Auxiliary R-Peak Analysis", style="Heading 2")
    body(
        document,
        "Classification uses reference beat anchors. As a separate signal-processing "
        "analysis, the project evaluates an energy-based Pan-Tompkins-inspired "
        "R-peak detector on the first lead: 5-15 Hz band-pass filtering, "
        "differentiation, squaring, 150 ms moving-window integration, energy-peak "
        "selection with a 0.25 s minimum separation, and local refinement to the "
        "largest high-pass deflection. Detected peaks are matched to reference "
        "anchors within 100 ms, corresponding to 36 samples at 360 Hz.",
    )

    document.add_page_break()
    document.add_paragraph("4. Results", style="Heading 1")
    document.add_paragraph("4.1 Signal Cohort and Class Distribution", style="Heading 2")
    add_figure(
        document,
        "signal_example.png",
        "Figure 2. Record 100 before and after 0.5-40 Hz zero-phase filtering, "
        "with reference normal and abnormal beat annotations.",
        5.8,
    )
    body(
        document,
        "Figure 2 illustrates that the filter preserves QRS timing while reducing "
        "slow baseline variation and high-frequency ripple. Figure 3 shows the "
        "AAMI composition: normal beats dominate, ventricular and paced/other "
        "groups are the largest abnormal subgroups, and fusion beats are rare.",
    )
    add_figure(
        document,
        "class_distribution.png",
        "Figure 3. MIT-BIH beat distribution after AAMI grouping.",
        4.7,
    )

    document.add_paragraph("4.2 Auxiliary R-Peak Detection", style="Heading 2")
    body(
        document,
        f"Across all 48 recordings, the energy-based detector achieved mean "
        f"sensitivity {f3(r_peak['mean_sensitivity'])}, mean positive predictive "
        f"value {f3(r_peak['mean_positive_predictive_value'])}, and mean F1 "
        f"{f3(r_peak['mean_f1'])}. High positive predictive value indicates that "
        "almost every reported peak matches a reference annotation.",
    )
    add_table(
        document,
        ["R-peak metric", "Mean", "SD", "Minimum", "Maximum"],
        [
            ["Sensitivity", "0.906", "0.092", "0.653", "1.000"],
            ["Positive predictive value", "0.996", "0.016", "0.898", "1.000"],
            ["F1", "0.946", "0.055", "0.788", "1.000"],
        ],
    )

    document.add_paragraph("4.3 Model Comparison", style="Heading 2")
    model_rows = []
    display_names = {
        "extratrees_unweighted_all": "Extremely randomized trees, unweighted",
        "extratrees_balanced_all": "Extremely randomized trees, balanced",
        "hist_gradient_boosting_all": "Histogram gradient boosting",
        "logistic_balanced_raw": "Balanced logistic regression",
        "majority_baseline": "Majority baseline",
    }
    for _, row in models.iterrows():
        model_rows.append(
            [
                display_names.get(str(row["model"]), str(row["model"])),
                f3(row["macro_f1"]),
                f3(row["abnormal_precision"]),
                f3(row["abnormal_recall"]),
                pct(row["false_positive_rate"]),
                f3(row["pr_auc"]),
            ]
        )
    add_table(
        document,
        ["Model", "Macro-F1", "Precision", "Recall", "False-positive rate", "PR-AUC"],
        model_rows,
    )
    body(
        document,
        "The unweighted extremely randomized forest ranks first by macro-F1, "
        "abnormal precision, and false-positive rate. The balanced forest is "
        "nearly identical, trading a 0.39 percentage-point increase in recall for "
        "a 0.21 percentage-point increase in false positives. Histogram gradient "
        "boosting has the highest ROC-AUC but lower precision and higher false "
        "positives at its operating threshold.",
    )
    add_figure(
        document,
        "model_comparison.png",
        "Figure 4. Nested grouped cross-validation metrics for all candidate models.",
        6.25,
    )

    document.add_paragraph("4.4 Selected Model Performance", style="Heading 2")
    add_table(
        document,
        ["Metric", "Nested grouped CV", "Pooled threshold 0.435"],
        [
            ["Accuracy", f3(cv["accuracy"]), f3(pooled["accuracy"])],
            ["Balanced accuracy", f3(cv["balanced_accuracy"]), f3(pooled["balanced_accuracy"])],
            ["Macro-F1", f3(cv["macro_f1"]), f3(pooled["macro_f1"])],
            ["Abnormal precision", f3(cv["abnormal_precision"]), f3(pooled["abnormal_precision"])],
            ["Abnormal recall", f3(cv["abnormal_recall"]), f3(pooled["abnormal_recall"])],
            ["Abnormal F1", f3(cv["abnormal_f1"]), f3(pooled["abnormal_f1"])],
            ["F0.5", f3(cv["f0_5"]), f3(pooled["f0_5"])],
            ["Specificity", f3(cv["specificity"]), f3(pooled["specificity"])],
            ["False-positive rate", pct(cv["false_positive_rate"]), pct(pooled["false_positive_rate"])],
            ["ROC-AUC", f3(cv["roc_auc"]), f3(pooled["roc_auc"])],
            ["PR-AUC", f3(cv["pr_auc"]), f3(pooled["pr_auc"])],
        ],
    )
    body(
        document,
        f"Under the primary nested protocol, the inner folds choose thresholds "
        f"with mean {cv['decision_threshold_mean']:.3f} and standard deviation "
        f"{cv['decision_threshold_sd']:.3f}. The selected model correctly "
        f"identifies {cv['TP']:,} abnormal beats and {cv['TN']:,} normal beats. "
        f"It produces {cv['FP']:,} false positives and misses {cv['FN']:,} "
        f"abnormal beats. Abnormal precision is {f3(cv['abnormal_precision'])}: "
        f"about three of four abnormal alarms are true abnormal beats. The normal "
        f"false-positive rate is {pct(cv['false_positive_rate'])}.",
    )
    add_figure(
        document,
        "confusion_matrix.png",
        "Figure 5. Nested grouped cross-validation confusion matrix for the selected model.",
        4.65,
    )
    add_figure(
        document,
        "roc_pr_curves.png",
        "Figure 6. Pooled out-of-fold ROC and precision-recall curves.",
        6.2,
    )
    body(
        document,
        "With the single pooled out-of-fold threshold of 0.435, precision rises "
        "to 0.794 and the false-positive rate falls to 3.31%, while recall is "
        "0.612. This comparison shows how moving the operating point toward "
        "precision reduces alarm burden while increasing missed abnormal beats.",
    )

    document.add_paragraph("4.5 Patient- and Fold-Level Variability", style="Heading 2")
    fold_rows = []
    for fold in sorted(summary["fold_metrics"], key=lambda item: int(item["outer_fold"])):
        fold_rows.append(
            [
                str(int(fold["outer_fold"])),
                str(int(fold["n_subjects"])),
                str(int(fold["n_beats"])),
                f3(fold["decision_threshold"]),
                f3(fold["macro_f1"]),
                f3(fold["abnormal_precision"]),
                f3(fold["abnormal_recall"]),
                pct(fold["false_positive_rate"]),
            ]
        )
    add_table(
        document,
        ["Fold", "Subjects", "Beats", "Threshold", "Macro-F1", "Precision", "Recall", "FPR"],
        fold_rows,
    )
    body(
        document,
        "Fold-level macro-F1 ranges from 0.669 to 0.948. Fold 1 has high specificity "
        "but lower recall, whereas fold 2 has high recall with more false positives. "
        "This variation confirms that cross-patient generalization is non-uniform: "
        "some recordings contain unusual normal morphologies or abnormal-dominated "
        "rhythms that differ from the rest of the cohort.",
    )

    document.add_paragraph("4.6 Feature Importance and Threshold Behavior", style="Heading 2")
    add_figure(
        document,
        "feature_importance.png",
        "Figure 7. Twenty most important features in the final extremely randomized forest.",
        5.75,
    )
    body(
        document,
        "Frequency ratios and spectral entropy are prominent, and template terms "
        "also contribute. Template correlation, RMSE, and MAE appear among the "
        "leading predictors, and the RR ratio remains important. The model therefore "
        "combines absolute waveform character, beat timing, and similarity to the "
        "same patient's habitual template.",
    )
    add_figure(
        document,
        "threshold_selection.png",
        "Figure 8. Pooled out-of-fold threshold analysis for the selected model.",
        5.75,
    )

    document.add_paragraph("5. Discussion", style="Heading 1")
    document.add_paragraph("5.1 False-Alarm Control and the Precision-Recall Trade-Off", style="Heading 2")
    body(
        document,
        "The final operating region is deliberately more conservative than an "
        "aggressive high-sensitivity screen. More than three quarters of predicted "
        "abnormal beats are correct on the primary nested evaluation, and fewer "
        "than one in twenty normal beats receives an abnormal alarm. This is a "
        "substantial improvement in alarm quality. The cost is that approximately "
        "37% of abnormal beats are missed at the macro-F1-selected threshold. If "
        "a clinical scenario prioritizes screening sensitivity, a lower threshold "
        "or a precision-weighted alternative can be selected without retraining.",
    )
    document.add_paragraph("5.2 Why Patient-Relative Information Helps", style="Heading 2")
    body(
        document,
        "Absolute robust normalization removes overall gain and offset, but two "
        "patients can still have different usual QRS widths, T-wave polarity, and "
        "frequency content. Record-relative features and the median-beat template "
        "turn the question from 'is this waveform unusual in the population?' to "
        "'is this beat unusual relative to this recording, while also retaining "
        "its absolute appearance?' Retaining both views is important because "
        "normalization alone can hide pathological amplitude or center on abnormal "
        "beats when a recording is abnormal-dominated.",
    )
    document.add_paragraph("5.3 Residual Patient Shift", style="Heading 2")
    body(
        document,
        "Performance remains heterogeneous. Some subjects produce clusters of "
        "false positives, whereas others have predominantly abnormal rhythms and "
        "high false-negative counts at the common threshold. The fold spread "
        "demonstrates that no single global operating point is optimal for every "
        "patient. Patient-specific calibration with a short confirmed reference "
        "segment is a promising extension, provided that calibration data are "
        "available before deployment.",
    )
    document.add_paragraph("5.4 Practical Interpretation", style="Heading 2")
    body(
        document,
        "The method is best viewed as an offline beat-level decision-support "
        "baseline. It produces interpretable evidence and an explicit trade-off "
        "between alarm precision and event recall. Record-relative statistics and "
        "the median template require the recording to be available in batch and "
        "should not be interpreted as a causal online monitor. Any clinical use "
        "would also require external validation, review of false positives, and "
        "governance of alarm thresholds.",
    )

    document.add_paragraph("6. Future Work", style="Heading 1")
    bullet(
        document,
        "Estimate patient baselines from an initial confirmed-normal reference "
        "segment, then recalibrate the decision threshold for each patient.",
        "Patient-specific calibration. ",
    )
    bullet(
        document,
        "Train AAMI five-class or hierarchical models so supraventricular, "
        "ventricular, fusion, and paced beats are represented separately.",
        "Finer target structure. ",
    )
    bullet(
        document,
        "Add interpretable QRS-width, ST-segment, and T-wave descriptors and compare "
        "with a one-dimensional convolutional model under the same grouped protocol.",
        "Richer morphology. ",
    )
    bullet(
        document,
        "Evaluate on modern hospital or wearable ECG data to test whether the "
        "patient-relative features transfer beyond MIT-BIH.",
        "External validation. ",
    )

    document.add_paragraph("7. Conclusion", style="Heading 1")
    body(
        document,
        "This project delivered a complete, reproducible patient-robust ECG "
        "classification pipeline. Nested stratified grouped cross-validation "
        "provided a conservative evaluation of generalization to unseen patients. "
        "The selected unweighted extremely randomized forest achieved 0.814 "
        "macro-F1, 0.752 abnormal precision, 0.632 abnormal recall, and a 4.34% "
        "normal false-positive rate. Patient-level normalization, template "
        "similarity, record-relative features, and nested threshold selection "
        "together reduce false alarms while making the sensitivity trade-off "
        "explicit. The remaining fold and patient variation defines a clear path "
        "toward patient-specific calibration and richer arrhythmia modeling.",
    )

    document.add_paragraph("References", style="Heading 1")
    references = [
        "Moody, G. B., and R. G. Mark. 2001. The impact of the MIT-BIH Arrhythmia "
        "Database. IEEE Engineering in Medicine and Biology Magazine 20 (3): 45-50.",
        "Goldberger, A. L., et al. 2000. PhysioBank, PhysioToolkit, and PhysioNet: "
        "Components of a New Research Resource for Complex Physiologic Signals. "
        "Circulation 101 (23): e215-e220. https://physionet.org/",
        "Pan, J., and W. J. Tompkins. 1985. A Real-Time QRS Detection Algorithm. "
        "IEEE Transactions on Biomedical Engineering 32 (3): 230-236.",
        "Geurts, P., E. Ernst, and L. Wehenkel. 2006. Extremely Randomized Trees. "
        "Machine Learning 63: 3-42.",
        "MIT-BIH Arrhythmia Database, version 1.0.0. PhysioNet. "
        "https://physionet.org/content/mitdb/1.0.0/",
    ]
    for reference in references:
        paragraph = document.add_paragraph(reference)
        paragraph.paragraph_format.left_indent = Inches(0.25)
        paragraph.paragraph_format.first_line_indent = Inches(-0.25)
        paragraph.paragraph_format.space_after = Pt(3)
        paragraph.paragraph_format.line_spacing = 1.05
        for run in paragraph.runs:
            run.font.size = Pt(11)

    output = REPORT_DIR / "BMSP_Course_Project_Report.docx"
    document.save(output)
    return output


def build_code_documentation(summary: dict) -> Path:
    document = Document()
    configure_document(document, "BMSP Fall 2026 | Code Documentation")
    add_cover(
        document,
        "Biomedical Signal Processing - Fall 2026",
        "Code Documentation and Reproducibility Manual",
        "Patient-robust beat-level arrhythmia detection on MIT-BIH ECG",
    )

    document.add_paragraph("1. Project Overview", style="Heading 1")
    body(
        document,
        "This repository implements a complete offline ECG workflow using all 48 "
        "MIT-BIH recordings. It loads WFDB signals and annotations, filters and "
        "normalizes both leads, segments beats, extracts 66 absolute and 66 "
        "record-relative features, compares five classifiers with nested grouped "
        "cross-validation, fits a final extremely randomized forest, and produces "
        "metrics and diagnostic figures.",
    )
    body(document, "The public GitHub repository is: " + GITHUB_URL)

    document.add_paragraph("2. System Requirements", style="Heading 1")
    bullet(document, "Python 3.12 was used for the reported experiments.")
    bullet(document, "A CPU is sufficient; no GPU is required.")
    bullet(document, "Approximately 2 GB of free disk space is recommended.")
    bullet(document, "Windows, Linux, or macOS with Python and PowerShell or a Unix shell.")
    bullet(document, "Git and a GitHub account are required for publication.")

    document.add_paragraph("3. Dataset Placement", style="Heading 1")
    body(
        document,
        "Download MIT-BIH from PhysioNet and identify the directory that directly "
        "contains RECORDS, 48 .hea files, .dat waveform files, and .atr annotation "
        "files. Do not point the pipeline at an individual recording. Original "
        "ECG data are ignored by Git and should not be committed.",
    )
    paragraph = document.add_paragraph()
    monospace(paragraph, "mitdb-1.0.0/mit-bih-arrhythmia-database-1.0.0/")

    document.add_paragraph("4. Installation", style="Heading 1")
    add_code_block(
        document,
        "python -m venv .venv\n"
        ".venv\\Scripts\\python.exe -m pip install -r requirements.txt",
    )
    body(
        document,
        "On Linux or macOS, replace the executable path with .venv/bin/python.",
    )

    document.add_paragraph("5. Running the Pipeline", style="Heading 1")
    body(
        document,
        "Run from the repository root. Replace the example data path if the "
        "archive is extracted elsewhere.",
    )
    add_code_block(
        document,
        ".venv\\Scripts\\python.exe scripts\\run_pipeline.py "
        "--data-dir \"mitdb-1.0.0\\mit-bih-arrhythmia-database-1.0.0\"",
    )
    body(
        document,
        "A full run extracts features and evaluates five models with nested "
        "grouped cross-validation. On the development computer it completes in "
        "several minutes after dependencies are installed.",
    )

    document.add_page_break()
    document.add_paragraph("6. Repository Structure", style="Heading 1")
    add_code_block(
        document,
        "scripts/run_pipeline.py                  End-to-end entry point\n"
        "scripts/make_pipeline_diagram.py         Methodology figure builder\n"
        "src/mitbih_arrhythmia/dataset.py         WFDB discovery and loading\n"
        "src/mitbih_arrhythmia/features.py        Filtering and feature extraction\n"
        "src/mitbih_arrhythmia/modeling.py        Nested grouped CV and metrics\n"
        "src/mitbih_arrhythmia/visualization.py   Signal and cohort figures\n"
        "tests/test_labels.py                     Annotation mapping tests\n"
        "tests/test_features.py                   Feature engineering tests\n"
        "report/build_reports.py                  DOCX report builder\n"
        "figures/                                Generated report figures\n"
        "results/                                Generated metrics and predictions",
    )

    document.add_paragraph("7. Methodological Safeguards", style="Heading 1")
    bullet(
        document,
        "All beats from one subject remain in the same outer and inner fold. "
        "Records 201 and 202 share one subject identifier.",
        "Patient isolation. ",
    )
    bullet(
        document,
        "Missing-value imputation, scaling, class weighting, and model fitting "
        "are learned from training partitions only.",
        "No training leakage. ",
    )
    bullet(
        document,
        "Each outer fold selects its abnormal threshold on four inner patient "
        "folds. Outer-fold subjects are used only for scoring.",
        "Nested threshold selection. ",
    )
    bullet(
        document,
        "Record-relative features and the median template use unlabeled signals "
        "from one recording only. They are offline, within-recording transforms.",
        "Unlabeled patient adaptation. ",
    )
    bullet(
        document,
        "Random states are fixed for cross-validation and extremely randomized "
        "trees.",
        "Reproducibility. ",
    )

    document.add_paragraph("8. Generated Outputs", style="Heading 1")
    add_table(
        document,
        ["File", "Purpose"],
        [
            ["metrics_cv_models.csv", "Nested grouped CV comparison of five models"],
            ["selected_fold_metrics.csv", "Threshold and scores for each outer fold"],
            ["cv_fold_metrics.csv", "Outer-fold metrics for all models"],
            ["cv_metrics_by_record.csv", "Record-level selected-model performance"],
            ["summary.json", "Complete machine-readable experiment summary"],
            ["feature_importance.csv", "Final extremely randomized-tree ranking"],
            ["threshold_selection.csv", "Pooled out-of-fold threshold grid"],
            ["r_peak_evaluation.csv", "R-peak sensitivity, PPV, and F1 by record"],
            ["figures/*.png", "Signal, model, ROC/PR, confusion, threshold, importance"],
        ],
    )

    document.add_paragraph("9. Reported Result Summary", style="Heading 1")
    cv = summary["cross_validation"]
    body(
        document,
        f"The selected model is {summary['selected_model']}. Primary nested-CV "
        f"results are accuracy {f3(cv['accuracy'])}, macro-F1 "
        f"{f3(cv['macro_f1'])}, abnormal precision "
        f"{f3(cv['abnormal_precision'])}, abnormal recall "
        f"{f3(cv['abnormal_recall'])}, normal false-positive rate "
        f"{pct(cv['false_positive_rate'])}, ROC-AUC {f3(cv['roc_auc'])}, and "
        f"PR-AUC {f3(cv['pr_auc'])}.",
    )

    document.add_paragraph("10. Troubleshooting", style="Heading 1")
    bullet(
        document,
        "Confirm that --data-dir contains RECORDS directly, or points to a parent "
        "from which the standard record folder can be discovered.",
        "Data directory not found. ",
    )
    bullet(
        document,
        "Run pip install -r requirements.txt with the same Python executable used "
        "to launch scripts/run_pipeline.py.",
        "Missing package. ",
    )
    bullet(
        document,
        "A restricted home directory may produce a Matplotlib font-cache warning. "
        "Figure generation continues when PNG files are created.",
        "Matplotlib cache warning. ",
    )
    bullet(
        document,
        "The pipeline is an offline analysis. A future online system should "
        "replace whole-record statistics with causal running estimates or a "
        "confirmed patient baseline.",
        "Real-time deployment. ",
    )

    output = REPORT_DIR / "BMSP_Code_Documentation.docx"
    document.save(output)
    return output


def monospace(paragraph, text: str) -> None:
    run = paragraph.add_run(text)
    run.font.name = "Courier New"
    run.font.size = Pt(9)


def add_code_block(document: Document, text: str) -> None:
    table = document.add_table(rows=1, cols=1)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    row_properties = table.rows[0]._tr.get_or_add_trPr()
    cant_split = OxmlElement("w:cantSplit")
    cant_split.set(qn("w:val"), "true")
    row_properties.append(cant_split)
    cell = table.cell(0, 0)
    set_cell_borders(cell, color="BFC9D2", size="6")
    set_cell_margins(cell, top=90, start=110, bottom=90, end=110)
    set_cell_shading(cell, "F3F5F7")
    paragraph = cell.paragraphs[0]
    paragraph.paragraph_format.space_after = Pt(0)
    paragraph.paragraph_format.line_spacing = 1.0
    for line_index, line in enumerate(text.splitlines()):
        run = paragraph.add_run(line)
        run.font.name = "Courier New"
        run.font.size = Pt(8.5)
        if line_index < len(text.splitlines()) - 1:
            run.add_break()
    document.add_paragraph().paragraph_format.space_after = Pt(2)


def main() -> None:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    summary = json.loads((RESULTS_DIR / "summary.json").read_text(encoding="utf-8"))
    models = pd.read_csv(RESULTS_DIR / "metrics_cv_models.csv")
    report = build_course_report(summary, models)
    code_documentation = build_code_documentation(summary)
    print(report)
    print(code_documentation)


if __name__ == "__main__":
    main()
