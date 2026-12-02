/* getmcpindex: shared page behaviour. Everything works without it; this only enhances. */
(function () {
  var d = document.documentElement;
  var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* theme switch: dark by default, remembered per browser */
  function paintTheme() {
    var dark = d.dataset.theme !== "light";
    document.querySelectorAll("[data-theme-toggle]").forEach(function (b) {
      b.setAttribute("aria-label", dark ? "Theme dark, switch to light" : "Theme light, switch to dark");
      var n = b.querySelector(".theme-name"); if (n) n.textContent = dark ? "dark" : "light";
    });
    var m = document.querySelector('meta[name="theme-color"]'); if (m) m.setAttribute("content", dark ? "#0B3548" : "#EFE8DE");
  }
  document.addEventListener("click", function (e) {
    if (!e.target.closest("[data-theme-toggle]")) return;
    d.dataset.theme = d.dataset.theme === "light" ? "dark" : "light";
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
    if (btn.dataset.orig == null) btn.dataset.orig = btn.textContent;
    btn.textContent = "Copied"; btn.classList.add("ok");
    clearTimeout(btn._t); btn._t = setTimeout(function () { btn.textContent = btn.dataset.orig; btn.classList.remove("ok"); }, 1600);
  });

  /* tabs: click or arrow keys; the newly shown command types itself out */
  function typeOut(panel) {
    if (reduce) return;
    var code = panel.querySelector("pre code, pre"); if (!code || code.dataset.typing) return;
    var full = code.textContent, n = 0; code.dataset.typing = "1";
    var timer = setInterval(function () {
      n += 3; code.textContent = full.slice(0, n);
      if (n >= full.length) { clearInterval(timer); code.textContent = full; delete code.dataset.typing; }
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
    var q = document.getElementById("q");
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
    var ranked = [].slice.call(document.querySelectorAll("[data-peak][data-terms]"));
    var empty = document.getElementById("rank-empty");
    hq.addEventListener("input", function () {
      var v = hq.value.trim().toLowerCase(), shown = 0, mask = [];
      ranked.forEach(function (r) { var ok = !v || r.dataset.terms.indexOf(v) >= 0; r.hidden = !ok; mask[+r.dataset.peak] = ok; if (ok) shown++; });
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
})();
