/* First load: the hero video resolves from noise the way a diffusion sample does.
   One small canvas sits over the video box (css/intro.css); over 12 steps the noise
   falls and its grain gets finer while the poster comes through, coarse first, then
   the canvas fades to the real video underneath and is removed. Without JS, or after
   the run, the page is the static one. */
(function () {
  var d = document, root = d.documentElement;
  var box = d.querySelector('.hero-media .clip-media'), vid = box && box.querySelector('video');
  if (!vid || window.__dreamIntro) return;
  var mq = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)');
  if ((mq && mq.matches) || d.visibilityState === 'hidden') return;
  var r = box.getBoundingClientRect(), vh = window.innerHeight || root.clientHeight;
  if (!r.width || r.bottom <= 0 || r.top >= vh) return;
  var url = vid.getAttribute('poster') || vid.getAttribute('data-poster');
  // cv: the visible canvas at half the box size; sm: the small working canvas of each step,
  // drawn into cv with smoothing so coarse steps read as soft noise, not blocks
  var cv = d.createElement('canvas'), out = cv.getContext && cv.getContext('2d');
  var sm = d.createElement('canvas'), g = sm.getContext && sm.getContext('2d');
  if (!url || !out || !g) return;
  window.__dreamIntro = 1;

  var STEPS = 12, STEP_MS = 150, W0 = 22, W1 = Math.max(W0 + 1, Math.min(420, Math.round(r.width / 2.4)));
  var aspect = r.height / r.width, src = null, mean = [52, 50, 47], done = false, t0 = 0, last = -1, raf, hold;
  cv.className = 'di-noise'; cv.setAttribute('aria-hidden', 'true');
  cv.width = Math.round(r.width / 2); cv.height = Math.round(r.height / 2);

  // cheap normal-ish sample (sum of three uniforms)
  function gauss() { return (Math.random() + Math.random() + Math.random() - 1.5) * 2; }

  // step k: s = noise level (falls fastest in the early steps), w = canvas width (grain gets finer)
  function draw(k) {
    var t = k / (STEPS - 1), s = Math.pow(1 - t, 1.7) * 0.94 + 0.06 * (1 - t);
    var w = Math.round(W0 * Math.pow(W1 / W0, Math.pow(t, 0.85))), h = Math.max(4, Math.round(w * aspect));
    sm.width = w; sm.height = h;
    var img = null;
    if (src) { g.drawImage(src, 0, 0, w, h); try { img = g.getImageData(0, 0, w, h); } catch (e) { img = null; } }
    var has = !!img;
    if (!img) img = g.createImageData(w, h);
    var p = img.data, a = 1 - s, amp = 88 * s;
    for (var i = 0; i < p.length; i += 4) {
      var n = gauss() * 0.85;
      for (var c = 0; c < 3; c++) {
        p[i + c] = a * (has ? p[i + c] : mean[c]) + s * mean[c] + amp * (n + gauss() * 0.22);
      }
      p[i + 3] = 255;
    }
    g.putImageData(img, 0, 0);
    out.imageSmoothingEnabled = true; out.imageSmoothingQuality = 'high';
    out.drawImage(sm, 0, 0, cv.width, cv.height);
  }

  function finish() {
    if (done) return; done = true;
    cancelAnimationFrame(raf); clearTimeout(hold);
    if (cv.parentNode) cv.parentNode.removeChild(cv);
  }
  function fadeOut() {
    cancelAnimationFrame(raf); clearTimeout(hold);
    cv.style.opacity = '0';
    setTimeout(finish, 300);
  }
  function tick(now) {
    if (done) return;
    if (!t0) t0 = now;
    var k = Math.min(STEPS - 1, Math.floor((now - t0) / STEP_MS));
    if (k !== last) { last = k; draw(k); }
    if (now - t0 >= STEPS * STEP_MS) { fadeOut(); return; }
    raf = requestAnimationFrame(tick);
  }

  draw(0);
  box.appendChild(cv);

  // the poster is the image that comes through; the steps begin once it has loaded
  var im = new Image();
  im.onload = function () {
    if (done || src) return;
    try {
      var m = d.createElement('canvas').getContext('2d');
      m.canvas.width = m.canvas.height = 1; m.drawImage(im, 0, 0, 1, 1);
      var q = m.getImageData(0, 0, 1, 1).data; mean = [q[0], q[1], q[2]];
    } catch (e) {}
    src = im; clearTimeout(hold);
    raf = requestAnimationFrame(tick);
  };
  im.onerror = fadeOut;
  hold = setTimeout(fadeOut, 1200);
  im.src = url;

  addEventListener('pageshow', function (e) { if (e.persisted) finish(); });
  d.addEventListener('visibilitychange', function () { if (d.visibilityState === 'hidden') finish(); });
})();
