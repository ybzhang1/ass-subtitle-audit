# ass-subtitle-audit

Independent quality checks for bilingual (Chinese/English) ASS subtitles in
vertical video pipelines. Two small, dependency-light Python scripts:

- **`audit_ass.py`** — aligns every rendered CN subtitle event against a
  word-level transcript of the final video and reports timing offsets.
  Catches subtitle tracks that drifted, lines locked onto the wrong phrase,
  and lines that were never spoken.
- **`check_ass.py`** — a delivery gate for paired CN/EN subtitles: pairing,
  language sanity, fixed slot layout, line-count and width limits, and
  on-screen overlap. Exits non-zero on any violation.

These tools run daily in a real livestream-clipping pipeline that produces
bilingual short videos; they were extracted and open-sourced as-is.

## Why independent auditing?

Checking subtitles against the same transcript that generated them proves
nothing. `audit_ass.py` expects the word stream to come from an
**independent re-transcription of the rendered video** (e.g. a second ASR
pass over the final audio). It then matches each subtitle line within
±3 seconds of its expected position, tolerates common Chinese homophone
confusions （的/得/地， 在/再， …), and reports:

- median / max absolute offset,
- signed median offset and same-sign ratio (a systematic whole-track shift
  shows up as a large same-sign ratio),
- problem lines: offset > 0.5s, weak matches, no match, and suspected
  mis-locks (matched only outside the expected window).

## Usage

```bash
# Timing audit: ASS file + word-level transcript of the final video
python3 audit_ass.py subtitles.ass words.json
python3 audit_ass.py subtitles.ass words.json --json report.json

# Layout/delivery gate (exit code 1 on violations)
python3 check_ass.py subtitles.ass [more.ass ...]
```

### Input formats

- **ASS**: standard `.ass` with styles named `CN` and `EN`. CN events are
  audited; `check_ass.py` validates CN/EN pairs sharing the same time window.
- **words.json**: a list of `[start, end, word]` triples in seconds, on the
  final video's timeline:

  ```json
  [[1.0, 3.0, "今天我们聊聊字幕审计"], [3.5, 5.5, "偏移超过半秒就要报警"]]
  ```

  Any ASR tool that emits word timestamps can be adapted to this format.

### Example

```bash
$ python3 check_ass.py examples/example.ass
OK examples/example.ass pairs=3 violations=0

$ python3 audit_ass.py examples/example.ass examples/words.json
events=3 matched=3 median=0.00 max=0.80
problems=1
(6.0, '这一行故意错位了', 'off=+0.80 sc=1.00 heard=这一行故意错位了')
```

The third line in the example is deliberately offset by 0.8s in
`words.json`, and the audit flags exactly that line.

## Requirements

- Python 3.8+ (standard library only for `audit_ass.py`)
- `check_ass.py` uses `textwidth.py`, which uses Pillow + a Noto Sans CJK
  font when available and falls back to a character-count estimate
  otherwise. No hard dependency.

## Layout constants

`check_ass.py` pins a fixed-slot layout for a 720×1280 canvas
(CN `MarginV=366`, EN top-anchored `Alignment=8, MarginV=938`, CN font 44).
Adjust the constants at the top of the file for your own template.

## License

MIT — see [LICENSE](LICENSE).

---

# 中文说明

面向竖屏视频流水线的双语（中/英）ASS 字幕独立质检工具，两个轻量
Python 脚本：

- **`audit_ass.py`**：把渲染出的每条中文字幕事件与成片的词级转写逐条
  对齐，报告时间偏移分布。能抓字幕轴整体漂移、行锁错短语、字幕里有
  而原声没说的话。
- **`check_ass.py`**：中英字幕交付门——成对校验、语言 sanity、固定槽位
  布局、行数与行宽上限、同屏重叠检查；任一违规退出码非 0，可直接挂
  在渲染流水线里当硬门。

这两个工具来自一个真实运行的直播切片流水线，每天对双语短视频成片做
质检，现原样开源。

## 为什么要独立审计

拿生成字幕的同一份转写来验字幕，什么都证明不了。`audit_ass.py` 要求
词流来自**对成片音频的独立重转**（第二次 ASR），然后在每行预期位置
±3 秒内匹配，容忍常见同音混淆（的/得/地、在/再等），并报告：

- 偏移中位数 / 最大值；
- 带符号中位偏移与同号占比（字幕轴整体移位时同号占比会显著升高）；
- 问题行：偏移 >0.5 秒、弱匹配、无匹配、疑似锁错（只在预期窗口外
  才匹配上）。

## 用法

```bash
# 时序审计：ASS 文件 + 成片词级转写
python3 audit_ass.py subtitles.ass words.json
python3 audit_ass.py subtitles.ass words.json --json report.json

# 布局/交付门（违规时退出码为 1）
python3 check_ass.py subtitles.ass [more.ass ...]
```

### 输入格式

- **ASS**：标准 `.ass`，样式名为 `CN` 与 `EN`；审计对象是 CN 事件，
  `check_ass.py` 校验同一时间窗的 CN/EN 配对。
- **words.json**：`[开始秒, 结束秒, 词]` 三元组列表，时间轴为成片时间轴：

  ```json
  [[1.0, 3.0, "今天我们聊聊字幕审计"], [3.5, 5.5, "偏移超过半秒就要报警"]]
  ```

  任何能输出词级时间戳的 ASR 工具都可转换成这个格式。

### 示例

```bash
$ python3 check_ass.py examples/example.ass
OK examples/example.ass pairs=3 violations=0

$ python3 audit_ass.py examples/example.ass examples/words.json
events=3 matched=3 median=0.00 max=0.80
problems=1
(6.0, '这一行故意错位了', 'off=+0.80 sc=1.00 heard=这一行故意错位了')
```

示例第三行在 `words.json` 里故意错位 0.8 秒，审计准确报出了这一行。

## 环境要求

- Python 3.8+（`audit_ass.py` 仅用标准库）
- `check_ass.py` 依赖同目录 `textwidth.py`：有 Pillow + Noto Sans CJK
  字体时按真实字宽测量，没有则退回字符数估算，无硬依赖。

## 布局常数

`check_ass.py` 锁定 720×1280 画布的固定槽位布局（CN `MarginV=366`、
EN 顶锚 `Alignment=8, MarginV=938`、CN 字号 44），换模板时改文件顶部
常数即可。

## 许可证

MIT，见 [LICENSE](LICENSE)。
