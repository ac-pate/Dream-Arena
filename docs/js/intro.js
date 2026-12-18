/* First load: the whole page resolves from noise, the way a diffusion sample forms.
   The inline script in <head> decides whether to run (not for reduced motion, a hidden tab or a URL with a
   #section) and sets html.di-on, whose CSS cover (css/intro.css) makes the first frame noise. This script
   swaps that cover for one low-resolution canvas scaled to the viewport and runs 12 steps of 150 ms: the
   noise fades, its grain gets finer and its colour settles towards the
   page colour, while the real page underneath comes through blurred first and then sharp. At the end the
   canvas, the classes and the filter are removed, so the page is exactly the static one. */
(function () {
  var d = document, root = d.documentElement;
  if (!root.classList.contains('di-on') || window.__diRun) return;
  window.__diRun = 1;
  var cv = d.createElement('canvas'), g = cv.getContext && cv.getContext('2d');
  // too late (slow load) or no canvas: just show the page
  if (!g || (window.performance && performance.now() > 2600)) { root.classList.remove('di-on'); return; }

  var STEPS = 12, STEP_MS = 150;
  var vw = root.clientWidth || innerWidth, vh = innerHeight || root.clientHeight;
  var W0 = 20, W1 = Math.max(W0 + 1, Math.min(360, Math.round(vw / 4))), aspect = vh / vw;
  var A = [72, 68, 63], B = [27, 27, 27];                // noise mean: warm grey -> page colour #1B1B1B
  var BLUR = [16, 16, 10, 10, 6, 6, 3, 3, 1.5, 1.5, 0, 0]; // few discrete values, page side
  var done = false, t0 = 0, last = -1, raf, guard, blur = -1;

  cv.className = 'di-noise'; cv.setAttribute('aria-hidden', 'true');

  function gauss() { return (Math.random() + Math.random() + Math.random() - 1.5) * 2; }

  function draw(k) {
    var t = k / STEPS;
    var w = Math.round(W0 * Math.pow(W1 / W0, t / ((STEPS - 1) / STEPS))), h = Math.max(4, Math.round(w * aspect));
    if (cv.width !== w) cv.width = w;
    if (cv.height !== h) cv.height = h;
    var img = g.createImageData(w, h), p = img.data;
    var mix = Math.pow(t, 0.8), amp = 52 * (1 - t) + 8, base = [];
    for (var c = 0; c < 3; c++) base[c] = A[c] + (B[c] - A[c]) * mix;
    for (var i = 0; i < p.length; i += 4) {
      var n = gauss() * 0.8;
      p[i] = base[0] + amp * (n + gauss() * 0.45);
      p[i + 1] = base[1] + amp * (n + gauss() * 0.45);
      p[i + 2] = base[2] + amp * (n + gauss() * 0.45);
      p[i + 3] = 255;
    }
    g.putImageData(img, 0, 0);
    cv.style.opacity = Math.pow(1 - t, 1.8).toFixed(3);
    if (BLUR[k] !== blur) { blur = BLUR[k]; root.style.setProperty('--di-blur', blur + 'px'); }
  }

  function finish() {
    if (done) return; done = true;
    cancelAnimationFrame(raf); clearTimeout(guard);
    if (cv.parentNode) cv.parentNode.removeChild(cv);
    root.classList.remove('di-on', 'di-blur');
    root.style.removeProperty('--di-blur');
    if (!root.getAttribute('style')) root.removeAttribute('style');
  }
  function tick(now) {
    if (done) return;
    if (!t0) t0 = now;
    var k = Math.floor((now - t0) / STEP_MS);
    if (k >= STEPS) { finish(); return; }
    if (k !== last) { last = k; draw(k); }
    raf = requestAnimationFrame(tick);
  }

  // take over from the CSS cover in the same frame: canvas up, page blurred, cover off
  draw(0); last = 0;
  (d.body || root).appendChild(cv);
  root.classList.add('di-blur');
  root.classList.remove('di-on');
  raf = requestAnimationFrame(tick);
  guard = setTimeout(finish, 3000);                          // never longer than this

  addEventListener('pageshow', function (e) { if (e.persisted) finish(); });
  d.addEventListener('visibilitychange', function () { if (d.visibilityState === 'hidden') finish(); });
})();
