# -*- coding: utf-8 -*-
"""NodeQuality 终端风格报告页构建器
按 nodequality-spec.md：原始 ANSI → 屏幕网格 → 静态终端块。
默认强制黑色（不随系统/博客主题切换），data-t="light" 可手动切浅色。
对比度增强：对带背景色的片段自动求解黑/白文字。
"""
import os, re, sys
from nq_ansi import parse_ansi, lines_to_html, lines_to_text, lines_width, _attr_classes

BANNER_RE = re.compile(r"体检报告：")
FONT_STACK = ('Noto Sans Mono CJK SC,Sarasa Mono SC,Source Han Mono SC,'
              'Consolas,SF Mono,Menlo,ui-monospace,NSimSun,MS Gothic,monospace')

# 前景调色板（文字色；浅色主题做了加深处理）
LIGHT = {
    "--nq-bg": "#edeada", "--nq-fg": "#1f2328", "--nq-border": "#cbc4b3",
    "--nq-tabbar-bg": "#e4e0cd", "--nq-tab-fg": "#656d76", "--nq-tab-active-fg": "#1f2328",
    "--nq-tab-on": "#8f4d12", "--nq-tab-on-bg": "rgba(143,77,18,.08)", "--nq-link": "#0550ae",
    "--nq-tfg": "#3a3326", "--nq-t0": "#3a3326", "--nq-t1": "#c2183a", "--nq-t2": "#3f9b17",
    "--nq-t3": "#b06a06", "--nq-t4": "#1f4fa8", "--nq-t5": "#6b4a86", "--nq-t6": "#2f7d6f",
    "--nq-t7": "#4a463e", "--nq-t8": "#6b6b6b", "--nq-t9": "#a2122f", "--nq-t10": "#2f7d10",
    "--nq-t11": "#8a5200", "--nq-t12": "#17408c", "--nq-t13": "#573a6d", "--nq-t14": "#256459",
    "--nq-t15": "#2c2a26",
}
DARK = {
    "--nq-bg": "#1c1c1f", "--nq-fg": "#c0caf5", "--nq-border": "#303036",
    "--nq-tabbar-bg": "#18181b", "--nq-tab-fg": "#8a90a8", "--nq-tab-active-fg": "#c0caf5",
    "--nq-tab-on": "#d99a5b", "--nq-tab-on-bg": "rgba(217,154,91,.1)", "--nq-link": "#7aa2f7",
    "--nq-tfg": "#f8dcc0", "--nq-t0": "#050404", "--nq-t1": "#bd0013", "--nq-t2": "#4ab118",
    "--nq-t3": "#e7741e", "--nq-t4": "#0f4ac6", "--nq-t5": "#665993", "--nq-t6": "#70a598",
    "--nq-t7": "#f8dcc0", "--nq-t8": "#4e7cbf", "--nq-t9": "#fc5f5a", "--nq-t10": "#9eff6e",
    "--nq-t11": "#efc11a", "--nq-t12": "#1997c6", "--nq-t13": "#9b5953", "--nq-t14": "#c8faf4",
    "--nq-t15": "#f6f5fb",
}
# 背景调色板（色块物理颜色，与前景分离）
BG_LIGHT = ["#2a2620", "#c2183a", "#3f9b17", "#b06a06", "#1f4fa8", "#6b4a86",
            "#2f7d6f", "#f6f3ea", "#8a8478", "#d5304f", "#4fb525", "#d98f1a",
            "#3a71d4", "#8a63ad", "#3fa191", "#fbfaf5"]
BG_DARK = ["#050404", "#bd0013", "#4ab118", "#e7741e", "#0f4ac6", "#665993",
           "#70a598", "#bbbbbb", "#4e7cbf", "#fc5f5a", "#9eff6e", "#efc11a",
           "#1997c6", "#9b5953", "#c8faf4", "#f6f5fb"]

def _lum(hex6):
    def f(c):
        c /= 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(int(hex6[1:3], 16)) + 0.7152 * f(int(hex6[3:5], 16)) + 0.0722 * f(int(hex6[5:7], 16))

def _ratio(a, b):
    la, lb = _lum(a), _lum(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)

def _vars(d):
    return "".join(f"{k}:{v};" for k, v in d.items())

# 每个 bg 序号配黑字还是白字：取深浅两套背景下对比度都成立的方案
_FORCED = {}
for _i in range(16):
    _kw = min(_ratio("#f8dcc0", BG_DARK[_i]), _ratio("#f6f3ea", BG_LIGHT[_i]))
    _kb = min(_ratio("#050404", BG_DARK[_i]), _ratio("#171310", BG_LIGHT[_i]))
    _FORCED[_i] = "a-tw" if _kw >= _kb else "a-tk"

def make_classer():
    """cell -> class 回调：忠实还原 NQ 原样配色（黑/白由日志原文决定，不做对比度替换）。
    仅为无前景色的 span 补 a-dfg（终端默认前景色），防止博客主题的全局 span 颜色规则干扰。"""
    def classer(cell):
        if cell is None:
            return ""
        base = _attr_classes(cell)
        # NQ(xterm.js) 粗体增亮：粗体 + 普通前景色(0-7) → 亮色变体(8-15)，实测 CPU 色块 #050404→#4e7cbf
        if cell["bold"] and cell["fg"] is not None and 0 <= cell["fg"] <= 7:
            base = base.replace(f"a-fg{cell['fg']} ", f"a-fg{cell['fg'] + 8} ")
        if cell["fg"] is None:
            base = (base + " a-dfg").strip()
        return base
    return classer

def component_css():
    cls = "".join(f".nodequality .a-fg{i}{{color:var(--nq-t{i})!important}}" for i in range(16)) + \
          "".join(f".nodequality .a-bg{i}{{--nq-bgc:var(--nq-b{i});background-color:var(--nq-b{i})!important}}" for i in range(16))
    dark_full = _vars(DARK) + "".join(f"--nq-b{i}:{c};" for i, c in enumerate(BG_DARK))
    light_full = _vars(LIGHT) + "".join(f"--nq-b{i}:{c};" for i, c in enumerate(BG_LIGHT))
    tab_rules_scoped = "".join(
        f'.nodequality .nq-radio:nth-of-type({k+1}):checked~.nq-tabs .nq-tab:nth-child({k+1}){{color:var(--nq-tab-active-fg)}}'
        f'.nodequality .nq-radio:nth-of-type({k+1}):checked~.nq-tabs .nq-tab:nth-child({k+1}):after{{background:var(--nq-tab-on)}}'
        f'.nodequality .nq-radio:nth-of-type({k+1}):checked~.nq-panels .nq-panel:nth-child({k+1}){{display:block}}'
        for k in range(12))
    return f"""
.nodequality{{{dark_full}}}
.nodequality[data-t="light"]{{{light_full}}}
.nodequality{{width:100%;margin:1.1rem 0;border:1px solid var(--nq-border);border-radius:10px;overflow:hidden;background:var(--nq-bg)!important;color-scheme:dark}}
.nodequality .nq-radio{{position:absolute;width:1px;height:1px;opacity:0;pointer-events:none}}
.nodequality .nq-tabs{{display:flex;flex-wrap:wrap;gap:.2rem;padding:.4rem .45rem 0;background:var(--nq-tabbar-bg)!important;border-bottom:1px solid var(--nq-border)}}
.nodequality .nq-tab{{position:relative;cursor:pointer;padding:.3rem .7rem .35rem;font-size:.82rem;color:var(--nq-tab-fg);user-select:none}}
.nodequality .nq-tab:hover{{color:var(--nq-tab-active-fg)}}
.nodequality .nq-tab:after{{content:"";position:absolute;left:.5rem;right:.5rem;bottom:0;height:2px;border-radius:2px 2px 0 0;background:transparent}}
.nodequality .nq-panels .nq-panel{{display:none}}
{tab_rules_scoped}
.nodequality .nq-panel span{{display:inline-block;height:16px;line-height:16px;vertical-align:top}}
.nodequality .nq-panel .a-cw1{{width:1ch}}
.nodequality .nq-panel .a-cw2{{width:2ch}}
.nodequality .nq-panel{{margin:0;padding:.75rem .9rem;background:var(--nq-bg)!important;color:var(--nq-tfg)!important;font-family:{FONT_STACK}!important;font-size:14px!important;line-height:16px!important;white-space:pre!important;overflow-x:auto;tab-size:4}}
.nodequality .nq-link{{display:inline-block;margin:.5rem 1rem .8rem;font-size:.85rem;color:var(--nq-link);text-decoration:none}}
.nodequality .nq-link:hover{{text-decoration:underline}}
{cls}
.nodequality .a-dfg{{color:var(--nq-tfg)!important}}
.nodequality .a-bo{{font-weight:700!important}}
.nodequality .a-it{{font-style:italic!important}}
.nodequality .a-ul{{text-decoration:underline!important}}
.nodequality .a-tw{{color:#f8dcc0!important}}
.nodequality .a-tk{{color:#050404!important}}
.nq-meta{{font-size:.82rem;color:#8a90a8;margin:0 .2rem .2rem}}
"""

def _asset(name):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(base, name), encoding="utf-8") as f:
        return f.read()


IMAGE_JS = "<script>" + _asset("image_gen.js") + "</script>"

def _is_blank(L):
    return all(cell is None or not (cell.get("ch") or "").strip("\u200b") for cell in L)

def _trim_blank(lines):
    # NQ 原站渲染完全没有空行：去掉段内所有空行 + 首尾裁剪
    return [L for L in lines if not _is_blank(L)]

def segments_for(log_text):
    """ANSI 文本 → [(html, 显示宽度)]。按「xx体检报告：」横幅自动拆段（spec §1）。"""
    lines, width, warns = parse_ansi(log_text)
    text_lines = lines_to_text(lines).split("\n")
    idx = [i for i, t in enumerate(text_lines) if BANNER_RE.search(t)]
    if len(idx) <= 1:
        segs = [_trim_blank(lines)]
    else:
        starts = [0] + idx[1:]
        ends = idx[1:] + [len(lines)]
        segs = [_trim_blank(lines[s:e]) for s, e in zip(starts, ends)]
    return [(lines_to_html(seg), lines_width(seg)) for seg in segs], warns

def _seg_lines(raw, j):
    lines, width, warns = parse_ansi(raw)
    text_lines = lines_to_text(lines).split("\n")
    idx = [i for i, t in enumerate(text_lines) if BANNER_RE.search(t)]
    if len(idx) <= 1:
        return _trim_blank(lines)
    starts = [0] + idx[1:]
    ends = idx[1:] + [len(lines)]
    return _trim_blank(lines[starts[j]:ends[j]])

def merged_lines(log_text):
    """ANSI 文本 → 屏幕行列表。若同时含 IPv4+IPv6 多段横幅，合并进同一页（段间留 1 空行），向原脚本 4 图靠拢。"""
    lines, _width, warns = parse_ansi(log_text)
    text_lines = lines_to_text(lines).split("\n")
    idx = [i for i, t in enumerate(text_lines) if BANNER_RE.search(t)]
    if len(idx) <= 1:
        return _trim_blank(lines), warns
    starts = [0] + idx[1:]
    ends = idx[1:] + [len(lines)]
    merged = []
    for s, e in zip(starts, ends):
        seg = _trim_blank(lines[s:e])
        if not seg:
            continue
        if merged:
            merged.append([])
        merged.extend(seg)
    return merged, warns


def build_component(logs, token):
    """logs: [(file_id, label, raw_text)]（缺段直接不传）→ (component_html, warns, max_width)。
    双栈 v4/v6 自动合并为同一面板，最终最多产出 4 个 Tab / 4 张图。"""
    group = f"nq{token[:8]}"
    classer = make_classer()
    radios, tabs, panels = [], [], []
    warns, maxw = set(), 0
    for k, (file_id, label, raw) in enumerate(logs):
        lines, w = merged_lines(raw)
        warns.update(w)
        maxw = max(maxw, lines_width(lines))
        html = lines_to_html(lines, classer)
        rid = f"{group}-{file_id}"
        radios.append(f'<input type="radio" class="nq-radio" name="{group}" id="{rid}"' + (" checked" if k == 0 else "") + ">")
        tabs.append(f'<label class="nq-tab" for="{rid}">{label}</label>')
        panels.append(f'<pre class="nq-panel">{html}</pre>')
    comp = (f'<div class="nodequality">{"".join(radios)}'
            f'<div class="nq-tabs" role="tablist">{"".join(tabs)}</div>'
            f'<div class="nq-panels">{"".join(panels)}</div>'
            f'<a class="nq-link" href="https://nodequality.com/r/{token}" target="_blank" rel="noreferrer">⚡ NodeQuality 原始报告</a>'
            '</div>')
    return comp, sorted(warns), maxw

def build_page(meta_html, comp_html, css=None, title="NodeQuality 测试报告"):
    css = css or component_css()
    pagebar = (
        '<div class="nq-pagebar">'
        '<div class="nq-pagebar-left">'
        '<button type="button" class="nq-btn nq-btn-primary" id="nq-upload-imgbed">☁ 上传图床并复制 Markdown</button>'
        '</div>'
        '<button type="button" class="nq-btn" id="nq-download-images">下载图片</button>'
        '</div>'
        '<div class="nq-drawer" id="nq-md-panel" hidden>'
        '<div class="nq-md-head">'
        '<span class="nq-drawer-title" style="margin:0">已生成 Markdown（按报告 Tab 顺序）</span>'
        '<div class="nq-md-actions">'
        '<div class="nq-fmt-group" id="nq-md-fmt-group">'
        '<button type="button" class="nq-btn nq-btn-sm nq-fmt-btn" data-fmt="heading">通用 Markdown 格式</button>'
        '<button type="button" class="nq-btn nq-btn-sm nq-fmt-btn" data-fmt="tabs">NodeSeek 格式</button>'
        '</div>'
        '<button type="button" class="nq-btn nq-btn-primary nq-btn-sm" id="nq-md-copy">📋 复制当前格式</button>'
        '</div>'
        '</div>'
        '<textarea class="nq-md-out" id="nq-md-output" readonly rows="8"></textarea>'
        '<div class="nq-status" id="nq-md-status"></div>'
        '</div>'
    )
    return (f'<!doctype html><html lang="zh"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{title}</title><style>{css}'
            f'body{{margin:0;color-scheme:dark;background:#141416;font-family:system-ui,"Segoe UI","Microsoft YaHei",sans-serif}}'
            f'.page{{max-width:880px;margin:0 auto;padding:2.2rem 1rem 3rem}}'
            f'.nq-pagebar{{display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:.5rem;box-sizing:border-box;width:100%;padding:.55rem .9rem .65rem;background:#18181b;border:1px solid #303036;border-top:0;border-radius:0 0 10px 10px;margin:-1.1rem 0 0}}'
            f'.nq-pagebar-left{{display:flex;align-items:center;flex-wrap:wrap;gap:.5rem}}'
            f'.nq-pagebar .nq-btn,.nq-drawer .nq-btn{{cursor:pointer;border:1px solid #424249;background:#1c1c1f;color:#f4f4f5;font-family:inherit;font-size:.82rem;font-weight:600;padding:.48rem .85rem;border-radius:6px}}'
            f'.nq-pagebar .nq-btn:hover,.nq-drawer .nq-btn:hover{{color:#d99a5b;border-color:#d99a5b}}'
            f'.nq-pagebar .nq-btn-primary,.nq-drawer .nq-btn-primary{{background:#2a2117;border-color:#d99a5b;color:#f8dcc0}}'
            f'.nq-pagebar .nq-btn-primary:hover,.nq-drawer .nq-btn-primary:hover{{background:#382a1b;color:#fff}}'
            f'.nq-drawer .nq-btn-sm{{padding:.34rem .7rem;font-size:.78rem}}'
            f'.nq-pagebar .nq-btn:disabled,.nq-drawer .nq-btn:disabled{{opacity:.6;cursor:wait}}'
            f'.nq-drawer{{margin-top:.8rem;padding:.9rem 1rem;background:#18181b;border:1px solid #303036;border-radius:10px;color:#e4e4e7}}'
            f'.nq-drawer[hidden]{{display:none}}'
            f'.nq-drawer-title{{font-size:.86rem;font-weight:600;color:#f8dcc0;margin:0 0 .7rem}}'
            f'.nq-form-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:.65rem .85rem}}'
            f'.nq-field{{display:flex;flex-direction:column;gap:.28rem;font-size:.78rem;color:#a1a1aa}}'
            f'.nq-field input,.nq-field select{{box-sizing:border-box;width:100%;padding:.45rem .6rem;border-radius:6px;border:1px solid #383840;background:#121215;color:#f4f4f5;font-family:inherit;font-size:.82rem}}'
            f'.nq-field input:focus,.nq-field select:focus{{outline:none;border-color:#d99a5b}}'
            f'.nq-drawer-foot{{display:flex;align-items:center;gap:.75rem;margin-top:.8rem}}'
            f'.nq-md-head{{display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:.5rem;margin-bottom:.6rem}}'
            f'.nq-md-actions{{display:flex;align-items:center;gap:.45rem;flex-wrap:wrap}}'
            f'.nq-fmt-group{{display:inline-flex;gap:.3rem;flex-wrap:wrap}}'
            f'.nq-drawer .nq-fmt-btn.is-active{{background:#2a2117;border-color:#d99a5b;color:#f8dcc0}}'
            f'.nq-md-out{{box-sizing:border-box;width:100%;padding:.65rem .75rem;border-radius:6px;border:1px solid #383840;background:#121215;color:#e4e4e7;font-family:Consolas,ui-monospace,monospace;font-size:.8rem;line-height:1.55;resize:vertical}}'
            f'.nq-status{{font-size:.8rem;color:#a1a1aa;margin-top:.4rem}}'
            f'.nq-status.ok{{color:#9eff6e}}'
            f'.nq-status.err{{color:#fc5f5a}}'
            f'.nq-embed .nq-pagebar,.nq-embed .nq-drawer{{display:none}}'
            f'</style></head><body><div class="page" id="nq-page">{meta_html}{comp_html}{pagebar}</div>'
            f'<script>if(location.search.indexOf("embed=1")!==-1){{document.getElementById("nq-page").className="page nq-embed";}}</script>'
            f'{IMAGE_JS}</body></html>')
