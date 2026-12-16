/* getmcpindex: shared page behaviour. Everything works without it; this only enhances. */
(function () {
  var d = document.documentElement;
  var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* theme switch: dark by default, remembered per browser */
  function paintTheme() {
    var dark = d.dataset.theme !== "light";
    document.querySelectorAll("[data-theme-toggle]").forEach(function (b) {
      var v = b.getAttribute("data-theme-value");
      if (v) {
        var on = v === (dark ? "dark" : "light");
        b.classList.toggle("on", on);
        b.setAttribute("aria-pressed", on ? "true" : "false");
      } else {
        b.setAttribute("aria-label", dark ? "Theme dark, switch to light" : "Theme light, switch to dark");
        var n = b.querySelector(".theme-name"); if (n) n.textContent = dark ? "dark" : "light";
      }
    });
    var m = document.querySelector('meta[name="theme-color"]'); if (m) m.setAttribute("content", dark ? "#0D0C0B" : "#FAFAF8");
  }
  document.addEventListener("click", function (e) {
    var b = e.target.closest("[data-theme-toggle]");
    if (!b) return;
    var v = b.getAttribute("data-theme-value");
    d.dataset.theme = v === "light" || v === "dark" ? v : (d.dataset.theme === "light" ? "dark" : "light");
    try { localStorage.setItem("theme", d.dataset.theme); } catch (x) {}
    paintTheme();
    window.dispatchEvent(new Event("themechange"));
  });
  paintTheme();

  /* copy buttons: any [data-copy] host; the button inside shows the result */
  function legacy(t) { try { var a = document.createElement("textarea"); a.value = t; a.style.position = "fixed"; a.style.opacity = "0"; document.body.appendChild(a); a.select(); document.execCommand("copy"); a.remove(); } catch (x) {} }
  document.addEventListener("click", function (e) {
    var host = e.target.closest("[data-copy]"); if (!host) return;
    var t = host.getAttribute("data-copy"), btn = e.target.closest(".copy") || host.querySelector(".copy") || host;
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(t).catch(function () { legacy(t); }); else legacy(t);
    if (btn._orig == null) btn._orig = btn.innerHTML;
    if (!btn.classList.contains("ok")) {
      var before = btn.getBoundingClientRect().width;
      var probe = btn.cloneNode(true);
      probe.textContent = "Copied";
      probe.style.cssText = "position:absolute;left:-9999px;right:auto;top:0;visibility:hidden;min-width:0;width:max-content;"; /* right:auto: pre.code .copy sets right:8px, which stretched the probe to ~11,000px */
      btn.parentNode.appendChild(probe);
      btn.style.minWidth = Math.max(before, probe.getBoundingClientRect().width) + "px";
      probe.remove();
      btn.textContent = "Copied"; btn.classList.add("ok");
    } else {
      btn.textContent = "Copied";
    }
    clearTimeout(btn._t); btn._t = setTimeout(function () { btn.innerHTML = btn._orig; btn.classList.remove("ok"); btn.style.minWidth = ""; }, 1600);
  });

  /* tabs: click or arrow keys; the newly shown command types itself out */
  function typeOut(panel) {
    if (reduce) return;
    var code = panel.querySelector("pre code"); /* never the <pre> itself: rewriting it would delete the Copy button */ if (!code || code.dataset.typing) return;
    var full = code.textContent, html = code.innerHTML, n = 0; code.dataset.typing = "1";
    var timer = setInterval(function () {
      n += 3; code.textContent = full.slice(0, n);
      if (n >= full.length) { clearInterval(timer); code.innerHTML = html; delete code.dataset.typing; }
    }, 16);
  }
  document.querySelectorAll("[role=tablist]").forEach(function (list) {
    var tabs = [].slice.call(list.querySelectorAll("[role=tab]"));
    function go(i, focus) {
      tabs.forEach(function (b, j) {
        var on = i === j; b.classList.toggle("on", on); b.setAttribute("aria-selected", on ? "true" : "false"); b.tabIndex = on ? 0 : -1;
        var p = document.getElementById(b.getAttribute("aria-controls")); if (p) { p.classList.toggle("on", on); if (on) typeOut(p); }
      });
      if (focus) tabs[i].focus();
    }
    tabs.forEach(function (b, i) {
      b.addEventListener("click", function () { go(i, false); });
      b.addEventListener("keydown", function (e) {
        if (e.key === "ArrowRight") { e.preventDefault(); go((i + 1) % tabs.length, true); }
        else if (e.key === "ArrowLeft") { e.preventDefault(); go((i - 1 + tabs.length) % tabs.length, true); }
      });
    });
  });

  /* ⌘K / Ctrl+K: focus search here, or go to the home search */
  document.addEventListener("keydown", function (e) {
    if (!((e.metaKey || e.ctrlKey) && (e.key === "k" || e.key === "K"))) return;
    e.preventDefault();
    var q = document.getElementById("hq") || document.getElementById("q");
    if (q) { q.focus(); q.select(); } else { location.href = "/#index"; }
  });

  /* terrain: load the WebGL module only on pages that draw one, after the page settles */
  /* creating a GL context is the costliest thing on the page, so it waits for the
     visitor's first move (or a few quiet seconds) and the contours fade in */
  if (document.querySelector("canvas.terrain")) {
    var loaded = false, evs = ["pointermove", "pointerdown", "touchstart", "scroll", "keydown"];
    var load = function () {
      if (loaded) return; loaded = true;
      evs.forEach(function (n) { window.removeEventListener(n, load, true); });
      var s = document.createElement("script"); s.src = "/terrain.js"; s.async = true; document.head.appendChild(s);
    };
    evs.forEach(function (n) { window.addEventListener(n, load, { capture: true, passive: true }); });
    var later = function () { setTimeout(load, 4000); };
    if (document.readyState === "complete") later(); else window.addEventListener("load", later);
  }

  /* home: the hero search drives the catalog search, the ranking rows and the summits */
  var hq = document.getElementById("hq"), q = document.getElementById("q");
  if (hq) {
    var ranked = [].slice.call(document.querySelectorAll("[data-rank][data-terms]"));
    var empty = document.getElementById("rank-empty");
    hq.addEventListener("input", function () {
      var v = hq.value.trim().toLowerCase(), shown = 0, mask = [];
      ranked.forEach(function (r) { var ok = !v || r.dataset.terms.indexOf(v) >= 0; r.hidden = !ok; mask[+r.dataset.rank] = ok; if (ok) shown++; });
      if (empty) empty.hidden = shown > 0;
      window.dispatchEvent(new CustomEvent("terrainmask", { detail: v ? mask : null }));
      if (q) { q.value = hq.value; q.dispatchEvent(new Event("input", { bubbles: true })); }
    });
    hq.form && hq.form.addEventListener("submit", function (e) { if (!q) return; e.preventDefault(); document.getElementById("index").scrollIntoView({ behavior: reduce ? "auto" : "smooth" }); });
  }

  /* rows that point at a summit: hover/focus highlights it */
  document.addEventListener("pointerover", function (e) { var r = e.target.closest("[data-peak]"); if (r) window.dispatchEvent(new CustomEvent("terrainfocus", { detail: +r.dataset.peak })); });
  document.addEventListener("pointerout", function (e) { var r = e.target.closest("[data-peak]"); if (r && !r.contains(e.relatedTarget)) window.dispatchEvent(new CustomEvent("terrainfocus", { detail: -1 })); });
  document.addEventListener("focusin", function (e) { var r = e.target.closest("[data-peak]"); window.dispatchEvent(new CustomEvent("terrainfocus", { detail: r ? +r.dataset.peak : -1 })); });

  document.addEventListener("click", function (e) {
    var menu = e.target.closest("[data-menu]");
    if (menu) {
      var hd = document.querySelector(".hd");
      if (hd) menu.setAttribute("aria-expanded", hd.classList.toggle("menu-open") ? "true" : "false");
    }
  });
  document.addEventListener("keydown", function (e) {
    if (e.key !== "Escape") return;
    var hd = document.querySelector(".hd.menu-open"); if (!hd) return;
    hd.classList.remove("menu-open");
    var b = hd.querySelector("[data-menu]"); if (b) { b.setAttribute("aria-expanded", "false"); b.focus(); }
  });

  document.addEventListener("click", function (e) {
    var a = e.target.closest("[data-search]");
    if (!a) return;
    var q = document.getElementById("q") || document.getElementById("hq");
    if (!q) return;
    e.preventDefault();
    q.scrollIntoView({ block: "center", behavior: reduce ? "auto" : "smooth" });
    q.focus();
  });

  document.addEventListener("click", function (e) {
    var tab = e.target.closest(".qtab");
    if (!tab) return;
    var box = tab.closest(".quick-install");
    if (!box) return;
    var i = tab.getAttribute("data-qtab");
    box.querySelectorAll(".qtab").forEach(function (b) { b.classList.toggle("on", b === tab); });
    box.querySelectorAll(".qpanel").forEach(function (p) { p.classList.toggle("on", p.getAttribute("data-qpanel") === i); });
  });

  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", "\"": "&quot;", "'": "&#39;" }[c]; }); }
  function paintStack(box, data) {
    if (!box || !data || !data.picks) return;
    box.innerHTML = data.picks.map(function (p) {
      var href = (typeof p.slug === "string" && /^[a-z0-9-]+$/.test(p.slug)) ? "/s/" + p.slug : "/";
      var n = (typeof p.npm_weekly === "number") ? p.npm_weekly.toLocaleString("en-US") + " npm / week" : "no weekly npm count";
      return '<a class="card" href="' + href + '"><b>' + esc(p.title || p.name) + "</b><span>" + esc(p.category || "") + " · " + esc(n) + "</span></a>";
    }).join("") || "<p>No matching servers in this snapshot.</p>";
  }
  document.addEventListener("submit", function (e) {
    var form = e.target.closest && e.target.closest(".stack-form, .ai-config");
    if (!form) return;
    e.preventDefault();
    var out = form.parentNode.querySelector(".stack-out, .ai-out");
    var body = form.classList.contains("ai-config")
      ? { slug: form.getAttribute("data-slug"), client: "Cursor", note: (form.querySelector("input") || {}).value || "" }
      : { prompt: (form.querySelector("input") || {}).value || "" };
    var stale = form.parentNode.querySelector(".stack-err"); if (stale) stale.remove();
    var path = form.classList.contains("ai-config") ? "/api/ai/config" : "/api/ai/stack";
    fetch(path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        if (data.picks) paintStack(out, data);
        else if (out && data.install) out.hidden = false, out.textContent = (data.summary ? data.summary + " " : "") + (data.install.command || data.install.note || "");
        else if (out && data.error) out.hidden = false, out.textContent = data.error;
      })
      .catch(function () {
        if (out) out.hidden = false;
        var note = form.parentNode.querySelector(".stack-err");
        if (!note) { note = document.createElement("p"); note.className = "stack-err"; note.setAttribute("role", "status"); form.parentNode.insertBefore(note, out ? out : form.nextSibling); }
        note.textContent = "Couldn't reach the assistant just now. Check your connection and try again.";
      });
  });
  /* share bar (bottom of every server page) and one-click Cursor / VS Code installs */
  var ICONS = {
    x: "<svg viewBox=\"0 0 24 24\" width=\"16\" height=\"16\" fill=\"currentColor\" aria-hidden=\"true\"><path d=\"M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z\"/></svg>",
    facebook: "<svg viewBox=\"0 0 24 24\" width=\"16\" height=\"16\" fill=\"currentColor\" aria-hidden=\"true\"><path d=\"M24 12.073c0-6.627-5.373-12-12-12s-12 5.373-12 12c0 5.99 4.388 10.954 10.125 11.854v-8.385H7.078v-3.47h3.047V9.43c0-3.007 1.792-4.669 4.533-4.669 1.312 0 2.686.235 2.686.235v2.953H15.83c-1.491 0-1.956.925-1.956 1.874v2.25h3.328l-.532 3.47h-2.796v8.385C19.612 23.027 24 18.062 24 12.073z\"/></svg>",
    linkedin: "<svg viewBox=\"0 0 24 24\" width=\"16\" height=\"16\" fill=\"currentColor\" aria-hidden=\"true\"><path d=\"M20.447 20.452h-3.554v-5.569c0-1.328-.027-3.037-1.852-3.037-1.853 0-2.136 1.445-2.136 2.939v5.667H9.351V9h3.414v1.561h.046c.477-.9 1.637-1.85 3.37-1.85 3.601 0 4.267 2.37 4.267 5.455v6.286zM5.337 7.433c-1.144 0-2.063-.926-2.063-2.065 0-1.138.92-2.063 2.063-2.063 1.14 0 2.064.925 2.064 2.063 0 1.139-.925 2.065-2.064 2.065zm1.782 13.019H3.555V9h3.564v11.452zM22.225 0H1.771C.792 0 0 .774 0 1.729v20.542C0 23.227.792 24 1.771 24h20.451C23.2 24 24 23.227 24 22.271V1.729C24 .774 23.2 0 22.222 0h.003z\"/></svg>",
    reddit: "<svg viewBox=\"0 0 24 24\" width=\"16\" height=\"16\" fill=\"currentColor\" aria-hidden=\"true\"><path d=\"M12 0A12 12 0 0 0 0 12a12 12 0 0 0 12 12 12 12 0 0 0 12-12A12 12 0 0 0 12 0zm5.01 4.744c.688 0 1.25.561 1.25 1.249a1.25 1.25 0 0 1-2.498.056l-2.597-.547-.8 3.747c1.824.07 3.48.632 4.674 1.488.308-.309.73-.491 1.207-.491.968 0 1.754.786 1.754 1.754 0 .716-.435 1.333-1.01 1.614a3.111 3.111 0 0 1 .042.52c0 2.694-3.13 4.87-7.004 4.87-3.874 0-7.004-2.176-7.004-4.87 0-.183.015-.366.043-.534A1.748 1.748 0 0 1 4.028 12c0-.968.786-1.754 1.754-1.754.463 0 .898.196 1.207.49 1.207-.883 2.878-1.43 4.744-1.487l.885-4.182a.342.342 0 0 1 .14-.197.35.35 0 0 1 .238-.042l2.906.617a1.214 1.214 0 0 1 1.108-.701zM9.25 12C8.561 12 8 12.562 8 13.25c0 .687.561 1.248 1.25 1.248.687 0 1.248-.561 1.248-1.249 0-.688-.561-1.249-1.249-1.249zm5.5 0c-.687 0-1.248.561-1.248 1.25 0 .687.561 1.248 1.249 1.248.688 0 1.249-.561 1.249-1.249 0-.687-.562-1.249-1.25-1.249zm-5.466 3.99a.327.327 0 0 0-.231.094.33.33 0 0 0 0 .463c.842.842 2.484.913 2.961.913.477 0 2.105-.056 2.961-.913a.361.361 0 0 0 .029-.463.33.33 0 0 0-.464 0c-.547.533-1.684.73-2.512.73-.828 0-1.979-.196-2.512-.73a.326.326 0 0 0-.232-.095z\"/></svg>",
    email: "<svg viewBox=\"0 0 24 24\" width=\"16\" height=\"16\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.75\" stroke-linecap=\"round\" stroke-linejoin=\"round\" aria-hidden=\"true\"><path d=\"M4 4h16c1.1 0 2 .9 2 2v12c0 1.1-.9 2-2 2H4c-1.1 0-2-.9-2-2V6c0-1.1.9-2 2-2z\"/><polyline points=\"22,6 12,13 2,6\"/></svg>",
    native: "<svg viewBox=\"0 0 24 24\" width=\"16\" height=\"16\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.75\" stroke-linecap=\"round\" stroke-linejoin=\"round\" aria-hidden=\"true\"><path d=\"M12 15V3.5M7.5 8 12 3.5 16.5 8\"/><path d=\"M5 12.5V19a1.5 1.5 0 0 0 1.5 1.5h11A1.5 1.5 0 0 0 19 19v-6.5\"/></svg>",
    hn: "<svg viewBox=\"0 0 24 24\" width=\"16\" height=\"16\" fill=\"currentColor\" aria-hidden=\"true\"><path d=\"M0 0v24h24V0zm12.85 13.6v5.4h-1.7v-5.4L6.6 5h1.95l3.45 6.75L15.45 5h1.95z\"/></svg>",
    copy: "<svg viewBox=\"0 0 24 24\" width=\"16\" height=\"16\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.75\" stroke-linecap=\"round\" stroke-linejoin=\"round\" aria-hidden=\"true\"><path d=\"M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1\"/><path d=\"M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1\"/></svg>"
  };
  function enc(s) { return encodeURIComponent(s); }
  function links(url, title) {
    var u = enc(url), t = enc(title);
    return {
      x: "https://x.com/intent/post?url=" + u + "&text=" + t,
      linkedin: "https://www.linkedin.com/sharing/share-offsite/?url=" + u,
      reddit: "https://www.reddit.com/submit?url=" + u + "&title=" + t,
      hn: "https://news.ycombinator.com/submitlink?u=" + u + "&t=" + t,
      facebook: "https://www.facebook.com/sharer/sharer.php?u=" + u,
      email: "mailto:?subject=" + t + "&body=" + u
    };
  }
  function firstServer(cursorJson) {
    try { var all = JSON.parse(cursorJson).mcpServers, name = Object.keys(all)[0]; return name ? { name: name, cfg: all[name] } : null; } catch (x) { return null; }
  }
  /* VS Code's own CLI form, from the same mcpServers declaration (code.visualstudio.com/docs/copilot/customization/mcp-servers) */
  function vscodeObj(s) {
    var c = s.cfg, o = { name: s.name };
    if (c.url) { o.type = /\/sse\/?$/.test(c.url) ? "sse" : "http"; o.url = c.url; if (c.headers) o.headers = c.headers; }
    else { o.command = c.command; if (c.args) o.args = c.args; if (c.env) o.env = c.env; }
    return o;
  }
  function vscodeLine(cursorJson) {
    var s = firstServer(cursorJson); if (!s) return null;
    var j = JSON.stringify(vscodeObj(s));
    return j.indexOf("'") >= 0 ? null : "code --add-mcp '" + j + "'";
  }
  function oneClick(cursorJson) {
    var s = firstServer(cursorJson); if (!s) return null;
    return {
      cursor: "https://cursor.com/en/install-mcp?name=" + enc(s.name) + "&config=" + enc(window.btoa(unescape(enc(JSON.stringify(s.cfg))))),
      vscode: "https://insiders.vscode.dev/redirect?url=" + enc("vscode:mcp/install?" + enc(JSON.stringify(vscodeObj(s))))
    };
  }
  window.gmiShare = { links: links, oneClick: oneClick, vscodeLine: vscodeLine };

  /* Built here, not in the page HTML: server pages are packed against one shared dictionary that cannot reach
     the bottom of a page, so the same markup server-side cost ~650 B on each of 85k pages (see tests/test_share_bar.py). */
  var NETS = [["native", "Share", "Share"], ["copy", "Copy link", "Copy link"], ["x", "Share on X"], ["linkedin", "Share on LinkedIn"],
              ["reddit", "Share on Reddit"], ["hn", "Share on Hacker News"], ["facebook", "Share on Facebook"], ["email", "Share by email"]];
  function pageUrl() { var c = document.querySelector('link[rel="canonical"]'); return c ? c.href : location.href; }
  function pageName() { var h = document.querySelector("h1"); return h ? h.textContent.trim() : document.title; }
  function pageTitle() { var t = pageName(); return t + (/\bmcp\b/i.test(t) ? "" : " MCP server") + " on getmcpindex"; }
  var detail = document.querySelector("main.detail .d-main"), meta = detail && detail.querySelector(".d-meta");
  if (meta && meta.parentNode === detail) {
    var bar = document.createElement("section");
    bar.className = "d-card share-bar"; bar.setAttribute("aria-label", "Share this server");
    bar.innerHTML = '<div class="shr-row"><b class="shr-t">Share this server</b><div class="shr" role="group" aria-label="Share links">'
      + NETS.map(function (n) { return '<button type="button" class="shr-b' + (n[2] ? " shr-w" : "") + '" data-share="' + n[0] + '" aria-label="' + n[1] + '" title="' + n[1] + '"'
        + (n[0] === "native" && !navigator.share ? " hidden" : "") + ">" + ICONS[n[0]] + (n[2] ? "<span>" + n[2] + "</span>" : "") + "</button>"; }).join("")
      + '<span class="shr-toast" role="status" aria-live="polite"></span></div></div>'
      + '<p class="shr-own">Maintain this server? This page rebuilds every day from its <a href="https://modelcontextprotocol.io/registry/about" target="_blank" rel="noopener">official MCP registry</a> entry, so publishing a new version updates it. '
      + 'Something wrong or missing? <a data-report href="mailto:contact@kymatalabs.com?subject=' + enc("getmcpindex listing correction: " + pageName()) + "&body=" + enc(pageUrl() + "\n\nWhat is wrong or missing:\n") + '">Report a problem</a>.</p>';
    detail.insertBefore(bar, meta);
  }
  document.addEventListener("click", function (e) {
    var b = e.target.closest("[data-share]"); if (!b) return;
    var k = b.getAttribute("data-share"), url = pageUrl(), title = pageTitle();
    var toast = b.parentNode.querySelector(".shr-toast");
    function say(t) { if (!toast) return; toast.textContent = t; clearTimeout(toast._t); toast._t = setTimeout(function () { toast.textContent = ""; }, 2500); }
    if (k === "native") { if (navigator.share) navigator.share({ title: title, url: url }).catch(function () {}); return; }
    if (k === "copy") {
      if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(url).catch(function () { legacy(url); }); else legacy(url);
      say("Link copied"); return;
    }
    var href = links(url, title)[k]; if (!href) return;
    if (k === "email") { location.href = href; say("Opening your email app"); return; }
    window.open(href, "_blank", "noopener,width=640,height=640");
  });

  /* quick install: a VS Code tab after Cursor, and one-click Cursor / VS Code buttons, from the Cursor JSON */
  document.querySelectorAll(".quick-install").forEach(function (box) {
    var json = null;
    box.querySelectorAll("[data-copy]").forEach(function (h) { var t = h.getAttribute("data-copy"); if (!json && t.indexOf('"mcpServers"') >= 0) json = t; });
    var line = json && vscodeLine(json), o = json && oneClick(json);
    if (!line || !o) return;
    var tabs = box.querySelector(".tabs"), panels = box.querySelectorAll(".qpanel"), cursorTab = null;
    box.querySelectorAll(".qtab").forEach(function (t) { if (t.textContent.trim() === "Cursor") cursorTab = t; });
    var i = String(panels.length), copyIcon = (box.querySelector(".copy svg") || { outerHTML: "" }).outerHTML;
    var tab = document.createElement("button");
    tab.type = "button"; tab.className = "qtab"; tab.setAttribute("data-qtab", i); tab.textContent = "VS Code";
    tabs.insertBefore(tab, cursorTab ? cursorTab.nextSibling : null);
    var panel = document.createElement("div");
    panel.className = "qpanel"; panel.setAttribute("data-qpanel", i);
    panel.innerHTML = '<div class="code" data-copy="' + esc(line) + '"><span class="pr">$</span><span class="tx" tabindex="0">' + esc(line) + '</span>'
      + '<button class="copy" type="button" aria-label="Copy VS Code install">' + copyIcon + '<span class="hide-m">Copy</span></button></div>';
    panels[panels.length - 1].parentNode.insertBefore(panel, panels[panels.length - 1].nextSibling);
    var row = document.createElement("div");
    row.className = "oneclick";
    row.innerHTML = '<a class="btn-line" data-oneclick="cursor" href="' + esc(o.cursor) + '" target="_blank" rel="noopener nofollow">Add to Cursor</a>'
      + '<a class="btn-line" data-oneclick="vscode" href="' + esc(o.vscode) + '" target="_blank" rel="noopener nofollow">Install in VS Code</a>';
    box.appendChild(row);
  });

  /* README badge: server pages ship an empty slot (#badge[data-badge]) because the packed detail pages
     are near their byte cap; the section is built here from the canonical /s/<slug> URL. */
  var BADGE_SITE = "https://getmcpindex.com";
  var BADGE_ICON = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15V5a2 2 0 0 1 2-2h10"/></svg>';
  function badgeSnippets(slug) {
    var page = BADGE_SITE + "/s/" + slug, img = BADGE_SITE + "/badge/listed/" + slug + ".svg";
    return {
      md: "[![Listed on getmcpindex](" + img + ")](" + page + ")",
      html: '<a href="' + page + '"><img src="' + img + '" alt="Listed on getmcpindex" width="150" height="20"></a>'
    };
  }
  function badgeBlock(label, text, aria) {
    return '<div class="run-head"><span class="run-label">' + label + '</span></div><pre class="code" data-copy="' + esc(text) + '"><code tabindex="0">' + esc(text)
      + '</code><button class="copy" type="button" aria-label="' + aria + '">' + BADGE_ICON + '<span>Copy</span></button></pre>';
  }
  function badgeRender(slug) {
    var s = badgeSnippets(slug);
    return '<p class="run-note">Maintain this server? Show it is listed on getmcpindex. The badge links to this page. <a href="/badge/">About the badge</a></p>'
      + '<p class="badge-prev"><img src="/badge/listed/' + esc(slug) + '.svg" alt="Listed on getmcpindex badge" width="150" height="20" decoding="async"></p>'
      + badgeBlock("Markdown", s.md, "Copy Markdown badge") + badgeBlock("HTML", s.html, "Copy HTML badge");
  }
  window.gmiBadge = { snippets: badgeSnippets, render: badgeRender };
  (function () {
    var slot = document.querySelector("[data-badge]"); if (!slot) return;
    var link = document.querySelector('link[rel="canonical"]');
    var m = link && /\/s\/([a-z0-9-]+)\/?$/.exec(link.getAttribute("href") || ""); if (!m) return;
    var sec = document.createElement("section");
    sec.className = "d-card embed"; sec.id = "badge"; sec.setAttribute("aria-labelledby", "badge-h");
    sec.innerHTML = '<h2 class="d-h" id="badge-h">Add the badge to your README</h2>' + badgeRender(m[1]);
    slot.parentNode.replaceChild(sec, slot);
  })();
})();
