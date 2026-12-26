#!/usr/bin/env python3
"""Subtitle text-width measurement.

Uses Pillow with a Noto Sans CJK font when available (matching typical
libass rendering), and falls back to a character-count estimate otherwise.
check_ass.py uses it to predict EN line wrapping and CN line overflow.
"""
import math

_FONT_PATH = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
USABLE_W = 720 - 72 - 72  # PlayResX - MarginL - MarginR = 576
_cache = {}


def _font(size):
    if size not in _cache:
        from PIL import ImageFont
        _cache[size] = ImageFont.truetype(_FONT_PATH, size, index=2)
    return _cache[size]


def text_width(text, size=26):
    try:
        return _font(size).getlength(text)
    except Exception:
        # font unavailable: fall back to a 0.5em-per-character estimate
        return len(text) * size * 0.5


def en_lines(text, size=26):
    """How many lines EN text wraps to at the given font size."""
    if not text:
        return 0
    return max(1, math.ceil(text_width(text, size) / USABLE_W - 1e-9))


def en_shrink_fs(text):
    """Font size that keeps EN text within 2 lines (26 if it already fits)."""
    w = text_width(text, 26)
    if w <= 2 * USABLE_W:
        return 26
    return max(16, int(26 * (2 * USABLE_W) / w))
