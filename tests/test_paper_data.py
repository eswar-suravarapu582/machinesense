import io
import re
import urllib.request
import zipfile
from types import SimpleNamespace

from scripts.prepare_paper_data import RemoteFile


class Answer(io.BytesIO):
    """What a website sends back when it is asked for a piece of a file."""

    def __init__(self, data, span):
        first, last = map(int, re.fullmatch(r"bytes=(\d+)-(\d+)", span).groups())
        super().__init__(data[first : last + 1])
        self.headers = {"Content-Range": f"bytes {first}-{last}/{len(data)}"}


def test_remote_zip_reads_only_what_it_needs(monkeypatch):
    noise, rest = bytes(range(256)) * 40, b"machine" * 100_000
    file = io.BytesIO()
    with zipfile.ZipFile(file, "w") as z:
        z.writestr("fan/train/clip.wav", rest)
        z.writestr("fan/supplemental/noise.wav", noise)
    asked = []

    def urlopen(request, timeout):
        asked.append(request.get_header("Range"))
        return Answer(file.getvalue(), asked[-1])

    monkeypatch.setattr(urllib, "request", SimpleNamespace(urlopen=urlopen, Request=urllib.request.Request))
    with zipfile.ZipFile(io.BufferedReader(RemoteFile("https://example.org/a.zip"), 1000)) as z:
        assert z.namelist() == ["fan/train/clip.wav", "fan/supplemental/noise.wav"]
        assert z.read("fan/supplemental/noise.wav") == noise
    read = sum(int(b) - int(a) + 1 for a, b in (r[6:].split("-") for r in asked))
    assert read < len(rest) / 10
