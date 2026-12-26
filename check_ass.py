#!/usr/bin/env python3
"""ASS subtitle delivery gate for bilingual (CN/EN) vertical video.

Validates paired Chinese/English subtitle events and exits non-zero on any
violation, so it can gate a rendering pipeline:

- every time window must have a CN and an EN event;
- CN lines must contain Chinese characters, EN lines must not;
- fixed slot layout: CN style MarginV is pinned (default 366) and events
  must not override it; EN style is top-anchored (Alignment 8,
  MarginV 938) and EN events must inherit the style (MarginV 0);
- EN text must wrap to at most 2 lines at its font size;
- a CN event may use at most 2 lines (long sentences must be split into
  short events upstream);
- CN events in different windows must not overlap by more than 0.05s
  (no two subtitle lines stacked on screen at once).

The layout constants below match a 720x1280 canvas; adjust them for your
own template.

Usage: check_ass.py <file.ass> [more.ass ...]
"""
import os
import re
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from textwidth import en_lines, text_width

CN_MAX_W = 700  # CN font size 44 on a 720-wide canvas; wider lines overflow

CN_FIXED_MV = 366
EN_STYLE_ALIGN = "8"
EN_STYLE_MV = "938"


def cjk(t):
    return sum(1 for ch in t if "\u4e00" <= ch <= "\u9fff")


def parse_fs(text):
    m = re.match(r"\{\\fs(\d+)\}", text)
    if m:
        return int(m.group(1)), text[m.end():]
    return 26, text


def check(path):
    cn_events = defaultdict(list)  # (start,end) -> [(marginv, text)]
    en_events = {}
    style_bad = []
    cn_style_mv = None
    for line in open(path, encoding="utf-8"):
        if line.startswith("Style: CN,"):
            f = line.rstrip("\n").split(",")
            cn_style_mv = f[21] if len(f) > 21 else None
            if cn_style_mv != str(CN_FIXED_MV):
                style_bad.append(f"CN样式MarginV={cn_style_mv}≠{CN_FIXED_MV}")
        elif line.startswith("Style: EN,"):
            f = line.rstrip("\n").split(",")
            al, mv = (f[18], f[21]) if len(f) > 21 else (None, None)
            if al != EN_STYLE_ALIGN or mv != EN_STYLE_MV:
                style_bad.append(f"EN样式 Alignment={al} MarginV={mv}（应为顶锚 {EN_STYLE_ALIGN}/{EN_STYLE_MV}）")
        if line.startswith("Dialogue:"):
            p = line.rstrip("\n").split(",", 9)
            if len(p) != 10:
                continue
            start, end, style, mv, text = p[1], p[2], p[3], p[7], p[9]
            if style == "CN":
                cn_events[(start, end)].append((mv, text))
            elif style == "EN":
                en_events[(start, end)] = (mv, text)
    bad = [("样式", w, "") for w in style_bad]
    keys = sorted(set(cn_events) | set(en_events))
    pairs = 0
    for key in keys:
        s, e = key
        cns = cn_events.get(key)
        env = en_events.get(key)
        if not cns or env is None:
            bad.append((s, "不成对", {"CN": cns, "EN": env}))
            continue
        pairs += 1
        en_mv, en = env
        if en_mv not in ("0", "", None):
            bad.append((s, f"EN事件覆写MarginV={en_mv}（顶锚位置必须恒定）", en[:40]))
        base_mv = int(cn_style_mv) if cn_style_mv and cn_style_mv.isdigit() else CN_FIXED_MV
        for mv, _ in cns:
            eff = int(mv) if mv and int(mv) > 0 else base_mv
            if eff != CN_FIXED_MV:
                bad.append((s, f"CN位置不固定 mv={eff}≠{CN_FIXED_MV}", ""))
                break
        cn_text = "".join(t for _, t in cns)
        if cjk(cn_text) == 0:
            bad.append((s, "CN行无中文", cn_text))
        for _, t in cns:
            w = text_width(t, 44)
            if w > CN_MAX_W:
                bad.append((s, f"CN行宽{w}>{CN_MAX_W}溢出屏幕", t[:40]))
        if cjk(en) > 0:
            bad.append((s, "EN行含中文", en))
            continue
        size, en_text = parse_fs(en)
        n = en_lines(en_text, size)
        if n > 2:
            bad.append((s, f"EN折{n}行(>2)", en_text[:60]))
        # at most 2 CN lines per event
        nlines = len(cns)
        if nlines >= 3:
            bad.append((s, f"CN超2行({nlines}行)长段未拆分", cn_text[:40]))
    # CN overlap check: events in different windows must not stack on screen
    def _sec(t):
        h, m, s = t.split(":")
        return int(h) * 3600 + int(m) * 60 + float(s)
    wins = sorted((_sec(s), _sec(e), (s, e)) for (s, e) in cn_events)
    for i in range(len(wins) - 1):
        if wins[i + 1][0] < wins[i][1] - 0.05:
            bad.append((wins[i][2][0],
                        f"CN事件重叠{wins[i][1] - wins[i + 1][0]:.2f}s(两行字幕同屏)",
                        "".join(t for _, t in cn_events[wins[i][2]])[:30]))
    return pairs, bad


def main():
    rc = 0
    for path in sys.argv[1:]:
        pairs, bad = check(path)
        status = "OK" if not bad else "FAIL"
        print(f"{status} {path} pairs={pairs} violations={len(bad)}")
        for s, why, d in bad:
            print(f"   {s} {why}: {d}")
        if bad:
            rc = 1
    sys.exit(rc)


if __name__ == "__main__":
    main()
