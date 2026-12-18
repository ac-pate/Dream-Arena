/* First load: the content forms out of noise, the way a diffusion sample does.
   The inline script in <head> decides whether to run (not for reduced motion, a hidden tab, a bfcache restore
   or a URL with a #section) and sets html.di-on, which only makes the content transparent (css/intro.css);
   the page background is never touched. This script puts an SVG filter on each block in the first viewport
   (nav text, title, tagline, byline, buttons, hero video, paragraphs): noise confined to the block's own
   glyphs or box (its dilated, blurred alpha) mixed with the block's own pixels, blurred at first. 12 steps of
   150 ms: the noise weight drops fast, its grain gets finer, the shape tightens and the blur goes, then the
   filters and classes are removed so the page is exactly the static one. Blocks further down are left alone. */
(function () {
  var d = document, root = d.documentElement;
  if (!root.classList.contains('di-on') || window.__diRun) return;
  window.__diRun = 1;
  var reveal = function () { root.classList.remove('di-on'); };
  if (window.performance && performance.now() > 2600) { reveal(); return; }   // slow load: just show it

  var STEPS = 12, STEP_MS = 150, vh = innerHeight || root.clientHeight;
  var q = /[?&]intro_t=(\d+)/.exec(location.search), freeze = q ? +q[1] : -1;  // test hook: hold one moment
  var svgOK = window.CSS && CSS.supports && CSS.supports('filter', 'url(#x)');

  // blocks: descend through layout containers, keep the outermost content blocks that touch the first viewport
  var blocks = [], BLOCKY = /^(P|H[1-6]|FIGURE|DIV|UL|OL|TABLE|PRE|BLOCKQUOTE)$/;
  function near(el) { var r = el.getBoundingClientRect(); return r.bottom > 0 && r.top < vh && r.height > 0; }
  function walk(el) {
    for (var c = el.firstElementChild; c; c = c.nextElementSibling) {
      if (!near(c)) continue;
      var container = /^(HEADER|SECTION|DIV)$/.test(c.tagName) && !/\b(fig|clip)\b/.test(c.className) &&
        [].some.call(c.children, function (k) { return BLOCKY.test(k.tagName); });
      if (container || c.tagName === 'FIGURE') walk(c);           // a figure: media box and caption separately
      else if (!/^(SCRIPT|STYLE|NOSCRIPT)$/.test(c.tagName)) blocks.push(c);
    }
  }
  var nav = d.querySelector('.nav-inner'), main = d.getElementById('main');
  if (nav) blocks.push.apply(blocks, nav.children);
  if (main) walk(main);

  // the filters: one for text (near white grain, a little colour) and one for boxes with video or images
  var F = '<feTurbulence type="fractalNoise" numOctaves="2" baseFrequency=".1" seed="1"/>' +
    '<feColorMatrix values="%M" result="n"/>' +
    '<feMorphology in="SourceAlpha" operator="dilate" radius="6"/><feGaussianBlur stdDeviation="3"/>' +
    '<feComposite in="n" operator="in" result="m"/>' +
    '<feGaussianBlur in="SourceGraphic" stdDeviation="8" result="s"/>' +
    '<feComposite in="s" in2="m" operator="arithmetic" k2="0" k3="1"/>';
  function filt(id, m) {
    return '<filter id="' + id + '" x=".1%" y="-30%" width="99.8%" height="160%" color-interpolation-filters="sRGB">' +
      F.replace('%M', m) + '</filter>';
  }
  var box = d.createElement('div');
  box.setAttribute('aria-hidden', 'true');
  box.style.cssText = 'position:absolute;width:0;height:0;overflow:hidden';
  box.innerHTML = '<svg width="0" height="0">' +
    filt('di-t', '3 .35 0 0 -.98  3 0 .35 0 -.98  3 0 0 0 -.83  0 0 0 3 -.65') +
    filt('di-v', '1.7 1 0 0 -.9  0 1.7 1 0 -.9  1 0 1.7 0 -.88  0 0 0 0 1') + '</svg>';
  var P = [].slice.call(box.querySelectorAll('filter')).map(function (f) {
    var e = f.children; return { tb: e[0], mo: e[2], mb: e[3], sb: e[5], ar: e[6] };
  });

  var mode = svgOK ? 'svg' : 'blur', done = false, t0 = 0, last = -1, prev = 0, slow = 0, raf, guard, cost = [];
  function cls(on) {
    blocks.forEach(function (b) {
      b.classList.remove('di-t', 'di-v');
      if (!on || mode === 'blur') { b.style.removeProperty('filter'); b.style.removeProperty('opacity'); }
      if (!b.getAttribute('style')) b.removeAttribute('style');
      if (on && mode === 'svg') b.classList.add(b.querySelector('video,img,canvas') ? 'di-v' : 'di-t');
    });
  }
  function draw(k) {
    var c0 = performance.now(), s = k / STEPS, u = 1 - s, nw = u * u;           // noise weight: most goes early
    if (mode === 'blur') blocks.forEach(function (b) {                         // inline: restyles only these
      b.style.filter = 'blur(' + Math.round(12 * Math.pow(u, 1.5) * 2) / 2 + 'px)';
      b.style.opacity = (1 - nw * 0.85).toFixed(2);
    });
    else P.forEach(function (p) {
      p.tb.setAttribute('baseFrequency', (0.1 * Math.pow(8, s)).toFixed(3));  // coarse grain -> fine grain
      p.tb.setAttribute('seed', k + 1);                                         // fresh noise every step
      p.mo.setAttribute('radius', Math.max(1, Math.round(7 * u)));             // blobs -> the glyphs' own shape
      p.mb.setAttribute('stdDeviation', (3 * u + 0.3).toFixed(2));
      p.sb.setAttribute('stdDeviation', (Math.round(8 * Math.pow(u, 1.5) * 2) / 2)); // rough form -> sharp
      p.ar.setAttribute('k2', (1 - nw).toFixed(3));
      p.ar.setAttribute('k3', nw.toFixed(3));
    });
    cost.push(+(performance.now() - c0).toFixed(2));
  }
  function finish() {
    if (done) return; done = true;
    cancelAnimationFrame(raf); clearTimeout(guard);
    cls(false); reveal();
    if (box.parentNode) box.parentNode.removeChild(box);
    window.__diCost = cost; window.__diMode = mode;
  }
  function tick(now) {
    if (done) return;
    if (!t0) t0 = now;
    // SVG filters too slow here (some Safari builds): after 3 very slow frames in the first half (one slow
    // frame is usually just page load), switch to the plain stepped blur for the rest
    if (mode === 'svg' && last < 6 && prev && now - prev > 120 && ++slow >= 3) { mode = 'blur'; cls(true); draw(last); }
    prev = now;
    if (last < 0 || now - t0 >= STEP_MS) {                    // one step at a time, none skipped on a slow frame
      if (++last >= STEPS) { finish(); return; }
      t0 = now; draw(last);
    }
    raf = requestAnimationFrame(tick);
  }

  if (!blocks.length) { reveal(); return; }
  (d.body || root).appendChild(box);
  if (freeze >= 0) {                                          // test hook: render one step and hold it
    if (freeze >= STEPS * STEP_MS) { finish(); return; }
    draw(Math.floor(freeze / STEP_MS)); cls(true); reveal(); return;
  }
  draw(0); last = 0; cls(true); reveal();                     // same task: filters on, content visible
  raf = requestAnimationFrame(tick);
  guard = setTimeout(finish, 3000);                           // never longer than this
  addEventListener('pageshow', function (e) { if (e.persisted) finish(); });
  d.addEventListener('visibilitychange', function () { if (d.visibilityState === 'hidden') finish(); });
  addEventListener('hashchange', finish);
})();
