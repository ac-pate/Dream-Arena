/* Scroll-triggered animation of the report figures data, training, replay and stages_viewswap, and of the extra
 * figures ex_replay_episodes, ex_tokenizer and ex_breaks (assets/figs/ex_*.svg, made by tools/export_extras.py).
 *
 * Markup: <figure class="fig" data-fig="training"><div class="fig-stage"></div><figcaption>...</figcaption></figure>
 * The SVG (assets/figs/<name>.svg, made by tools/export_charts.py or tools/export_extras.py) is fetched and inlined into .fig-stage.
 * Its elements carry the choreography as data attributes:
 *   data-anim  sweep | fade | grow-x | grow-y | pop | fade-seq
 *   data-t     start (ms) (fade-seq: one start per child, comma separated), data-dur  duration (ms)
 *   data-x, data-w   sweep: region revealed left to right (svg user units)
 * The SVG is fetched when the figure comes within about one viewport (css/figures.css reserves its height
 * from the viewBox meanwhile). The figure animates once when ~35% of it is visible; the corner button replays it. With
 * prefers-reduced-motion, or on any error, the final static figure is shown. If the fetch fails (file://),
 * the PNG assets/img/<name>.png is shown instead.
 * Base path for the assets: <html data-fig-base="../"> (default: relative to the page).
 * API: window.DreamFigures.replay(name), .finishAll(), .loadAll() (fetch every figure now), .init()
 */
(function () {
  "use strict";
  var NAMES = ["data", "training", "replay", "stages_viewswap",
               "ex_replay_episodes", "ex_tokenizer", "ex_breaks"];
  var SVGNS = "http://www.w3.org/2000/svg";
  var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var base = document.documentElement.getAttribute("data-fig-base") || "";
  var figs = {};

  function easeOut(p) { return 1 - Math.pow(1 - p, 3); }
  function clamp(p) { return p < 0 ? 0 : p > 1 ? 1 : p; }

  function Fig(figure, name) {
    this.figure = figure; this.name = name;
    this.stage = figure.querySelector(".fig-stage") || figure;
    this.items = []; this.raf = 0; this.done = true; this.played = false;
  }

  Fig.prototype.build = function (svg) {
    var self = this, defs = svg.querySelector("defs");
    if (!defs) { defs = document.createElementNS(SVGNS, "defs"); svg.insertBefore(defs, svg.firstChild); }
    var vb = svg.viewBox.baseVal, k = 0;
    var els = svg.querySelectorAll("[data-anim]");
    if (!els.length) throw new Error("no animated elements");
    Array.prototype.forEach.call(els, function (el) {
      var kind = el.getAttribute("data-anim"), dur = +el.getAttribute("data-dur") || 400;
      var ts = (el.getAttribute("data-t") || "0").split(",").map(Number);
      if (kind === "fade-seq") {
        Array.prototype.forEach.call(el.children, function (ch, i) {
          self.items.push({ el: ch, kind: "fade", t: ts[Math.min(i, ts.length - 1)], dur: dur });
        });
        return;
      }
      var it = { el: el, kind: kind, t: ts[0], dur: dur };
      if (kind === "sweep") {
        var cp = document.createElementNS(SVGNS, "clipPath"), r = document.createElementNS(SVGNS, "rect");
        cp.setAttribute("id", self.name + "-sweep-" + (k++));
        cp.setAttribute("clipPathUnits", "userSpaceOnUse");
        r.setAttribute("x", el.getAttribute("data-x")); r.setAttribute("y", vb.y - 50);
        r.setAttribute("height", vb.height + 100); r.setAttribute("width", 0);
        cp.appendChild(r); it.clip = cp; it.rect = r; it.w = +el.getAttribute("data-w");
      } else if (kind === "grow-x" || kind === "grow-y" || kind === "pop") {
        el.style.transformBox = "fill-box";
        el.style.transformOrigin = kind === "grow-x" ? "0% 50%" : kind === "grow-y" ? "50% 100%" : "50% 50%";
      }
      self.items.push(it);
    });
    this.end = Math.max.apply(null, this.items.map(function (it) { return it.t + it.dur; }));
    this.svg = svg; this.defs = defs;
  };

  Fig.prototype.apply = function (it, p) {
    var e = easeOut(p), s = it.el.style;
    switch (it.kind) {
      case "sweep":
        if (!it.clip.parentNode) { this.defs.appendChild(it.clip); it.el.setAttribute("clip-path", "url(#" + it.clip.id + ")"); }
        it.rect.setAttribute("width", it.w * e); break;
      case "fade": s.opacity = e; break;
      case "grow-x": s.transform = "scaleX(" + Math.max(e, 1e-4) + ")"; break;
      case "grow-y": s.transform = "scaleY(" + Math.max(e, 1e-4) + ")"; break;
      case "pop": s.opacity = e; s.transform = "scale(" + (0.6 + 0.4 * e) + ")"; break;
    }
  };

  Fig.prototype.hide = function () {             // start state, only used when motion is allowed
    var self = this;
    this.items.forEach(function (it) { self.apply(it, 0); });
    this.done = false;
  };

  Fig.prototype.finish = function () {           // exact static final state
    cancelAnimationFrame(this.raf); this.raf = 0;
    this.items.forEach(function (it) {
      var s = it.el.style;
      s.opacity = ""; s.transform = "";
      if (it.clip) { it.el.removeAttribute("clip-path"); if (it.clip.parentNode) it.clip.parentNode.removeChild(it.clip); }
    });
    this.done = true;
    if (this.button) this.button.classList.add("is-shown");
  };

  Fig.prototype.play = function () {
    var self = this;
    if (reduce || !this.items.length) { this.finish(); return; }
    try { this.finish(); this.hide(); } catch (err) { this.finish(); return; }
    this.played = true;
    var t0 = null;
    function frame(now) {
      try {
        if (t0 === null) t0 = now;
        var t = now - t0;
        for (var i = 0; i < self.items.length; i++) {
          var it = self.items[i];
          self.apply(it, clamp((t - it.t) / it.dur));
        }
        if (t >= self.end) self.finish(); else self.raf = requestAnimationFrame(frame);
      } catch (err) { self.finish(); }
    }
    this.raf = requestAnimationFrame(frame);
  };

  Fig.prototype.addButton = function () {
    var self = this, b = document.createElement("button");
    b.type = "button"; b.className = "fig-replay";
    b.setAttribute("aria-label", "Replay figure animation"); b.title = "Replay";
    b.innerHTML = '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M13 8a5 5 0 1 1-1.6-3.7" fill="none" ' +
      'stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/><path d="M13.6 1.8v3.6H10" fill="none" ' +
      'stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>';
    b.addEventListener("click", function () { self.play(); });
    this.stage.appendChild(b); this.button = b;
  };

  function label(figure) {
    var cap = figure.querySelector("figcaption");
    return cap ? cap.textContent.replace(/\s+/g, " ").trim().slice(0, 300) : "";
  }

  function fallback(f) {
    if (f.stage.querySelector("img, svg.fig-svg")) return;
    var img = document.createElement("img");
    img.className = "fig-fallback"; img.src = base + "assets/img/" + f.name + ".png";
    img.alt = label(f.figure); img.loading = "lazy";
    f.stage.classList.add("fig-fallback-on");
    f.stage.appendChild(img);
  }

  var io = null;
  if (!reduce && "IntersectionObserver" in window) {
    io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        var f = figs[en.target.getAttribute("data-fig")];
        if (!f || f.played) return;
        var vh = window.innerHeight || 1;
        if (en.isIntersecting && (en.intersectionRatio >= 0.35 || en.intersectionRect.height >= 0.35 * vh)) {
          io.unobserve(en.target); f.play();
        }
      });
    }, { threshold: [0, 0.1, 0.2, 0.35, 0.5] });
  }

  function load(figure) {
    var name = figure.getAttribute("data-fig");
    var f = new Fig(figure, name); figs[name] = f;
    return fetch(base + "assets/figs/" + name + ".svg").then(function (r) {
      if (!r.ok) throw new Error(r.status);
      return r.text();
    }).then(function (txt) {
      var doc = new DOMParser().parseFromString(txt, "image/svg+xml");
      var svg = doc.documentElement;
      if (!svg || svg.nodeName.toLowerCase() !== "svg") throw new Error("bad svg");
      svg = document.importNode(svg, true);
      svg.removeAttribute("width"); svg.removeAttribute("height");
      svg.setAttribute("role", "img"); svg.setAttribute("aria-label", label(figure));
      svg.setAttribute("preserveAspectRatio", "xMidYMid meet");
      f.stage.classList.add("fig-anim");
      f.stage.appendChild(svg);
      if (reduce || !io) return;
      try { f.build(svg); f.hide(); f.addButton(); io.observe(figure); }
      catch (err) { f.finish(); f.items = []; }
    }).catch(function () { fallback(f); });
  }

  // fetch each SVG only when its figure is within about one viewport of the screen
  var near = "IntersectionObserver" in window ? new IntersectionObserver(function (entries) {
    entries.forEach(function (en) {
      if (!en.isIntersecting) return;
      near.unobserve(en.target);
      if (!figs[en.target.getAttribute("data-fig")]) load(en.target);
    });
  }, { rootMargin: "100% 0px" }) : null;

  function init() {
    var list = document.querySelectorAll("figure.fig[data-fig]");
    Array.prototype.forEach.call(list, function (fig) {
      var name = fig.getAttribute("data-fig");
      if (NAMES.indexOf(name) < 0 || figs[name] || fig._dfQueued) return;
      fig._dfQueued = true;
      if (near) near.observe(fig); else load(fig);
    });
  }

  function loadAll() {                           // e.g. before printing: every figure, now
    var list = document.querySelectorAll("figure.fig[data-fig]");
    return Promise.all(Array.prototype.map.call(list, function (fig) {
      var name = fig.getAttribute("data-fig");
      if (NAMES.indexOf(name) < 0 || figs[name]) return null;
      if (near) near.unobserve(fig);
      return load(fig);
    }));
  }

  function finishAll() { Object.keys(figs).forEach(function (k) { if (!figs[k].done) figs[k].finish(); }); }
  window.addEventListener("beforeprint", function () { finishAll(); loadAll().then(finishAll); });
  window.DreamFigures = {
    replay: function (name) { if (figs[name]) figs[name].play(); },
    finishAll: finishAll, init: init, loadAll: loadAll
  };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})();
