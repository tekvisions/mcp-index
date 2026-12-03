/* Ecosystem constellation. Static draw (no animation loop) so it cannot move LCP.
   window.GL_CATS = [[name, count], ...] overrides the baked category snapshot. */
(function () {
  var DEFAULT = [["Finance", 4587], ["Developer Tools", 3094], ["Data", 2629], ["Commerce", 2125], ["Communication", 1889], ["Media", 1815], ["Maps & Travel", 1541], ["Files", 1263], ["Productivity", 1129], ["Legal", 1012], ["Business Ops", 958], ["Web Search", 820], ["AI & Models", 809], ["Docs", 770], ["Education", 696], ["Security", 672], ["Health", 634], ["Databases", 614], ["Cloud", 595], ["Sports", 543], ["Monitoring", 507], ["Code & Git", 409], ["Browser", 328], ["Design", 290], ["Projects", 87]];
  function cats() {
    var live = window.GL_CATS;
    return (live && live.length) ? live : DEFAULT;
  }
  function light() { return document.documentElement.dataset.theme === "light"; }
  function pal() { return light() ? ["#B83A0B", "#047857", "#4338CA", "#92400E", "#BE185D", "#64625B"] : ["#FF6B2C", "#34D399", "#A5B4FC", "#FBBF24", "#F472B6", "#9A9188"]; }
  function hex(h) { return [parseInt(h.slice(1, 3), 16) / 255, parseInt(h.slice(3, 5), 16) / 255, parseInt(h.slice(5, 7), 16) / 255]; }
  function rnd(s) { return function () { s = (s * 16807) % 2147483647; return s / 2147483647; }; }
  function centers(CATS) {
    var ga = 2.39996;
    return CATS.map(function (c, i) {
      var rr = 0.06 + 0.84 * Math.sqrt((i + 0.5) / CATS.length), a = i * ga + 0.6;
      return [Math.cos(a) * rr * 0.98, Math.sin(a) * rr * 0.86];
    });
  }
  function gauss(r) { var u = Math.max(1e-6, r()), v = r(); return Math.sqrt(-2 * Math.log(u)) * Math.cos(6.283 * v); }
  function points() {
    var CATS = cats(), r = rnd(7), pts = [], P = pal(), C = centers(CATS);
    var peak = CATS.reduce(function (m, c) { return Math.max(m, c[1] || 0); }, 1);
    CATS.forEach(function (c, i) {
      var n = Math.round((c[1] || 0) / 10), sp = 0.018 + 0.045 * Math.sqrt((c[1] || 0) / peak), col = hex(P[Math.min(i, 5)]);
      for (var k = 0; k < n; k++) pts.push([C[i][0] + gauss(r) * sp * 0.62, C[i][1] + gauss(r) * sp, col, i < 5 ? 0.95 : 0.75]);
    });
    var lc = hex(P[5]);
    C.forEach(function (a, i) {
      var d = C.map(function (b, j) { return [j, Math.hypot(a[0] - b[0], a[1] - b[1])]; }).filter(function (x) { return x[0] !== i; }).sort(function (x, y) { return x[1] - y[1]; }).slice(0, 2);
      d.forEach(function (x) {
        var b = C[x[0]], m = Math.round(x[1] * 90);
        for (var s = 1; s < m; s++) { var f = s / m; pts.push([a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, lc, 0.28]); }
      });
    });
    return { pts: pts, C: C, CATS: CATS, peak: peak };
  }
  function gl2(cv, pts, size, alpha) {
    var g = cv.getContext("webgl", { premultipliedAlpha: false, antialias: true });
    if (!g) return false;
    var vs = "attribute vec2 p;attribute vec4 c;uniform float s;varying vec4 v;void main(){gl_Position=vec4(p,0.,1.);gl_PointSize=s;v=c;}",
      fs = "precision mediump float;varying vec4 v;void main(){float d=length(gl_PointCoord-.5);if(d>.5)discard;gl_FragColor=vec4(v.rgb,v.a*smoothstep(.5,.2,d));}";
    function sh(t, s) { var o = g.createShader(t); g.shaderSource(o, s); g.compileShader(o); return o; }
    var pr = g.createProgram();
    g.attachShader(pr, sh(g.VERTEX_SHADER, vs));
    g.attachShader(pr, sh(g.FRAGMENT_SHADER, fs));
    g.linkProgram(pr);
    g.useProgram(pr);
    var d = new Float32Array(pts.length * 6);
    pts.forEach(function (q, i) { d.set([q[0], q[1], q[2][0], q[2][1], q[2][2], q[3] * alpha], i * 6); });
    var b = g.createBuffer();
    g.bindBuffer(g.ARRAY_BUFFER, b);
    g.bufferData(g.ARRAY_BUFFER, d, g.STATIC_DRAW);
    var lp = g.getAttribLocation(pr, "p"), lc = g.getAttribLocation(pr, "c");
    g.enableVertexAttribArray(lp);
    g.vertexAttribPointer(lp, 2, g.FLOAT, false, 24, 0);
    g.enableVertexAttribArray(lc);
    g.vertexAttribPointer(lc, 4, g.FLOAT, false, 24, 8);
    g.uniform1f(g.getUniformLocation(pr, "s"), size * (window.devicePixelRatio || 1));
    g.enable(g.BLEND);
    g.blendFunc(g.SRC_ALPHA, g.ONE_MINUS_SRC_ALPHA);
    g.viewport(0, 0, cv.width, cv.height);
    g.clearColor(0, 0, 0, 0);
    g.clear(g.COLOR_BUFFER_BIT);
    g.drawArrays(g.POINTS, 0, pts.length);
    return true;
  }
  function c2d(cv, pts, size, alpha) {
    var x = cv.getContext("2d");
    pts.forEach(function (q) {
      x.globalAlpha = q[3] * alpha;
      x.fillStyle = "rgb(" + q[2].map(function (v) { return v * 255 | 0; }).join(",") + ")";
      x.beginPath();
      x.arc((q[0] + 1) / 2 * cv.width, (1 - q[1]) / 2 * cv.height, size / 2 * (window.devicePixelRatio || 1), 0, 6.283);
      x.fill();
    });
  }
  function fit(cv) {
    var r = cv.getBoundingClientRect(), d = window.devicePixelRatio || 1;
    cv.width = Math.max(1, r.width * d);
    cv.height = Math.max(1, r.height * d);
  }
  function draw(id, size, alpha, labels) {
    var cv = document.getElementById(id);
    if (!cv) return;
    if (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) alpha = Math.min(alpha, 0.9);
    fit(cv);
    var pack = points();
    var ok = false;
    try { ok = gl2(cv, pack.pts, size, alpha); } catch (e) {}
    if (!ok) c2d(cv, pack.pts, size, alpha);
    cv.dataset.renderer = ok ? "webgl" : "2d";
    if (labels) {
      var box = cv.parentNode, C = pack.C, CATS = pack.CATS, peak = pack.peak;
      [].slice.call(box.querySelectorAll(".gll")).forEach(function (n) { n.remove(); });
      CATS.slice(0, 10).forEach(function (c, i) {
        var sp = 0.018 + 0.045 * Math.sqrt((c[1] || 0) / peak), l = document.createElement("span");
        l.className = "gll";
        l.textContent = c[0] + " " + Number(c[1] || 0).toLocaleString("en-US");
        l.style.left = ((C[i][0] + 1) / 2 * 100) + "%";
        l.style.top = ((1 - (C[i][1] - sp * 2.6)) / 2 * 100) + "%";
        box.appendChild(l);
      });
    }
  }
  window.glAmbient = function (id) { draw(id, 2.2, 0.35, false); };
  window.glEco = function (id) { draw(id, window.innerWidth < 640 ? 2.6 : 3.6, 0.9, window.innerWidth >= 640); };
  window.addEventListener("themechange", function () {
    if (document.getElementById("eco")) window.glEco("eco");
    if (document.getElementById("amb")) window.glAmbient("amb");
  });
})();
