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
      probe.style.cssText = "position:absolute;left:-9999px;visibility:hidden;min-width:0;width:auto;";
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
})();
