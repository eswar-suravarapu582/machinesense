"""Cut the website's fonts down to the letters it uses, so the page doesn't wait for whole Japanese fonts.

Run it again after changing the website's text: python -m scripts.build_fonts
It needs the three .ttf files below in the data folder's fonts folder. They come from
https://github.com/google/fonts (ofl/bizudpgothic and ofl/mplusrounded1c).
"""

from fontTools import subset

from machinesense.data import DATA_DIR, MANIFEST

SITE = MANIFEST.parent / "site"
FONTS = {
    "body": "BIZUDPGothic-Regular.ttf",
    "body-bold": "BIZUDPGothic-Bold.ttf",
    "sign": "MPLUSRounded1c-ExtraBold.ttf",
}


def letters():
    """The letters on the page in two groups, because English visitors don't need the Japanese ones."""
    text = "".join((SITE / name).read_text(encoding="utf-8") for name in ("index.html", "text.js"))
    used = {c for c in text if c.isprintable()} | {chr(code) for code in range(32, 127)}
    return {
        "latin": {c for c in used if c < "\u3000"},
        "japanese": {c for c in used if c >= "\u3000"},
    }


def main():
    (SITE / "fonts").mkdir(exist_ok=True)
    options = subset.Options(flavor="woff2")
    for group, characters in letters().items():
        for name, source in FONTS.items():
            font = subset.load_font(DATA_DIR / "fonts" / source, options)
            cutter = subset.Subsetter(options)
            cutter.populate(text="".join(characters))
            cutter.subset(font)
            out = SITE / f"fonts/{name}-{group}.woff2"
            subset.save_font(font, out, options)
            print(f"{out.name}: {len(characters)} letters, {out.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
