"""Draw the graphs of the alarm rules from the saved results. The dataset isn't needed.

Run from the repo folder: python -m scripts.draw_figures
"""

import csv
import json

import numpy as np
from matplotlib import rcParams
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

from machinesense import alarms
from machinesense.data import MANIFEST

RESULTS = MANIFEST.parent / "results"
INK, MUTED, GRID, PALE = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
BLUE, ORANGE = "#257de0", "#f47230"
KINDS = {"pump": "Pumps", "valve": "Valves", "slider": "Slide rails", "fan": "Fans"}
rcParams.update({"font.family": ["Segoe UI", "DejaVu Sans"], "font.size": 9, "axes.edgecolor": PALE, "axes.linewidth": 0.8,
                 "text.color": INK, "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED})  # fmt: skip


def clean(ax):
    ax.spines[["top", "right"]].set_visible(False)
    ax.tick_params(length=0)
    ax.set_axisbelow(True)


def draw_limits(rows):
    """One column for each other rule, always against the peer check. Each line is one rule as its limit moves."""
    curves = {}
    for r in rows:
        curves.setdefault(r["rule"], []).append({k: float(v) for k, v in r.items() if k != "rule"})
    others = [name for name in curves if name != "peer check"]
    fig = Figure(figsize=(11, 5), dpi=200, layout="constrained")
    axes = fig.subplots(2, len(others), sharex=True, sharey="row")
    panels = [("hours_to_notice", "Hours to notice a slow fault\n(lower is better)", (0, 84)),
              ("faults_found_in_noise", "Faults found in noise, %\n(higher is better)", (0, 62))]  # fmt: skip
    for row, (measure, label, limits) in zip(axes, panels):
        for ax, other in zip(row, others):
            for name, color, front in ((other, MUTED, 2), ("peer check", BLUE, 3)):
                points = curves[name]
                ax.plot([p["false_alarms_noise"] for p in points], [p[measure] for p in points], color=color, lw=2, zorder=front, solid_capstyle="round")
                main = next(p for p in points if p["allowed_%"] == 1)
                ax.plot(main["false_alarms_noise"], main[measure], "o", ms=8, mfc=color, mec="white", mew=1.5, zorder=front + 2, clip_on=False)
            ax.set(xscale="log", xlim=(1.2, 100), ylim=limits)
            ax.set_xticks([2, 5, 10, 20, 50], ["2", "5", "10", "20", "50"])
            ax.minorticks_off()
            ax.grid(color=GRID, lw=0.8)
            clean(ax)
        row[0].set_ylabel(label)
    for ax, other in zip(axes[0], others):
        ax.set_title(f"Against {other}", fontsize=10, color=INK, loc="left")
    fig.supxlabel("Hours with a false alarm while the room is noisy, % (log scale)", color=MUTED, fontsize=9)
    fig.legend(handles=[Line2D([], [], color=BLUE, lw=2, label="Peer check"), Line2D([], [], color=MUTED, lw=2, label="The other rule"),
                        Line2D([], [], color=INK, marker="o", ls="", ms=6, label="Limit that allows 1% alarms in a quiet room")],
               loc="outside upper left", ncols=3, frameon=False, fontsize=9)  # fmt: skip
    return fig


def draw_example(demo):
    """The first run of each kind of machine: scores on top, then the alarms of two rules."""
    fig = Figure(figsize=(11, 5.2), dpi=200, layout="constrained")
    axes = fig.subplots(3, len(KINDS), sharex=True, sharey="row", height_ratios=[2.6, 1, 1])
    for column, (kind, title) in zip(axes.T, KINDS.items()):
        d = demo["machines"][kind]
        scores = alarms.smooth(np.array(d["scores"]["both"]))
        failing = d["failing"][0]
        hours = np.arange(scores.shape[1])
        top = column[0]
        for machine, line in enumerate(scores):
            top.plot(hours, line, color=INK if machine == failing else PALE, lw=2 if machine == failing else 1.2, zorder=3 if machine == failing else 2)
        top.axhline(d["limits"]["fixed"], color=MUTED, lw=1.2, dashes=(5, 3), zorder=2.5)
        top.axvspan(demo["start"], hours[-1] + 1, color="#f5f5f5", zorder=0)
        top.set_title(title, fontsize=10, color=INK, loc="left")
        for ax, name in zip(column[1:], ("fixed", "peer check")):
            on = alarms.RULES[name](scores, d["sister_limit"]) > d["limits"][name]
            order = [failing] + [m for m in range(4) if m != failing]
            for y, machine in enumerate(order):
                ax.barh(y, 1, left=hours[on[machine]], height=0.72, align="center", color=BLUE if machine == failing else ORANGE, lw=0)
            ax.axvline(demo["start"], color=PALE, lw=0.8)
            ax.set(ylim=(3.6, -0.6), xlim=(0, hours[-1] + 1))
            ax.set_yticks(range(4), ["failing", "healthy", "healthy", "healthy"])
        for ax in column:
            clean(ax)
        column[-1].set_xticks([0, 40, 80, 120])
    axes[0, 0].set_ylabel("Strangeness of the sound")
    axes[1, 0].set_ylabel("Fixed limit")
    axes[2, 0].set_ylabel("Peer check")
    fig.supxlabel("Hour. The noise starts at 40, and from then on one machine slowly gets worse", color=MUTED, fontsize=9)
    fig.legend(handles=[Line2D([], [], color=INK, lw=2, label="The failing machine"), Line2D([], [], color=PALE, lw=1.2, label="Its three healthy sisters"),
                        Line2D([], [], color=MUTED, lw=1.2, dashes=(5, 3), label="Fixed limit"),
                        Patch(color=BLUE, label="Alarm on the failing machine"), Patch(color=ORANGE, label="Alarm on a healthy one")],
               loc="outside upper left", ncols=5, frameon=False, fontsize=9)  # fmt: skip
    return fig


def main():
    with open(RESULTS / "tables/alarm_limits_final.csv", encoding="utf-8") as f:
        draw_limits(csv.DictReader(f)).savefig(RESULTS / "figures/alarm_limits.png")
    draw_example(json.loads((RESULTS / "demo_timelines.json").read_text(encoding="utf-8"))).savefig(RESULTS / "figures/alarm_example.png")


if __name__ == "__main__":
    main()
