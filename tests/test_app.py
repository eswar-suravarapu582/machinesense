import csv
import io

import numpy as np
import pytest
import soundfile as sf
from streamlit.testing.v1 import AppTest

from machinesense.data import MANIFEST
from machinesense.features import RATE, load_clip
from machinesense.report import write_csv
from machinesense.text import CHECKS, MACHINES, TEXT, translate

APP = str(MANIFEST.parent / "app.py")
NOISE = 0.1 * np.random.default_rng(0).standard_normal(3 * RATE)


def open_app(language="en"):
    app = AppTest.from_file(APP, default_timeout=60)
    app.query_params["lang"] = language
    return app.run()


def test_every_text_has_both_languages():
    for table in (MACHINES, CHECKS, TEXT):
        for key, value in table.items():
            assert set(value) == {"en", "ja"} and all(value.values()), key


@pytest.mark.parametrize("language", ["en", "ja"])
def test_every_machine_and_sample(language):
    app = open_app(language)
    assert app.title[0].value == TEXT["title"][language]
    for kind in MACHINES:
        app.selectbox[0].select(kind).run()
        for sample in ("normal", "anomaly"):
            app.radio[0].set_value(sample).run()
            assert not app.exception
            verdict = (app.error or app.success)[0].value
            assert TEXT["alarm" if app.error else "ok"][language] in verdict


@pytest.mark.parametrize(
    ("audio", "message"),
    [(None, "bad_file"), (NOISE[:100], "too_short"), (0 * NOISE, "silent"), (np.nan * NOISE, "bad_file"), (NOISE, None)],
)
def test_uploads(audio, message):
    file = io.BytesIO(b"this is not a sound")
    if audio is not None:
        file = io.BytesIO()
        sf.write(file, audio, RATE, format="WAV", subtype="FLOAT")
    app = open_app()
    app.radio[0].set_value("upload").run()
    app.file_uploader[0].upload("clip.wav", file.getvalue(), "audio/wav").run()
    assert not app.exception
    if message:
        assert [e.value for e in app.error] == [translate(message, "en")]
    else:
        assert app.error or app.success


def test_long_recordings_are_cut(tmp_path):
    file = tmp_path / "long.flac"
    sf.write(file, np.zeros(90 * RATE, dtype="int16"), RATE)
    assert len(load_clip(file)) == 10 * RATE


def test_csv_opens_in_excel_with_japanese():
    data = write_csv([("設備名", "ポンプ 00, 1号")])
    assert data.startswith(b"\xef\xbb\xbf")
    assert list(csv.reader(io.StringIO(data.decode("utf-8-sig")))) == [["設備名", "ポンプ 00, 1号"]]


def test_changing_the_language_keeps_the_choices():
    app = open_app()
    app.selectbox[0].select("valve").run()
    app.segmented_control[1].set_value("valve/id_04").run()
    app.radio[0].set_value("normal").run()
    app.segmented_control[0].set_value("日本語").run()
    assert not app.exception
    assert app.title[0].value == TEXT["title"]["ja"]
    assert (app.selectbox[0].value, app.segmented_control[1].value, app.radio[0].value) == ("valve", "valve/id_04", "normal")
