/* getmcpindex advertising (Dec 16, 2026). This file is included only when the build's three ads flags are on.
 * The AdSense SDK, and with it Google's consent message, starts on the first tap, key press, touch or scroll, or
 * 6 s after load, so it never competes with the first paint. Each reserved slot's unit is requested once, near the
 * viewport, only on the canonical host and only on a public URL (no query or fragment), so text typed into search
 * never reaches the ad request. Google CMP manages consent: https://developers.google.com/funding-choices/fc-api-docs
 */
(() => {
  'use strict';
  const own = document.currentScript;
  const host = own && own.dataset.host;
  const client = own && own.dataset.client;
  function publicUrl(messagingOnly) {
    if (!host || location.hostname !== host || location.hash || location.search.length > 512) return false;
    const pairs = [...new URLSearchParams(location.search).entries()];
    if (pairs.length === 0) return true;
    if (!messagingOnly || pairs.length !== 2 || new Set(pairs.map(([k]) => k)).size !== 2) return false;
    const q = new URLSearchParams(location.search);
    return q.get('fc') === 'alwaysshow' && ['gdpr', 'ccpa', 'usnat', 'usfl'].includes(q.get('fctype'));
  }
  if (!/^ca-pub-\d+$/.test(client || '') || !publicUrl(true)) return;

  const fc = window.googlefc = window.googlefc || {};
  fc.callbackQueue = fc.callbackQueue || [];
  fc.callbackQueue.push({CONSENT_API_READY: () => {
    const choice = document.querySelector('[data-ad-privacy]');
    if (!choice || typeof fc.showRevocationMessage !== 'function') return;
    choice.hidden = false;
    choice.addEventListener('click', () => fc.showRevocationMessage());
  }});

  const EVENTS = ['pointerdown', 'keydown', 'touchstart', 'scroll'];
  const opts = {capture: true, passive: true};
  let started = false, timer = 0;
  function start() {
    if (started) return;
    started = true;
    for (const n of EVENTS) window.removeEventListener(n, start, opts);
    if (timer) clearTimeout(timer);
    const s = document.createElement('script');
    s.async = true; s.crossOrigin = 'anonymous';
    s.setAttribute('data-privacy-treatments', 'disablePersonalization');
    s.src = 'https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=' + client;
    document.head.appendChild(s);
    if (publicUrl(false)) watch();
  }
  function watch() {
    const units = [...document.querySelectorAll('[data-ad-frame] ins[data-ad-slot]')];
    const seen = new Set(), done = new Set();
    let io = null, ro = null;
    const request = u => {
      if (done.has(u) || !seen.has(u) || !publicUrl(false) || u.hasAttribute('data-adsbygoogle-status')) return;
      if (u.getBoundingClientRect().width <= 0) return;
      done.add(u);
      io && io.unobserve && io.unobserve(u);
      // The class marks this unit, and only this one, as the next for AdSense to fill.
      u.classList.add('adsbygoogle');
      try { (window.adsbygoogle = window.adsbygoogle || []).push({}); } catch (e) { /* ad blocking must not break the page */ }
      if (done.size === units.length) { io && io.disconnect(); ro && ro.disconnect(); }
    };
    if (window.ResizeObserver) {
      ro = new window.ResizeObserver(entries => { for (const e of entries) request(e.target); });
      for (const u of units) ro.observe(u);
    }
    if (window.IntersectionObserver) {
      io = new window.IntersectionObserver(entries => {
        for (const e of entries) { if (e.isIntersecting) seen.add(e.target); else seen.delete(e.target); request(e.target); }
      }, {rootMargin: '200px'});
      for (const u of units) io.observe(u);
    } else for (const u of units) { seen.add(u); request(u); }
  }
  for (const n of EVENTS) window.addEventListener(n, start, opts);
  const arm = () => { if (!started) timer = setTimeout(start, 6000); };
  if (document.readyState === 'complete') arm(); else window.addEventListener('load', arm, {once: true});
})();
