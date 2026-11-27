# -*- coding: utf-8 -*-
"""NodeQuality 报告生成器 · 桌面 GUI 界面（基于 Python 标准库 tkinter + Pillow）"""
import os
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk

import nq_extract

# ---------------- 配色体系（与图标 #4ab118 终端绿 & 报告页暗色主题统一） ----------------
BG_ROOT = "#141417"
BG_CARD = "#1c1c21"
BG_INPUT = "#121215"
BORDER = "#2d2d35"
ACCENT = "#4ab118"
ACCENT_HOVER = "#59c425"
ACCENT_DARK = "#398c11"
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
        hwnd = ctypes.windll.user32.GetParent(win.winfo_id())
        val = ctypes.c_int(1)
        # Windows 11 (20) & Windows 10 1903+ (19)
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
    """扁平现代感按钮（支持悬停、禁用态、圆润视觉）"""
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


class ImgBedDialog(tk.Toplevel):
    """CloudFlare-ImgBed 图床配置弹窗（支持测试连接并动态获取可用上传渠道）"""
    _DEFAULT_CH_LABEL = "默认（按后台设置）"
    _LOCKED_CH_LABEL = "请先点击「测试连接」获取渠道"

    def __init__(self, parent, on_saved=None):
        super().__init__(parent)
        self.on_saved = on_saved
        self.title("CloudFlare-ImgBed 图床设置")
        self.configure(bg=BG_ROOT)
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        ico = _resource_path("app_icon.ico")
        if os.path.exists(ico):
            try:
                self.iconbitmap(ico)
            except Exception:
                pass

        cfg = nq_extract.load_imgbed_config()
        self._available_channels = list(cfg.get("available_channels") or [])
        self._verified = bool(cfg.get("base_url") and self._available_channels)
        self._testing = False
        self._suppress_trace = True

        wrap = tk.Frame(self, bg=BG_ROOT, padx=22, pady=18)
        wrap.pack(fill="both", expand=True)

        tk.Label(
            wrap, text="CloudFlare-ImgBed 图床设置", font=("Microsoft YaHei UI", 12, "bold"),
            bg=BG_ROOT, fg=FG_MAIN, anchor="w"
        ).pack(fill="x")
        tk.Label(
            wrap, text="填好图床地址与鉴权后点击「测试连接」，通过后即可选择该图床已启用的上传渠道。",
            font=FONT_SUB, bg=BG_ROOT, fg=FG_MUTED, anchor="w"
        ).pack(fill="x", pady=(2, 12))

        card = tk.Frame(wrap, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1, padx=16, pady=14)
        card.pack(fill="x")

        self._vars = {}

        # 图床地址 + 旁边的「测试连接」按钮
        row_base = tk.Frame(card, bg=BG_CARD)
        row_base.pack(fill="x", pady=(0, 9))
        tk.Label(row_base, text="图床地址 *", font=FONT_SUB, bg=BG_CARD, fg=FG_SUB, anchor="w").pack(fill="x")
        base_line = tk.Frame(row_base, bg=BG_CARD)
        base_line.pack(fill="x", pady=(3, 0))
        base_var = tk.StringVar(value=cfg.get("base_url", ""))
        self._vars["base_url"] = base_var
        tk.Entry(
            base_line, textvariable=base_var, font=FONT_UI, bg=BG_INPUT, fg=FG_MAIN,
            insertbackground=FG_MAIN, relief="flat", width=34,
            highlightbackground=BORDER, highlightcolor=ACCENT, highlightthickness=1
        ).pack(side="left", fill="x", expand=True, ipady=5, padx=(0, 8))
        self._btn_test = HoverButton(
            base_line, text="测试连接", command=self._start_test,
            primary=False, font=FONT_SUB, padx=12, pady=6
        )
        self._btn_test.pack(side="left")

        other_fields = [
            ("api_token", "API Token（推荐，Bearer）", True),
            ("auth_code", "上传密码 authCode（可选，未填 Token 时使用）", True),
            ("upload_folder", "上传目录 uploadFolder（可选，如 nodequality）", False),
            ("custom_domain", "自定义访问域名（可选，留空用图床默认域名）", False),
        ]
        for key, label, is_secret in other_fields:
            row = tk.Frame(card, bg=BG_CARD)
            row.pack(fill="x", pady=(0, 9))
            tk.Label(row, text=label, font=FONT_SUB, bg=BG_CARD, fg=FG_SUB, anchor="w").pack(fill="x")
            var = tk.StringVar(value=cfg.get(key, ""))
            self._vars[key] = var
            tk.Entry(
                row, textvariable=var, font=FONT_UI, bg=BG_INPUT, fg=FG_MAIN,
                insertbackground=FG_MAIN, relief="flat", width=44,
                show="•" if is_secret else "",
                highlightbackground=BORDER, highlightcolor=ACCENT, highlightthickness=1
            ).pack(fill="x", ipady=5, pady=(3, 0))

        # 监听地址/鉴权变动：改动后需重新测试连接才能解锁渠道列表
        for auth_key in ("base_url", "api_token", "auth_code"):
            self._vars[auth_key].trace_add("write", self._on_auth_changed)

        # 下拉选择行：上传渠道（测试后解锁） + Markdown 格式
        sel_row = tk.Frame(card, bg=BG_CARD)
        sel_row.pack(fill="x", pady=(2, 4))

        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure(
            "Dark.TCombobox",
            fieldbackground=BG_INPUT, background=BTN_BG, foreground=FG_MAIN,
            arrowcolor=FG_MAIN, bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER
        )
        style.map(
            "Dark.TCombobox",
            fieldbackground=[("disabled", "#17171b")],
            foreground=[("disabled", FG_MUTED)],
        )

        left_col = tk.Frame(sel_row, bg=BG_CARD)
        left_col.pack(side="left", fill="x", expand=True, padx=(0, 8))
        tk.Label(left_col, text="上传渠道 uploadChannel", font=FONT_SUB, bg=BG_CARD, fg=FG_SUB, anchor="w").pack(fill="x")
        self._vars["upload_channel"] = tk.StringVar()
        self._ch_box = ttk.Combobox(
            left_col, textvariable=self._vars["upload_channel"],
            state="disabled", style="Dark.TCombobox", font=FONT_SUB
        )
        self._ch_box.pack(fill="x", pady=(3, 0))

        right_col = tk.Frame(sel_row, bg=BG_CARD)
        right_col.pack(side="left", fill="x", expand=True, padx=(8, 0))
        tk.Label(right_col, text="默认 Markdown 格式", font=FONT_SUB, bg=BG_CARD, fg=FG_SUB, anchor="w").pack(fill="x")
        md_map = {
            "plain": "纯图片链接",
            "heading": "带小节标题 + 图片",
            "details": "折叠标题（NS / details）",
        }
        md_var = tk.StringVar(value=md_map.get(cfg.get("md_format", "plain"), "纯图片链接"))
        self._vars["md_format"] = md_var
        ttk.Combobox(
            right_col, textvariable=md_var, state="readonly", style="Dark.TCombobox",
            values=["纯图片链接", "带小节标题 + 图片", "折叠标题（NS / details）"], font=FONT_SUB
        ).pack(fill="x", pady=(3, 0))

        self._msg = tk.Label(wrap, text="", font=FONT_SUB, bg=BG_ROOT, fg=FG_OK, anchor="w", wraplength=430, justify="left")
        self._msg.pack(fill="x", pady=(10, 6))

        foot = tk.Frame(wrap, bg=BG_ROOT)
        foot.pack(fill="x")
        HoverButton(foot, text="保存设置", command=self._save, primary=True, padx=20, pady=7).pack(side="right")
        HoverButton(foot, text="取消", command=self.destroy, primary=False, padx=16, pady=7).pack(side="right", padx=(0, 8))

        # 初始化渠道下拉框状态
        if self._verified:
            self._apply_channels(self._available_channels, preferred=cfg.get("upload_channel", ""))
            self._msg.configure(
                text=f"已加载上次检测到的可用渠道：{', '.join(self._available_channels)}（可随时重新测试）",
                fg=FG_SUB
            )
        else:
            self._lock_channels()
        self._suppress_trace = False

        self.update_idletasks()
        px = parent.winfo_rootx() + (parent.winfo_width() - self.winfo_width()) // 2
        py = parent.winfo_rooty() + (parent.winfo_height() - self.winfo_height()) // 2
        self.geometry(f"+{max(40, px)}+{max(40, py)}")
        _enable_dpi_and_dark_titlebar(self)

    def _lock_channels(self):
        self._verified = False
        self._available_channels = []
        self._ch_box.configure(state="disabled", values=[])
        self._vars["upload_channel"].set(self._LOCKED_CH_LABEL)

    def _apply_channels(self, channels, preferred=""):
        self._verified = True
        self._available_channels = list(channels)
        opts = [self._DEFAULT_CH_LABEL] + self._available_channels
        self._ch_box.configure(state="readonly", values=opts)
        if preferred and preferred in self._available_channels:
            self._vars["upload_channel"].set(preferred)
        else:
            self._vars["upload_channel"].set(self._DEFAULT_CH_LABEL)

    def _on_auth_changed(self, *_args):
        if self._suppress_trace:
            return
        if self._verified:
            self._lock_channels()
            self._msg.configure(text="地址或鉴权信息已修改，请重新点击「测试连接」获取可用渠道。", fg=AMBER)

    def _start_test(self):
        if self._testing:
            return
        base_url = self._vars["base_url"].get().strip()
        api_token = self._vars["api_token"].get().strip()
        auth_code = self._vars["auth_code"].get().strip()
        if not base_url:
            self._msg.configure(text="请先填写图床地址（例如 https://img.example.com）。", fg=FG_ERR)
            return
        self._testing = True
        self._btn_test.set_disabled(True, "测试中…")
        self._msg.configure(text="正在连接图床并获取可用上传渠道…", fg=AMBER)

        def worker():
            try:
                res = nq_extract.test_imgbed_connection(base_url, api_token, auth_code)
                self.after(0, lambda r=res: self._on_test_ok(r))
            except Exception as e:
                self.after(0, lambda err=e: self._on_test_err(err))

        threading.Thread(target=worker, daemon=True).start()

    def _on_test_ok(self, res):
        self._testing = False
        self._btn_test.set_disabled(False, "测试连接")
        cur_ch = self._vars["upload_channel"].get()
        if cur_ch in (self._DEFAULT_CH_LABEL, self._LOCKED_CH_LABEL):
            cur_ch = ""
        self._apply_channels(res.get("channels") or [], preferred=cur_ch)
        self._msg.configure(text="✓ " + res.get("message", "连接成功"), fg=FG_OK)

    def _on_test_err(self, err):
        self._testing = False
        self._btn_test.set_disabled(False, "测试连接")
        self._lock_channels()
        self._msg.configure(text=f"✗ 测试失败：{err}", fg=FG_ERR)

    def _save(self):
        ch = self._vars["upload_channel"].get()
        if not self._verified or ch in (self._DEFAULT_CH_LABEL, self._LOCKED_CH_LABEL):
            ch = ""
        md_text = self._vars["md_format"].get()
        if "折叠" in md_text:
            md_fmt = "details"
        elif "标题" in md_text:
            md_fmt = "heading"
        else:
            md_fmt = "plain"
        data = {
            "base_url": self._vars["base_url"].get().strip(),
            "api_token": self._vars["api_token"].get().strip(),
            "auth_code": self._vars["auth_code"].get().strip(),
            "upload_folder": self._vars["upload_folder"].get().strip(),
            "upload_channel": ch,
            "custom_domain": self._vars["custom_domain"].get().strip(),
            "md_format": md_fmt,
            "available_channels": self._available_channels if self._verified else [],
        }
        if not data["base_url"]:
            self._msg.configure(text="请填写图床地址（例如 https://img.example.com）。", fg=FG_ERR)
            return
        try:
            cfg = nq_extract.save_imgbed_config(data)
            if self.on_saved:
                self.on_saved(cfg)
            self.destroy()
        except Exception as e:
            self._msg.configure(text=f"保存失败：{e}", fg=FG_ERR)


class NQApp:
    def __init__(self):
        _set_app_dpi()
        self.root = tk.Tk()
        self.root.title("NodeQuality 报告生成器")
        self.root.configure(bg=BG_ROOT)
        self.root.minsize(640, 490)
        self.root.geometry("700x540")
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

        # 居中显示 + 启用 Windows 暗色标题栏
        self.root.update_idletasks()
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        ww, wh = self.root.winfo_width(), self.root.winfo_height()
        self.root.geometry(f"+{(sw - ww) // 2}+{(sh - wh) // 2}")
        _enable_dpi_and_dark_titlebar(self.root)

        self._append_log("欢迎使用 NodeQuality 报告生成器。粘贴测试链接或 Token，点击「生成并打开报告」即可。", "muted")

    def _build_ui(self):
        outer = tk.Frame(self.root, bg=BG_ROOT, padx=24, pady=20)
        outer.pack(fill="both", expand=True)

        # ---- 顶部 Header ----
        header = tk.Frame(outer, bg=BG_ROOT)
        header.pack(fill="x", pady=(0, 16))

        if self._logo_img:
            tk.Label(header, image=self._logo_img, bg=BG_ROOT).pack(side="left", padx=(0, 12))

        title_box = tk.Frame(header, bg=BG_ROOT)
        title_box.pack(side="left", fill="x", expand=True)
        tk.Label(title_box, text="NodeQuality 报告生成器", font=FONT_TITLE, bg=BG_ROOT, fg=FG_MAIN, anchor="w").pack(fill="x")
        tk.Label(
            title_box, text="逐字符还原测评报告 · 导出高清 PNG · 一键上传图床复制 Markdown",
            font=FONT_SUB, bg=BG_ROOT, fg=FG_SUB, anchor="w"
        ).pack(fill="x", pady=(2, 0))

        self._pill = tk.Label(
            header, text="● 就绪", font=("Microsoft YaHei UI", 9, "bold"),
            bg="#1b2a17", fg=FG_OK, padx=10, pady=4
        )
        self._pill.pack(side="right", anchor="center")

        # ---- 链接输入卡片 ----
        card_in = tk.Frame(outer, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1, padx=18, pady=16)
        card_in.pack(fill="x", pady=(0, 14))

        tk.Label(
            card_in, text="报告链接或 Token", font=FONT_UI_BOLD,
            bg=BG_CARD, fg=FG_MAIN, anchor="w"
        ).pack(fill="x", pady=(0, 8))

        in_row = tk.Frame(card_in, bg=BG_CARD)
        in_row.pack(fill="x")

        self._link_var = tk.StringVar()
        self._entry = tk.Entry(
            in_row, textvariable=self._link_var, font=("Consolas", 10),
            bg=BG_INPUT, fg=FG_MAIN, insertbackground=ACCENT, relief="flat",
            highlightbackground=BORDER, highlightcolor=ACCENT, highlightthickness=1
        )
        self._entry.pack(side="left", fill="x", expand=True, ipady=8, padx=(0, 8))
        self._entry.bind("<Return>", lambda _e: self._start_generate())
        self._entry.focus_set()

        HoverButton(in_row, text="粘贴", command=self._paste_clipboard, primary=False, font=FONT_SUB, padx=12, pady=8).pack(side="left", padx=(0, 6))
        HoverButton(in_row, text="清空", command=lambda: self._link_var.set(""), primary=False, font=FONT_SUB, padx=12, pady=8).pack(side="left")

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
            btn_row, text="⚙ 图床设置", command=self._open_settings,
            primary=False, font=FONT_UI, padx=16, pady=9
        ).pack(side="left", padx=(10, 0))

        # 轻量进度条（空闲时隐藏色条）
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
        tk.Label(log_head, text="运行状态", font=FONT_UI_BOLD, bg=BG_CARD, fg=FG_MAIN).pack(side="left")
        HoverButton(log_head, text="清空日志", command=self._clear_log, primary=False, font=("Microsoft YaHei UI", 8), padx=8, pady=3).pack(side="right")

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
        self._imgbed_lbl = tk.Label(foot, text="", font=FONT_SUB, bg=BG_ROOT, fg=FG_SUB, anchor="w")
        self._imgbed_lbl.pack(side="left")
        tk.Label(foot, text="纯内存预览 · 本地零临时文件残留", font=FONT_SUB, bg=BG_ROOT, fg=FG_MUTED, anchor="e").pack(side="right")

    def _set_pill(self, text, fg=FG_OK, bg="#1b2a17"):
        self._pill.configure(text=text, fg=fg, bg=bg)

    def _refresh_imgbed_badge(self):
        cfg = nq_extract.load_imgbed_config()
        base = cfg.get("base_url", "")
        if base:
            self._imgbed_lbl.configure(text=f"☁ 图床已就绪：{base}", fg=FG_OK)
        else:
            self._imgbed_lbl.configure(text="☁ 图床未配置（可点击「⚙ 图床设置」配置）", fg=FG_MUTED)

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
        self._append_log(f"已保存图床设置：{cfg.get('base_url', '')}", "ok")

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
