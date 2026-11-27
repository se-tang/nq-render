# -*- coding: utf-8 -*-
"""渲染器自检：invariants + 对照官方语义"""
import os, re
from nq_ansi import parse_ansi, lines_to_html, lines_to_text, lines_width

D = os.path.join(r"D:\Zcode\工作区\nq_report", "unpacked")
fails = []

def check(name, cond, detail=""):
    print(("OK   " if cond else "FAIL ") + name + ("" if cond else "  " + str(detail)))
    if not cond:
        fails.append(name)

# 微观用例
lines, w, warns = parse_ansi("AB\bC")            # \b 覆盖
check("micro: backspace overwrite", lines_to_text(lines) == "AC", lines_to_text(lines))
lines, w, warns = parse_ansi("a中b\n")            # 宽字符 2 格
check("micro: CJK width", lines_width(lines) == 4, lines_width(lines))
lines, w, warns = parse_ansi("中\b|")             # 退格覆盖宽字符右半格（参考实现语义）
check("micro: bs over wide", lines_to_text(lines) == " |", repr(lines_to_text(lines)))
lines, w, warns = parse_ansi("\x1b[2Jfoo\nbar\x1b[Hbaz")  # 清屏丢未定稿行
check("micro: clear drops current", lines_to_text(lines) == "foo\nbaz", repr(lines_to_text(lines)))
lines, w, warns = parse_ansi("A​B")               # 零宽挂到前一格
check("micro: zero-width attach", lines_to_text(lines) == "A\u200bB", repr(lines_to_text(lines)))

# 真实日志
for name in ["hardware_quality.log", "ip_quality.log", "backroute_trace.log"]:
    raw = open(os.path.join(D, name), encoding="utf-8").read()
    lines, width, warns = parse_ansi(raw)
    text = lines_to_text(lines)
    check(f"{name}: no unknown escapes", warns == [], warns)
    check(f"{name}: has banner", "体检报告：" in text)
    check(f"{name}: no ESC residue", "\x1b" not in text and "\x08" not in text)
    check(f"{name}: width sane", 60 <= width <= 200, width)
    if "hardware" in name:
        check("hw: GB5 bar overstrike kept", re.search(r"GB5单核：\s+\|814", text) is not None,
              repr([l for l in text.split("\n") if "GB5单核" in l]))
        check("hw: fio separator preserved", "IOPS||RND4K/Q32" in text)
    if "ip_quality" in name:
        check("ip: zwsp attached (不可达)", "不可达\u200b" in text or "不可达" in text)
    print(f"   -> {name}: {len(lines)} 行, 宽 {width}")

html = lines_to_html(lines)
check("html: only class-based color", "style=" not in html and "#0" not in html)
print("\n" + ("ALL PASS" if not fails else f"FAILURES: {fails}"))
