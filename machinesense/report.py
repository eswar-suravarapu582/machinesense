"""Draw the spectrogram and write the incident report as PDF and CSV."""

import csv
import io
import textwrap

import librosa
import numpy as np
from matplotlib import rcParams
from matplotlib.figure import Figure
from matplotlib.font_manager import fontManager
from matplotlib.lines import Line2D

from machinesense.features import HOP, RATE

# The server has IPAGothic (packages.txt). The others are what Windows and Mac have.
installed = {font.name for font in fontManager.ttflist}
rcParams["font.family"] = [f for f in ("IPAGothic", "Yu Gothic", "Hiragino Sans", "DejaVu Sans") if f in installed]
rcParams["pdf.fonttype"] = 42


def draw_spectrogram(ax, bands, t, marked=None):
    """Draw loudness over time and outline the unusual tones, given as (low Hz, high Hz)."""
    pitches = librosa.mel_frequencies(n_mels=len(bands) + 2, fmax=RATE / 2)[1:-1]
    ax.imshow(bands, origin="lower", aspect="auto", cmap="magma", extent=(0, bands.shape[1] * HOP / RATE, 0, len(bands)))
    ticks = [250, 500, 1000, 2000, 4000]
    ax.set_yticks(np.interp(ticks, pitches, np.arange(len(bands))), [f"{x:,}" for x in ticks])
    ax.set_xlabel(t("seconds"))
    ax.set_ylabel(t("pitch"))
    if marked:
        for edge in np.interp(marked, pitches, np.arange(len(bands))):
            ax.axhline(edge, color="#ffc914", linewidth=2.5)


def write_csv(rows):
    out = io.StringIO()
    csv.writer(out).writerows(rows)
    return out.getvalue().encode("utf-8-sig")  # Excel needs the marker to show Japanese


def write_pdf(rows, bands, marked, checks, t):
    page = Figure(figsize=(8.27, 11.69))  # A4
    page.text(0.08, 0.94, t("report"), fontsize=22)
    page.text(0.92, 0.945, "MachineSense", fontsize=11, ha="right")
    y = 0.895
    for name, value in rows:
        page.text(0.08, y, name, fontsize=10, color="#555")
        # Japanese has no spaces, so start a new line after each sentence
        for line in textwrap.wrap(value, 68) if value.isascii() else value.replace("。", "。\n").splitlines():
            page.text(0.36, y, line, fontsize=10)
            y -= 0.02
        y -= 0.01
    draw_spectrogram(page.add_axes((0.14, 0.42, 0.78, 0.26)), bands, t, marked)
    page.text(0.08, 0.35, t("card"), fontsize=14)
    for i, check in enumerate(checks):
        page.text(0.10, 0.32 - 0.028 * i, f"□  {check}", fontsize=11)
    for i, name in enumerate(("inspector", "action")):
        page.text(0.08, 0.20 - 0.06 * i, t(name), fontsize=10, color="#555")
        page.add_artist(Line2D([0.30, 0.92], [0.195 - 0.06 * i] * 2, color="#999", linewidth=0.8))
    out = io.BytesIO()
    page.savefig(out, format="pdf")
    return out.getvalue()
