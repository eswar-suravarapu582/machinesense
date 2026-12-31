"""The MachineSense web demo. Run it with: streamlit run app.py"""

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import soundfile as sf
import streamlit as st
from matplotlib.figure import Figure

from machinesense.detectors import NearestNeighbour
from machinesense.features import biggest_difference, fingerprint, load_clip, log_mel
from machinesense.report import draw_spectrogram, write_csv, write_pdf
from machinesense.text import CHECKS, MACHINES, translate

DEMO = Path(__file__).parent / "demo"
INFO = json.loads((DEMO / "info.json").read_text(encoding="utf-8"))
JAPAN = timezone(timedelta(hours=9), "JST")


@st.cache_resource
def load_detector(machine):
    with np.load(DEMO / "model.npz") as model:
        return NearestNeighbour().fit(model[machine.replace("/", "-")])


def read_recording(file):
    """Return the sound, or stop the page with a message the visitor can act on."""
    try:
        audio = load_clip(file)
    except (sf.LibsndfileError, ValueError):
        st.error(t("bad_file"))
        st.stop()
    if len(audio) < 16000:
        st.error(t("too_short"))
        st.stop()
    if np.abs(audio).max() < 1e-4:
        st.error(t("silent"))
        st.stop()
    return audio


st.set_page_config(page_title="MachineSense", page_icon="⚙️", layout="wide")
languages = {"English": "en", "日本語": "ja"}
start = "日本語" if st.query_params.get("lang") == "ja" else "English"
language = languages[st.segmented_control("Language / 言語", languages, default=start, required=True)]


def t(key, *args, **values):
    return translate(key, language, *args, **values)


st.title(t("title"))
st.write(t("intro"))

left, right = st.columns([2, 3], gap="large")
with left:
    kind = st.selectbox(t("type"), MACHINES, key="kind", format_func=lambda k: MACHINES[k][language])
    numbers = [m for m in INFO["limits"] if m.startswith(kind)]
    machine = st.segmented_control(
        t("number"), numbers, default=numbers[0], required=True, key=f"number-{kind}", format_func=lambda m: m[-2:]
    )
    choice = st.radio(t("sound"), ["anomaly", "normal", "upload"], key="sound", format_func=t)
    if choice == "upload":
        st.info(t("upload_note"))
        file = st.file_uploader(t("choose"), type=["wav", "flac", "ogg", "mp3"], key="file")
        if file is None:
            st.stop()
    else:
        file = DEMO / "samples" / f"{machine.replace('/', '-')}-{choice}.flac"
    audio = read_recording(file)
    st.audio(audio, sample_rate=16000)
    facts = INFO["limits"][machine]
    st.markdown(f"**{t('trust')}**")
    st.write(t("trust_note", **facts))

detector = load_detector(machine)
bands = log_mel(audio)
clip = fingerprint(audio, kind)
scores, matches = detector.closest([clip])
strangeness = scores[0] / facts["limit"]
alarm = strangeness > 1
low, high, louder = biggest_difference(clip, detector.normal[matches[0]], detector.spread)
marked = (low, high) if alarm else None
finding = t("where", round(low, -1), round(high, -1), abs(louder), t("louder" if louder > 0 else "quieter"))
verdict = t("alarm" if alarm else "ok")
checks = CHECKS[kind][language]

with right:
    (st.error if alarm else st.success)(f"## {verdict}\n{t('score', strangeness)}")
    if choice != "upload":
        st.write(t("right" if alarm == (choice == "anomaly") else "wrong", t(f"truth_{choice}")))
    figure = Figure(figsize=(8, 3.4), layout="constrained")
    draw_spectrogram(figure.subplots(), bands, t, marked)
    st.subheader(t("spectrogram"))
    st.pyplot(figure)
    if alarm:
        st.write(finding)
        st.subheader(t("card"))
        st.markdown("\n".join(f"- {check}" for check in checks))
        st.caption(t("card_note"))

        rows = [
            (t("time"), datetime.now(JAPAN).strftime("%Y-%m-%d %H:%M JST")),
            (t("machine"), f"{MACHINES[kind][language]} {machine[-2:]}"),
            (t("sound"), t("own_file") if choice == "upload" else t(choice)),
            (t("verdict"), verdict),
            (t("strangeness"), f"{strangeness:.2f}"),
            (t("finding"), finding),
        ]
        st.subheader(t("report"))
        a, b = st.columns(2)
        name = f"machinesense-{machine.replace('/', '-')}"
        pdf = write_pdf(rows, bands, marked, checks, t)
        table = write_csv([*rows, (t("card"), " / ".join(checks))])
        # A rerun would replace the file while a slow phone is still fetching it
        keep = {"on_click": "ignore", "width": "stretch"}
        a.download_button(t("pdf"), pdf, f"{name}.pdf", "application/pdf", **keep)
        b.download_button(t("csv"), table, f"{name}.csv", "text/csv", **keep)

st.caption(t("credit"))
