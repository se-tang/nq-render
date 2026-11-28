/* NodeQuality 报告页 · 图片生成（canvas 逐 span 绘制，与页面渲染一致） */
(function () {
  var NL = String.fromCharCode(10);

  function token8() {
    var link = document.querySelector(".nq-link");
    var href = link ? link.getAttribute("href") : "";
    var seg = href.split("/r/")[1] || "";
    var m = seg.match(/[A-Za-z0-9]+/);
    return (m ? m[0] : "NQ").slice(0, 8);
  }
  function safeName(label) {
    return label.replace(/[^一-龥A-Za-z0-9]/g, "") || "report";
  }
  function downloadCanvas(canvas, fname) {
    canvas.toBlob(function (blob) {
      var a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = fname;
      document.body.appendChild(a);
      a.click();
      setTimeout(function () {
        document.body.removeChild(a);
        URL.revokeObjectURL(a.href);
      }, 800);
    }, "image/png");
  }
  function labelList() {
    return Array.prototype.map.call(
      document.querySelectorAll(".nq-tab"),
      function (l) { return l.textContent.trim(); }
    );
  }
  function visibleContentRight(panel, panelRect) {
    var right = panelRect.left;
    var walker = document.createTreeWalker(panel, NodeFilter.SHOW_TEXT, null, false);
    var node;
    while ((node = walker.nextNode())) {
      var text = node.nodeValue || "";
      var end = text.length;
      while (end > 0 && /\s/.test(text.charAt(end - 1))) end--;
      if (!end) continue;
      var range = document.createRange();
      range.setStart(node, 0);
      range.setEnd(node, end);
      right = Math.max(right, range.getBoundingClientRect().right);
    }
    var spans = panel.querySelectorAll("span");
    for (var i = 0; i < spans.length; i++) {
      var st = getComputedStyle(spans[i]);
      var underlined = (st.textDecorationLine || st.textDecoration || "").indexOf("underline") !== -1;
      var filled = st.backgroundColor && st.backgroundColor !== "rgba(0, 0, 0, 0)";
      if (underlined || filled) {
        right = Math.max(right, spans[i].getBoundingClientRect().right + 3);
      }
    }
    var ps = getComputedStyle(panel);
    var padLeft = parseFloat(ps.paddingLeft) || 0;
    var padRight = parseFloat(ps.paddingRight) || 0;
    return Math.max(1, Math.ceil(right - panelRect.left + padRight + 2), Math.ceil(padLeft + padRight + 2));
  }
  function captureOne(clone, panels, idx) {
    var panel = panels[idx];
    panel.style.display = "block";
    panel.style.position = "static";
    var preRect = panel.getBoundingClientRect();
    var W = visibleContentRight(panel, preRect);
    var H = Math.ceil(panel.scrollHeight) + 2;
    var scale = 2;
    var canvas = document.createElement("canvas");
    canvas.width = W * scale;
    canvas.height = H * scale;
    var ctx = canvas.getContext("2d");
    ctx.scale(scale, scale);
    ctx.fillStyle = getComputedStyle(panel).backgroundColor;
    ctx.fillRect(0, 0, W, H);
    var fontCache = {};
    function metrics(st) {
      var key = st.fontWeight + "|" + st.fontStyle + "|" + st.fontSize;
      if (!fontCache[key]) {
        ctx.font = st.fontStyle + " " + st.fontWeight + " " + st.fontSize + " " + st.fontFamily;
        var m = ctx.measureText("Mg");
        fontCache[key] = {
          asc: m.fontBoundingBoxAscent || parseFloat(st.fontSize) * 0.88,
          desc: m.fontBoundingBoxDescent || parseFloat(st.fontSize) * 0.12
        };
      }
      return fontCache[key];
    }
    var spans = panel.querySelectorAll("span");
    var items = [];
    for (var i = 0; i < spans.length; i++) {
      var sp = spans[i];
      var st = getComputedStyle(sp);
      var r = sp.getBoundingClientRect();
      var x = r.left - preRect.left + 1;
      var y = r.top - preRect.top + 1;
      var bg = (st.backgroundColor && st.backgroundColor !== "rgba(0, 0, 0, 0)") ? st.backgroundColor : "";
      var font = st.fontStyle + " " + st.fontWeight + " " + st.fontSize + " " + st.fontFamily;
      var txt = sp.textContent || "";
      items.push({
        sp: sp, st: st, r: r, x: x, y: y, bg: bg, font: font, txt: txt,
        hasInk: /\S/.test(txt)
      });
    }
    function hasAdjacentDiffBg(idx, dir) {
      var cur = items[idx];
      var nb = items[idx + dir];
      if (!nb || !nb.bg || nb.bg === cur.bg) return false;
      if (Math.abs(nb.y - cur.y) > 2) return false;
      var gap = dir < 0 ? (cur.x - (nb.x + nb.r.width)) : (nb.x - (cur.x + cur.r.width));
      return gap < 2;
    }
    for (var i = 0; i < items.length; i++) {
      var it = items[i];
      ctx.font = it.font;
      var m = it.hasInk ? ctx.measureText(it.txt) : null;
      var leftInk = m ? Math.max(0, m.actualBoundingBoxLeft || 0) : 0;
      var rightInk = m ? Math.max(it.r.width, m.width || 0, m.actualBoundingBoxRight || 0) : it.r.width;
      it.leftInk = leftInk;
      it.rightInk = rightInk;
      if (!it.bg) continue;
      var bx = it.x;
      var rightEdge = it.x + it.r.width;
      if (it.hasInk) {
        if (!hasAdjacentDiffBg(i, -1)) {
          bx = Math.max(0, it.x - leftInk);
        }
        if (!hasAdjacentDiffBg(i, 1)) {
          rightEdge = Math.max(rightEdge, it.x + rightInk);
        }
      }
      bx = Math.floor(bx);
      var bw = Math.ceil(rightEdge - bx);
      ctx.fillStyle = it.bg;
      ctx.fillRect(bx, it.y, bw, Math.ceil(it.r.height));
    }
    for (var i = 0; i < items.length; i++) {
      var it = items[i];
      var met = metrics(it.st);
      ctx.font = it.font;
      ctx.textBaseline = "alphabetic";
      var baseline = it.y + (it.r.height - met.asc - met.desc) / 2 + met.asc;
      ctx.fillStyle = it.st.color;
      ctx.fillText(it.txt, it.x, baseline);
      if (it.sp.classList.contains("a-ul")) {
        var ulX = it.x - Math.ceil(it.leftInk);
        var ulW = Math.ceil(it.rightInk) + Math.ceil(it.leftInk);
        ctx.fillRect(ulX, baseline + 1.6, ulW, 1.3);
      }
    }
    return canvas;
  }
  function makeStage() {
    var stage = document.createElement("div");
    stage.style.cssText = "position:fixed;left:-30000px;top:0;width:1200px";
    document.body.appendChild(stage);
    var clone = document.querySelector(".nodequality").cloneNode(true);
    stage.appendChild(clone);
    return { stage: stage, clone: clone, panels: clone.querySelectorAll(".nq-panel") };
  }
  function downloadAll(btn) {
    btn.disabled = true;
    var orig = btn.textContent;
    var st = makeStage();
    var panels = st.panels;
    var labels = labelList();
    var t8 = token8();
    var k = 0;
    function next() {
      if (k >= panels.length) {
        document.body.removeChild(st.stage);
        btn.textContent = "✓ 已下载 " + k + " 张图片，可关闭此标签页";
        btn.style.color = "";
        // 通知本地服务：图片已下载完成（可选，让服务器知道状态）
        try { fetch(location.origin + "/ping", { cache: "no-store" }).catch(function () {}); } catch (e) {}
        // 不自动恢复按钮文字，保留提示直到标签关闭
        return;
      }
      btn.textContent = "正在下载 " + (k + 1) + "/" + panels.length + " …";
      var canvas = captureOne(st.clone, panels, k);
      downloadCanvas(canvas, "NodeQuality_" + t8 + "_" + safeName(labels[k] || ("page" + (k + 1))) + ".png");
      k++;
      setTimeout(next, 350);
    }
    next();
  }
  function canvasToBlob(canvas) {
    return new Promise(function (resolve, reject) {
      canvas.toBlob(function (blob) {
        if (blob) resolve(blob);
        else reject(new Error("Canvas 生成 PNG 失败"));
      }, "image/png");
    });
  }
  function copyText(txt) {
    if (navigator.clipboard && window.isSecureContext) {
      return navigator.clipboard.writeText(txt).then(function () { return true; }, function () { return fallbackCopy(txt); });
    }
    return Promise.resolve(fallbackCopy(txt));
  }
  function fallbackCopy(txt) {
    try {
      var ta = document.createElement("textarea");
      ta.value = txt;
      ta.setAttribute("readonly", "");
      ta.style.cssText = "position:fixed;left:-9999px;top:0;opacity:0";
      document.body.appendChild(ta);
      ta.select();
      ta.setSelectionRange(0, txt.length);
      var ok = document.execCommand("copy");
      document.body.removeChild(ta);
      return !!ok;
    } catch (e) {
      return false;
    }
  }
  function isLocalServer() {
    return location.protocol === "http:" || location.protocol === "https:";
  }
  function $(id) { return document.getElementById(id); }
  function setStatus(id, msg, kind) {
    var el = $(id);
    if (!el) return;
    el.textContent = msg || "";
    el.className = "nq-status" + (kind ? (" " + kind) : "");
  }

  var imgbedCfg = { base_url: "", md_format: "plain" };
  var uploadedItems = [];
  var currentMdFormat = "plain";

  var VALID_FORMATS = { plain: true, heading: true, tabs: true };
  var FORMAT_NAMES = { plain: "纯图片", heading: "带标题", tabs: "折叠标题" };

  function normalizeFormat(fmt) {
    if (fmt === "details") return "tabs";
    return VALID_FORMATS[fmt] ? fmt : "plain";
  }
  function loadConfig() {
    if (!isLocalServer()) return Promise.resolve(imgbedCfg);
    return fetch(location.origin + "/api/config", { cache: "no-store" })
      .then(function (r) { return r.json(); })
      .then(function (j) {
        if (j && j.ok && j.config) {
          imgbedCfg = j.config;
          currentMdFormat = normalizeFormat(imgbedCfg.md_format);
          updateFormatButtons();
        }
        return imgbedCfg;
      })
      .catch(function () { return imgbedCfg; });
  }
  function cleanAlt(label) {
    return (label || "").replace(/^\s*[\uD800-\uDBFF][\uDC00-\uDFFF]\s*/, "").trim() || label || "NodeQuality";
  }
  function formatMarkdown(items, mode) {
    if (!items || !items.length) return "";
    if (mode === "tabs") {
      var blocks = items.map(function (it) {
        var tabTitle = (it.label || "").replace(/^(\s*[\uD800-\uDBFF][\uDC00-\uDFFF])\s+/, "$1").trim() || cleanAlt(it.label);
        return "::: tab-item " + tabTitle + NL + NL + "![image](" + it.url + ")" + NL + ":::";
      });
      return ":::: tabs" + NL + blocks.join(NL + NL) + NL + "::::";
    }
    return items.map(function (it) {
      var alt = cleanAlt(it.label);
      if (mode === "heading") {
        return "### " + it.label + NL + NL + "![" + alt + "](" + it.url + ")";
      }
      return "![" + alt + "](" + it.url + ")";
    }).join(NL + NL);
  }
  function updateFormatButtons() {
    var btns = document.querySelectorAll(".nq-fmt-btn");
    for (var i = 0; i < btns.length; i++) {
      var fmt = btns[i].getAttribute("data-fmt");
      btns[i].classList.toggle("is-active", fmt === currentMdFormat);
    }
  }
  function renderMarkdownOutput() {
    var ta = $("nq-md-output");
    if (!ta) return "";
    var md = formatMarkdown(uploadedItems, currentMdFormat);
    ta.value = md;
    ta.rows = Math.min(24, Math.max(5, md.split(NL).length + 1));
    updateFormatButtons();
    return md;
  }
  function uploadAllToImgBed(btn) {
    if (!isLocalServer()) {
      alert("请通过 NodeQuality报告生成器.exe 打开报告页，才能使用图床上传功能。");
      return;
    }
    loadConfig().then(function (cfg) {
      var ready = !!(cfg && (cfg.provider === "nodeimage" ? cfg.nodeimage_api_key : cfg.base_url));
      if (!ready) {
        var mdPanel0 = $("nq-md-panel");
        if (mdPanel0) mdPanel0.hidden = false;
        setStatus("nq-md-status", "尚未配置图床，请先在桌面软件「NodeQuality 报告生成器」中点击「⚙ 图床设置」填写并保存。", "err");
        return;
      }
      btn.disabled = true;
      var st = makeStage();
      var panels = st.panels;
      var labels = labelList();
      var t8 = token8();
      uploadedItems = [];
      var mdPanel = $("nq-md-panel");
      if (mdPanel) mdPanel.hidden = false;
      setStatus("nq-md-status", "准备渲染并上传 " + panels.length + " 张图片…", "");

      function uploadStep(k) {
        if (k >= panels.length) {
          document.body.removeChild(st.stage);
          var md = renderMarkdownOutput();
          copyText(md).then(function (copied) {
            btn.disabled = false;
            if (copied) {
              btn.textContent = "✓ 已上传 " + uploadedItems.length + " 张并复制 Markdown";
              setStatus("nq-md-status", "✓ 全部 " + uploadedItems.length + " 张已按顺序上传到图床，Markdown 已自动复制到剪贴板，可直接粘贴到博文。", "ok");
            } else {
              btn.textContent = "✓ 已上传 " + uploadedItems.length + " 张，点击复制 Markdown";
              setStatus("nq-md-status", "✓ 全部 " + uploadedItems.length + " 张已上传完成，请点击上方「📋 复制 Markdown」按钮复制。", "ok");
            }
          });
          return;
        }
        var label = labels[k] || ("第" + (k + 1) + "页");
        var fname = "NodeQuality_" + t8 + "_" + safeName(label) + ".png";
        btn.textContent = "正在上传 " + (k + 1) + "/" + panels.length + "（" + cleanAlt(label) + "）…";
        setStatus("nq-md-status", "正在上传第 " + (k + 1) + "/" + panels.length + " 张：" + label + " …", "");
        var canvas = captureOne(st.clone, panels, k);
        canvasToBlob(canvas)
          .then(function (blob) {
            return fetch(location.origin + "/api/upload", {
              method: "POST",
              headers: {
                "Content-Type": "image/png",
                "X-Filename": encodeURIComponent(fname)
              },
              body: blob
            });
          })
          .then(function (r) { return r.json(); })
          .then(function (j) {
            if (!j || !j.ok || !j.url) {
              throw new Error((j && j.error) || "图床返回异常");
            }
            uploadedItems.push({ label: label, url: j.url });
            renderMarkdownOutput();
            uploadStep(k + 1);
          })
          .catch(function (err) {
            try { document.body.removeChild(st.stage); } catch (e) {}
            btn.disabled = false;
            btn.textContent = btn.getAttribute("data-label") || "☁ 上传图床并复制 Markdown";
            setStatus("nq-md-status", "✗ 第 " + (k + 1) + " 张（" + label + "）上传失败：" + err.message, "err");
          });
      }
      uploadStep(0);
    });
  }
  function bind(id, fn) {
    var b = document.getElementById(id);
    if (!b) return;
    b.setAttribute("data-label", b.textContent);
    b.addEventListener("click", function () {
      if (!b.disabled) fn(b);
    });
  }
  bind("nq-download-images", downloadAll);
  bind("nq-upload-imgbed", uploadAllToImgBed);
  var fmtBtns = document.querySelectorAll(".nq-fmt-btn");
  for (var fi = 0; fi < fmtBtns.length; fi++) {
    (function (b) {
      b.addEventListener("click", function () {
        currentMdFormat = normalizeFormat(b.getAttribute("data-fmt"));
        renderMarkdownOutput();
        if (uploadedItems.length) {
          setStatus("nq-md-status", "已切换为「" + (FORMAT_NAMES[currentMdFormat] || currentMdFormat) + "」格式，点击右侧按钮即可复制。", "");
        }
      });
    })(fmtBtns[fi]);
  }
  bind("nq-md-copy", function (btn) {
    var ta = $("nq-md-output");
    if (!ta || !ta.value) return;
    copyText(ta.value).then(function (ok) {
      if (ok) {
        var orig = btn.getAttribute("data-label");
        btn.textContent = "✓ 已复制";
        setStatus("nq-md-status", "✓ 已复制「" + (FORMAT_NAMES[currentMdFormat] || currentMdFormat) + "」格式 Markdown 到剪贴板，直接粘贴即可。", "ok");
        setTimeout(function () { btn.textContent = orig; }, 1800);
      } else {
        setStatus("nq-md-status", "✗ 自动复制被浏览器拦截，请手动全选下方文本框复制。", "err");
      }
    });
  });
  updateFormatButtons();
  loadConfig();
})();
