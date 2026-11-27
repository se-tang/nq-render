# -*- coding: utf-8 -*-
"""NodeQuality 原始 ANSI 日志 → 屏幕网格 → 静态 HTML / 纯文本

按 nodequality-spec.md 的约束实现（参考 nq-ansi.js 的算法，Python 移植）：
  - \b 是真覆盖（GB5 色条末尾的 "|" 靠退格覆盖底色空格）
  - \n 按 ONLCR 处理（下移 + 回列首）
  - 清屏/回原点：丢掉当前未定稿的行，已定稿的行保留
  - 行尾空白不裁；宽字符(CJK/emoji 2格)右半格为续格不重复输出
  - 零宽字符挂到前一格；盲文按 1 格
  - 遇到没见过的序列只记警告，不猜

转义语法在这批日志里是封闭的：ESC[Nm / ESC[N;Nm、ESC[NJ、ESC[H。无 OSC/光标寻址/256 色。
"""
ESC = "\x1b"


def char_width(cp):
    """字符显示宽度：控制符/组合符/零宽 0，CJK 与 emoji 2，其余(含盲文) 1"""
    if cp < 32 or (0x7f <= cp < 0xa0):
        return 0
    if (0x0300 <= cp <= 0x036f or 0x1ab0 <= cp <= 0x1aff or
            0x1dc0 <= cp <= 0x1dff or 0x200b <= cp <= 0x200f or
            0xfe00 <= cp <= 0xfe0f or 0xfe20 <= cp <= 0xfe2f):
        return 0
    if (0x1100 <= cp <= 0x115f or cp in (0x2329, 0x232a) or
            0x2e80 <= cp <= 0x303e or 0x3041 <= cp <= 0x33ff or
            0x3400 <= cp <= 0x4dbf or 0x4e00 <= cp <= 0x9fff or
            0xa000 <= cp <= 0xa4cf or 0xac00 <= cp <= 0xd7a3 or
            0xf900 <= cp <= 0xfaff or 0xfe10 <= cp <= 0xfe19 or
            0xfe30 <= cp <= 0xfe6f or 0xff00 <= cp <= 0xff60 or
            0xffe0 <= cp <= 0xffe6 or
            0x1f300 <= cp <= 0x1f64f or 0x1f900 <= cp <= 0x1f9ff or
            0x20000 <= cp <= 0x3fffd):
        return 2
    return 1


def _new_attr():
    return {"fg": None, "bg": None, "bold": False, "italic": False, "underline": False}


def _apply_sgr(st, params, warns):
    ps = params if params else [0]
    i = 0
    while i < len(ps):
        p = ps[i]
        if p == 0:
            st.clear()
            st.update(_new_attr())
        elif p == 1:
            st["bold"] = True
        elif p == 3:
            st["italic"] = True
        elif p == 4:
            st["underline"] = True
        elif p == 22:
            st["bold"] = False
        elif p == 23:
            st["italic"] = False
        elif p == 24:
            st["underline"] = False
        elif 30 <= p <= 37:
            st["fg"] = p - 30
        elif p == 39:
            st["fg"] = None
        elif 40 <= p <= 47:
            st["bg"] = p - 40
        elif p == 49:
            st["bg"] = None
        elif 90 <= p <= 97:
            st["fg"] = p - 90 + 8
        elif 100 <= p <= 107:
            st["bg"] = p - 100 + 8
        elif p in (38, 48):
            mode = ps[i + 1] if i + 1 < len(ps) else 0
            i += 1 if mode == 5 else 3 if mode == 2 else 0
            warns.add("extended-color")
        else:
            warns.add("sgr-" + str(p))
        i += 1


def parse_ansi(text):
    """ANSI 文本 → (lines, width, warns)。行 = 格子稀疏数组，每格: dict(ch,w,fg,bg,bold,italic,underline) 或 None(默认属性空格)"""
    warns = set()
    st = _new_attr()
    lines = []
    cur = []
    col = 0

    def put(ch, w):
        if col - 1 >= 0 and col - 1 < len(cur) and cur[col - 1] and cur[col - 1]["w"] == 2:
            cur[col - 1] = None  # 覆盖宽字符右半格：整个宽字符让位
        cell = {"ch": ch, "w": w, "fg": st["fg"], "bg": st["bg"],
                "bold": st["bold"], "italic": st["italic"], "underline": st["underline"]}
        while len(cur) <= col:
            cur.append(None)
        cur[col] = cell
        if w == 2:
            while len(cur) <= col + 1:
                cur.append(None)
            cur[col + 1] = {"ch": "", "w": 0, "cont": True, "fg": st["fg"], "bg": st["bg"],
                            "bold": st["bold"], "italic": st["italic"], "underline": st["underline"]}
        return col + w

    def next_line():
        nonlocal cur, col
        lines.append(cur)
        cur, col = [], 0

    def clear_screen():
        nonlocal cur, col
        cur, col = [], 0

    def erase_display(mode):
        nonlocal cur, col, lines
        if mode == 3:
            return
        if mode in (0, 2):
            cur, col = [], 0
        elif mode == 1:
            lines = []
            cur, col = [], 0

    def erase_line(mode):
        nonlocal cur
        if mode == 0:
            del cur[col:]
        elif mode == 2:
            cur = []
        elif mode == 1:
            for c in range(0, min(col + 1, len(cur))):
                cur[c] = None

    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c == ESC:
            nxt = text[i + 1] if i + 1 < n else ""
            if nxt == "[":
                j = i + 2
                while j < n and text[j] in "0123456789;?":
                    j += 1
                final = text[j] if j < n else ""
                raw_params = text[i + 2:j]
                params = [int(p) if p else 0 for p in raw_params.split(";")] if raw_params else []
                i = j + 1
                if final == "m":
                    _apply_sgr(st, params, warns)
                elif final == "J":
                    erase_display(params[0] if params else 0)
                elif final == "K":
                    erase_line(params[0] if params else 0)
                elif final in ("H", "f"):
                    col = params[1] if len(params) > 1 and params[1] else 0
                    if not (params and params[0]):
                        clear_screen()
                else:
                    warns.add("csi-" + final)
            elif nxt == "]":  # OSC：跳到 BEL 或 ST
                j = i + 2
                while j < n and text[j] != "\x07" and not (text[j] == ESC and j + 1 < n and text[j + 1] == "\\"):
                    j += 1
                i = j + 2 if (j < n and text[j] == ESC) else j + 1
                warns.add("osc")
            else:
                i += 2
            continue
        if c == "\n":
            next_line()
            i += 1
            continue
        if c == "\r":
            col = 0
            i += 1
            continue
        if c == "\b":
            col = max(0, col - 1)
            i += 1
            continue
        if c == "\t":
            col = (col // 8 + 1) * 8
            i += 1
            continue
        if c in ("\x07", "\x00", "\x0e", "\x0f"):
            i += 1
            continue
        cp = ord(c)
        if 0xd800 <= cp <= 0xdbff and i + 1 < n:
            cp = 0x10000 + ((cp - 0xd800) << 10) + (ord(text[i + 1]) - 0xdc00)
        s = chr(cp)
        i += len(s)
        w = char_width(cp)
        if w == 0:
            # 零宽/组合符：挂到前一格（宽字符右半格 → 挂到基字符）
            for k in range(min(col, len(cur)) - 1, -1, -1):
                cell = cur[k]
                if cell is None:
                    continue
                target = cur[k - 1] if cell.get("cont") and k >= 1 else cell
                if target is not None:
                    target["ch"] += s
                break
            continue
        col = put(s, w)

    if cur:
        lines.append(cur)  # 末尾写过东西才定稿
    return lines, lines_width(lines), sorted(warns)


def _line_end(L):
    end = len(L) - 1
    while end >= 0 and L[end] is not None and L[end].get("cont"):
        end -= 1
    return end


def lines_width(lines):
    w = 0
    for L in lines:
        end = _line_end(L)
        total = 0
        for c in range(end + 1):
            cell = L[c]
            total += 0 if (cell is not None and cell.get("cont")) else (cell["w"] if cell is not None else 1)
        w = max(w, total)
    return w


def _esc_html(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _attr_classes(cell):
    if cell is None:
        return ""
    s = ""
    if cell["fg"] is not None:
        s += f"a-fg{cell['fg']} "
    if cell["bg"] is not None:
        s += f"a-bg{cell['bg']} "
    if cell["bold"]:
        s += "a-bo "
    if cell["italic"]:
        s += "a-it "
    if cell["underline"]:
        s += "a-ul "
    return s.strip()


def _needs_cw(ch):
    """非 ASCII 字符（盲文/符号/汉字/全角等）→ 包进固定格宽的 inline-block，
    使列位置不依赖具体字体是否有该字形（spec §5 盲文问题的通用解）。"""
    return any(ord(c) > 0x7E for c in ch)


def lines_to_html(lines, classer=None):
    """classer(cell) -> class 字符串回调（供调色板对比度修正注入），默认 _attr_classes"""
    if classer is None:
        classer = _attr_classes
    out = []
    for L in lines:
        end = _line_end(L)
        html = []
        run_key, run_cls, buf = None, "", ""

        def flush(keep_state=False):
            """刷出缓冲文本。keep_state=True 时保留运行状态（用于定宽字符包裹：
            先刷出前面的同属性文本，随后单独发的定宽 span 仍带完整样式类）。"""
            nonlocal buf, run_key, run_cls
            if buf:
                if run_cls:
                    html.append(f'<span class="{run_cls}">{_esc_html(buf)}</span>')
                else:
                    html.append(_esc_html(buf))
            buf = ""
            if not keep_state:
                run_key, run_cls = None, ""

        for c in range(end + 1):
            cell = L[c]
            if cell is not None and cell.get("cont"):
                continue  # 宽字符右半格不重复输出
            ch = (cell["ch"] if cell is not None and cell["ch"] else " ")
            key = ("|", "|", "000") if cell is None else (
                cell["fg"], cell["bg"], f"{int(cell['bold'])}{int(cell['italic'])}{int(cell['underline'])}")
            if run_key is not None and key != run_key:
                flush()
            if run_key is None or key != run_key:
                run_key = key
                run_cls = classer(cell)
            if _needs_cw(ch):
                # 非 ASCII 字符：固定格宽渲染（盲文/符号 1 格，汉字/全角 2 格）
                flush(keep_state=True)   # 刷出缓冲但保留 run_cls，样式类不能丢
                cw = "a-cw2" if (cell is not None and cell["w"] == 2) else "a-cw1"
                cls_cw = (run_cls + " " + cw).strip()
                html.append(f'<span class="{cls_cw}">{_esc_html(ch)}</span>')
            else:
                buf += ch
        flush()
        out.append("".join(html))
    return "\n".join(out)


def lines_to_text(lines):
    return "\n".join(
        "".join((cell["ch"] if cell is not None and cell["ch"] else " ")
                for c in range(_line_end(L) + 1)
                for cell in [L[c]]
                if not (cell is not None and cell.get("cont")))
        for L in lines)


def ansi_to_html(text):
    lines, _, _ = parse_ansi(text)
    return lines_to_html(lines)


def ansi_to_text(text):
    lines, _, _ = parse_ansi(text)
    return lines_to_text(lines)
