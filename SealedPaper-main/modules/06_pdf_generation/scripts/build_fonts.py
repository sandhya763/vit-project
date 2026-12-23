"""Rebuild SealedSans (Noto Sans + Tamil + Devanagari merged into one face).

ReportLab shapes each word with a single font, so Latin, Tamil and Devanagari must
share one. Run only to regenerate fonts: pip install fonttools
usage: python scripts/build_fonts.py <folder with the Noto .ttf files>
"""
import sys
from pathlib import Path

from fontTools.merge import Merger

src = Path(sys.argv[1])
out = Path(__file__).resolve().parents[1] / "sealedpaper_pdf" / "fonts"
for weight in ("Regular", "Bold"):
    font = Merger().merge([str(src / f"{n}-{weight}.ttf")
                           for n in ("NotoSans", "NotoSansTamil", "NotoSansDevanagari")])
    for record in font["name"].names:
        if record.nameID in (1, 3, 4, 6, 16):
            value = {1: "SealedSans", 16: "SealedSans", 4: f"SealedSans {weight}"}.get(
                record.nameID, f"SealedSans-{weight}")
            record.string = value
    font.save(out / f"SealedSans-{weight}.ttf")
