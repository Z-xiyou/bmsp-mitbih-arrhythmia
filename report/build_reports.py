"""Build the course report and code-documentation DOCX files."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pandas as pd
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
REPORT_DIR = ROOT / "report"
RESULTS_DIR = ROOT / "results"
FIGURES_DIR = ROOT / "figures"

STUDENT_NAME = os.environ.get("STUDENT_NAME", "[STUDENT NAME]")
STUDENT_ID = os.environ.get("STUDENT_ID", "[STUDENT ID]")
GITHUB_URL = os.environ.get(
    "GITHUB_REPOSITORY_URL",
    "[INSERT PUBLIC GITHUB REPOSITORY URL]",
)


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


def set_cell_margins(cell, top=60, start=90, bottom=60, end=90) -> None:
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
    row_properties = row._tr.get_or_add_trPr()
    repeat = OxmlElement("w:tblHeader")
    repeat.set(qn("w:val"), "true")
    row_properties.append(repeat)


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


def set_repeatable_table_style(table) -> None:
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    for row_index, row in enumerate(table.rows):
        row_properties = row._tr.get_or_add_trPr()
        cant_split = OxmlElement("w:cantSplit")
        cant_split.set(qn("w:val"), "true")
        row_properties.append(cant_split)
        for cell in row.cells:
            set_cell_borders(cell)
            set_cell_margins(cell)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            if row_index == 0:
                set_cell_shading(cell, "D9EAF7")
            elif row_index % 2 == 0:
                set_cell_shading(cell, "F4F7F9")
        if row_index == 0:
            repeat_table_header(row)
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    paragraph.paragraph_format.keep_with_next = True
                    for run in paragraph.runs:
                        run.bold = True
        elif row_index < len(table.rows) - 1:
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    paragraph.paragraph_format.keep_with_next = True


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
    caption.paragraph_format.keep_with_next = False

    header = section.header.paragraphs[0]
    header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    header_run = header.add_run(footer_label)
    header_run.font.name = "Times New Roman"
    header_run.font.size = Pt(9)
    header_run.font.color.rgb = RGBColor(90, 90, 90)

    footer = section.footer.paragraphs[0]
    add_page_number(footer)
    for run in footer.runs:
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
    set_repeatable_table_style(table)
    for row in table.rows:
        for cell in row.cells:
            for paragraph in cell.paragraphs:
                paragraph.paragraph_format.space_after = Pt(0)
                paragraph.paragraph_format.line_spacing = 1.0
                for run in paragraph.runs:
                    run.font.name = "Times New Roman"
                    run.font.size = Pt(9.5)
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
    course_paragraph = document.add_paragraph()
    course_paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    course_run = course_paragraph.add_run(course)
    course_run.font.size = Pt(14)
    course_run.bold = True

    title_paragraph = document.add_paragraph()
    title_paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title_paragraph.paragraph_format.space_before = Pt(28)
    title_paragraph.paragraph_format.space_after = Pt(12)
    title_run = title_paragraph.add_run(title)
    title_run.font.name = "Times New Roman"
    title_run.font.size = Pt(22)
    title_run.bold = True

    subtitle_paragraph = document.add_paragraph()
    subtitle_paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    subtitle_run = subtitle_paragraph.add_run(subtitle)
    subtitle_run.font.size = Pt(13)
    subtitle_run.italic = True
    subtitle_run.font.color.rgb = RGBColor(70, 70, 70)

    for _ in range(6):
        document.add_paragraph()
    details = [
        ("Student", STUDENT_NAME),
        ("Student ID", STUDENT_ID),
        ("Instructor", "Dr. Duan Fang"),
        ("Institution", "Huaqiao University"),
        ("Date", "December 13, 2026"),
        ("GitHub repository", GITHUB_URL),
    ]
    for label, value in details:
        paragraph = document.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        label_run = paragraph.add_run(f"{label}: ")
        label_run.bold = True
        paragraph.add_run(value)
    document.add_page_break()


def build_course_report(summary: dict) -> Path:
    document = Document()
    configure_document(document, "BMSP Fall 2026 | Course Project")
    add_cover(
        document,
        "Biomedical Signal Processing - Fall 2026",
        "Beat-Level Arrhythmia Detection\non MIT-BIH ECG",
        "Class-imbalance-aware signal processing with subject-isolated evaluation",
    )

    document.add_paragraph("Abstract", style="Heading 1")
    body(
        document,
        "This project evaluates an interpretable beat-level arrhythmia detector "
        "on the MIT-BIH Arrhythmia Database. The method combines 0.5-40 Hz "
        "zero-phase filtering, record-wise robust normalization, fixed beat "
        "segmentation, time-domain and spectral features, wavelet energies, and "
        "RR-interval descriptors. A random forest trained with random oversampling "
        "was selected on validation subjects. On a subject-isolated test set it "
        "achieved 0.963 ROC-AUC and 0.640 PR-AUC, with 0.972 abnormal-beat recall "
        "but only 0.302 abnormal-beat precision. These results show that signal "
        "abnormalities remain detectable in unseen subjects, while patient-level "
        "morphology variation remains an important source of false positives.",
    )
    body(
        document,
        "Keywords: electrocardiography; MIT-BIH; arrhythmia detection; "
        "class imbalance; subject-wise validation; biomedical signal processing",
    )

    document.add_paragraph("1. Introduction", style="Heading 1")
    body(
        document,
        "Automatic ECG analysis can support arrhythmia screening by identifying "
        "beats whose timing or morphology differs from normal conduction. A useful "
        "classifier must do more than fit a collection of familiar patients. It "
        "must retain detection ability when an unseen patient has a different "
        "heart axis, electrode placement, amplitude scale, and distribution of "
        "beat types.",
    )
    body(
        document,
        "This study asks whether a compact set of interpretable features can "
        "distinguish normal from abnormal beats when records from the same subject "
        "are kept in only one data partition. The analysis also asks how class "
        "imbalance methods affect the trade-off between missed abnormal beats and "
        "false alarms.",
    )
    bullet(
        document,
        "To build a complete ECG pipeline from WFDB acquisition through classification.",
        "Objective 1. ",
    )
    bullet(
        document,
        "To prevent subject leakage and report performance on unseen patients.",
        "Objective 2. ",
    )
    bullet(
        document,
        "To compare imbalance strategies and quantify operating-point limitations.",
        "Objective 3. ",
    )

    document.add_paragraph("2. Dataset and Target Definition", style="Heading 1")
    body(
        document,
        "The MIT-BIH Arrhythmia Database contains 48 half-hour two-lead ECG "
        "recordings from 47 subjects. Signals are sampled at 360 Hz and include "
        "cardiologist annotations for individual beats. Records 201 and 202 are "
        "treated as two recordings from the same subject.",
    )
    body(
        document,
        "Beat annotations were grouped using standard AAMI superclasses. AAMI N "
        "was mapped to normal; AAMI S, V, F, and Q were merged into abnormal. "
        "Rhythm and signal-quality markers were not treated as heartbeats.",
    )
    add_table(
        document,
        ["AAMI group", "MIT-BIH symbols", "Project label"],
        [
            ["N", "N, L, R, e, j", "Normal"],
            ["S", "a, J, A, S", "Abnormal"],
            ["V", "V, E", "Abnormal"],
            ["F", "F", "Abnormal"],
            ["Q", "/, f, Q", "Abnormal"],
        ],
    )

    document.add_paragraph("3. Methods", style="Heading 1")
    add_figure(
        document,
        "methodology_pipeline.png",
        "Figure 1. End-to-end signal-processing and evaluation pipeline.",
        6.4,
    )
    document.add_paragraph("3.1 Preprocessing and beat segmentation", style="Heading 2")
    body(
        document,
        "Each lead was filtered with a fourth-order zero-phase Butterworth "
        "band-pass filter from 0.5 to 40 Hz. Zero-phase filtering avoids shifting "
        "the position of QRS complexes. A record-level robust normalization then "
        "subtracted the signal median and divided by 1.4826 times the median "
        "absolute deviation. This step reduces gain and offset differences between "
        "patients without using class labels.",
    )
    body(
        document,
        "Every mapped reference annotation was used as the beat anchor. Windows "
        "extended from 0.35 s before to 0.55 s after the anchor. This asymmetric "
        "window retained more of the ST segment and T wave while keeping the "
        "preceding RR interval context in a separate feature group.",
    )
    document.add_paragraph("3.2 Feature extraction", style="Heading 2")
    body(
        document,
        "The classifier used 60 engineered features. They summarize amplitude and "
        "shape, frequency content, wavelet energy, and beat timing. No deep "
        "convolutional representation was used, allowing the model to run on a CPU "
        "and making the failure modes easier to interpret.",
    )
    add_table(
        document,
        ["Feature family", "Features", "Count"],
        [
            [
                "Beat morphology",
                "Mean, standard deviation, min/max, peak-to-peak, RMS, skewness, "
                "kurtosis, zero crossings, energy, derivative energy",
                "28",
            ],
            [
                "Spectral power",
                "Total 0.5-40 Hz power and absolute/relative power in three bands",
                "14",
            ],
            [
                "Wavelet energy",
                "Four-level Daubechies-4 log energy and residual approximation energy",
                "10",
            ],
            ["Spectral entropy", "Entropy of normalized FFT power per lead", "2"],
            [
                "RR context",
                "Previous/next RR, local mean and SD, previous ratio, RR difference",
                "6",
            ],
        ],
    )
    document.add_paragraph("3.3 Subject-isolated experiment", style="Heading 2")
    body(
        document,
        "Data were split by subject rather than by beat. The final partition "
        "contained 32 training, 7 validation, and 8 test subjects. One test subject "
        "contributed records 201 and 202, so the test partition contained nine "
        "recordings but eight unique subjects.",
    )
    add_table(
        document,
        ["Partition", "Subjects", "Records", "Beats", "Normal", "Abnormal"],
        [
            ["Training", "32", "32", "74,920", "60,736", "14,184"],
            ["Validation", "7", "7", "16,050", "12,474", "3,576"],
            ["Test", "8", "9", "18,473", "17,376", "1,097"],
        ],
    )
    body(
        document,
        "Four candidates were compared on validation data: a majority baseline, "
        "unweighted logistic regression, balanced logistic regression, and a random "
        "forest trained after random oversampling of abnormal beats. The model with "
        "the highest validation macro-F1 was selected. Its abnormal-probability "
        "threshold was then chosen on validation data. The selected model was refit "
        "on training plus validation data and evaluated once on held-out subjects.",
    )
    document.add_paragraph("3.4 R-peak detection and metrics", style="Heading 2")
    body(
        document,
        "A secondary evaluation implemented an energy-based detector inspired by "
        "the Pan-Tompkins sequence: 5-15 Hz band-pass filtering, differentiation, "
        "squaring, 150 ms moving-window integration, peak selection, and local "
        "refinement. Detected locations were matched to reference annotations "
        "within 100 ms.",
    )
    body(
        document,
        "Classification performance was summarized with balanced accuracy, "
        "macro-F1, abnormal precision and recall, ROC-AUC, and PR-AUC. PR-AUC was "
        "emphasized because abnormal beats are the minority class.",
    )

    document.add_page_break()
    document.add_paragraph("4. Results", style="Heading 1")
    document.add_paragraph("4.1 Signal cohort and class distribution", style="Heading 2")
    add_figure(
        document,
        "signal_example.png",
        "Figure 2. Record 100 after acquisition and 0.5-40 Hz zero-phase filtering. "
        "Reference normal and abnormal annotations are marked on the raw trace.",
        6.3,
    )
    body(
        document,
        "The full feature table contained 109,343 mapped beats. As shown in Figure "
        "3, normal beats dominated the cohort, while paced/other beats formed the "
        "largest abnormal subgroup. This skew motivates reporting PR-AUC and "
        "minority-class recall rather than accuracy alone.",
    )
    add_figure(
        document,
        "class_distribution.png",
        "Figure 3. Beat distribution after AAMI grouping.",
        5.9,
    )

    document.add_paragraph("4.2 R-peak detection", style="Heading 2")
    body(
        document,
        "Across 48 records, the secondary R-peak detector obtained mean sensitivity "
        "0.906, mean positive predictive value 0.996, and mean F1 0.946. The high "
        "positive predictive value indicates that most detections matched a "
        "reference beat, while the lower sensitivity indicates that some beats, "
        "particularly difficult morphology or paced events, were missed.",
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

    document.add_paragraph("4.3 Model selection", style="Heading 2")
    add_table(
        document,
        ["Model", "Macro-F1", "Abnormal F1", "Balanced accuracy", "PR-AUC"],
        [
            ["Random forest + ROS", "0.940", "0.904", "0.916", "0.962"],
            ["Balanced logistic regression", "0.852", "0.763", "0.825", "0.882"],
            ["Unweighted logistic regression", "0.752", "0.585", "0.709", "0.914"],
            ["Majority baseline", "0.437", "0.000", "0.500", "0.223"],
        ],
    )
    body(
        document,
        "The random-forest model produced the highest validation macro-F1 and was "
        "therefore selected. Its validation-selected abnormal threshold was 0.395. "
        "Figure 4 compares the principal validation metrics across candidates.",
    )
    add_figure(
        document,
        "model_comparison.png",
        "Figure 4. Validation performance of baseline and imbalance-aware models.",
        6.3,
    )

    document.add_paragraph("4.4 Held-out subject performance", style="Heading 2")
    add_table(
        document,
        ["Metric", "Validation", "Subject-isolated test"],
        [
            ["Macro-F1", "0.940", "0.692"],
            ["Balanced accuracy", "0.916", "0.915"],
            ["Abnormal precision", "0.987", "0.302"],
            ["Abnormal recall", "0.835", "0.972"],
            ["Abnormal F1", "0.904", "0.461"],
            ["ROC-AUC", "0.978", "0.963"],
            ["PR-AUC", "0.962", "0.640"],
        ],
    )
    body(
        document,
        "The test result preserves high balanced accuracy and high abnormal recall "
        "but loses substantial precision. The classifier flags 2,459 of 17,376 "
        "normal test beats as abnormal while missing only 31 of 1,097 abnormal "
        "beats at the selected operating point.",
    )
    add_figure(
        document,
        "confusion_matrix.png",
        "Figure 5. Test confusion matrix for the selected random forest.",
        4.7,
    )
    add_figure(
        document,
        "roc_pr_curves.png",
        "Figure 6. ROC and precision-recall curves on held-out subjects.",
        6.3,
    )
    body(
        document,
        "ROC-AUC remains high because the model usually ranks abnormal beats above "
        "normal beats. PR-AUC is more sensitive to the selected threshold and to "
        "the small abnormal prevalence, so its lower test value more clearly "
        "exposes false-positive behavior.",
    )

    document.add_paragraph("4.5 Feature importance and threshold behavior", style="Heading 2")
    add_figure(
        document,
        "feature_importance.png",
        "Figure 7. The 20 most important random-forest features.",
        5.8,
    )
    body(
        document,
        "The most influential variables included QRS-band and very-low-frequency "
        "power ratios, spectral entropy, kurtosis, peak-to-mean amplitude, and RR "
        "timing. Their mixture is consistent with arrhythmias that alter both "
        "morphology and rhythm rather than a single isolated signal property.",
    )
    add_figure(
        document,
        "threshold_selection.png",
        "Figure 8. Validation-only threshold selection for the selected model.",
        5.8,
    )

    document.add_paragraph("5. Discussion", style="Heading 1")
    document.add_paragraph("5.1 The test splits reveal subject shift", style="Heading 2")
    body(
        document,
        "The large validation-to-test change in abnormal precision is not explained "
        "by random sampling noise alone. Validation and test patients have different "
        "morphology distributions and abnormal prevalence. Record-wise robust "
        "normalization improved discrimination, but it did not remove differences in "
        "QRS shape, conduction pattern, or the proportion of paced events.",
    )
    body(
        document,
        "The per-record results concentrate most false positives in a small number "
        "of subjects. This indicates that a single global probability threshold "
        "does not transfer equally well to every patient. A subject-specific "
        "calibration stage using a short unlabeled adaptation period, or a small "
        "normal reference segment where clinically available, is a plausible next "
        "step.",
    )
    document.add_paragraph("5.2 Recall alone is not sufficient", style="Heading 2")
    body(
        document,
        "Random oversampling and a validation-optimized threshold strongly favor "
        "abnormal recall. Such behavior is useful for screening when missed events "
        "are costly, but it is not acceptable for autonomous diagnosis because most "
        "positive predictions on the unseen cohort are normal beats. Clinical use "
        "would require an explicitly chosen cost trade-off, calibration data from "
        "the target population, and clinician review.",
    )
    document.add_paragraph("5.3 The binary target hides arrhythmia mechanism", style="Heading 2")
    body(
        document,
        "Merging S, V, F, and Q beats creates a heterogeneous abnormal class. "
        "Supraventricular beats often preserve a narrow QRS, ventricular beats "
        "usually broaden it, and paced beats contain device artifacts. A multiclass "
        "or hierarchical model could improve interpretation and reduce the chance "
        "that one abnormal subtype dominates the learned boundary.",
    )

    document.add_paragraph("6. Limitations and Future Work", style="Heading 1")
    bullet(
        document,
        "The analysis uses one deterministic subject split rather than repeated "
        "grouped cross-validation. The reported test estimate is therefore tied to "
        "the selected eight subjects.",
        "Single held-out split. ",
    )
    bullet(
        document,
        "Features use both preceding and following RR intervals. This is suitable "
        "for offline batch analysis but not for a strictly causal bedside monitor.",
        "Offline timing context. ",
    )
    bullet(
        document,
        "The random forest is interpretable but not a state-of-the-art waveform "
        "encoder. Future work should compare it with a regularized one-dimensional "
        "CNN under the same subject-isolated protocol.",
        "Model scope. ",
    )
    bullet(
        document,
        "The MIT-BIH cohort is small and historical. External validation on modern "
        "wearable or hospital ECG data is required before clinical claims.",
        "External validity. ",
    )

    document.add_paragraph("7. Conclusion", style="Heading 1")
    body(
        document,
        "The project demonstrates a complete, reproducible biomedical signal "
        "processing pipeline for MIT-BIH ECG. Subject-isolated testing produced "
        "strong discrimination (ROC-AUC 0.963) and high abnormal recall, but low "
        "abnormal precision. The result supports a careful conclusion: interpretable "
        "features can detect morphology and rhythm changes in unseen patients, "
        "while robust cross-subject calibration and finer arrhythmia labels remain "
        "necessary before the classifier can support clinical decisions.",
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
        "MIT-BIH Arrhythmia Database, version 1.0.0. PhysioNet. "
        "https://physionet.org/content/mitdb/1.0.0/",
    ]
    for reference in references:
        paragraph = document.add_paragraph(reference)
        paragraph.paragraph_format.left_indent = Inches(0.25)
        paragraph.paragraph_format.first_line_indent = Inches(-0.25)

    output = REPORT_DIR / "BMSP_Course_Project_Report.docx"
    document.save(output)
    return output


def build_code_documentation() -> Path:
    document = Document()
    configure_document(document, "BMSP Fall 2026 | Code Documentation")
    add_cover(
        document,
        "Biomedical Signal Processing - Fall 2026",
        "Code Documentation and Reproducibility Manual",
        "Beat-level arrhythmia detection on MIT-BIH ECG",
    )

    document.add_paragraph("1. Project Overview", style="Heading 1")
    body(
        document,
        "This repository implements a complete ECG signal-processing and "
        "classification workflow using all 48 MIT-BIH records. It loads WFDB data, "
        "filters and normalizes both leads, segments annotated beats, extracts 60 "
        "features, performs subject-isolated model selection, evaluates the final "
        "classifier on unseen subjects, and generates tables and figures.",
    )
    body(
        document,
        "The public repository link is: " + GITHUB_URL,
    )

    document.add_paragraph("2. System Requirements", style="Heading 1")
    bullet(document, "Python 3.12 was used for the reported run.")
    bullet(document, "A standard laptop CPU is sufficient; no GPU is required.")
    bullet(document, "Approximately 2 GB of free disk space for the environment, dataset, and results.")
    bullet(document, "Windows, Linux, or macOS with a shell capable of running Python.")
    bullet(document, "Git and a GitHub account to publish the repository.")

    document.add_paragraph("3. Dataset Placement", style="Heading 1")
    body(
        document,
        "Download MIT-BIH from PhysioNet and identify the directory that directly "
        "contains RECORDS, 48 .hea files, .dat waveform files, and .atr annotation "
        "files. Do not point the program at an individual record. Original data are "
        "ignored by Git and should not be committed.",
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
        "On Linux or macOS, activate the environment with source .venv/bin/activate "
        "before installing the same pinned requirements.",
    )

    document.add_paragraph("5. Running the Pipeline", style="Heading 1")
    body(
        document,
        "Run the full experiment from the repository root. Replace the example data "
        "path if the archive is located elsewhere.",
    )
    add_code_block(
        document,
        ".venv\\Scripts\\python.exe scripts\\run_pipeline.py "
        "--data-dir \"mitdb-1.0.0\\mit-bih-arrhythmia-database-1.0.0\"",
    )
    body(
        document,
        "The full run on the development computer completed feature extraction and "
        "modeling in approximately one minute after dependencies had been installed.",
    )
    body(
        document,
        "A 12-record smoke test checks that the environment works without running "
        "the complete experiment.",
    )
    add_code_block(
        document,
        ".venv\\Scripts\\python.exe scripts\\run_pipeline.py "
        "--data-dir \"mitdb-1.0.0\\mit-bih-arrhythmia-database-1.0.0\" "
        "--max-records 12 --results-dir results\\smoke "
        "--figures-dir figures\\smoke --skip-peak-evaluation",
    )

    document.add_paragraph("6. Repository Structure", style="Heading 1")
    add_code_block(
        document,
        "scripts/run_pipeline.py             End-to-end entry point\n"
        "src/mitbih_arrhythmia/dataset.py    WFDB discovery and loading\n"
        "src/mitbih_arrhythmia/features.py   Filtering, segmentation, features\n"
        "src/mitbih_arrhythmia/modeling.py   Splitting, models, metrics\n"
        "src/mitbih_arrhythmia/visualization.py  Signal and cohort figures\n"
        "tests/test_labels.py                Label and subject-group checks\n"
        "figures/                            Generated report figures\n"
        "results/                            Generated metrics and predictions",
    )

    document.add_paragraph("7. Methodological Safeguards", style="Heading 1")
    bullet(
        document,
        "Records belonging to the same subject remain in one partition. Records 201 "
        "and 202 share a single subject identifier.",
        "Subject isolation. ",
    )
    bullet(
        document,
        "Imputation, scaling, random oversampling, and model fitting are performed "
        "on training data only.",
        "No training leakage. ",
    )
    bullet(
        document,
        "Validation subjects select the model and threshold. Test subjects are "
        "evaluated after those choices are fixed.",
        "Validation-only tuning. ",
    )
    bullet(
        document,
        "Every random operation uses a fixed seed where applicable.",
        "Reproducibility. ",
    )

    document.add_paragraph("8. Generated Outputs", style="Heading 1")
    add_table(
        document,
        ["File", "Purpose"],
        [
            ["metrics_validation.csv", "Validation comparison of four models"],
            ["metrics_test.csv", "Final held-out classification metrics"],
            ["test_metrics_by_record.csv", "Record-level error analysis"],
            ["threshold_selection.csv", "Validation threshold search"],
            ["r_peak_evaluation.csv", "R-peak results for each recording"],
            ["feature_importance.csv", "Random-forest feature ranking"],
            ["summary.json", "Machine-readable experiment summary"],
            ["figures/*.png", "Signal, performance, and diagnostic plots"],
        ],
    )

    document.add_paragraph("9. Troubleshooting", style="Heading 1")
    bullet(
        document,
        "Confirm that --data-dir contains RECORDS directly. A parent download "
        "folder or an x_mitdb directory is not sufficient unless auto-discovery can "
        "locate the standard record folder below it.",
        "Data directory not found. ",
    )
    bullet(
        document,
        "Run pip install -r requirements.txt with the same Python executable that "
        "will run scripts/run_pipeline.py.",
        "Missing package. ",
    )
    bullet(
        document,
        "The first Matplotlib run may display a warning when it cannot write a font "
        "cache in a restricted home directory. Figure generation still proceeds if "
        "the PNG files are created.",
        "Matplotlib cache warning. ",
    )

    document.add_paragraph("10. Known Limitations", style="Heading 1")
    body(
        document,
        "The current classifier uses one deterministic subject split and an offline "
        "beat window. It is a course project baseline, not a clinical device. The "
        "test precision indicates substantial false-positive risk on unseen "
        "patients, and external ECG cohorts have not yet been evaluated.",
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
    report = build_course_report(summary)
    code_documentation = build_code_documentation()
    print(report)
    print(code_documentation)


if __name__ == "__main__":
    main()

