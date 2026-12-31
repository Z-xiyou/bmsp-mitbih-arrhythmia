"""Create the processing-pipeline diagram used in the course report."""

from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch


def add_box(axis, x, y, width, height, label, color):
    box = FancyBboxPatch(
        (x, y),
        width,
        height,
        boxstyle="round,pad=0.018,rounding_size=0.02",
        linewidth=1.2,
        edgecolor="#42566b",
        facecolor=color,
    )
    axis.add_patch(box)
    axis.text(
        x + width / 2,
        y + height / 2,
        label,
        ha="center",
        va="center",
        fontsize=9,
        color="#17212b",
        wrap=True,
    )


def add_arrow(axis, start, end):
    arrow = FancyArrowPatch(
        start,
        end,
        arrowstyle="-|>",
        mutation_scale=12,
        linewidth=1.3,
        color="#51657a",
    )
    axis.add_patch(arrow)


def main() -> None:
    figure, axis = plt.subplots(figsize=(10, 6.2))
    axis.set_xlim(0, 1)
    axis.set_ylim(0, 1)
    axis.axis("off")

    columns = [0.02, 0.21, 0.40, 0.59, 0.78]
    width = 0.16
    height = 0.15
    labels = [
        "WFDB record\nand annotations",
        "0.5-40 Hz\nband-pass filter",
        "Record-level\nrobust normalization",
        "Beat segmentation\n-0.35 to +0.55 s",
        "Raw + template\nfeature extraction",
    ]
    top_y = 0.72
    for index, (x, label) in enumerate(zip(columns, labels)):
        add_box(
            axis,
            x,
            top_y,
            width,
            height,
            label,
            "#EAF2F8" if index % 2 == 0 else "#E8F6EF",
        )
        if index < len(columns) - 1:
            add_arrow(
                axis,
                (x + width, top_y + height / 2),
                (columns[index + 1], top_y + height / 2),
            )

    bottom_y = 0.37
    bottom_labels = [
        "Results, figures,\nand error analysis",
        "Outer folds\nunseen-patient scoring",
        "Inner folds\nthreshold selection",
        "Nested grouped CV\n5 outer x 4 inner folds",
        "66 record-relative\nmedian/MAD features",
    ]
    reverse_columns = list(reversed(columns))
    for index, (x, label) in enumerate(zip(reverse_columns, bottom_labels)):
        add_box(
            axis,
            x,
            bottom_y,
            width,
            height,
            label,
            "#FDF2E9" if index % 2 == 0 else "#F4ECF7",
        )
        if index < len(reverse_columns) - 1:
            add_arrow(
                axis,
                (x, bottom_y + height / 2),
                (reverse_columns[index + 1] + width, bottom_y + height / 2),
            )

    add_arrow(
        axis,
        (columns[-1] + width / 2, top_y),
        (columns[-1] + width / 2, bottom_y + height),
    )
    axis.text(
        0.5,
        0.93,
        "Patient-robust MIT-BIH beat-classification pipeline",
        ha="center",
        va="center",
        fontsize=14,
        fontweight="bold",
        color="#17212b",
    )
    axis.text(
        0.5,
        0.21,
        "Patient groups remain disjoint across train, validation, and test partitions.",
        ha="center",
        va="center",
        fontsize=10,
        color="#42566b",
    )
    figure.tight_layout()
    output = Path(__file__).resolve().parents[1] / "figures" / "methodology_pipeline.png"
    figure.savefig(output, dpi=240, bbox_inches="tight")
    plt.close(figure)
    print(output)


if __name__ == "__main__":
    main()

