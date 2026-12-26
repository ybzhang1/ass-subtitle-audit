# -*- coding: utf-8 -*-
#!/usr/bin/env python3
"""Independent ASS subtitle audit.

Aligns each rendered CN subtitle event in an .ass file against a word-level
transcript of the final video and reports timing offsets and problem lines.

Usage:
    audit_ass.py <file.ass> <words.json> [--json out.json]

words.json is a list of [start, end, word] triples on the final video's
timeline. For a meaningful audit the word stream should come from an
independent re-transcription of the rendered video, not from the same
transcript used to build the subtitles.
"""
import json, re, statistics, sys
from collections import defaultdict


def nrm(t): return re.sub(r'[\s，。！？、；：,.!?;:·…—"\'「」]+', '', t)
CONFUSE = {frozenset(p) for p in [('谈','弹'),('的','得'),('的','地'),('得','地'),('啊','呀'),
                                  ('麽','么'),('么','麽'),('像','象'),('做','作'),('在','再'),('再','在')]}
def match(a, b):
    if a == b: return 1.0
    return 0.8 if frozenset((a, b)) in CONFUSE else 0.0
def ts(x):
    h, m, s = x.split(':'); return int(h) * 3600 + int(m) * 60 + float(s)

_pos = [a for a in sys.argv[1:] if not a.startswith("--")]
_json_out = None
if "--json" in sys.argv:
    _json_out = sys.argv[sys.argv.index("--json") + 1]
ass_path, words_path = _pos[0], _pos[1]
groups = defaultdict(list)
for line in open(ass_path, encoding='utf-8'):
    if line.startswith('Dialogue:'):
        p = line.rstrip('\n').split(',', 9)
        if len(p) == 10 and p[3] == 'CN':
            groups[(p[1], p[2])].append(p[9])
evs = []
for (s, e), parts in groups.items():
    text = ''.join(reversed(parts))  # fragments are stored in reverse order
    evs.append((ts(s), ts(e), text))
evs.sort()
words = json.load(open(words_path))
stream = []
for ws, we, wt in words:
    t = nrm(wt)
    for i, ch in enumerate(t):
        stream.append((ch, ws + (we - ws) * (i / max(len(t), 1)), ws + (we - ws) * ((i + 1) / max(len(t), 1))))
ptr = 0; offs = []; offs_signed = []; problems = []
suspects = []; problems_detail = []
_times = [c[1] for c in stream]
import bisect as _bisect

def _search(lo_i, hi_i, T, L, prefer_t=None):
    """在字符索引 [lo_i, hi_i] 内找 T 的最佳匹配，返回 (best_i, best_sc)。
    prefer_t 给定时（本地窗口）：同分候选里取离预期位置最近的一个——
    重复短语在 ±3s 内出现两次时，取真身而非同分替身。"""
    best_i, best_sc, best_d = None, -1.0, None
    hi_i = min(hi_i, len(stream) - L)
    for i in range(max(0, lo_i), hi_i + 1):
        sc = sum(match(stream[i + j][0], T[j]) for j in range(L)) / L
        if sc > best_sc + 1e-9:
            best_sc, best_i = sc, i
            best_d = abs(stream[i][1] - prefer_t) if prefer_t is not None else None
        elif prefer_t is not None and best_i is not None and abs(sc - best_sc) <= 1e-9:
            d = abs(stream[i][1] - prefer_t)
            if d < best_d:
                best_i, best_d = i, d
    return best_i, best_sc

for cs, ce, t in evs:
    T = nrm(t); L = len(T)
    if L < 3: continue
    # Position-constrained matching first: search within +/-3s of the
    # expected position. Only fall back to a sequential global window when
    # that fails, and flag such hits as suspected mis-locks.
    li = _bisect.bisect_left(_times, cs - 3.0)
    ri = _bisect.bisect_right(_times, ce + 3.0) - L
    best_i, best_sc = _search(li, ri, T, L, prefer_t=cs)
    is_local = best_i is not None and best_sc >= 0.55
    if not is_local:
        g_i, g_sc = _search(ptr - 6, ptr + 4 * L + 40, T, L)
        if g_i is not None and g_sc >= 0.55:
            off = stream[g_i][1] - cs
            span = ''.join(c for c, _, _ in stream[g_i:g_i + L])
            problems.append((round(cs, 2), t, f'off={off:+.2f} sc={g_sc:.2f} heard={span} [疑似锁错]'))
            problems_detail.append({"t": round(cs, 2), "text": t, "off": round(off, 2),
                                    "sc": round(g_sc, 2), "kind": "suspect"})
            suspects.append({"t": round(cs, 2), "text": t, "off": round(off, 2),
                             "sc": round(g_sc, 2)})
            ptr = g_i + L
            continue
        sc_show = max(best_sc, g_sc if g_i is not None else -1.0)
        problems.append((round(cs, 2), t, f'NOMATCH sc={sc_show:.2f}'))
        problems_detail.append({"t": round(cs, 2), "text": t, "off": None,
                                "sc": round(sc_show, 2), "kind": "nomatch"})
        continue
    off = stream[best_i][1] - cs
    offs.append(abs(off))
    offs_signed.append(off)
    if abs(off) > 0.5 or best_sc < 0.85:
        span = ''.join(c for c, _, _ in stream[best_i:best_i + L])
        problems.append((round(cs, 2), t, f'off={off:+.2f} sc={best_sc:.2f} heard={span}'))
        problems_detail.append({"t": round(cs, 2), "text": t, "off": round(off, 2),
                                "sc": round(best_sc, 2), "kind": "local"})
    ptr = best_i + L
_n_matched = len(offs) + len(suspects)
_med_show = statistics.median(offs) if offs else 0.0
_max_show = max(offs) if offs else 0.0
print(f'events={len(evs)} matched={_n_matched} median={_med_show:.2f} max={_max_show:.2f}')
print(f'problems={len(problems)}')
for p in problems: print(p)
if _json_out:
    # Structured output: signed median offset and same-sign ratio are the
    # key signals for a systematic whole-track shift. Median/max/same-sign
    # only count position-constrained local hits; global hits go to
    # "suspects" for per-line review.
    _med_s = statistics.median(offs_signed) if offs_signed else 0.0
    _big = [o for o in offs_signed if abs(o) > 0.1]
    _same = (sum(1 for o in _big if (o > 0) == (_med_s > 0)) / len(_big)
             if _big and _med_s != 0 else 0.0)
    json.dump({"events": len(evs), "matched": _n_matched,
               "match_rate": round(_n_matched / len(evs), 4) if evs else 0.0,
               "median_signed": round(_med_s, 3),
               "median_abs": round(statistics.median(offs), 3) if offs else 0.0,
               "max_abs": round(max(offs), 3) if offs else 0.0,
               "same_sign_ratio": round(_same, 3),
               "n_off_gt_01": len(_big),
               "n_suspects": len(suspects),
               "suspects": suspects,
               "problems_detail": problems_detail},
              open(_json_out, "w"), ensure_ascii=False)
