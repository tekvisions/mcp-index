/* getmcpindex terrain: contour lines drawn in WebGL2. Each data-peaks entry is a
   real server or group ([x, y, height] in canvas fractions). Decorative only:
   canvases are aria-hidden, the page reads the same without them. Pauses when
   off screen or in a background tab; one still frame under reduced motion. */
(function () {
  var FRAG = "#version 300 es\nprecision highp float;\n" +
    "uniform vec2 r;uniform float t;uniform vec2 m;uniform vec3 pk[6];uniform float np;uniform float hov;uniform float dark;out vec4 o;\n" +
    "float h21(vec2 p){p=fract(p*vec2(123.34,456.21));p+=dot(p,p+45.32);return fract(p.x*p.y);}\n" +
    "float n2(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h21(i),h21(i+vec2(1,0)),f.x),mix(h21(i+vec2(0,1)),h21(i+vec2(1,1)),f.x),f.y);}\n" +
    "float fbm(vec2 p){float a=.5,s=0.;mat2 R=mat2(.8,-.6,.6,.8);for(int i=0;i<4;i++){s+=a*n2(p);p=R*p*2.02;a*=.5;}return s;}\n" +
    "void main(){float asp=r.x/r.y;vec2 uv=gl_FragCoord.xy/r;vec2 p=vec2(uv.x*asp,uv.y);\n" +
    "float h=fbm(p*2.4+vec2(t*.012,t*.006))*.55;float glow=0.,top=0.;\n" +
    "for(int i=0;i<6;i++){if(float(i)>=np)break;vec2 c=vec2(pk[i].x*asp,pk[i].y);float dd=dot(p-c,p-c);float e=pk[i].z*exp(-dd*14.);h+=e;top=max(top,smoothstep(.8,1.,e/max(pk[i].z,.01))*step(.6,pk[i].z));if(float(i)==hov)glow=exp(-dd*9.);}\n" +
    "vec2 mm=vec2(m.x/r.x*asp,m.y/r.y);float cur=m.x>-9000.?exp(-dot(p-mm,p-mm)*30.):0.;h+=.18*cur;\n" +
    "float v=h*20.;float fw=fwidth(v);float line=1.-smoothstep(0.,1.1,abs(fract(v-.5)-.5)/fw);\n" +
    "float major=step(abs(mod(floor(v+.5),5.)),.5);float calm=mix(.35,1.,smoothstep(.1,.75,uv.x*.95+uv.y*.6));\n" +
    "vec3 bg=mix(vec3(.957,.933,.902),vec3(.059,.267,.361),dark),mi=mix(vec3(.80,.85,.86),vec3(.17,.42,.52),dark),ma=mix(vec3(.059,.267,.361),vec3(.62,.76,.81),dark);\n" +
    "vec3 tg=vec3(1.,.518,.286);float hot=clamp(max(glow*1.2,top)+cur*.8,0.,1.);vec3 lc=mix(mix(mi,ma,major),tg,hot);\n" +
    "float a=max(line*mix(.55,.9,major)*calm,line*hot);o=vec4(mix(bg,lc,a)+(h21(gl_FragCoord.xy)-.5)*.015,1.);}";
  var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function start(cv) {
    var peaks; try { peaks = JSON.parse(cv.dataset.peaks || "[]").slice(0, 6); } catch (e) { peaks = []; }
    var gl = cv.getContext("webgl2", { antialias: false, powerPreference: "low-power" });
    if (!gl) return;
    /* software rasterisers (no GPU) get one still frame; slow GPUs drop resolution, then stop animating */
    var info = gl.getExtension("WEBGL_debug_renderer_info");
    var renderer = String(info ? gl.getParameter(info.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER));
    var still = reduce || /swiftshader|llvmpipe|software|basic render/i.test(renderer);
    var scale = window.innerWidth < 820 ? 0.75 : 1, slow = 0, last = 0;
    function sh(type, src) { var s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); return s; }
    var p = gl.createProgram();
    gl.attachShader(p, sh(gl.VERTEX_SHADER, "#version 300 es\nin vec2 a;void main(){gl_Position=vec4(a,0.,1.);}"));
    gl.attachShader(p, sh(gl.FRAGMENT_SHADER, FRAG));
    gl.linkProgram(p);
    /* compile off the main thread where the browser allows it, then draw */
    var par = gl.getExtension("KHR_parallel_shader_compile");
    (function ready() {
      if (par && !gl.getProgramParameter(p, par.COMPLETION_STATUS_KHR)) return setTimeout(ready, 40);
      if (gl.getProgramParameter(p, gl.LINK_STATUS)) run();
    })();
    function run() {
    gl.useProgram(p);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
    var loc = gl.getAttribLocation(p, "a"); gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);
    var U = {}; ["r", "t", "m", "pk[0]", "np", "hov", "dark"].forEach(function (n) { U[n] = gl.getUniformLocation(p, n); });
    var cur = peaks.map(function () { return 0; }), hov = -1, dark = document.documentElement.dataset.theme !== "light" ? 1 : 0, themeT = dark;
    var mx = -1e4, my = -1e4, tx = -1e4, ty = -1e4, t0 = performance.now(), raf = 0, visible = true;
    cv.classList.add("on");
    window.addEventListener("terrainfocus", function (e) { hov = e.detail; kick(); });
    window.addEventListener("themechange", function () { themeT = document.documentElement.dataset.theme !== "light" ? 1 : 0; kick(); });
    window.addEventListener("terrainmask", function (e) { cv._mask = e.detail; kick(); });
    var host = cv.parentElement;
    host.addEventListener("pointermove", function (e) { var b = cv.getBoundingClientRect(), k = cv.width / b.width; tx = (e.clientX - b.left) * k; ty = (b.bottom - e.clientY) * k; if (mx < -9e3) { mx = tx; my = ty; } kick(); });
    function frame() {
      raf = 0;
      var now = performance.now();
      if (last && now - last > 45) { slow++; if (slow === 8) scale = 0.5; if (slow === 20) still = true; } else if (slow > 0 && slow < 8) slow--;
      last = now;
      var dpr = Math.min(window.devicePixelRatio || 1, 1.5) * scale, w = Math.round(cv.clientWidth * dpr), h = Math.round(cv.clientHeight * dpr);
      if (!w || !h) return;
      if (cv.width !== w || cv.height !== h) { cv.width = w; cv.height = h; }
      gl.viewport(0, 0, w, h);
      var arr = [], moving = false, mask = cv._mask;
      peaks.forEach(function (q, i) {
        var tgt = (mask && !mask[i]) ? 0.02 : q[2] * (hov === i ? 1.25 : 1);
        cur[i] = still ? tgt : cur[i] + (tgt - cur[i]) * 0.08; if (Math.abs(tgt - cur[i]) > 0.002) moving = true;
        arr.push(q[0], q[1], cur[i]);
      });
      while (arr.length < 18) arr.push(0, 0, 0);
      dark = still ? themeT : dark + (themeT - dark) * 0.1; if (Math.abs(themeT - dark) > 0.002) moving = true;
      if (still) { mx = tx; my = ty; } else { mx += (tx - mx) * 0.08; my += (ty - my) * 0.08; } if (Math.abs(tx - mx) > 0.5) moving = true;
      gl.uniform2f(U.r, w, h); gl.uniform1f(U.t, still ? 6 : (now - t0) / 1000);
      gl.uniform2f(U.m, mx, my); gl.uniform3fv(U["pk[0]"], new Float32Array(arr)); gl.uniform1f(U.np, peaks.length);
      gl.uniform1f(U.hov, hov); gl.uniform1f(U.dark, dark);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
      if (visible && !document.hidden && (!still || moving)) raf = requestAnimationFrame(frame); else last = 0;
    }
    function kick() { if (!raf) { last = 0; raf = requestAnimationFrame(frame); } }
    if ("IntersectionObserver" in window) new IntersectionObserver(function (es) { visible = es[0].isIntersecting; if (visible) kick(); }).observe(cv);
    document.addEventListener("visibilitychange", function () { if (!document.hidden) kick(); });
    kick();
    }
  }
  document.querySelectorAll("canvas.terrain").forEach(start);
})();
