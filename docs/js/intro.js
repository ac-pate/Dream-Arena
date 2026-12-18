/* Title resolves out of noise on first load (see css/intro.css). Cleans up
   after itself so the page ends identical to the static render. */
(function () {
  var d = document, root = d.documentElement, t = d.getElementById('dream-title');
  if (!t || window.__dreamIntro) return;
  var mq = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)');
  if ((mq && mq.matches) || d.visibilityState === 'hidden') return;
  var r = t.getBoundingClientRect();
  if (r.bottom <= 0 || r.top >= (window.innerHeight || root.clientHeight)) return;
  window.__dreamIntro = 1;

  // hero items to settle after the title, in document order
  var items = [], hero = d.getElementById('dream-hero');
  if (hero) {
    var box = hero;
    while (box.children.length === 1 && box.firstElementChild.contains(t)) box = box.firstElementChild;
    for (var i = 0; i < box.children.length; i++) {
      var c = box.children[i];
      if (c.contains(t)) continue;
      if (c.getBoundingClientRect().top > (window.innerHeight || 900)) break;
      items.push(c);
    }
  }

  // small tile of grain for the glyph mask
  var noise = '';
  try {
    var cv = d.createElement('canvas'); cv.width = cv.height = 80;
    var g = cv.getContext('2d'), im = g.createImageData(80, 80), p = im.data;
    for (var k = 0; k < p.length; k += 4) {
      var q = Math.random();
      if (q < .3) { var w = q < .12; p[k] = 255; p[k + 1] = w ? 250 : 176; p[k + 2] = w ? 240 : 80; p[k + 3] = 255; }
    }
    g.putImageData(im, 0, 0); noise = 'url(' + cv.toDataURL() + ')';
  } catch (e) {}

  t.setAttribute('data-di', t.textContent.trim());
  if (noise) t.style.setProperty('--di-noise', noise);
  items.forEach(function (el, j) {
    el.classList.add('di-item');
    if (el.querySelector('video,img,canvas') && !el.querySelector('p,a')) el.classList.add('di-media');
    el.style.setProperty('--di-d', (430 + j * 40) + 'ms');
  });
  root.classList.add('di-pre');

  var started = false, timer;
  function finish() {
    clearTimeout(timer);
    root.classList.remove('di-pre', 'di-run');
    t.removeAttribute('data-di'); t.style.removeProperty('--di-noise');
    if (!t.getAttribute('style')) t.removeAttribute('style');
    items.forEach(function (el) {
      el.classList.remove('di-item', 'di-media'); el.style.removeProperty('--di-d');
      if (!el.getAttribute('style')) el.removeAttribute('style');
      if (!el.getAttribute('class')) el.removeAttribute('class');
    });
  }
  function go() {
    if (started) return; started = true;
    requestAnimationFrame(function () {
      root.classList.add('di-run'); root.classList.remove('di-pre');
      timer = setTimeout(finish, Math.max(640, 430 + items.length * 40 + 260));
    });
  }
  setTimeout(go, 150);
  if (d.fonts && d.fonts.ready) d.fonts.ready.then(go, go); else go();
  addEventListener('pageshow', function (e) { if (e.persisted) finish(); });
  d.addEventListener('visibilitychange', function () { if (d.visibilityState === 'hidden') finish(); });
})();
