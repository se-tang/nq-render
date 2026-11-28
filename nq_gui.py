# -*- coding: utf-8 -*-
"""NodeQuality 报告生成器 · 桌面 GUI 界面（基于 Python 标准库 tkinter）"""
import os
import sys
import threading
import time
import urllib.parse
import tkinter as tk
from tkinter import ttk

import nq_extract

# ---------------- 配色体系（与图标 #4ab118 终端绿 & 报告页暗色主题统一） ----------------
BG_ROOT = "#141417"
BG_CARD = "#1c1c21"
BG_SUBCARD = "#18181d"
BG_INPUT = "#121215"
BORDER = "#2d2d35"
BORDER_HOVER = "#3e3e4a"
ACCENT = "#4ab118"
ACCENT_HOVER = "#59c425"
ACCENT_BG = "#162714"
AMBER = "#d99a5b"
FG_MAIN = "#f4f4f6"
FG_SUB = "#9ca3af"
FG_MUTED = "#6b7280"
FG_ERR = "#fc5f5a"
FG_OK = "#9eff6e"
BTN_BG = "#25252c"
BTN_HOVER = "#30303a"

FONT_UI = ("Microsoft YaHei UI", 10)
FONT_UI_BOLD = ("Microsoft YaHei UI", 10, "bold")
FONT_TITLE = ("Microsoft YaHei UI", 15, "bold")
FONT_SUB = ("Microsoft YaHei UI", 9)
FONT_SMALL = ("Microsoft YaHei UI", 8)
FONT_MONO = ("Consolas", 9)


def _resource_path(name):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, name)


def _enable_dpi_and_dark_titlebar(win):
    if os.name != "nt":
        return
    try:
        import ctypes
        win.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(win.winfo_id()) or win.winfo_id()
        val = ctypes.c_int(1)
        for attr in (20, 19):
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd, attr, ctypes.byref(val), ctypes.sizeof(val)
            )
    except Exception:
        pass


def _set_app_dpi():
    if os.name != "nt":
        return
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass


class HoverButton(tk.Label):
    """扁平现代感按钮"""
    def __init__(self, master, text, command=None, primary=False, font=FONT_UI_BOLD,
                 padx=16, pady=8, **kw):
        self._primary = primary
        self._command = command
        self._disabled = False
        self._bg_norm = ACCENT if primary else BTN_BG
        self._bg_hover = ACCENT_HOVER if primary else BTN_HOVER
        self._bg_dis = "#2a3b22" if primary else "#202026"
        self._fg_norm = "#091305" if primary else FG_MAIN
        self._fg_dis = "#6b7280"
        super().__init__(
            master, text=text, font=font, padx=padx, pady=pady,
            bg=self._bg_norm, fg=self._fg_norm, cursor="hand2",
            relief="flat", bd=0, **kw
        )
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._on_click)

    def _on_enter(self, _e):
        if not self._disabled:
            self.configure(bg=self._bg_hover)

    def _on_leave(self, _e):
        if not self._disabled:
            self.configure(bg=self._bg_norm)

    def _on_click(self, _e):
        if not self._disabled and self._command:
            self._command()

    def set_disabled(self, flag, text=None):
        self._disabled = bool(flag)
        if text is not None:
            self.configure(text=text)
        if self._disabled:
            self.configure(bg=self._bg_dis, fg=self._fg_dis, cursor="arrow")
        else:
            self.configure(bg=self._bg_norm, fg=self._fg_norm, cursor="hand2")


class ChoiceCard(tk.Frame):
    """可视化单选卡片（替代生硬下拉框，用于图床类型 / 导出格式选择）"""
    def __init__(self, master, title, subtitle, selected=False, on_click=None):
        super().__init__(master, bg=BG_SUBCARD, highlightthickness=1, cursor="hand2", padx=12, pady=9)
        self._selected = selected
        self._on_click = on_click

        top = tk.Frame(self, bg=BG_SUBCARD, cursor="hand2")
        top.pack(fill="x")
        self._badge = tk.Label(top, text="✓", font=("Microsoft YaHei UI", 9, "bold"), bg=BG_SUBCARD, fg=FG_OK, cursor="hand2")
        self._badge.pack(side="right")
        self._title = tk.Label(top, text=title, font=FONT_UI_BOLD, bg=BG_SUBCARD, fg=FG_MAIN, anchor="w", cursor="hand2")
        self._title.pack(side="left", fill="x", expand=True)
        self._sub = tk.Label(self, text=subtitle, font=FONT_SMALL, bg=BG_SUBCARD, fg=FG_SUB, anchor="w", cursor="hand2")
        self._sub.pack(fill="x", pady=(3, 0))

        for w in (self, top, self._badge, self._title, self._sub):
            w.bind("<Button-1>", lambda _e: self._on_click and self._on_click())
            w.bind("<Enter>", lambda _e: self._hover(True))
            w.bind("<Leave>", lambda _e: self._hover(False))

        self._apply_style(False)

    def set_selected(self, flag):
        self._selected = bool(flag)
        self._apply_style(False)

    def _hover(self, over):
        if not self._selected:
            self._apply_style(over)

    def _apply_style(self, hover):
        if self._selected:
            bg, bd, fg_t, fg_s, badge = ACCENT_BG, ACCENT, FG_MAIN, FG_OK, "✓"
        elif hover:
            bg, bd, fg_t, fg_s, badge = "#222229", BORDER_HOVER, FG_MAIN, FG_SUB, ""
        else:
            bg, bd, fg_t, fg_s, badge = BG_SUBCARD, BORDER, FG_MAIN, FG_SUB, ""
        self.configure(bg=bg, highlightbackground=bd, highlightcolor=bd)
        for w in self.winfo_children():
            w.configure(bg=bg)
            for child in w.winfo_children():
                child.configure(bg=bg)
        self._title.configure(fg=fg_t)
        self._sub.configure(fg=fg_s)
        self._badge.configure(text=badge, fg=FG_OK)


class ChipButton(tk.Label):
    """胶囊式标签按钮（用于多图床切换与上传渠道选择）"""
    def __init__(self, master, text, selected=False, command=None, **kw):
        self._selected = selected
        self._command = command
        super().__init__(
            master, text=text, font=FONT_SUB, padx=11, pady=5,
            cursor="hand2", highlightthickness=1, relief="flat", **kw
        )
        self.bind("<Button-1>", lambda _e: self._command and self._command())
        self.bind("<Enter>", lambda _e: self._apply(True))
        self.bind("<Leave>", lambda _e: self._apply(False))
        self._apply(False)

    def set_selected(self, flag):
        self._selected = bool(flag)
        self._apply(False)

    def _apply(self, hover):
        if self._selected:
            self.configure(bg=ACCENT_BG, fg=FG_OK, highlightbackground=ACCENT, highlightcolor=ACCENT)
        elif hover:
            self.configure(bg=BTN_HOVER, fg=FG_MAIN, highlightbackground=BORDER_HOVER, highlightcolor=BORDER_HOVER)
        else:
            self.configure(bg="#1e1e25", fg=FG_SUB, highlightbackground=BORDER, highlightcolor=BORDER)


class ImgBedDialog(tk.Toplevel):
    """可视化图床与导出设置弹窗（支持多图床保存切换、CloudFlare-ImgBed 与 NodeImage、卡片式排版）"""
    _DEFAULT_CH_LABEL = "默认（按后台设置）"

    def __init__(self, parent, on_saved=None):
        super().__init__(parent)
        self.withdraw()
        self.on_saved = on_saved
        self.title("图床与导出设置")
        self.configure(bg=BG_ROOT)
        self.resizable(False, False)
        self.transient(parent)

        ico = _resource_path("app_icon.ico")
        if os.path.exists(ico):
            try:
                self.iconbitmap(ico)
            except Exception:
                pass

        cfg = nq_extract.load_imgbed_config()
        self._profiles = [dict(p, available_channels=list(p["available_channels"])) for p in cfg["profiles"]]
        self._active_id = cfg["active_profile"]
        self._md_format = nq_extract._normalize_md_format(cfg.get("md_format"))
        self._testing = False
        self._suppress_trace = True

        self._vars = {
            "name": tk.StringVar(),
            "base_url": tk.StringVar(),
            "api_token": tk.StringVar(),
            "auth_code": tk.StringVar(),
            "upload_folder": tk.StringVar(),
            "custom_domain": tk.StringVar(),
            "nodeimage_api_key": tk.StringVar(),
        }
        for auth_key in ("base_url", "api_token", "auth_code"):
            self._vars[auth_key].trace_add("write", self._on_auth_changed)

        self._build_dialog_ui()
        self._load_active_profile(clear_msg=False)
        self._suppress_trace = False

        self.update_idletasks()
        sw, sh = parent.winfo_screenwidth(), parent.winfo_screenheight()
        ww, wh = self.winfo_reqwidth(), self.winfo_reqheight()
        px = parent.winfo_rootx() + (parent.winfo_width() - ww) // 2
        py = parent.winfo_rooty() + (parent.winfo_height() - wh) // 2
        px = max(20, min(px, sw - ww - 20))
        py = max(20, min(py, sh - wh - 40))
        self.geometry(f"+{px}+{py}")
        _enable_dpi_and_dark_titlebar(self)
        self.deiconify()
        self.lift()
        self.focus_force()
        self.grab_set()

    def _build_dialog_ui(self):
        wrap = tk.Frame(self, bg=BG_ROOT, padx=22, pady=16)
        wrap.pack(fill="both", expand=True)

        # ---- Header ----
        tk.Label(
            wrap, text="图床与导出设置", font=("Microsoft YaHei UI", 13, "bold"),
            bg=BG_ROOT, fg=FG_MAIN, anchor="w"
        ).pack(fill="x")
        tk.Label(
            wrap, text="可保存多个图床方案随时切换，各自独立保存 API 凭据（保存在 imgbed_config.json）。",
            font=FONT_SUB, bg=BG_ROOT, fg=FG_MUTED, anchor="w"
        ).pack(fill="x", pady=(2, 12))

        # ---- 1. 多图床方案管理卡片 ----
        prof_card = tk.Frame(wrap, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1, padx=14, pady=11)
        prof_card.pack(fill="x", pady=(0, 10))

        prof_head = tk.Frame(prof_card, bg=BG_CARD)
        prof_head.pack(fill="x", pady=(0, 7))
        HoverButton(prof_head, text="删除", command=self._delete_profile, primary=False, font=FONT_SMALL, padx=9, pady=3).pack(side="right")
        HoverButton(prof_head, text="+ 新增方案", command=self._add_profile, primary=False, font=FONT_SMALL, padx=10, pady=3).pack(side="right", padx=(0, 6))
        tk.Label(prof_head, text="图床方案（点击切换）", font=FONT_UI_BOLD, bg=BG_CARD, fg=FG_MAIN, anchor="w").pack(side="left")

        self._profile_bar = tk.Frame(prof_card, bg=BG_CARD)
        self._profile_bar.pack(fill="x", pady=(0, 8))

        name_row = tk.Frame(prof_card, bg=BG_CARD)
        name_row.pack(fill="x")
        tk.Label(name_row, text="方案备注名", font=FONT_SUB, bg=BG_CARD, fg=FG_SUB, width=10, anchor="w").pack(side="left")
        self._make_entry(name_row, self._vars["name"], width=36).pack(side="left", fill="x", expand=True, ipady=4)

        # ---- 2. 主配置卡片（图床类型 + 参数 + 上传渠道） ----
        main_card = tk.Frame(wrap, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1, padx=14, pady=12)
        main_card.pack(fill="x", pady=(0, 10))

        tk.Label(main_card, text="图床类型", font=FONT_UI_BOLD, bg=BG_CARD, fg=FG_MAIN, anchor="w").pack(fill="x", pady=(0, 6))
        prov_grid = tk.Frame(main_card, bg=BG_CARD)
        prov_grid.pack(fill="x", pady=(0, 10))
        prov_grid.columnconfigure(0, weight=1, uniform="prov")
        prov_grid.columnconfigure(1, weight=1, uniform="prov")

        self._card_cf = ChoiceCard(
            prov_grid, "☁ CloudFlare-ImgBed", "自建 CF 图床 · 支持多渠道与自定义域名",
            on_click=lambda: self._select_provider("cf_imgbed")
        )
        self._card_cf.grid(row=0, column=0, sticky="ew", padx=(0, 6))

        self._card_ni = ChoiceCard(
            prov_grid, "🖼 NodeImage", "nodeimage.com · 仅需 API Key",
            on_click=lambda: self._select_provider("nodeimage")
        )
        self._card_ni.grid(row=0, column=1, sticky="ew", padx=(6, 0))

        # 动态容器：放当前图床的参数面板
        self._provider_host = tk.Frame(main_card, bg=BG_CARD)
        self._provider_host.pack(fill="x")

        # (A) CloudFlare-ImgBed 面板
        self._cf_frame = tk.Frame(self._provider_host, bg=BG_CARD)

        tk.Label(self._cf_frame, text="图床地址 *", font=FONT_SUB, bg=BG_CARD, fg=FG_SUB, anchor="w").pack(fill="x")
        base_line = tk.Frame(self._cf_frame, bg=BG_CARD)
        base_line.pack(fill="x", pady=(3, 8))
        self._btn_cf_test = HoverButton(base_line, text="测试连接", command=self._start_test, primary=False, font=FONT_SUB, padx=12, pady=5)
        self._btn_cf_test.pack(side="right", padx=(8, 0))
        self._make_entry(base_line, self._vars["base_url"], width=36).pack(side="left", fill="x", expand=True, ipady=4)

        g1 = tk.Frame(self._cf_frame, bg=BG_CARD)
        g1.pack(fill="x", pady=(0, 8))
        g1.columnconfigure(0, weight=1, uniform="g1")
        g1.columnconfigure(1, weight=1, uniform="g1")
        self._labeled_entry(g1, 0, 0, "API Token（推荐）", self._vars["api_token"], secret=True, padx=(0, 6))
        self._labeled_entry(g1, 0, 1, "上传密码 authCode（可选）", self._vars["auth_code"], secret=True, padx=(6, 0))

        g2 = tk.Frame(self._cf_frame, bg=BG_CARD)
        g2.pack(fill="x", pady=(0, 8))
        g2.columnconfigure(0, weight=1, uniform="g2")
        g2.columnconfigure(1, weight=1, uniform="g2")
        self._labeled_entry(g2, 0, 0, "上传目录 uploadFolder（可选）", self._vars["upload_folder"], padx=(0, 6))
        self._labeled_entry(g2, 0, 1, "自定义访问域名（可选）", self._vars["custom_domain"], padx=(6, 0))

        tk.Label(self._cf_frame, text="上传渠道 uploadChannel", font=FONT_SUB, bg=BG_CARD, fg=FG_SUB, anchor="w").pack(fill="x")
        self._ch_bar = tk.Frame(self._cf_frame, bg=BG_SUBCARD, highlightbackground=BORDER, highlightthickness=1, padx=8, pady=6)
        self._ch_bar.pack(fill="x", pady=(3, 0))

        # (B) NodeImage 面板
        self._ni_frame = tk.Frame(self._provider_host, bg=BG_CARD)
        tk.Label(
            self._ni_frame,
            text="官方地址：https://www.nodeimage.com（登录后可在 API 设置页面生成 X-API-Key）",
            font=FONT_SMALL, bg=BG_CARD, fg=FG_MUTED, anchor="w", wraplength=520, justify="left"
        ).pack(fill="x", pady=(0, 8))
        tk.Label(self._ni_frame, text="NodeImage API Key *", font=FONT_SUB, bg=BG_CARD, fg=FG_SUB, anchor="w").pack(fill="x")
        ni_line = tk.Frame(self._ni_frame, bg=BG_CARD)
        ni_line.pack(fill="x", pady=(3, 0))
        self._btn_ni_test = HoverButton(ni_line, text="测试连接", command=self._start_test, primary=False, font=FONT_SUB, padx=12, pady=5)
        self._btn_ni_test.pack(side="right", padx=(8, 0))
        self._make_entry(ni_line, self._vars["nodeimage_api_key"], width=36, secret=True).pack(side="left", fill="x", expand=True, ipady=4)

        # ---- 3. 默认导出格式（视觉卡片二选一） ----
        fmt_card = tk.Frame(wrap, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1, padx=14, pady=11)
        fmt_card.pack(fill="x")
        tk.Label(fmt_card, text="默认导出格式", font=FONT_UI_BOLD, bg=BG_CARD, fg=FG_MAIN, anchor="w").pack(fill="x", pady=(0, 6))
        fmt_grid = tk.Frame(fmt_card, bg=BG_CARD)
        fmt_grid.pack(fill="x")
        fmt_grid.columnconfigure(0, weight=1, uniform="fmt")
        fmt_grid.columnconfigure(1, weight=1, uniform="fmt")

        self._card_heading = ChoiceCard(
            fmt_grid, "📝 通用 Markdown 格式", "### 标题 + 图片链接，适配各类论坛与平台",
            on_click=lambda: self._select_format("heading")
        )
        self._card_heading.grid(row=0, column=0, sticky="ew", padx=(0, 6))

        self._card_tabs = ChoiceCard(
            fmt_grid, "📑 NodeSeek 格式", ":::: tabs 折叠标签页，适配 NodeSeek",
            on_click=lambda: self._select_format("tabs")
        )
        self._card_tabs.grid(row=0, column=1, sticky="ew", padx=(6, 0))

        # ---- 底部状态与按钮 ----
        self._msg = tk.Label(wrap, text="", font=FONT_SUB, bg=BG_ROOT, fg=FG_OK, anchor="w", wraplength=540, justify="left")
        self._msg.pack(fill="x", pady=(10, 6))

        foot = tk.Frame(wrap, bg=BG_ROOT)
        foot.pack(fill="x")
        HoverButton(foot, text="保存并启用", command=self._save, primary=True, padx=20, pady=7).pack(side="right")
        HoverButton(foot, text="取消", command=self.destroy, primary=False, padx=16, pady=7).pack(side="right", padx=(0, 8))

    def _make_entry(self, parent, var, width=24, secret=False):
        return tk.Entry(
            parent, textvariable=var, font=FONT_UI, bg=BG_INPUT, fg=FG_MAIN,
            insertbackground=FG_MAIN, relief="flat", width=width,
            show="•" if secret else "",
            highlightbackground=BORDER, highlightcolor=ACCENT, highlightthickness=1
        )

    def _labeled_entry(self, parent, row, col, label, var, secret=False, padx=(0, 0)):
        cell = tk.Frame(parent, bg=BG_CARD)
        cell.grid(row=row, column=col, sticky="ew", padx=padx)
        tk.Label(cell, text=label, font=FONT_SUB, bg=BG_CARD, fg=FG_SUB, anchor="w").pack(fill="x")
        self._make_entry(cell, var, width=22, secret=secret).pack(fill="x", ipady=4, pady=(3, 0))

    def _active_profile(self):
        for p in self._profiles:
            if p["id"] == self._active_id:
                return p
        self._active_id = self._profiles[0]["id"]
        return self._profiles[0]

    def _commit_form_to_active(self):
        p = self._active_profile()
        for k in ("name", "base_url", "api_token", "auth_code", "upload_folder", "custom_domain", "nodeimage_api_key"):
            p[k] = self._vars[k].get().strip()
        p["provider"] = self._cur_provider
        p["upload_channel"] = self._cur_channel
        p["available_channels"] = list(self._available_channels)

    def _rebuild_profile_bar(self):
        for w in self._profile_bar.winfo_children():
            w.destroy()
        row = tk.Frame(self._profile_bar, bg=BG_CARD)
        row.pack(fill="x")
        col_count = 0
        for p in self._profiles:
            if col_count >= 4:
                row = tk.Frame(self._profile_bar, bg=BG_CARD)
                row.pack(fill="x", pady=(5, 0))
                col_count = 0
            label = p.get("name") or nq_extract._default_profile_name(p)
            ChipButton(
                row, text=label, selected=(p["id"] == self._active_id),
                command=lambda pid=p["id"]: self._switch_profile(pid)
            ).pack(side="left", padx=(0, 6))
            col_count += 1

    def _rebuild_channel_bar(self):
        for w in self._ch_bar.winfo_children():
            w.destroy()
        if not self._verified:
            tk.Label(
                self._ch_bar, text="请先填写图床地址并点击「测试连接」以获取可用渠道",
                font=FONT_SMALL, bg=BG_SUBCARD, fg=FG_MUTED, anchor="w"
            ).pack(fill="x")
            return
        opts = [("", self._DEFAULT_CH_LABEL)] + [(c, c) for c in self._available_channels]
        for val, text in opts:
            ChipButton(
                self._ch_bar, text=text, selected=(self._cur_channel == val),
                command=lambda v=val: self._select_channel(v)
            ).pack(side="left", padx=(0, 6))

    def _load_active_profile(self, clear_msg=True):
        self._suppress_trace = True
        p = self._active_profile()
        self._cur_provider = nq_extract._normalize_provider(p.get("provider"))
        self._cur_channel = p.get("upload_channel", "")
        self._available_channels = list(p.get("available_channels") or [])
        self._verified = bool(p.get("base_url") and self._available_channels)
        for k in ("name", "base_url", "api_token", "auth_code", "upload_folder", "custom_domain", "nodeimage_api_key"):
            self._vars[k].set(p.get(k, ""))
        self._rebuild_profile_bar()
        self._apply_provider_ui(clear_msg=clear_msg)
        self._select_format(self._md_format)
        self._suppress_trace = False

    def _switch_profile(self, pid):
        if pid == self._active_id or self._testing:
            return
        self._commit_form_to_active()
        self._active_id = pid
        self._load_active_profile(clear_msg=True)
        self.update_idletasks()

    def _add_profile(self):
        if self._testing:
            return
        self._commit_form_to_active()
        idx = len(self._profiles) + 1
        existing = {p["id"] for p in self._profiles}
        pid = f"p{idx}"
        while pid in existing:
            idx += 1
            pid = f"p{idx}"
        new_p = nq_extract._normalize_profile({"id": pid, "name": f"图床方案 {idx}"}, fallback_id=pid)
        self._profiles.append(new_p)
        self._active_id = pid
        self._load_active_profile(clear_msg=True)
        self._msg.configure(text="已新建图床方案，请填写参数并保存。", fg=FG_SUB)
        self.update_idletasks()

    def _delete_profile(self):
        if self._testing:
            return
        if len(self._profiles) <= 1:
            self._msg.configure(text="至少需保留 1 个图床方案。", fg=AMBER)
            return
        self._profiles = [p for p in self._profiles if p["id"] != self._active_id]
        self._active_id = self._profiles[0]["id"]
        self._load_active_profile(clear_msg=True)
        self._msg.configure(text="已移除该图床方案（点击「保存并启用」生效）。", fg=FG_SUB)
        self.update_idletasks()

    def _select_provider(self, prov):
        if self._testing:
            return
        self._cur_provider = nq_extract._normalize_provider(prov)
        self._apply_provider_ui(clear_msg=True)
        self.update_idletasks()

    def _apply_provider_ui(self, clear_msg=True):
        self._card_cf.set_selected(self._cur_provider == "cf_imgbed")
        self._card_ni.set_selected(self._cur_provider == "nodeimage")
        self._cf_frame.pack_forget()
        self._ni_frame.pack_forget()
        if self._cur_provider == "nodeimage":
            self._ni_frame.pack(fill="x")
            if clear_msg:
                self._msg.configure(text="请填写 NodeImage API Key，可点击「测试连接」验证。", fg=FG_SUB)
            elif self._vars["nodeimage_api_key"].get().strip():
                self._msg.configure(text="已加载保存的 NodeImage API Key。", fg=FG_SUB)
            else:
                self._msg.configure(text="", fg=FG_SUB)
        else:
            self._cf_frame.pack(fill="x")
            self._rebuild_channel_bar()
            if clear_msg:
                self._msg.configure(text="", fg=FG_SUB)
            elif self._verified:
                self._msg.configure(
                    text=f"已加载可用渠道：{', '.join(self._available_channels)}（可点击标签切换或重新测试）",
                    fg=FG_SUB
                )
            else:
                self._msg.configure(text="", fg=FG_SUB)

    def _select_channel(self, ch):
        self._cur_channel = ch
        self._rebuild_channel_bar()

    def _select_format(self, fmt):
        self._md_format = nq_extract._normalize_md_format(fmt)
        self._card_heading.set_selected(self._md_format == "heading")
        self._card_tabs.set_selected(self._md_format == "tabs")

    def _on_auth_changed(self, *_args):
        if self._suppress_trace:
            return
        if self._verified:
            self._verified = False
            self._available_channels = []
            self._cur_channel = ""
            if self._cur_provider == "cf_imgbed":
                self._rebuild_channel_bar()
                self._msg.configure(text="地址或鉴权已修改，请重新点击「测试连接」获取可用渠道。", fg=AMBER)

    def _start_test(self):
        if self._testing:
            return
        prov = self._cur_provider
        base_url = self._vars["base_url"].get().strip()
        api_token = self._vars["api_token"].get().strip()
        auth_code = self._vars["auth_code"].get().strip()
        ni_key = self._vars["nodeimage_api_key"].get().strip()

        if prov == "nodeimage":
            if not ni_key:
                self._msg.configure(text="请先填写 NodeImage API Key。", fg=FG_ERR)
                return
        elif not base_url:
            self._msg.configure(text="请先填写图床地址（例如 https://img.example.com）。", fg=FG_ERR)
            return

        self._testing = True
        btn = self._btn_ni_test if prov == "nodeimage" else self._btn_cf_test
        btn.set_disabled(True, "测试中…")
        self._msg.configure(
            text="正在验证 NodeImage API Key…" if prov == "nodeimage" else "正在连接图床并获取可用上传渠道…",
            fg=AMBER
        )

        def worker():
            try:
                res = nq_extract.test_imgbed_connection(
                    base_url=base_url,
                    api_token=api_token,
                    auth_code=auth_code,
                    provider=prov,
                    nodeimage_api_key=ni_key,
                )
                self.after(0, lambda r=res, p=prov: self._on_test_ok(r, p))
            except Exception as e:
                self.after(0, lambda err=e, p=prov: self._on_test_err(err, p))

        threading.Thread(target=worker, daemon=True).start()

    def _on_test_ok(self, res, prov="cf_imgbed"):
        self._testing = False
        self._btn_cf_test.set_disabled(False, "测试连接")
        self._btn_ni_test.set_disabled(False, "测试连接")
        if prov == "cf_imgbed":
            self._verified = True
            self._available_channels = list(res.get("channels") or [])
            if self._cur_channel not in self._available_channels:
                self._cur_channel = ""
            self._rebuild_channel_bar()
            self.update_idletasks()
        self._msg.configure(text="✓ " + res.get("message", "连接成功"), fg=FG_OK)

    def _on_test_err(self, err, prov="cf_imgbed"):
        self._testing = False
        self._btn_cf_test.set_disabled(False, "测试连接")
        self._btn_ni_test.set_disabled(False, "测试连接")
        if prov == "cf_imgbed":
            self._verified = False
            self._available_channels = []
            self._cur_channel = ""
            self._rebuild_channel_bar()
        self._msg.configure(text=f"✗ 测试失败：{err}", fg=FG_ERR)

    def _save(self):
        self._commit_form_to_active()
        active = self._active_profile()
        if active["provider"] == "nodeimage" and not active["nodeimage_api_key"]:
            self._msg.configure(text="请填写当前方案的 NodeImage API Key。", fg=FG_ERR)
            return
        if active["provider"] == "cf_imgbed" and not active["base_url"]:
            self._msg.configure(text="请填写当前方案的图床地址（例如 https://img.example.com）。", fg=FG_ERR)
            return
        if not active["name"] or active["name"].startswith("图床方案 "):
            active["name"] = ""
        try:
            cfg = nq_extract.save_imgbed_config({
                "active_profile": self._active_id,
                "md_format": self._md_format,
                "profiles": self._profiles,
            })
            if self.on_saved:
                self.on_saved(cfg)
            self.destroy()
        except Exception as e:
            self._msg.configure(text=f"保存失败：{e}", fg=FG_ERR)


class NQApp:
    def __init__(self):
        _set_app_dpi()
        self.root = tk.Tk()
        self.root.withdraw()
        self.root.title("NodeQuality 报告生成器")
        self.root.configure(bg=BG_ROOT)
        self._busy = False
        self._logo_img = None

        ico = _resource_path("app_icon.ico")
        if os.path.exists(ico):
            try:
                self.root.iconbitmap(ico)
            except Exception:
                pass
        try:
            self._logo_img = tk.PhotoImage(data="iVBORw0KGgoAAAANSUhEUgAAACgAAAAoCAYAAACM/rhtAAAFc0lEQVR4nM2YW2xURRjH/3M5Z7e3bbcFWhBTruWBeHlQjA+mIF6gD0JCivGFSDQoJsbEW6JRCSHGBxMTJUajxkjwqfUuUdBgXNQEY2KUYIwGaqBQ2y4t7dal3XPmzJhvzm6tyF4qu1u+ZLvdmd2Z3/nuM8AM6e6BwBxL90UMcuZE71YEa3Y1x9rWuZuZMLcDWGCUnWYVoWEwjAOcs3EEJjFxTH3Yu3VkYJcB382gpzfODWzonX9HZL54XY3zpaljHN45BnAApiJ4sLtrQMaA2DUabqsayYyxxw5uGtyXUxjL/dP1Ues62cC+GvpM4mwPVyrFKqO1PMJrYFrvDGT7do3MmNrx+ebhN4mNwYDd9kY8VrPcPZ783Fnc95pQbhySyQpq7mJhgNGAN4Jg4aYA7fcr5Q0Hqw/ekzzJyQ8i7ZFNJi0Wn+nhyolDkpuaIPxRVV5ByBmZBzF8SJipfhFxW9l9NEYeBh7VG8ePcaMmGDjFkHXPKovJvmmw0aPcgGE9oVlABjY/k2TW3JhrYWCZJJhRrKWzszMEhEFA4X6lCCMWDmv4HFZhzeVmq6lfE+5WXG/0NQqYANCZ7NNVUXjBWRZCiXqg42kPjddr+OMMrIoFURacpSxfByzZ6aNhtUZNuw8ZMzh3WELU58IOc6NBMmUwCbSsDRC/MYA3StkUWLJDYdHdCsGFbDricwRICVTUAskvBQZ6JZwmwBhA/QVc1a2wdKcfJlm/sn5ZfGkD9O+X6H9HQkQB5gDeGDBvncbyR32ImlDTlfLL4oAckPXA4AGBvpcdG80E6o3CBg0FT3ShsZqtBGRJGiRTOo3A+e85TrzgQqUA2QD4Y0B0scHKZzwbRDRebnOXvBxpjqDSJxl+2+Ni8hSD2wwEaUDWAh1P+Wi+JQjNXUbIWS1lzVsL+KMMvz/vYuQbDh4Nx/3zDJkhZuEomOYE0EJSCpKASodQYP+kJJXKduBllFktZ7WTCSvMisd9tN0VQE+FPlq7TCN2nYb2gHL24rJkOBH6mzvPYNkjPupWGHjnYdMMqbVvr4vRI9z6IwFXFZDgKELrVhose9iHu8DYCJYNgJoA/njVQepnbj/n4IoFivVTUwZAMpc/DsRv0ljyoG9zIMFSZZk8zdC317HvdDLLte60MfnopRcM5+1xM3K5gAwIpoDWjQGu3qZAZ2Rr5jiQOk5w7nROtHBUrhXgthi0bw0P1P8RA3AXmDzD8ecHwgZcIU3mBbSRmQYWdNEpy4c3Enq+bALOHRE49Za0C5MPTmsuW8Mp9cTX6II1Xv4CDLwnivbAspCPMBcY/4kj3ccRXUQlBfapz/ZICDKPLBAQpsC4Lj1X5jcxATrA1ABD3ysOVj7hYfBTCTrYOzET7q8v7bPU5KaO8/wajAAXTrGS0lHRhpXMkRlk+PXZiI1YaljzPr0JkzhVmhMvOvnXpd9TkNBXzOWmmeymVCls1JViGlZahJaeZoqdiE22lZpNjTX4/8KyTNOlzkDMjMSybzhLsdcuJnvrYQeAlNNoroR7BRAM9Z6MI51IrNXh1UeAw43XGsajMDYA5gqU2b86fgOlNPYtsFtz8j7Vr98XTcFE64aA0xUYhT/5HCXrqr2EvX4zTWs06lYF8MbY20Qru3vBe7cnB7s+bnuo/V69n9qn4S+EMhq83M1n3tIc7qGbb9Zs1ZNaepN6z6EtQz+GF5gz7qe7Pml7wKk3L02elrWjRzm8ZPhklYJk9uKSGg0DMmtdh4JWZs+BDUPPZZn0tLflINfvW9QRW2G2aaVvNQFasqWsMl5prHkNl5iAYN9NDeHdg1sGf7BJL5tm/rVxDjL3uXNXp0x8DXRWhA5I0B5rgcTuxHTrczHD3174dN8EG4KoAAAAAElFTkSuQmCC")
        except Exception:
            pass

        self._build_ui()
        self._refresh_imgbed_badge()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        # DPI 自适应尺寸计算，避免高缩放下标题栏状态胶囊或文本被截断
        self.root.update_idletasks()
        scale = max(1.0, self.root.winfo_fpixels("1i") / 96.0)
        req_w = self.root.winfo_reqwidth() + int(40 * scale)
        req_h = self.root.winfo_reqheight() + int(24 * scale)
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        min_w = min(int(sw * 0.88), max(int(740 * scale), req_w))
        min_h = min(int(sh * 0.86), max(int(540 * scale), req_h))
        init_w = min(int(sw * 0.90), max(int(800 * scale), min_w))
        init_h = min(int(sh * 0.88), max(int(580 * scale), min_h))
        self.root.minsize(min_w, min_h)
        self.root.geometry(f"{init_w}x{init_h}+{(sw - init_w) // 2}+{(sh - init_h) // 2}")
        _enable_dpi_and_dark_titlebar(self.root)
        self.root.deiconify()
        self.root.lift()

        self._append_log("欢迎使用 NodeQuality 报告生成器。粘贴测试链接或 Token，点击「生成并打开报告」即可。", "muted")

    def _build_ui(self):
        outer = tk.Frame(self.root, bg=BG_ROOT, padx=24, pady=20)
        outer.pack(fill="both", expand=True)

        # ---- 顶部 Header（先 pack 右侧状态胶囊，保证任何宽度下都不被挤压裁剪） ----
        header = tk.Frame(outer, bg=BG_ROOT)
        header.pack(fill="x", pady=(0, 16))

        self._pill = tk.Label(
            header, text="● 就绪", font=("Microsoft YaHei UI", 9, "bold"),
            bg="#1b2a17", fg=FG_OK, padx=12, pady=5
        )
        self._pill.pack(side="right", anchor="center", padx=(12, 0))

        if self._logo_img:
            tk.Label(header, image=self._logo_img, bg=BG_ROOT).pack(side="left", padx=(0, 12))

        title_box = tk.Frame(header, bg=BG_ROOT)
        title_box.pack(side="left", fill="x", expand=True)
        tk.Label(title_box, text="NodeQuality 报告生成器", font=FONT_TITLE, bg=BG_ROOT, fg=FG_MAIN, anchor="w").pack(fill="x")
        tk.Label(
            title_box, text="逐字符还原测评报告 · 导出 4 张高清图 · 多图床一键上传复制 Markdown",
            font=FONT_SUB, bg=BG_ROOT, fg=FG_SUB, anchor="w"
        ).pack(fill="x", pady=(2, 0))

        # ---- 链接输入卡片 ----
        card_in = tk.Frame(outer, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1, padx=18, pady=16)
        card_in.pack(fill="x", pady=(0, 14))

        tk.Label(
            card_in, text="报告链接或 Token", font=FONT_UI_BOLD,
            bg=BG_CARD, fg=FG_MAIN, anchor="w"
        ).pack(fill="x", pady=(0, 8))

        in_row = tk.Frame(card_in, bg=BG_CARD)
        in_row.pack(fill="x")

        HoverButton(in_row, text="清空", command=lambda: self._link_var.set(""), primary=False, font=FONT_SUB, padx=12, pady=8).pack(side="right")
        HoverButton(in_row, text="粘贴", command=self._paste_clipboard, primary=False, font=FONT_SUB, padx=12, pady=8).pack(side="right", padx=(0, 6))

        self._link_var = tk.StringVar()
        self._entry = tk.Entry(
            in_row, textvariable=self._link_var, font=("Consolas", 10),
            bg=BG_INPUT, fg=FG_MAIN, insertbackground=ACCENT, relief="flat",
            highlightbackground=BORDER, highlightcolor=ACCENT, highlightthickness=1
        )
        self._entry.pack(side="left", fill="x", expand=True, ipady=8, padx=(0, 8))
        self._entry.bind("<Return>", lambda _e: self._start_generate())
        self._entry.focus_set()

        tk.Label(
            card_in, text="支持形如 https://nodequality.com/r/xxxxxxxx 的链接，或直接粘贴 32 位报告代号。",
            font=FONT_SUB, bg=BG_CARD, fg=FG_MUTED, anchor="w"
        ).pack(fill="x", pady=(7, 12))

        btn_row = tk.Frame(card_in, bg=BG_CARD)
        btn_row.pack(fill="x")

        self._btn_go = HoverButton(
            btn_row, text="▶ 生成并打开报告", command=self._start_generate,
            primary=True, font=FONT_UI_BOLD, padx=22, pady=9
        )
        self._btn_go.pack(side="left")

        HoverButton(
            btn_row, text="⚙ 图床与格式设置", command=self._open_settings,
            primary=False, font=FONT_UI, padx=16, pady=9
        ).pack(side="left", padx=(10, 0))

        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure(
            "NQ.Horizontal.TProgressbar",
            troughcolor=BG_INPUT, background=ACCENT, bordercolor=BG_CARD, lightcolor=ACCENT, darkcolor=ACCENT,
            thickness=4
        )
        self._pbar = ttk.Progressbar(card_in, mode="indeterminate", style="NQ.Horizontal.TProgressbar")

        # ---- 运行日志卡片 ----
        card_log = tk.Frame(outer, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1, padx=16, pady=12)
        card_log.pack(fill="both", expand=True)

        log_head = tk.Frame(card_log, bg=BG_CARD)
        log_head.pack(fill="x", pady=(0, 6))
        HoverButton(log_head, text="清空日志", command=self._clear_log, primary=False, font=FONT_SMALL, padx=8, pady=3).pack(side="right")
        tk.Label(log_head, text="运行状态", font=FONT_UI_BOLD, bg=BG_CARD, fg=FG_MAIN).pack(side="left")

        log_wrap = tk.Frame(card_log, bg=BG_INPUT, highlightbackground=BORDER, highlightthickness=1)
        log_wrap.pack(fill="both", expand=True)

        self._log = tk.Text(
            log_wrap, bg=BG_INPUT, fg=FG_MAIN, font=FONT_MONO, relief="flat", bd=0,
            padx=10, pady=8, wrap="word", state="disabled", cursor="arrow"
        )
        sb = tk.Scrollbar(log_wrap, command=self._log.yview, bg=BG_CARD, troughcolor=BG_INPUT, relief="flat")
        self._log.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self._log.pack(side="left", fill="both", expand=True)

        self._log.tag_config("info", foreground="#d4d4d8")
        self._log.tag_config("ok", foreground=FG_OK)
        self._log.tag_config("err", foreground=FG_ERR)
        self._log.tag_config("warn", foreground=AMBER)
        self._log.tag_config("muted", foreground=FG_MUTED)

        # ---- 底部状态栏 ----
        foot = tk.Frame(outer, bg=BG_ROOT)
        foot.pack(fill="x", pady=(10, 0))
        tk.Label(foot, text="纯内存预览 · 本地零临时文件残留", font=FONT_SUB, bg=BG_ROOT, fg=FG_MUTED, anchor="e").pack(side="right", padx=(12, 0))
        self._imgbed_lbl = tk.Label(foot, text="", font=FONT_SUB, bg=BG_ROOT, fg=FG_SUB, anchor="w", cursor="hand2")
        self._imgbed_lbl.pack(side="left", fill="x", expand=True)
        self._imgbed_lbl.bind("<Button-1>", lambda _e: self._open_settings())

    def _set_pill(self, text, fg=FG_OK, bg="#1b2a17"):
        self._pill.configure(text=text, fg=fg, bg=bg)

    def _refresh_imgbed_badge(self):
        cfg = nq_extract.load_imgbed_config()
        count = len(cfg.get("profiles") or [])
        pname = cfg.get("active_profile_name") or "默认图床"
        fmt_label = "NodeSeek 格式" if cfg.get("md_format") == "tabs" else "通用 Markdown"
        suffix = f"（共 {count} 个方案，点此切换）" if count > 1 else ""
        if cfg.get("provider") == "nodeimage":
            if cfg.get("nodeimage_api_key"):
                self._imgbed_lbl.configure(text=f"☁ 图床：{pname} [NodeImage] · {fmt_label}{suffix}", fg=FG_OK)
            else:
                self._imgbed_lbl.configure(text="☁ 图床未配置（点此打开「⚙ 图床与格式设置」）", fg=FG_MUTED)
            return
        base = cfg.get("base_url", "")
        if base:
            self._imgbed_lbl.configure(text=f"☁ 图床：{pname} ({base}) · {fmt_label}{suffix}", fg=FG_OK)
        else:
            self._imgbed_lbl.configure(text="☁ 图床未配置（点此打开「⚙ 图床与格式设置」）", fg=FG_MUTED)

    def _append_log(self, msg, tag="info"):
        ts = time.strftime("%H:%M:%S")
        self._log.configure(state="normal")
        self._log.insert("end", f"[{ts}] {msg}\n", tag)
        self._log.see("end")
        self._log.configure(state="disabled")

    def _clear_log(self):
        self._log.configure(state="normal")
        self._log.delete("1.0", "end")
        self._log.configure(state="disabled")

    def _paste_clipboard(self):
        try:
            txt = self.root.clipboard_get().strip()
            if txt:
                self._link_var.set(txt)
                self._entry.icursor("end")
        except Exception:
            self._append_log("剪贴板为空或无法读取。", "warn")

    def _open_settings(self):
        ImgBedDialog(self.root, on_saved=self._on_cfg_saved)

    def _on_cfg_saved(self, cfg):
        self._refresh_imgbed_badge()
        pname = cfg.get("active_profile_name") or ""
        target = "NodeImage" if cfg.get("provider") == "nodeimage" else cfg.get("base_url", "")
        self._append_log(f"已启用图床方案「{pname}」（{target}）", "ok")

    def _start_generate(self):
        if self._busy:
            return
        raw = self._link_var.get().strip().strip('"').strip("'")
        if not raw:
            self._append_log("请先粘贴 NodeQuality 报告链接或 Token。", "warn")
            self._entry.focus_set()
            return
        try:
            nq_extract.parse_token(raw)
        except Exception as e:
            self._append_log(str(e), "err")
            return

        self._busy = True
        self._btn_go.set_disabled(True, "正在生成报告…")
        self._set_pill("● 生成中", fg="#091305", bg=AMBER)
        self._pbar.pack(fill="x", pady=(12, 0))
        self._pbar.start(14)

        def log_cb(line):
            text = str(line).strip()
            if not text:
                return
            tag = "ok" if ("✔" in text or "完成" in text or "已删除" in text) else (
                "warn" if "警告" in text else "info"
            )
            self.root.after(0, lambda t=text, g=tag: self._append_log(t, g))

        def worker():
            try:
                nq_extract.run_one(raw, want_html=True, open_result=True, log_cb=log_cb)
                self.root.after(0, self._on_done_ok)
            except Exception as e:
                self.root.after(0, lambda err=e: self._on_done_err(err))

        threading.Thread(target=worker, daemon=True).start()

    def _stop_busy(self):
        self._busy = False
        self._pbar.stop()
        self._pbar.pack_forget()
        self._btn_go.set_disabled(False, "▶ 生成并打开报告")

    def _on_done_ok(self):
        self._stop_busy()
        self._set_pill("● 已打开预览", fg=FG_OK, bg="#1b2a17")
        self._append_log("报告已在浏览器打开，可直接下载图片或一键上传图床并复制 Markdown。", "ok")

    def _on_done_err(self, err):
        self._stop_busy()
        self._set_pill("● 出错", fg=FG_ERR, bg="#2c1718")
        self._append_log(f"✘ 生成失败：{err}", "err")

    def _on_close(self):
        try:
            nq_extract._cleanup_all_temp()
        except Exception:
            pass
        self.root.destroy()

    def run(self):
        self.root.mainloop()


def launch():
    NQApp().run()


if __name__ == "__main__":
    launch()
