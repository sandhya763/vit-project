"""Embedded TrueType fonts with per-character fallback.

Characters that no font can draw are rejected, so a paper never prints blank boxes.
Right-to-left scripts are rejected because they need bidirectional layout.
"""
import threading
import unicodedata
from functools import lru_cache
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib.fonts import addMapping
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

from .config import get_settings
from .errors import UnsupportedText

FONT_DIR = Path(__file__).parent / "fonts"
BASE = "SealedSans"
SYMBOL = "DejaVuSans"
_FAMILIES = [
    (BASE, "SealedSans-Regular.ttf", "SealedSans-Bold.ttf"),
    (SYMBOL, "DejaVuSans.ttf", "DejaVuSans-Bold.ttf"),
    ("NotoMath", "NotoSansMath-Regular.ttf", "NotoSansMath-Regular.ttf"),
]
_lock = threading.Lock()


@lru_cache
def chain() -> tuple[tuple[str, frozenset[int]], ...]:
    """Register fonts once; return (family, supported code points) in fallback order."""
    with _lock:
        families = list(_FAMILIES)
        for i, path in enumerate(filter(None, get_settings().extra_font_paths.split(","))):
            families.append((f"Extra{i}", path.strip(), path.strip()))
        result = []
        for name, regular, bold in families:
            face = TTFont(name, str(FONT_DIR / regular))
            pdfmetrics.registerFont(face)
            pdfmetrics.registerFont(TTFont(f"{name}-Bold", str(FONT_DIR / bold)))
            for b in (0, 1):
                for it in (0, 1):
                    addMapping(name, b, it, f"{name}-Bold" if b else name)
            result.append((name, frozenset(face.face.charToGlyph)))
        return tuple(result)


def _runs(text: str) -> list[tuple[str, str]]:
    fonts = chain()
    runs: list[list[str]] = []
    for ch in text:
        cp = ord(ch)
        current = runs[-1][0] if runs else BASE
        # Keep marks, joiners, spaces and punctuation with the current run so shaping works.
        neutral = ch in " \u200c\u200d" or unicodedata.category(ch)[0] in "MP"
        covered = dict(fonts)
        if neutral and (cp in covered[current] or ch in "\u200c\u200d"):
            name = current
        else:
            if unicodedata.bidirectional(ch) in ("R", "AL"):
                raise UnsupportedText(f"Right-to-left text is not supported (U+{cp:04X})")
            name = next((n for n, cps in fonts if cp in cps), None)
            if name is None:
                raise UnsupportedText(f"No embedded font can draw U+{cp:04X}")
        if runs and runs[-1][0] == name:
            runs[-1][1] += ch
        else:
            runs.append([name, ch])
    return [(n, t) for n, t in runs]


def needs_shaping(text: str) -> bool:
    return any("\u0900" <= c <= "\u0dff" for c in text)


def markup(text: str) -> str:
    """Escape user text for a ReportLab Paragraph, preserving line breaks and indentation."""
    text = unicodedata.normalize("NFC", text).replace("\r\n", "\n").replace("\t", "    ")
    out = []
    for line in text.split("\n"):
        line = "".join(c for c in line if c.isprintable() or c in "\u200c\u200d")
        stripped = line.lstrip(" ")
        if needs_shaping(text) and any(len(_runs(word)) > 1 for word in stripped.split()):
            raise UnsupportedText("A word joins Indic text to a symbol from another font; "
                                  "separate them with a space")
        parts = []
        for name, chunk in _runs(stripped):
            safe = escape(chunk)
            parts.append(safe if name == BASE else f'<font name="{name}">{safe}</font>')
        out.append("\u00a0" * (len(line) - len(stripped)) + "".join(parts))
    return "<br/>".join(out)
