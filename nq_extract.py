# -*- coding: utf-8 -*-
"""NodeQuality 测试结果提取器（独立运行，无需浏览器）

用法:
    python nq_extract.py <NodeQuality链接或token>            # 生成 Markdown
    python nq_extract.py <链接或token> --html                 # 同时生成博客可用的 HTML

示例:
    python nq_extract.py https://nodequality.com/r/aUw4gsJ0KVEQ5Dk04HdCph0vYASioBdF
    python nq_extract.py aUw4gsJ0KVEQ5Dk04HdCph0vYASioBdF --html

原理: 调用 api.nodequality.com 的记录接口(带动态签名)，下载 base64 ZIP 原始数据，
     解包后从 JSON/日志重渲染为纯 Markdown 表格 —— 不使用 i.111666.best 图床。
"""
import atexit, base64, hashlib, http.server, io, json, os, re, shutil, socketserver, subprocess, sys, tempfile, threading, time, urllib.error, urllib.parse, urllib.request, uuid, zipfile

UA = "curl/8.9.1"          # Cloudflare 拦截浏览器 UA 与 python UA，仅放行 curl 形式
BASE = "https://api.nodequality.com"


# ---------------- 抓取 ----------------
def _curl(url, headers=None):
    """优先 urllib（打包成 exe 后无外部依赖），失败回退系统 curl。"""
    h = {"User-Agent": UA, "Accept": "*/*"}
    if headers:
        h.update(headers)
    try:
        req = urllib.request.Request(url, headers=h)
        return urllib.request.urlopen(req, timeout=30).read()
    except Exception:
        pass
    cmd = ["curl", "-sS", "--fail", url, "-H", "User-Agent: " + UA]
    for k, v in (headers or {}).items():
        cmd += ["-H", f"{k}: {v}"]
    p = subprocess.run(cmd, capture_output=True)
    if p.returncode != 0:
        raise RuntimeError(f"curl 失败: {p.stderr.decode(errors='replace').strip()}")
    return p.stdout


def fetch_record(token):
    """拉取记录 JSON（含动态签名）。"""
    info = json.loads(_curl(f"{BASE}/api/v1/ipinfo"))
    ip, ts = str(info["ip"]), str(info["ts"])
    url = f"{BASE}/api/v1/record/{token}"
    msg = "\n\n".join(["GET", url, UA, ip + ts, ""])   # 签名分隔符是双换行
    sig = hashlib.sha1(msg.encode("utf-8")).hexdigest()
    data = json.loads(_curl(url, {"x-dynamic-sign-v": sig, "x-dynamic-sign-t": ts}))
    if not data.get("success"):
        raise RuntimeError("接口返回失败: " + str(data.get("message", data))[:200])
    return data["data"]


def unpack(data, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    raw = base64.b64decode(data["result"])
    z = zipfile.ZipFile(io.BytesIO(raw))
    for n in z.namelist():
        open(os.path.join(out_dir, n), "wb").write(z.read(n))
    return sorted(z.namelist())


# ---------------- 工具 ----------------
def strip_ansi(s):
    s = re.sub(r'\x1b\[[0-9;]*[A-Za-z]', '', s)
    s = re.sub(r'\x1b\[?[0-9;]*m', '', s)
    return s.replace('\x1b', '')


def grab(text, label, flags=0):
    m = re.search(label + r"：\s*([^\n\r]+)", text, flags)
    return m.group(1).strip() if m else ""


def yesno(v):
    if v is True: return "是"
    if v is False: return "否"
    if isinstance(v, str) and v.strip(): return v.strip()
    return "无"


def code_block(text):
    """终端原始文本 -> 代码块（压缩连续空行，方便博客阅读）"""
    lines = [l.rstrip() for l in strip_ansi(text).replace('\r\n', '\n').replace('\r', '\n').split('\n')]
    out, blank = [], 0
    for l in lines:
        if l.strip() == "":
            blank += 1
            if blank > 1: continue
        else:
            blank = 0
        out.append(l)
    return "```\n" + "\n".join(out).strip("\n") + "\n```"


class R:
    """按文件存在情况渲染。"""
    def __init__(self, d, token):
        self.d, self.token = d, token
        self.lines = []
        self.header_log = self.log("header_info.log")
        self.files_present = []

    def log(self, name):
        p = os.path.join(self.d, name)
        return strip_ansi(open(p, encoding="utf-8", errors="replace").read()) if os.path.exists(p) else None

    def js(self, name):
        p = os.path.join(self.d, name)
        if not os.path.exists(p):
            return None
        raw = open(p, encoding="utf-8").read()
        # 双栈(v4+v6)测试的 json 是两份文档直接拼接，取第一份(v4)
        dec = json.JSONDecoder()
        obj, _end = dec.raw_decode(raw)
        return obj

    def A(self, s): self.lines.append(s)

    def has(self, name): return os.path.exists(os.path.join(self.d, name))

    def report_link(self, log_text):
        m = re.search(r'报告链接：\s*(\S+)', log_text or "")
        return m.group(1) if m else None


# ---------------- 渲染：基本信息 ----------------
def render_basic(r):
    hw_log = r.log("hardware_quality.log")
    hw = r.js("hardware_quality.json")
    basic_info_log = r.log("basic_info.log")
    yabs = r.js("yabs.json")
    if not (hw_log or basic_info_log):
        return
    r.A("## 💻 基本信息\n")
    if hw_log and hw:
        os_, cpu, mem, disk, bench = hw["OS"], hw["CPU"], hw["Memory"], hw["Disk"], hw["Benchmark"]
        topo, freq, cache, feat = cpu["topology"], cpu["frequency_mhz"], cpu["cache"], cpu["features"]
        sb = cpu.get("benchmarks", {}).get("sysbench", {})
        gb5 = cpu.get("benchmarks", {}).get("geekbench5", {})
        la, usr, prc, svc, tz = os_["load_average"], os_["users"], os_["processes"], os_["services"], os_["timezone"]
        mb = hw["Motherboard"]
        virt = os_.get("virtualization", {})
        r.A("**系统信息**\n")
        r.A("| 项目 | 内容 |"); r.A("| --- | --- |")
        r.A(f"| 虚拟化 | {'KVM 虚拟机' if virt.get('type') == 'kvm' else virt.get('kind','')} |")
        r.A(f"| 架构 | {os_.get('architecture','')} |")
        r.A(f"| 操作系统 / 内核 | {os_.get('name','')} / {os_.get('kernel','')} |")
        r.A(f"| 运行时间 | {grab(hw_log, r'运行时间') or '—'} |")
        r.A(f"| 负载 | {la.get('load_1','')}, {la.get('load_5','')}, {la.get('load_15','')} |")
        r.A(f"| 进程 / 服务 | {usr.get('online','')} 用户，{prc.get('total','')} 进程，{svc.get('running','')}/{svc.get('total','')} 活跃/总服务 |")
        r.A(f"| 区域设置 | {os_['locale'].get('language','')}, {os_['locale'].get('charset','')}, {tz.get('name','').strip()} {tz.get('abbr','')} {tz.get('offset','')} |")
        r.A("")
        r.A("**CPU 测评**\n")
        r.A("| 项目 | 内容 |"); r.A("| --- | --- |")
        r.A(f"| 型号 | {cpu.get('model','')}（步进{cpu.get('stepping','')}，{cpu.get('family','')}代，{cpu.get('op_mode','')}）|")
        r.A(f"| 核心 / 线程 | {topo.get('cores','')} 核心 / {topo.get('threads','')} 线程（{topo.get('sockets','')} 路）|")
        r.A(f"| 当前频率 | {freq.get('current','')} MHz，利用率 {cpu.get('usage_percent','')}% |")
        r.A(f"| 缓存 | L1d {cache.get('l1d','')} · L1i {cache.get('l1i','')} · L2 {cache.get('l2','')} · L3 {cache.get('l3','')} |")
        flags = " · ".join(f"{lbl} {'✔' if feat.get(k) else '✘'}" for k, lbl in
                           [("virtualization","VT-x/AMD-V"),("aes","AES-NI"),("avx2","AVX2"),("bmi","BMI1/2"),("ept","EPT/NPT")])
        r.A(f"| 指令集 | {flags} |")
        if sb: r.A(f"| Sysbench | 单线程 **{sb.get('single','')}** / 多线程 **{sb.get('multi','')}** |")
        if gb5 and gb5.get("single"):
            r.A(f"| Geekbench 5 | 单核 **{gb5.get('single','')}** / 多核 **{gb5.get('multi','')}**（[详细结果]({gb5.get('url','')})）|")
        r.A("")
        mbench, mem_sum = mem.get("benchmarks", {}), mem.get("summary", {})
        r.A("**内存测评**\n")
        r.A("| 项目 | 内容 |"); r.A("| --- | --- |")
        r.A(f"| 容量 | 总 {mem_sum.get('total','')}，已用 {mem_sum.get('used','')}（{mem_sum.get('used_percent','')}%），可用 {mem_sum.get('available','')}（{mem_sum.get('avail_percent','')}%）|")
        if mem.get("virtualization") is not None:
            bv = "✘" if not mem["virtualization"].get("balloon") else "✔"
            ks = "✘" if not mem["virtualization"].get("ksm") else "✔"
            r.A(f"| 超开指标 | {bv} 气球回收 · {ks} KSM 复用 |")
        if mbench:
            r.A(f"| Sysbench | 读取 {mbench.get('read_MBps','')} MB/s · 写入 {mbench.get('write_MBps','')} MB/s · 延迟 {mbench.get('latency_ns','')} ns |")
        r.A("")
        fio = disk.get("benchmarks", {}).get("fio", {})
        if fio:
            r.A("**硬盘测评**\n")
            r.A(f"- {grab(hw_log, r'硬盘').replace(',', '，') or '磁盘 FIO 测试'}")
            r.A(f"- 测试设备：{disk.get('test',{}).get('device','')}")
            r.A("")
            r.A("| Fio 测试项 | 读取 | 写入 |"); r.A("| --- | --- | --- |")
            def cell(d):
                if not d: return "—"
                mbps = d.get("bw", 0) / 1000.0
                iops = d.get("iops", 0)
                iops = f"{iops/1000:.1f}k" if iops >= 1000 else str(iops)
                return f"{mbps:.0f} MB/s · {iops} IOPS"
            rr, wr = fio.get("read", {}), fio.get("write", {})
            r.A(f"| SEQ1M / Q8 | {cell(rr.get('1M_q8'))} | {cell(wr.get('1M_q8'))} |")
            r.A(f"| SEQ1M / Q1 | {cell(rr.get('1M_q1'))} | {cell(wr.get('1M_q1'))} |")
            rr, wr = fio.get("randread", {}), fio.get("randwrite", {})
            r.A(f"| RND4K / Q1 | {cell(rr.get('4K_q1'))} | {cell(wr.get('4K_q1'))} |")
            r.A(f"| RND4K / Q32 | {cell(rr.get('4K_q32'))} | {cell(wr.get('4K_q32'))} |")
            r.A("")
        if bench:
            r.A("**HQ 硬件加权评分**\n")
            r.A("| 总分 | CPU | GPU | 内存 | 硬盘 |"); r.A("| --- | --- | --- | --- | --- |")
            def sc(v, p):
                if v is None: return "N/A"
                return f"{v}（{p}%）" if p is not None else str(v)
            r.A("| **" + str(bench.get("total")) + "**（" + str(bench.get("total_pct")) + "%）| " +
                " | ".join(sc(bench.get(k), bench.get(k + "_pct")) for k in ("cpu", "gpu", "memory", "disk")) + " |")
            r.A("")
    elif basic_info_log:
        r.A("(YABS 模式，终端原文)\n")
        r.A(code_block(basic_info_log))
        r.A("")
        if yabs:
            b = yabs.get("dd", [])
            if b:
                r.A("| 位置 | 读 (MB/s) | 写 (MB/s) | 总 (MB/s) |"); r.A("| --- | --- | --- | --- |")
                for x in b:
                    r.A(f"| {x.get('location',{}).get('name','')} | {x.get('read_speed_str','')} | {x.get('write_speed_str','')} | {x.get('total_speed_str','')} |")
                r.A("")


# ---------------- 渲染：IP 质量 ----------------
def render_ip(r):
    ip_log, ipq = r.log("ip_quality.log"), r.js("ip_quality.json")
    if not ip_log:
        return
    r.A("## 🎬 IP 质量\n")
    info = ipq.get("Info", {})
    r.A("**基础信息（Maxmind 数据库）**\n")
    r.A("| 项目 | 内容 |"); r.A("| --- | --- |")
    r.A(f"| 自治系统号 | AS{info.get('ASN','')} |")
    r.A(f"| 组织 | {info.get('Organization','')} |")
    r.A(f"| 坐标 | {info.get('DMS','')} |")
    r.A(f"| 使用地 / 注册地 | {info.get('Region',{}).get('Name','')} [AS] / {info.get('RegisteredRegion',{}).get('Name','')} |")
    r.A(f"| 大洲 / 时区 | {info.get('Continent',{}).get('Name','')} / {info.get('TimeZone','')} |")
    r.A(f"| IP 类型 | {info.get('Type','')} |")
    r.A("")
    usage, company = ipq.get("Type", {}).get("Usage", {}), ipq.get("Type", {}).get("Company", {})
    r.A("**IP 类型属性**\n")
    r.A("| 数据库 | 使用类型 | 公司类型 |"); r.A("| --- | --- | --- |")
    for db in ["IPinfo", "ipregistry", "ipapi", "IP2LOCATION", "AbuseIPDB"]:
        if db in usage:
            r.A(f"| {db} | {usage.get(db,'—')} | {company.get(db,'—')} |")
    r.A("")
    r.A("**风险评分**\n")
    r.A("| 数据库 | 评分 | 风险等级 |"); r.A("| --- | --- | --- |")
    for row in ["IP2Location", "Scamalytics", "ipapi", "AbuseIPDB", "IPQS"]:
        val = grab(ip_log, r"^\s*" + re.escape(row), flags=re.MULTILINE)
        m = re.match(r'([\d.]+%?)\s*\|(.+)', val) if val else None
        if m: r.A(f"| {row} | {m.group(1)} | {m.group(2).strip()} |")
    r.A("")
    fac = ipq.get("Factor", {})
    DB_COLS = [("IP2LOCATION","IP2Location"),("ipapi","ipapi"),("ipregistry","ipregistry"),("IPQS","IPQS"),
               ("SCAMALYTICS","Scamalytics"),("ipdata","ipdata"),("IPinfo","IPinfo"),("DBIP","DB-IP")]
    r.A("**风险因子**（各数据库判定）\n")
    r.A("| 因子 | " + " | ".join(c for _, c in DB_COLS) + " |")
    r.A("| --- | " + " | ".join(["---"] * len(DB_COLS)) + " |")
    for key, label in [("CountryCode","地区"),("Proxy","代理"),("Tor","Tor"),("VPN","VPN"),
                       ("Server","服务器"),("Abuser","滥用"),("Robot","机器人")]:
        rowd = fac.get(key, {})
        cells = []
        for k, _ in DB_COLS:
            v = rowd.get(k)
            if key == "CountryCode":
                cells.append(f"[{v}]" if v and v != "null" else "无")
            else:
                cells.append(yesno(v))
        r.A(f"| {label} | " + " | ".join(cells) + " |")
    r.A("")
    media = ipq.get("Media", {})
    if media:
        r.A("**流媒体及 AI 服务解锁**\n")
        r.A("| 服务商 | 状态 | 地区 | 方式 |"); r.A("| --- | --- | --- | --- |")
        for k, label in [("TikTok","TikTok"),("DisneyPlus","Disney+"),("Netflix","Netflix"),("Youtube","YouTube"),
                         ("AmazonPrimeVideo","AmazonPV"),("Reddit","Reddit"),("ChatGPT","ChatGPT")]:
            m = media.get(k, {})
            region = strip_ansi(str(m.get("Region",""))).strip()
            r.A(f"| {label} | {m.get('Status','—')} | {'[' + region + ']' if region else '—'} | {m.get('Type') or '—'} |")
        r.A("")
    mail = ipq.get("Mail", {})
    if mail:
        dbl = mail.get("DNSBlacklist", {})
        r.A("**邮局连通性及黑名单**\n")
        r.A(f"- 本地 25 端口出站：{'阻断' if not mail.get('Port25', False) else '开放'}（{grab(ip_log, r'通信')}）")
        r.A(f"- IP 黑名单数据库：有效 {dbl.get('Total')} · 正常 {dbl.get('Clean')} · 已标记 {dbl.get('Marked')} · **黑名单 {dbl.get('Blacklisted')}**")
        r.A("")


# ---------------- 渲染：网络质量 ----------------
def render_net(r):
    net_log = r.log("net_quality.log")
    if net_log:
        r.A("## 🌐 网络质量\n")
        r.A("(测速终端原文，路由明细见下一节)\n")
        r.A(code_block(re.sub(r'五、三网回程路由.*?(?=={10,})', '', net_log, flags=re.S)))
        r.A("")


# ---------------- 渲染：回程路由 ----------------
def render_route(r):
    net_log = r.log("backroute_trace.log")
    if not net_log:
        return
    hop_re = re.compile(r'^\s*(\d+(?:-\d+)?)\s+([\d.]+)ms\s+(\S+)(?:\s+(AS\d+))?(?:\s+\[([^\]]+)\])?\s+(\*)?\s*(.*?)\s*$')
    head_re = re.compile(r'^\s{2}(\S+)\s+(\S+)\s+(\S+)\s*->\s*(\S+)\s*$')
    geo_re = re.compile(r'地理路径：(.+?)\s{2,}自治系统路径：(.+)$')
    routes, cur = [], None
    for raw in net_log.splitlines():
        m = head_re.match(raw)
        if m and "路径" not in raw:
            cur = {"city": m.group(1), "carrier": m.group(2), "mode": m.group(3), "line": m.group(4),
                   "geo": "", "aspath": "", "hops": []}
            routes.append(cur); continue
        if "地理路径" in raw and cur:
            g = geo_re.search(raw)
            if g: cur["geo"], cur["aspath"] = g.group(1).strip(), g.group(2).strip()
            continue
        m = hop_re.match(raw)
        if m and cur:
            cur["hops"].append({"hop": m.group(1), "ms": m.group(2), "ip": m.group(3), "as": m.group(4) or "",
                                "tag": m.group(5) or "", "star": "*" if m.group(6) else "",
                                "loc": re.sub(r'\s+', ' ', m.group(7) or "").strip()})
    if not routes:
        return
    r.A("## 📍 三网回程路由（NextTrace）\n")
    for rt in routes:
        r.A(f"### {rt['city']} {rt['carrier']}（{rt['mode']} → {rt['line']}）\n")
        r.A(f"> 地理路径：{rt['geo']}　|　AS 路径：{rt['aspath']}\n")
        r.A("| 跳数 | 延迟 | 节点 IP | AS / 骨干标签 | 位置 |")
        r.A("| --- | --- | --- | --- | --- |")
        for h in rt["hops"]:
            ascell = " ".join(x for x in [h["as"], f"[{h['tag']}]" if h["tag"] else ""] if x) or "—"
            loc = (h["star"] + " " if h["star"] else "") + h["loc"]
            r.A(f"| {h['hop']} | {h['ms']} ms | `{h['ip']}` | {ascell} | {loc} |")
        r.A("")


# ---------------- 主流程 ----------------
def render_markdown(data, unpack_dir, include_official=True):
    token = data.get("token", "")
    r = R(unpack_dir, token)
    report_time = grab(r.header_log, r"报告时间").split("脚本版本")[0].strip() if r.header_log else ""
    ip_masked = ""
    for name in ("hardware_quality.log", "ip_quality.log", "net_quality.log"):
        t = r.log(name)
        if t:
            m = re.search(r'报告[：:]\s*([\d.]+(?:\.\*)*)', t) or re.search(r'([\d.]+\*{2,}[\d.*]*)', t)
            if m: ip_masked = m.group(1); break
    r.A("# 📊 NodeQuality 测试报告\n")
    r.A(f"> **节点 IP**：{ip_masked or '—'}　|　**测试时间**：{report_time}　|　**[NodeQuality 原始报告](https://nodequality.com/r/{token})**\n")
    r.A("> 由 NodeQuality 原始数据重渲染为纯 Markdown 表格，无图床依赖，可直接粘贴。\n")
    n_basic = len(r.lines)
    render_basic(r)
    if len(r.lines) == n_basic: r.A("## 💻 基本信息\n\n> 本次测试未包含硬件信息。\n")
    n_ip = len(r.lines)
    render_ip(r)
    if len(r.lines) == n_ip: r.A("## 🎬 IP 质量\n\n> 本次测试未包含 IP 质量检测。\n")
    n_net = len(r.lines)
    render_net(r)
    if len(r.lines) == n_net: r.A("## 🌐 网络质量\n\n> 本次测试未包含网络测速。\n")
    n_rt = len(r.lines)
    render_route(r)
    if len(r.lines) == n_rt: r.A("## 📍 回程路由\n\n> 本次测试未包含回程路由。\n")
    # 官方报告图（各 log 尾部的 Report.Check.Place 链接）
    official = []
    for name, cap in [("hardware_quality.log", "硬件"), ("ip_quality.log", "IP"), ("net_quality.log", "网络"), ("backroute_trace.log", "网络")]:
        u = r.report_link(r.log(name))
        if u and u not in [x[1] for x in official]:
            official.append((cap, u))
    if include_official and official:
        r.A("## 🖼 官方 SVG 报告图（可选，如失效可直接删除本节）\n")
        for cap, u in official:
            r.A(f"- [{cap}质量报告 SVG]({u})")
        r.A("")
    r.A("---")
    r.A(f"*数据来源：[NodeQuality](https://nodequality.com/r/{token}) · 重渲染生成*")
    return "\n".join(r.lines), official


CSS = """
:root { color-scheme: light dark;
  --fg: light-dark(#24292f, #e6edf3); --muted: light-dark(#6e7781, #9ea7b3);
  --border: light-dark(#d8dee4, #30363d); --blue: light-dark(#0969da, #58a6ff);
  --th-bg: light-dark(#f6f8fa, #161b22); --row-alt: light-dark(#fafbfc, #10161d);
  --code-bg: light-dark(#f6f8fa, #161b22); --page-bg: light-dark(#ffffff, #0d1117); }
body { font-family: -apple-system, 'Segoe UI', 'Microsoft YaHei', sans-serif; color: var(--fg);
  background: var(--page-bg); max-width: 960px; margin: 0 auto; padding: 28px 20px; line-height: 1.6; }
h1,h2,h3 { font-weight: 600; } h1 { font-size: 26px; border-bottom: 2px solid var(--border); padding-bottom: .4em; } h2 { font-size: 20px; border-bottom: 1px solid var(--border); padding-bottom: .3em; margin-top: 2em; }
table { border-collapse: collapse; width: 100%; font-size: 14px; margin: .8em 0; }
th, td { border: 1px solid var(--border); padding: 6px 10px; text-align: left; }
th { background: var(--th-bg); } tr:nth-child(even) td { background: var(--row-alt); }
code { background: var(--code-bg); padding: 1px 5px; border-radius: 4px; font-size: 92%; }
pre { background: var(--code-bg); padding: 12px; border-radius: 8px; overflow-x: auto; } pre code { background: none; padding: 0; }
blockquote { border-left: 4px solid var(--border); margin: 1em 0; padding: .2em 1em; color: var(--muted); }
a { color: var(--blue); text-decoration: none; } img { max-width: 100%; }
.mut { color: var(--muted); }
"""

def md_to_html(md_text):
    """轻量 md->html（标题/表格/引用/代码块/加粗/链接/图片），够报告用。"""
    out, i = [], 0
    lines = md_text.split("\n")
    while i < len(lines):
        l = lines[i]
        if l.startswith("```"):
            j = i + 1
            while j < len(lines) and not lines[j].startswith("```"): j += 1
            out.append("<pre><code>" + "\n".join(lines[i+1:j]).replace("&", "&amp;").replace("<", "&lt;") + "</code></pre>")
            i = j + 1; continue
        if l.startswith("|"):
            tbl = []
            while i < len(lines) and lines[i].startswith("|"):
                tbl.append(lines[i]); i += 1
            rows = [[c.strip() for c in t.strip("|").split("|")] for t in tbl if not re.match(r'^\|[\s:|-]+\|$', t)]
            if rows:
                out.append("<table><thead><tr>" + "".join(f"<th>{c}</th>" for c in rows[0]) + "</tr></thead><tbody>")
                for row in rows[1:]:
                    out.append("<tr>" + "".join(f"<td>{c}</td>" for c in row) + "</tr>")
                out.append("</tbody></table>")
            continue
        m = re.match(r'^(#{1,4})\s+(.*)', l)
        if m:
            lvl = len(m.group(1))
            out.append(f"<h{lvl}>{inline(m.group(2))}</h{lvl}>"); i += 1; continue
        if l.startswith(">"):
            out.append(f"<blockquote>{inline(l.lstrip('> '))}</blockquote>"); i += 1; continue
        if l.startswith("- "):
            items = []
            while i < len(lines) and lines[i].startswith("- "):
                items.append(f"<li>{inline(lines[i][2:])}</li>"); i += 1
            out.append("<ul>" + "".join(items) + "</ul>"); continue
        if l.strip():
            out.append(f"<p>{inline(l)}</p>")
        i += 1
    return "\n".join(out)

def inline(s):
    s = s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    s = re.sub(r'!\[([^\]]*)\]\(([^)]+)\)', r'<img src="\2" alt="\1">', s)
    s = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', r'<a href="\2">\1</a>', s)
    s = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', s)
    s = re.sub(r'`([^`]+)`', r'<code>\1</code>', s)
    s = re.sub(r'^\*(.+)\*$', r'<em>\1</em>', s)
    return s


def parse_token(text):
    """从粘贴的任意内容里提取 token，失败给友好提示。"""
    s = str(text).strip().strip('"').strip("'").strip()
    m = re.search(r'/r/([A-Za-z0-9]+)', s)
    if m:
        return m.group(1)
    if re.fullmatch(r'[A-Za-z0-9]{6,}', s):
        return s
    raise ValueError("链接好像不对哦～需要形如 https://nodequality.com/r/xxxxx 的链接，或直接粘贴 xxxxx 那串代号。")


_TEMP_FILES = set()
_TEMP_LOCK = threading.Lock()
_CLEANUP_REGISTERED = False

NODEIMAGE_API_BASE = "https://api.nodeimage.com"

DEFAULT_PROFILE = {
    "id": "p1",
    "name": "",
    "provider": "cf_imgbed",
    "base_url": "",
    "api_token": "",
    "auth_code": "",
    "upload_folder": "",
    "upload_channel": "",
    "custom_domain": "",
    "nodeimage_api_key": "",
    "available_channels": [],
}


def _app_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def _imgbed_config_path():
    return os.path.join(_app_dir(), "imgbed_config.json")


def _normalize_url_origin(u):
    u = str(u or "").strip().rstrip("/")
    if u and not re.match(r"^https?://", u, re.I):
        u = "https://" + u
    return u


def _normalize_md_format(val):
    return "tabs" if val in ("details", "tabs") else "heading"


def _normalize_provider(val):
    return "nodeimage" if val == "nodeimage" else "cf_imgbed"


def _default_profile_name(prof):
    if prof.get("provider") == "nodeimage":
        return "NodeImage"
    base = prof.get("base_url", "")
    if base:
        host = urllib.parse.urlsplit(base).netloc
        return host or "CloudFlare-ImgBed"
    return "默认图床"


def _normalize_profile(raw, fallback_id="p1"):
    p = dict(DEFAULT_PROFILE)
    p["available_channels"] = []
    if isinstance(raw, dict):
        for k in DEFAULT_PROFILE:
            if k == "available_channels":
                v = raw.get(k)
                if isinstance(v, list):
                    p[k] = [str(x).strip() for x in v if str(x).strip()]
            elif k in raw and raw[k] is not None:
                p[k] = str(raw[k]).strip()
    p["id"] = str(p.get("id") or fallback_id).strip() or fallback_id
    p["provider"] = _normalize_provider(p.get("provider"))
    p["base_url"] = _normalize_url_origin(p.get("base_url", ""))
    p["custom_domain"] = _normalize_url_origin(p.get("custom_domain", ""))
    if not p["name"]:
        p["name"] = _default_profile_name(p)
    return p


def is_imgbed_configured(cfg):
    if not isinstance(cfg, dict):
        return False
    if _normalize_provider(cfg.get("provider")) == "nodeimage":
        return bool(str(cfg.get("nodeimage_api_key", "")).strip())
    return bool(str(cfg.get("base_url", "")).strip())


def _flatten_config(profiles, active_id, md_format):
    active = next((p for p in profiles if p["id"] == active_id), profiles[0])
    out = {
        "active_profile": active["id"],
        "active_profile_name": active["name"],
        "md_format": md_format,
        "profiles": [dict(p, available_channels=list(p["available_channels"])) for p in profiles],
    }
    for k in ("provider", "base_url", "api_token", "auth_code", "upload_folder",
              "upload_channel", "custom_domain", "nodeimage_api_key"):
        out[k] = active[k]
    out["available_channels"] = list(active["available_channels"])
    return out


def load_imgbed_config():
    p = _imgbed_config_path()
    raw = None
    if os.path.exists(p):
        try:
            raw = json.loads(open(p, "r", encoding="utf-8").read())
        except Exception:
            raw = None

    profiles = []
    active_id = ""
    md_format = "heading"

    if isinstance(raw, dict) and isinstance(raw.get("profiles"), list) and raw["profiles"]:
        seen = set()
        for idx, item in enumerate(raw["profiles"], 1):
            prof = _normalize_profile(item, fallback_id=f"p{idx}")
            while prof["id"] in seen:
                prof["id"] = f"{prof['id']}_{idx}"
            seen.add(prof["id"])
            profiles.append(prof)
        active_id = str(raw.get("active_profile") or "").strip()
        md_format = _normalize_md_format(raw.get("md_format"))
    elif isinstance(raw, dict):
        md_format = _normalize_md_format(raw.get("md_format"))
        has_cf = bool(str(raw.get("base_url") or "").strip())
        has_ni = bool(str(raw.get("nodeimage_api_key") or "").strip())
        legacy_prov = _normalize_provider(raw.get("provider"))
        if has_cf or (legacy_prov == "cf_imgbed" and not has_ni):
            cf_raw = dict(raw)
            cf_raw["provider"] = "cf_imgbed"
            cf_raw["id"] = "cf1"
            cf_raw["name"] = ""
            profiles.append(_normalize_profile(cf_raw, fallback_id="cf1"))
        if has_ni or legacy_prov == "nodeimage":
            ni_raw = dict(raw)
            ni_raw["provider"] = "nodeimage"
            ni_raw["id"] = "ni1"
            ni_raw["name"] = "NodeImage"
            profiles.append(_normalize_profile(ni_raw, fallback_id="ni1"))
        active_id = "ni1" if legacy_prov == "nodeimage" else profiles[0]["id"]

    if not profiles:
        profiles = [_normalize_profile({}, fallback_id="p1")]
        active_id = "p1"

    return _flatten_config(profiles, active_id, md_format)


def save_imgbed_config(data):
    cur = load_imgbed_config()
    md_format = _normalize_md_format(data.get("md_format") if isinstance(data, dict) and "md_format" in data else cur["md_format"])

    if isinstance(data, dict) and isinstance(data.get("profiles"), list) and data["profiles"]:
        profiles = []
        seen = set()
        for idx, item in enumerate(data["profiles"], 1):
            prof = _normalize_profile(item, fallback_id=f"p{idx}")
            while prof["id"] in seen:
                prof["id"] = f"{prof['id']}_{idx}"
            seen.add(prof["id"])
            profiles.append(prof)
        active_id = str(data.get("active_profile") or cur["active_profile"]).strip()
        if not any(p["id"] == active_id for p in profiles):
            active_id = profiles[0]["id"]
    else:
        profiles = [dict(p, available_channels=list(p["available_channels"])) for p in cur["profiles"]]
        active_id = str((data.get("active_profile") if isinstance(data, dict) else "") or cur["active_profile"]).strip()
        target_idx = next((i for i, p in enumerate(profiles) if p["id"] == active_id), 0)
        if isinstance(data, dict):
            merged = dict(profiles[target_idx])
            for k in DEFAULT_PROFILE:
                if k in data and data[k] is not None:
                    merged[k] = data[k]
            # 若原先是默认名，更新为新地址/类型对应的友好名称
            if merged.get("name") in ("默认图床", "CloudFlare-ImgBed", "NodeImage", ""):
                merged["name"] = ""
            profiles[target_idx] = _normalize_profile(merged, fallback_id=profiles[target_idx]["id"])
        active_id = profiles[target_idx]["id"]

    to_write = {
        "active_profile": active_id,
        "md_format": md_format,
        "profiles": profiles,
    }
    with open(_imgbed_config_path(), "w", encoding="utf-8") as f:
        json.dump(to_write, f, ensure_ascii=False, indent=2)
    return _flatten_config(profiles, active_id, md_format)


def _http_get_json(url, headers=None, timeout=20):
    """GET 请求并解析 JSON，urllib 被 Cloudflare 拦截时自动回退系统 curl。"""
    h = {"User-Agent": UA, "Accept": "application/json, */*"}
    if headers:
        h.update(headers)
    raw = None
    last_err = None
    try:
        req = urllib.request.Request(url, headers=h, method="GET")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
    except urllib.error.HTTPError as e:
        err_body = ""
        try:
            err_body = e.read().decode("utf-8", errors="replace")[:240]
        except Exception:
            pass
        if e.code == 401:
            raise PermissionError("鉴权失败（HTTP 401），请检查 API Token 或上传密码 authCode。")
        if e.code == 404:
            raise FileNotFoundError("HTTP 404")
        last_err = f"HTTP {e.code}: {err_body or e.reason}"
        if e.code not in (403, 520, 521, 522, 525):
            raise RuntimeError(last_err)
    except Exception as e:
        last_err = str(e)

    if raw is None:
        cmd = ["curl", "-sS", "-w", "\n%{http_code}", url, "-H", f"User-Agent: {UA}", "-H", "Accept: application/json, */*"]
        for k, v in (headers or {}).items():
            cmd += ["-H", f"{k}: {v}"]
        p = subprocess.run(cmd, capture_output=True, timeout=timeout)
        if p.returncode != 0:
            raise RuntimeError(last_err or p.stderr.decode("utf-8", errors="replace").strip()[:200])
        out = p.stdout.rsplit(b"\n", 1)
        body_b = out[0] if len(out) == 2 else p.stdout
        code_s = out[1].decode("ascii", errors="ignore").strip() if len(out) == 2 else ""
        if code_s == "401":
            raise PermissionError("鉴权失败（HTTP 401），请检查 API Token 或上传密码 authCode。")
        if code_s == "404":
            raise FileNotFoundError("HTTP 404")
        if code_s and not code_s.startswith("2"):
            raise RuntimeError(f"HTTP {code_s}: {body_b.decode('utf-8', errors='replace')[:200]}")
        raw = body_b

    text = raw.decode("utf-8", errors="replace").strip()
    try:
        return json.loads(text)
    except Exception:
        raise RuntimeError(f"接口返回的不是有效 JSON：{text[:160]}")


def test_nodeimage_connection(api_key, api_base=NODEIMAGE_API_BASE):
    """测试 NodeImage (nodeimage.com) API Key 连通性与有效性。"""
    key = str(api_key or "").strip()
    if not key:
        raise ValueError("请先填写 NodeImage API Key。")
    base = _normalize_url_origin(api_base or NODEIMAGE_API_BASE)
    try:
        _http_get_json(f"{base}/api/v1/list", headers={"X-API-Key": key})
    except PermissionError:
        raise PermissionError("NodeImage API Key 无效或已失效（HTTP 401）。")
    return {
        "ok": True,
        "provider": "nodeimage",
        "channels": [],
        "message": "NodeImage 连接成功，API Key 验证通过",
    }


def test_imgbed_connection(base_url="", api_token="", auth_code="",
                           provider="cf_imgbed", nodeimage_api_key="",
                           nodeimage_api_base=NODEIMAGE_API_BASE):
    """测试图床连通性与鉴权（支持 CloudFlare-ImgBed 与 NodeImage）。"""
    if _normalize_provider(provider) == "nodeimage":
        return test_nodeimage_connection(nodeimage_api_key, api_base=nodeimage_api_base)

    base = _normalize_url_origin(base_url)
    if not base:
        raise ValueError("请先填写图床地址（例如 https://img.example.com）。")
    headers = {}
    if api_token and str(api_token).strip():
        headers["Authorization"] = f"Bearer {str(api_token).strip()}"
    q = f"?{urllib.parse.urlencode({'authCode': str(auth_code).strip()})}" if (auth_code and str(auth_code).strip()) else ""

    try:
        data = _http_get_json(f"{base}/api/channels{q}", headers=headers)
        channels = []
        if isinstance(data, dict):
            for key, items in data.items():
                if isinstance(items, list) and len(items) > 0:
                    channels.append(str(key))
        return {
            "ok": True,
            "provider": "cf_imgbed",
            "channels": channels,
            "legacy": False,
            "message": (
                f"连接成功，检测到 {len(channels)} 个可用渠道：{', '.join(channels)}"
                if channels else "连接成功，但未检测到已启用的具体渠道（可使用后台默认渠道）"
            ),
        }
    except FileNotFoundError:
        # 兼容极老版本 CloudFlare-ImgBed（无 /api/channels 时探测 /api/userConfig）
        _http_get_json(f"{base}/api/userConfig", headers=headers)
        return {
            "ok": True,
            "provider": "cf_imgbed",
            "channels": [],
            "legacy": True,
            "message": "连接成功（该图床版本未提供渠道查询接口，将使用后台默认渠道）",
        }


def _extract_imgbed_src(payload):
    if isinstance(payload, list) and payload:
        return _extract_imgbed_src(payload[0])
    if isinstance(payload, dict):
        links = payload.get("links")
        if isinstance(links, dict):
            for k in ("direct", "url", "raw", "src"):
                v = links.get(k)
                if isinstance(v, str) and v.strip():
                    return v.strip()
            md = links.get("markdown")
            if isinstance(md, str):
                m = re.search(r"\((https?://[^)\s]+)\)", md)
                if m:
                    return m.group(1).strip()
        for k in ("src", "url", "link"):
            v = payload.get(k)
            if isinstance(v, str) and v.strip():
                return v.strip()
        data = payload.get("data")
        if isinstance(data, (dict, list)):
            return _extract_imgbed_src(data)
    return ""


def _safe_png_name(filename):
    safe_name = re.sub(r"[^A-Za-z0-9_.\-\u4e00-\u9fff]", "_", str(filename or "report.png"))
    if not safe_name.lower().endswith(".png"):
        safe_name += ".png"
    return safe_name


def _post_multipart_png(upload_url, png_bytes, safe_name, field_name="file", headers=None):
    """发送 multipart/form-data 上传 PNG 并解析 JSON，被 Cloudflare 拦截时自动回退系统 curl。"""
    base_headers = {"User-Agent": UA, "Accept": "application/json, */*"}
    if headers:
        base_headers.update(headers)

    boundary = "----NQBoundary" + uuid.uuid4().hex
    part_head = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="{field_name}"; filename="{safe_name}"\r\n'
        f"Content-Type: image/png\r\n\r\n"
    ).encode("utf-8")
    part_tail = f"\r\n--{boundary}--\r\n".encode("utf-8")
    body = part_head + png_bytes + part_tail

    resp_bytes = None
    last_err = None
    try:
        req_headers = dict(base_headers)
        req_headers["Content-Type"] = f"multipart/form-data; boundary={boundary}"
        req = urllib.request.Request(upload_url, data=body, headers=req_headers, method="POST")
        with urllib.request.urlopen(req, timeout=60) as resp:
            resp_bytes = resp.read()
    except urllib.error.HTTPError as e:
        err_body = ""
        try:
            err_body = e.read().decode("utf-8", errors="replace")[:300]
        except Exception:
            pass
        last_err = f"HTTP {e.code}: {err_body or e.reason}"
        if e.code not in (403, 520, 521, 522, 525):
            raise RuntimeError(f"图床上传失败（{last_err}）")
    except Exception as e:
        last_err = str(e)

    if resp_bytes is None:
        tmp_path = None
        try:
            with tempfile.NamedTemporaryFile(delete=False, suffix=".png") as tf:
                tf.write(png_bytes)
                tmp_path = tf.name
            cmd = ["curl", "-sS", "--fail-with-body", "-X", "POST", upload_url,
                   "-H", f"User-Agent: {UA}", "-H", "Accept: application/json, */*",
                   "-F", f"{field_name}=@{tmp_path};filename={safe_name};type=image/png"]
            for k, v in (headers or {}).items():
                cmd += ["-H", f"{k}: {v}"]
            p = subprocess.run(cmd, capture_output=True, timeout=60)
            if p.returncode != 0:
                msg = (p.stdout or p.stderr).decode("utf-8", errors="replace").strip()[:300]
                raise RuntimeError(f"图床上传失败（{msg or last_err}）")
            resp_bytes = p.stdout
        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except Exception:
                    pass

    raw_text = resp_bytes.decode("utf-8", errors="replace").strip()
    try:
        return json.loads(raw_text), raw_text
    except Exception:
        raise RuntimeError(f"图床返回非 JSON 响应：{raw_text[:200]}")


def upload_to_nodeimage(png_bytes, filename, cfg=None, api_base=None):
    """上传 PNG 到 NodeImage (https://www.nodeimage.com/) 的 /api/upload 接口，返回直链 URL。"""
    cfg = cfg or load_imgbed_config()
    api_key = str(cfg.get("nodeimage_api_key", "")).strip()
    if not api_key:
        raise ValueError("尚未配置 NodeImage API Key，请先点击「⚙ 图床设置」填写并保存。")
    base = _normalize_url_origin(api_base or NODEIMAGE_API_BASE)
    safe_name = _safe_png_name(filename)
    parsed, raw_text = _post_multipart_png(
        f"{base}/api/upload",
        png_bytes,
        safe_name,
        field_name="image",
        headers={"X-API-Key": api_key},
    )
    if isinstance(parsed, dict) and parsed.get("success") is False:
        err = parsed.get("error") or parsed.get("message") or raw_text[:200]
        raise RuntimeError(f"NodeImage 上传失败：{err}")
    src = _extract_imgbed_src(parsed)
    if not src:
        raise RuntimeError(f"NodeImage 返回中未找到图片链接：{raw_text[:200]}")
    if re.match(r"^https?://", src, re.I):
        return src
    return "https://cdn.nodeimage.com/" + src.lstrip("/")


def upload_to_imgbed(png_bytes, filename, cfg=None):
    """根据配置的图床类型上传 PNG（支持 CloudFlare-ImgBed 与 NodeImage），返回完整图片 URL。"""
    cfg = cfg or load_imgbed_config()
    if _normalize_provider(cfg.get("provider")) == "nodeimage":
        return upload_to_nodeimage(png_bytes, filename, cfg=cfg)

    base_url = _normalize_url_origin(cfg.get("base_url", ""))
    if not base_url:
        raise ValueError("尚未配置图床地址，请先点击「图床设置」填写 CloudFlare-ImgBed 域名。")
    safe_name = _safe_png_name(filename)

    params = [("returnFormat", "full")]
    if cfg.get("auth_code"):
        params.append(("authCode", cfg["auth_code"]))
    if cfg.get("upload_folder"):
        params.append(("uploadFolder", cfg["upload_folder"].strip("/")))
    if cfg.get("upload_channel"):
        params.append(("uploadChannel", cfg["upload_channel"]))
    upload_url = f"{base_url}/upload?{urllib.parse.urlencode(params)}"

    headers = {}
    if cfg.get("api_token"):
        headers["Authorization"] = f"Bearer {cfg['api_token']}"

    parsed, raw_text = _post_multipart_png(
        upload_url, png_bytes, safe_name, field_name="file", headers=headers
    )

    src = _extract_imgbed_src(parsed)
    if not src:
        raise RuntimeError(f"图床返回中未找到图片链接：{raw_text[:200]}")

    if re.match(r"^https?://", src, re.I):
        full_url = src
    else:
        full_url = base_url + ("/" + src.lstrip("/"))

    custom_domain = _normalize_url_origin(cfg.get("custom_domain", ""))
    if custom_domain:
        sp = urllib.parse.urlsplit(full_url)
        cp = urllib.parse.urlsplit(custom_domain)
        full_url = urllib.parse.urlunsplit((cp.scheme, cp.netloc, sp.path, sp.query, sp.fragment))

    return full_url


def _cleanup_all_temp(*_a):
    with _TEMP_LOCK:
        paths = list(_TEMP_FILES)
        _TEMP_FILES.clear()
    for p in paths:
        try:
            if os.path.exists(p):
                os.remove(p)
        except Exception:
            pass


def _ensure_cleanup_hooks():
    global _CLEANUP_REGISTERED
    if _CLEANUP_REGISTERED:
        return
    _CLEANUP_REGISTERED = True
    atexit.register(_cleanup_all_temp)
    if os.name == "nt":
        try:
            import ctypes
            HANDLER = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_uint)
            def _ctrl_handler(_evt):
                _cleanup_all_temp()
                return 0
            # 保活回调引用防止 GC
            _ensure_cleanup_hooks._cb = HANDLER(_ctrl_handler)
            ctypes.windll.kernel32.SetConsoleCtrlHandler(_ensure_cleanup_hooks._cb, 1)
        except Exception:
            pass


def serve_and_open(html_path=None, log_cb=None, html_content=None):
    """本地 HTTP 服务打开报告（支持纯内存 html_content 零落盘，或兼容旧的 html_path）：
    关闭浏览器标签页后自动释放并退出服务，硬盘零垃圾残留。

    工作原理：
      1. 随机端口起一个 http.server，向 HTML 注入心跳 + 告别 JS。
      2. 浏览器每 3 秒 GET /ping 保持心跳；关闭标签页时 pagehide/beforeunload 发送 sendBeacon POST /bye。
      3. 收到 /bye 后等待 1.5s 宽限期（兼容 F5 刷新），确认无新请求后停服并释放内存（若传了 html_path 则同步删除文件）。
      4. 兜底：页面打开后若心跳中断超过 15s，或从未打开超过 30 分钟，自动停服释放。
    """
    _emit = log_cb or print
    if html_path:
        _ensure_cleanup_hooks()
        with _TEMP_LOCK:
            _TEMP_FILES.add(html_path)

    with socketserver.TCPServer(("127.0.0.1", 0), socketserver.BaseRequestHandler) as _s:
        port = _s.server_address[1]

    state = {
        "opened": False,
        "last_active": time.monotonic(),
        "bye_at": None,
    }
    done_event = threading.Event()

    cleanup_js = (
        '\n<script>\n'
        '(function(){\n'
        f'  var _srv="http://127.0.0.1:{port}";\n'
        '  var _iv=setInterval(function(){fetch(_srv+"/ping",{cache:"no-store"}).catch(function(){});},3000);\n'
        '  var _sent=false;\n'
        '  function _bye(){\n'
        '    if(_sent)return; _sent=true;\n'
        '    clearInterval(_iv);\n'
        '    try{navigator.sendBeacon(_srv+"/bye","1");}catch(e){}\n'
        '  }\n'
        '  window.addEventListener("pagehide",_bye);\n'
        '  window.addEventListener("beforeunload",_bye);\n'
        '})();\n'
        '</script>'
    )
    if html_content is not None:
        _html = html_content
    else:
        with open(html_path, "r", encoding="utf-8") as _f:
            _html = _f.read()
    if "</body></html>" in _html:
        _html = _html.replace("</body></html>", cleanup_js + "</body></html>")
    else:
        _html += cleanup_js
    html_bytes = _html.encode("utf-8")
    if html_path and html_content is None:
        with open(html_path, "wb") as _f:
            _f.write(html_bytes)

    class _Handler(http.server.BaseHTTPRequestHandler):
        def _send_json(self, code, obj):
            raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            if self.path in ("/", "/index.html"):
                data = html_bytes
                state["opened"] = True
                state["last_active"] = time.monotonic()
                state["bye_at"] = None
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(data)
            elif self.path.startswith("/ping"):
                state["opened"] = True
                state["last_active"] = time.monotonic()
                state["bye_at"] = None
                self.send_response(204); self.end_headers()
            elif self.path.startswith("/api/config"):
                state["opened"] = True
                state["last_active"] = time.monotonic()
                state["bye_at"] = None
                cfg = load_imgbed_config()
                self._send_json(200, {"ok": True, "config": cfg, "configured": is_imgbed_configured(cfg)})
            else:
                self.send_response(404); self.end_headers()

        def do_POST(self):
            if self.path.startswith("/bye"):
                state["bye_at"] = time.monotonic()
                self.send_response(204); self.end_headers()
            elif self.path.startswith("/api/config"):
                state["opened"] = True
                state["last_active"] = time.monotonic()
                state["bye_at"] = None
                try:
                    n = int(self.headers.get("Content-Length", "0"))
                    body = self.rfile.read(n) if n > 0 else b"{}"
                    data = json.loads(body.decode("utf-8"))
                    cfg = save_imgbed_config(data)
                    self._send_json(200, {"ok": True, "config": cfg})
                except Exception as e:
                    self._send_json(400, {"ok": False, "error": str(e)})
            elif self.path.startswith("/api/upload"):
                state["opened"] = True
                state["last_active"] = time.monotonic()
                state["bye_at"] = None
                try:
                    n = int(self.headers.get("Content-Length", "0"))
                    if n <= 0:
                        raise ValueError("上传图片数据为空")
                    png_bytes = self.rfile.read(n)
                    fname = urllib.parse.unquote(self.headers.get("X-Filename", "report.png"))
                    url = upload_to_imgbed(png_bytes, fname)
                    state["last_active"] = time.monotonic()
                    self._send_json(200, {"ok": True, "url": url})
                except Exception as e:
                    state["last_active"] = time.monotonic()
                    self._send_json(500, {"ok": False, "error": str(e)})
            else:
                self.send_response(404); self.end_headers()

        def log_message(self, *_a):
            pass

    class _ThreadedTCPServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
        allow_reuse_address = True
        daemon_threads = True

    srv = _ThreadedTCPServer(("127.0.0.1", port), _Handler)

    def _serve_loop():
        srv.serve_forever()

    def _watchdog():
        start_ts = time.monotonic()
        while True:
            time.sleep(0.3)
            now = time.monotonic()
            # 1) 收到 /bye 且经过 1.5s 宽限期未刷新 -> 立即清理
            if state["bye_at"] is not None and (now - state["bye_at"]) >= 1.5:
                break
            # 2) 页面已打开过，但心跳中断超过 15s -> 清理
            if state["opened"] and (now - state["last_active"]) >= 15.0:
                break
            # 3) 从未打开且超过 30 分钟 -> 兜底清理
            if (now - start_ts) >= 1800.0:
                break
        srv.shutdown()
        srv.server_close()
        if html_path:
            with _TEMP_LOCK:
                _TEMP_FILES.discard(html_path)
            try:
                if os.path.exists(html_path):
                    os.remove(html_path)
                    fname = os.path.basename(html_path)
                    _emit(f"[清理] 已删除临时报告文件: {fname}")
            except Exception as e:
                _emit(f"[清理] 删除失败: {e}")
        else:
            _emit("[清理] 预览标签页已关闭，本地预览服务已释放。")
        done_event.set()

    threading.Thread(target=_serve_loop, daemon=True, name="nq-httpd").start()
    threading.Thread(target=_watchdog,  daemon=True, name="nq-watchdog").start()

    url = f"http://127.0.0.1:{port}/"
    _emit(f"浏览器预览: {url}")
    _emit("纯内存预览，不会在本地留下任何临时文件。")
    try:
        import webbrowser
        webbrowser.open(url)
    except Exception:
        pass
    return done_event


def run_one(link, want_html=True, open_result=False, log_cb=None):
    """处理一条链接：纯内存拉取 -> 解包 -> 渲染。
    - open_result=True（GUI/浏览器预览）：全程纯内存服务，硬盘零临时文件；
    - open_result=False 且 want_html=True（CLI 显式导出 --html）：将 HTML 写入磁盘。
    """
    _emit = log_cb or print
    token = parse_token(link)
    out_dir = _app_dir()
    _emit(f"[1/4] 正在拉取测试记录（{token}）...")
    try:
        data = fetch_record(token)
    except Exception as e:
        raise RuntimeError(f"拉取失败：{e}\n请检查网络；如果测试是很久以前做的，记录可能已被服务器清理。")
    _emit(f"节点: {data.get('location',{}).get('city','')} | ASN {data.get('asn')}")
    _emit("[2/4] 内存解包原始数据 ...")
    raw_zip = base64.b64decode(data["result"])
    zf = zipfile.ZipFile(io.BytesIO(raw_zip))
    files_map = {n: zf.read(n).decode("utf-8", errors="replace") for n in zf.namelist()}
    names = sorted(files_map.keys())
    _emit("数据段: " + ", ".join(names))
    _emit("[3/4] 渲染报告 ...")
    from nq_page import build_component, build_page, component_css
    logs = []
    basic = "hardware_quality.log" if "hardware_quality.log" in files_map else "basic_info.log"
    for fid, label, fname in [("basic_info", "💻 基本信息", basic),
                              ("ip_quality", "🎬 IP质量", "ip_quality.log"),
                              ("net_quality", "🌐 网络质量", "net_quality.log"),
                              ("backroute_trace", "📍 回程路由", "backroute_trace.log")]:
        if fname in files_map:
            logs.append((fid, label, files_map[fname]))
    if not logs:
        raise RuntimeError("报告数据为空（服务器返回的记录里没有任何检测段）")
    comp, warns, maxw = build_component(logs, token)
    if warns:
        _emit("未识别的转义序列(已按规格警告): " + str(warns))
    header_log = strip_ansi(files_map.get("header_info.log", ""))
    report_time = grab(header_log, r"报告时间").split("脚本版本")[0].strip() if header_log else ""
    ip_masked = ""
    for fname in ("hardware_quality.log", "ip_quality.log", "net_quality.log", "basic_info.log"):
        if fname in files_map:
            content = strip_ansi(files_map[fname])
            m = re.search(r"体检报告[：:]\s*([\d.]+\*[\d.*]*)", content)
            if m:
                ip_masked = m.group(1)
                break
    meta = (f'<p class="nq-meta" id="nq-meta">节点 IP：{ip_masked or "—"}　·　测试时间：{report_time or "—"}　·　'
            f'由 <a href="https://nodequality.com/r/{token}" target="_blank" rel="noreferrer">NodeQuality</a> 原始数据逐字符还原</p>')
    css = component_css()
    page = build_page(meta, comp, css, f"NodeQuality 测试报告 {token[:8]}")
    html_path = None
    if want_html and not open_result:
        html_path = os.path.join(out_dir, f"NodeQuality报告_{token[:8]}.html")
        open(html_path, "w", encoding="utf-8").write(page)
        _emit(f"已导出离线 HTML: {html_path}")
    _emit("[4/4] 完成 ✔")
    if open_result and not os.environ.get("_NQ_TEST_NO_OPEN"):
        serve_and_open.last_done = serve_and_open(html_path=None, log_cb=log_cb, html_content=page)
    return html_path


def interactive():
    print("=" * 50)
    print("   NodeQuality 测试报告生成器（菜鸟模式）")
    print("=" * 50)
    print("把 NodeQuality 测试链接粘贴到下面，按回车就行。")
    print("例如: https://nodequality.com/r/aUw4gsJ0KVEQ5Dk04HdCph0vYASioBdF")
    print("生成后会自动打开浏览器，关闭标签页后文件自动删除。\n")
    while True:
        try:
            link = input("请粘贴链接: ").strip().strip('"').strip("'")
            if not link:
                continue
            run_one(link, want_html=True, open_result=True)
            print("\n搞定！报告已在浏览器打开，关闭标签页文件将自动删除。")
        except Exception as e:
            print(f"\n✘ 出错了：{e}")
        choice = input("\n回车 = 继续提取下一条；输入 q 回车 = 退出：").strip().lower()
        if choice == "q":
            print("再见！")
            return


def main():
    # 管道/重定向输出时避免个别字符（✔ 等）触发编码崩溃
    for stream in (sys.stdout, sys.stderr):
        try:
            if stream and hasattr(stream, "reconfigure"):
                stream.reconfigure(errors="replace")
        except Exception:
            pass
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        if "--cli" not in sys.argv:
            try:
                import nq_gui
                nq_gui.launch()
                return
            except Exception:
                pass
        interactive()
        return
    want_html  = "--html"  in sys.argv
    open_result = "--open" in sys.argv
    try:
        serve_and_open.last_done = None
        html_path = run_one(args[0], want_html=want_html, open_result=open_result)
        if open_result and getattr(serve_and_open, "last_done", None) is not None:
            try:
                while not serve_and_open.last_done.wait(timeout=0.5):
                    pass
            except KeyboardInterrupt:
                pass
    except Exception as e:
        print(f"✘ {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
