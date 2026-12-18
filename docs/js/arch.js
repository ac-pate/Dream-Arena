/* Animated Figure 1: the world model taking one dream step, again and again.
 *
 * Base layer : assets/arch/arch.svg, the report figure exported from matplotlib (text as paths). Every raster in
 *              it (photos, latent grids, noise / next patches, state bar, action chunk) is a placeholder that is
 *              re-filled here; elements we animate carry ids (layout.json lists them).
 * Live layer : six <canvas> tiles (real row left, dream row right) drawn from one video (assets/arch/strip.mp4:
 *              real row on top of dream row, so all six views stay frame-locked), the dimmed back copies of the
 *              past frames, and the cell rasters (latent grids, noise / next, state, chunk; 1 canvas pixel per
 *              cell, scaled with image-rendering: pixelated). All are <canvas> elements laid over their boxes, so
 *              nothing is ever encoded to a data URL. An overlay SVG on top holds everything the base draws above
 *              those boxes (grid lines, borders, label chips) plus every element that moves per frame.
 * Cost       : nothing is read back from the video at run time (a GPU readback stalls the main thread): the latent
 *              grids and the flow target of every step are precomputed in assets/arch/latents.png (read once at
 *              build). Each video frame is converted once into an offscreen canvas and copied to the six tiles;
 *              the rest is putImageData of tiny ImageData, canvas-to-canvas copies and cached SVG writes.
 * Loading    : nothing is fetched until the figure is within about one viewport (a small WebP poster shows
 *              while the SVG and video load); the 1 MB arch.png is only used for the static fallback.
 * Clock      : the video's currentTime. One dream step = STEP_FRAMES video frames; at PLAY_RATE that is ~1.6 s, in
 *              which a pulse walks left to right: cameras -> encoder -> latents -> tokens -> transformer -> 8 Euler
 *              steps -> decoder -> dream, and the new step loops back into the context.
 */
(function () {
  "use strict";
  var stage = document.getElementById("arch-stage");
  if (!stage) return;

  var SCRIPT = document.currentScript && document.currentScript.src;
  var BASE = new URL("../assets/arch/", SCRIPT || (location.href)).href;
  var NS = "http://www.w3.org/2000/svg";
  var FPS = 15, PLAY_RATE = 0.5, STEP_FRAMES = 12;        // 12 frames / (15 fps * 0.5) = 1.6 s per dream step
  var START_T = 75 / 15;
  var VB_W = 504, VB_H = 291;
  var PFX = "ax-";
  var VIEWS = ["top", "left", "right"];
  // crop of each view in strip.mp4 (804 x 352): real row y 0-175, dream row y 176-351
  var SRC = { top: [0, 320], left: [320, 242], right: [562, 242] };
  var reduce = (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) ||
    /arch-static/.test(location.hash);           // test hook

  // ------------------------------------------------------------------ small helpers
  function el(tag, attrs, parent) {
    var e = document.createElementNS(NS, tag);
    for (var k in attrs) e.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(e);
    return e;
  }
  // style / attribute writes that skip unchanged values (most per-frame values repeat for many frames)
  function css(e, k, v) { var c = "__s" + k; if (e[c] !== v) { e[c] = v; e.style[k] = v; } }
  function att(e, k, v) { var c = "__a" + k; if (e[c] !== v) { e[c] = v; e.setAttribute(k, v); } }
  function clamp(x, a, b) { return x < a ? a : x > b ? b : x; }
  function smooth(x) { x = clamp(x, 0, 1); return x * x * (3 - 2 * x); }
  function win(u, a, b) { return u >= a && u <= b ? (u - a) / (b - a) : -1; }       // progress in [a, b] or -1
  function bump(u, c, w) { var d = (u - c) / w; return Math.exp(-d * d); }          // soft pulse around c
  function hex(c) { c = c.replace("#", ""); return [parseInt(c.substr(0, 2), 16), parseInt(c.substr(2, 2), 16), parseInt(c.substr(4, 2), 16)]; }
  function mix(a, b, t) { return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t]; }
  function rgb(c) { return "rgb(" + (c[0] | 0) + "," + (c[1] | 0) + "," + (c[2] | 0) + ")"; }
  function cmap(stops) {                      // linear colormap like matplotlib's LinearSegmentedColormap.from_list
    var s = stops.map(hex), n = s.length - 1;
    return function (v) {
      v = clamp(v, 0, 1) * n; var i = Math.min(n - 1, Math.floor(v));
      return mix(s[i], s[i + 1], v - i);
    };
  }
  function rng(seed) {                        // small deterministic PRNG (mulberry32)
    return function () {
      seed |= 0; seed = (seed + 0x6D2B79F5) | 0;
      var t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  // ------------------------------------------------------------------ DOM skeleton
  stage.innerHTML = "";
  var root = document.createElement("div");
  root.className = "arch-root";
  stage.appendChild(root);
  // placeholder / fallback image: no src until needed (poster when near the viewport, arch.png when static)
  var still = document.createElement("img");
  still.className = "arch-static";
  still.alt = "Overview of Dream Arena: past camera frames are encoded to latents, turned into tokens, processed by a diffusion transformer and sampled by flow matching into the next frames, which the X-VLA policy acts on.";
  still.decoding = "async";
  still.width = 1400; still.height = 808;
  root.appendChild(still);
  function setStill(name) { if (still.getAttribute("data-src") !== name) { still.setAttribute("data-src", name); still.src = BASE + name; } }
  var btn = document.createElement("button");
  btn.type = "button";
  btn.className = "arch-btn";
  root.appendChild(btn);
  var ICON_PLAY = '<svg viewBox="0 0 12 12" aria-hidden="true"><path d="M3 1.6v8.8L10.4 6z" fill="currentColor"/></svg>';
  var ICON_PAUSE = '<svg viewBox="0 0 12 12" aria-hidden="true"><path d="M2.6 1.6h2.4v8.8H2.6zM7 1.6h2.4v8.8H7z" fill="currentColor"/></svg>';
  function setBtn(playing) {
    var isStatic = root.classList.contains("is-static");
    btn.innerHTML = playing ? ICON_PAUSE : ICON_PLAY + (isStatic ? '<span class="arch-btn-label">Play animation</span>' : "");
    btn.setAttribute("aria-label", playing ? "Pause the animation" : "Play the animation");
    btn.title = playing ? "Pause" : "Play";
  }
  setBtn(false);

  var state = {
    built: false, building: false, failed: false,
    userPaused: false, inView: false, pageVisible: !document.hidden,
    running: false, raf: 0, ready: false
  };
  var X = {};          // everything built in build()

  function goStatic() {
    root.classList.add("is-static");
    root.classList.remove("is-live");
    still.loading = "lazy";
    setStill("arch.png");
    setBtn(false);
  }

  // px per figure point (also used before the figure is built: the button sits on that grid)
  function sizeU() {
    var w = root.clientWidth;
    if (w) root.style.setProperty("--u", (w / VB_W) + "px");
    if (X.tiles) sizeTiles(w);
  }
  if (window.ResizeObserver) new ResizeObserver(sizeU).observe(root);
  else window.addEventListener("resize", sizeU);
  sizeU();

  btn.addEventListener("click", function () {
    if (root.classList.contains("is-static")) {
      root.classList.remove("is-static");
      state.userPaused = false; reduce = false;
      ensureBuilt(true);
      return;
    }
    state.userPaused = !state.userPaused;
    update();
  });

  if (reduce) goStatic();

  // ------------------------------------------------------------------ build
  function ensureBuilt(userGesture) {
    if (state.built) { update(userGesture); return; }
    if (state.building) return;
    state.building = true;
    Promise.all([
      fetch(BASE + "arch.svg").then(function (r) { if (!r.ok) throw new Error("svg " + r.status); return r.text(); }),
      fetch(BASE + "layout.json").then(function (r) { if (!r.ok) throw new Error("layout " + r.status); return r.json(); }),
      loadLatents()
    ]).then(function (res) {
      X.lat = res[2];
      build(res[0], res[1]);
      state.built = true;
      update(userGesture);
    }).catch(function (e) {
      if (window.console) console.warn("[arch] static figure:", e);
      state.failed = true; goStatic();
    });
  }

  function build(svgText, L) {
    X.L = L;
    // prefix every id so they cannot clash with the rest of the page
    svgText = svgText.replace(/<\?xml[^>]*>/, "").replace(/<!DOCTYPE[^>]*>/, "")
      .replace(/<metadata>[\s\S]*?<\/metadata>/, "")
      .replace(/\sid="([^"]+)"/g, ' id="' + PFX + '$1"')
      .replace(/url\(#/g, "url(#" + PFX)
      .replace(/href="#/g, 'href="#' + PFX);
    var live = document.createElement("div");
    live.className = "arch-live";
    live.setAttribute("aria-hidden", "true");
    live.innerHTML = svgText;
    var svg = live.querySelector("svg");
    svg.removeAttribute("width"); svg.removeAttribute("height");
    svg.setAttribute("class", "arch-base");
    svg.setAttribute("preserveAspectRatio", "none");
    X.svg = svg;
    function g(id) { return svg.querySelector("#" + PFX + id) || (X.over && X.over.querySelector("#" + PFX + id)); }
    X.g = g;

    // video source (hidden; frames are drawn into the tiles)
    var video = document.createElement("video");
    video.className = "arch-video";
    video.muted = true; video.defaultMuted = true; video.loop = true; video.playsInline = true;
    video.setAttribute("muted", ""); video.setAttribute("playsinline", ""); video.setAttribute("webkit-playsinline", "");
    video.preload = "auto";
    video.defaultPlaybackRate = PLAY_RATE;      // load() resets playbackRate to this
    video.src = BASE + "strip.mp4";
    live.appendChild(video);
    X.video = video;
    X.frame = document.createElement("canvas");       // one decoded frame of the strip (804 x 352)
    X.frame.width = 804; X.frame.height = 352;
    X.frameCtx = X.frame.getContext("2d", { alpha: false });

    var B = L.boxes;
    // a canvas laid exactly over a box of the figure (in % of the stage, so it scales with it); hides the base image
    function boxCanvas(b, cls, w, h) {
      var c = document.createElement("canvas");
      c.className = cls;
      c.style.left = (b.x / VB_W * 100) + "%";
      c.style.top = (b.y / VB_H * 100) + "%";
      c.style.width = (b.w / VB_W * 100) + "%";
      c.style.height = (b.h / VB_H * 100) + "%";
      if (w) { c.width = w; c.height = h; }
      live.appendChild(c);
      var im = b.img && g(b.img); if (im) im.setAttribute("visibility", "hidden");
      return c;
    }
    X.boxCanvas = boxCanvas;
    setupRasters(L);           // cell rasters (below the tiles in the DOM; they never overlap)

    // the three dimmed copies behind each front tile (frames of earlier steps), back of the stack first
    X.back = {};
    VIEWS.forEach(function (v) {
      X.back[v] = [0, 1, 2].map(function (k) {
        var b = B["past-" + v + "-" + k];
        var c = boxCanvas(b, "arch-tile arch-back", Math.round(b.w * 4), Math.round(b.h * 4));
        return { c: c, ctx: c.getContext("2d") };
      });
    });

    // what the base draws above the back copies but below the front tile: their borders and the camera arrows
    // (the front tile covers the back borders, as in the live figure so far)
    var mid = el("svg", { viewBox: "0 0 " + VB_W + " " + VB_H, preserveAspectRatio: "none", "class": "arch-over" });
    live.appendChild(mid);
    VIEWS.forEach(function (v) {
      ["past-" + v + "-0-1", "past-" + v + "-1-1", "past-" + v + "-2-1", "arr-cam-" + v + "-1", "arr-cam-" + v + "-0"]
        .forEach(function (id) { var n = g(id); if (n) mid.appendChild(n); });
    });

    // tiles: real (left, front of each stack) and dream (right)
    X.tiles = [];
    VIEWS.forEach(function (v) {
      [["real", "past-" + v + "-3", 0], ["dream", "dream-" + v, 176]].forEach(function (d) {
        var b = B[d[1]];
        var c = boxCanvas(b, "arch-tile");
        X.tiles.push({ c: c, ctx: c.getContext("2d"), sx: SRC[v][0], sy: d[2], sw: SRC[v][1], sh: 176, b: b, row: d[0], view: v });
      });
    });

    // overlay SVG: borders and chips of the live tiles, then everything that moves every frame (in figure order)
    var over = el("svg", { viewBox: "0 0 " + VB_W + " " + VB_H, preserveAspectRatio: "none", "class": "arch-over" });
    live.appendChild(over);
    X.over = over;
    var moveIds = [];
    VIEWS.forEach(function (v) { moveIds.push("past-" + v + "-3-1", "chip-" + v, "dream-" + v + "-1"); });
    // everything the base draws after (above) a canvas-replaced raster and overlapping it must sit above the
    // canvases too: grid lines and borders of the latent stacks and of noise / next / state / chunk (found from
    // document order + bounding boxes; the back copies' borders and the camera arrows are in the middle layer)
    var stillAbove = ["noise-1", "noise-2", "next-1", "next-2", "state-1", "state-2", "chunk-1", "chunk-2"];
    VIEWS.forEach(function (v) {
      ["1-0", "0-1", "2-0", "1-1", "3-1", "2-1", "3-2"].forEach(function (s) { stillAbove.push("lat-" + v + "-" + s); });
    });
    var animated = ["arr-loop", "loop-label", "tok", "tok-sa", "tok-frame", "att", "node", "mlp", "cond-t", "cond-s",
      "cond-a", "dot", "xvla-box", "xvla-net", "xvla-text"];
    stillAbove.forEach(function (id) { if (g(id)) moveIds.push(id); });
    // collect every gid that starts with one of these names, keep document order
    var all = svg.querySelectorAll("[id^='" + PFX + "']");
    for (var i = 0; i < all.length; i++) {
      var id = all[i].id.slice(PFX.length);
      for (var j = 0; j < animated.length; j++) {
        var a = animated[j];
        if (id === a || id.indexOf(a + "-") === 0) {
          if (a === "tok" && /^tok-(sep|past|next|sa-label)/.test(id)) continue;
          if (a === "dot" && !/^dot-\d$/.test(id)) continue;
          if (a === "node" && !/^node-\d+$/.test(id)) continue;
          if (a === "att" && !/^att-\d+$/.test(id)) continue;
          if (a === "mlp" && !/^mlp-\d+$/.test(id)) continue;
          moveIds.push(id); break;
        }
      }
    }
    // keep figure z-order: sort by position in the base document
    var order = {};
    for (i = 0; i < all.length; i++) order[all[i].id.slice(PFX.length)] = i;
    var front = moveIds.slice(0, 9);
    var rest = moveIds.slice(9).filter(function (id, k, arr) { return arr.indexOf(id) === k; });
    rest.sort(function (p, q) { return order[p] - order[q]; });
    X.fxUnder = el("g", {}, over);            // pulses drawn under the moved groups
    rest.forEach(function (id) { var n = g(id); if (n) over.appendChild(n); });
    front.forEach(function (id) { var n = g(id); if (n) over.appendChild(n); });
    X.fx = el("g", {}, over);                 // pulses and highlights on top

    root.insertBefore(live, btn);
    X.live = live;

    setupAnim(L);
    sizeU();

    video.addEventListener("error", function () { state.failed = true; goStatic(); });
  }

  function sizeTiles(w) {
    if (!w) return;
    var dpr = Math.min(window.devicePixelRatio || 1, 2);
    X.tiles.forEach(function (t) {
      var cw = Math.max(8, Math.round(Math.min(t.sw, t.b.w / VB_W * w * dpr)));
      var ch = Math.max(8, Math.round(cw * t.b.h / t.b.w));
      if (t.c.width !== cw || t.c.height !== ch) { t.c.width = cw; t.c.height = ch; t.drawn = -1; }
    });
    X.lastFrame = -1;
  }

  // ------------------------------------------------------------------ cell rasters (latent grids etc.) as <canvas>
  // one canvas pixel per cell, scaled up by CSS (image-rendering: pixelated); the grid lines stay in the SVG
  function setupRasters(L) {
    var B = L.boxes, C = L.colors;
    X.seq = cmap(C.seq);
    X.amberMap = cmap([C.panel2, C.amber]);
    X.lavMap = cmap([C.panel2, C.lavender]);
    X.chunkMap = cmap([C.panel2, C.lavender, C.lav_hi]);
    X.rasters = {};
    function raster(key, boxName) {
      var b = B[boxName], c = X.boxCanvas(b, "arch-cells", b.nx, b.ny), ctx = c.getContext("2d");
      X.rasters[key] = { b: b, c: c, ctx: ctx, img: ctx.createImageData(b.nx, b.ny), nx: b.nx, ny: b.ny };
    }
    VIEWS.forEach(function (v) { raster("lat-" + v, "lat-" + v + "-3"); });
    raster("noise", "noise");
    raster("next", "next");
    raster("state", "state");
    raster("chunk", "chunk");
    // regions of one step in latents.png (see tools/export_arch.py): real top, left, right; dream top
    var x = 0;
    X.rdRegions = [["top", 0], ["left", 0], ["right", 0], ["top", 176]].map(function (d) {
      var r = X.rasters["lat-" + d[0]], o = { view: d[0], sy: d[1], x: x, nx: r.nx, ny: r.ny };
      x += r.nx; return o;
    });
  }

  // latents.png -> one byte per cell (read once, when the figure is built)
  function loadLatents() {
    return new Promise(function (res) {
      var img = new Image();
      img.onload = function () {
        try {
          var c = document.createElement("canvas"); c.width = img.width; c.height = img.height;
          var ctx = c.getContext("2d", { willReadFrequently: true });
          ctx.drawImage(img, 0, 0);
          var d = ctx.getImageData(0, 0, c.width, c.height).data, g = new Uint8Array(c.width * c.height);
          for (var i = 0; i < g.length; i++) g[i] = d[i * 4];
          res({ g: g, w: c.width, rows: 22, steps: Math.floor(c.height / 22) });
        } catch (e) { res(null); }
      };
      img.onerror = function () { res(null); };
      img.src = BASE + "latents.png";
    });
  }

  function paintCells(r, vals, colorFn) {          // vals: ny rows of nx values (row 0 = top)
    var d = r.img.data, nx = r.nx, i = 0, j = 0;
    for (var y = 0; y < r.ny; y++) for (var x = 0; x < nx; x++, i++, j += 4) {
      var c = colorFn(vals[i], x, y);
      d[j] = c[0]; d[j + 1] = c[1]; d[j + 2] = c[2]; d[j + 3] = 255;
    }
    r.ctx.putImageData(r.img, 0, 0);
  }

  // latent grids of step n, like the figure's lum_grid (box-pooled luminance, min-max normalised, 0.15 + 0.8 g):
  // precomputed per step from strip.mp4, so nothing is read back from the video at run time
  function readLatents(n) {
    var R = X.rdRegions, P = X.lat, out = [];
    for (var k = 0; k < R.length; k++) {
      var g = R[k];
      if (!P) { out.push(proceduralGrid(g.nx, g.ny, g.view, g.sy ? "dream" : "real")); continue; }
      var o = new Float32Array(g.nx * g.ny), s = ((n % P.steps) + P.steps) % P.steps, base = s * P.rows * P.w + g.x;
      for (var y = 0; y < g.ny; y++) for (var x = 0; x < g.nx; x++) o[y * g.nx + x] = 0.15 + 0.8 * P.g[base + y * P.w + x] / 255;
      out.push(o);
    }
    return out;
  }
  function proceduralGrid(nx, ny, view, row) {       // file:// or no video: a slowly drifting smooth field
    var out = new Float32Array(nx * ny), t = (X.step || 0) * 0.35 + (row === "dream" ? 0.4 : 0) + VIEWS.indexOf(view);
    for (var y = 0; y < ny; y++) for (var x = 0; x < nx; x++) {
      var v = 0.5 + 0.25 * Math.sin(x / nx * 5.0 + t) * Math.cos(y / ny * 4.0 - t * 0.7) + 0.2 * Math.sin((x + y) / 6 + t * 1.3);
      out[y * nx + x] = 0.15 + 0.8 * clamp(v, 0, 1);
    }
    return out;
  }

  // ------------------------------------------------------------------ animated elements
  function setupAnim(L) {
    var g = X.g, ids = L.ids;
    function nodes(name) { return (ids[name] || []).map(g).filter(Boolean); }
    function firstShape(n) { return n && n.querySelector("path, use"); }
    X.att = nodes("att").map(function (n) { return n.querySelector("path"); });
    X.nodes = nodes("node").map(function (n) { return n.querySelector("path"); });
    X.mlp = g("mlp-0") ? nodes("mlp") : [];
    X.mlpGroup = el("g", {}, X.over);
    X.mlp.forEach(function (n) { X.mlpGroup.appendChild(n); });
    // keep z-order: put the MLP group right after the last attention node
    var lastNode = X.nodes.length ? X.nodes[X.nodes.length - 1].parentNode : null;
    if (lastNode && lastNode.nextSibling) X.over.insertBefore(X.mlpGroup, lastNode.nextSibling);
    var mc = L.boxes.dit; // MLP glyph centre: bx + bw/2 + 12, by + 18 (figure pt) -> svg
    X.mlpC = [mc.x + mc.w / 2 + 12, mc.y + mc.h - 18];
    X.layers = [1, 2, 3].map(function (k) { return firstShape(g("dit-layer-" + k)); });
    X.cond = ["t", "s", "a"].map(function (s) { return { c: firstShape(g("cond-" + s + "-0")), p: L.pts["cond-" + s] }; });
    X.dots = []; for (var i = 0; i < 9; i++) X.dots.push(firstShape(g("dot-" + i)));
    X.tokens = L.tokens.map(function (t) { var n = g(t.id); return { p: n && n.querySelector("path"), t: t }; })
      .filter(function (o) { return o.p; });
    X.tokSa = strokeSet(nodes("tok-sa"));
    X.mlpS = strokeSet(X.mlp);
    X.xvla = firstShape(g("xvla-box-0") || g("xvla-box"));
    X.loopLine = (function () {
      var n = g("arr-loop-1") || g("arr-loop"); return n && n.querySelector("path");
    })();
    X.tokRand = rng(7);
    X.tokBase = X.tokens.map(function (o) { return o.t.a; });
    X.tokNext = X.tokens.map(function (o) { return o.t.a; });

    // pulses: dot + halo travelling along an arrow polyline
    X.paths = {};
    for (var k in L.arrows) X.paths[k] = poly(L.arrows[k]);
    X.pulses = [];
    // playhead on the action chunk and the dimmed "played" columns
    var cb = L.boxes.chunk;
    X.played = el("rect", { x: cb.x, y: cb.y, width: 0, height: cb.h, fill: L.colors.panel, opacity: 0.38 }, X.fxUnder);
    var c2 = g("chunk-2");                     // above the chunk's grid lines, as over the old raster
    if (c2 && c2.parentNode === X.over) X.over.insertBefore(X.played, c2.nextSibling);
    X.playhead = el("rect", { x: cb.x, y: cb.y - 0.6, width: cb.w / 32, height: cb.h + 1.2, fill: "none",
      stroke: L.colors.cream, "stroke-width": 0.5, rx: 0.4, opacity: 0.9 }, X.fx);
    // ring that marks the current Euler step on the arc
    X.eulerHalo = el("circle", { r: 3.4, fill: "none", stroke: L.colors.cream, "stroke-width": 0.45, opacity: 0 }, X.fx);
    // landing flash on the dream tiles
    X.flash = VIEWS.map(function (v) {
      var b = L.boxes["dream-" + v];
      return el("rect", { x: b.x - 0.6, y: b.y - 0.6, width: b.w + 1.2, height: b.h + 1.2, rx: 2.6, fill: "none",
        stroke: L.colors.amber, "stroke-width": 1.4, opacity: 0 }, X.fx);
    });
    // split bar of the offline-data card grows in once
    // remember the figure's own inline style values so they can be restored exactly
    [].concat(X.att, X.nodes, X.layers, X.cond.map(function (c) { return c.c; }), X.dots, [X.xvla],
      X.tokens.map(function (o) { return o.p; })).forEach(function (n) {
      if (n) n._o = { fill: n.style.fill, stroke: n.style.stroke, strokeOpacity: n.style.strokeOpacity,
        strokeWidth: n.style.strokeWidth };
    });
    X.split = ["train", "val", "held"].map(function (n) { return { g: g("split-" + n), b: L.boxes["split-" + n] }; });
    X.splitT0 = null;
  }

  // paths of some groups whose stroke width can be pulsed (and restored exactly)
  function strokeSet(groups) {
    var out = [];
    groups.forEach(function (gr) {
      [].forEach.call(gr.querySelectorAll("path"), function (p) {
        var w = parseFloat(p.style.strokeWidth); if (w > 0) out.push({ p: p, w: w, o: p.style.strokeWidth });
      });
    });
    out.last = 0;
    return out;
  }
  function pulseStroke(set, amt) {
    if (Math.abs(amt - set.last) < 0.01 && !(amt === 0 && set.last !== 0)) return;
    set.last = amt;
    for (var i = 0; i < set.length; i++) set[i].p.style.strokeWidth = amt > 0.005 ? (set[i].w * (1 + amt)).toFixed(3) : set[i].o;
  }

  function poly(pts) {
    var segs = [], L = 0;
    for (var i = 1; i < pts.length; i++) {
      var dx = pts[i][0] - pts[i - 1][0], dy = pts[i][1] - pts[i - 1][1], l = Math.sqrt(dx * dx + dy * dy);
      segs.push({ a: pts[i - 1], dx: dx, dy: dy, l: l, s: L }); L += l;
    }
    return { segs: segs, L: L };
  }
  function along(p, f) {
    var d = clamp(f, 0, 1) * p.L;
    for (var i = 0; i < p.segs.length; i++) {
      var s = p.segs[i];
      if (d <= s.s + s.l || i === p.segs.length - 1) {
        var t = s.l ? (d - s.s) / s.l : 0;
        return [s.a[0] + s.dx * t, s.a[1] + s.dy * t];
      }
    }
    return p.segs[0].a;
  }
  var pulsePool = [];
  function pulseEl(col) {
    var o = pulsePool.pop();
    if (!o) {
      o = { g: el("g", {}, X.fxUnder) };
      o.h = el("circle", { r: 2.6, opacity: 0.22 }, o.g);
      o.d = el("circle", { r: 1.15 }, o.g);
    }
    o.h.setAttribute("fill", col); o.d.setAttribute("fill", col);
    o.g.style.display = "";
    return o;
  }

  // ------------------------------------------------------------------ the timeline of one dream step
  // windows in step-phase units (0..1 = one step; values > 1 spill into the next step)
  var CREAM = "#EAE3D2", AMBER = "#F0A043", LAV = "#A98BF8", TEAL = "#3CC3A9";
  var H_GREY = hex("#5A5650"), H_CREAM = hex(CREAM), H_PANEL = hex("#222222"), H_LAV = hex(LAV);
  var PULSES = [
    ["cam-top", 0.00, 0.10, CREAM], ["cam-left", 0.00, 0.10, CREAM], ["cam-right", 0.00, 0.10, CREAM],
    ["enc-top", 0.08, 0.17, TEAL], ["enc-left", 0.08, 0.17, TEAL], ["enc-right", 0.08, 0.17, TEAL],
    ["lat-top", 0.17, 0.31, TEAL], ["lat-left", 0.17, 0.31, TEAL], ["lat-right", 0.17, 0.31, TEAL],
    ["action", 0.12, 0.40, LAV], ["action-tok", 0.30, 0.40, LAV],
    ["tok", 0.38, 0.45, CREAM], ["adaln", 0.50, 0.57, CREAM],
    ["v", 0.58, 0.64, CREAM], ["state-head", 0.58, 0.64, LAV],
    ["next", 0.92, 0.99, TEAL],
    ["dec-top", 0.99, 1.06, AMBER], ["dec-left", 0.99, 1.06, AMBER], ["dec-right", 0.99, 1.06, AMBER],
    ["loop", 0.95, 1.30, AMBER], ["frames", 1.05, 1.25, AMBER], ["state", 0.66, 0.98, LAV]
  ];
  var FLOW0 = 0.62, FLOW1 = 0.92;           // 8 Euler steps between these phases

  function onStep(n, frame) {
    X.step = n;
    // past frames: shift the dimmed copies (t-1, t-2, t-3) and refill the front latent grids
    VIEWS.forEach(function (v, vi) {
      var t = X.tiles[vi * 2], bk = X.back[v];
      if (X.haveFrame && t.c.width > 8) {
        // back of the stack is index 0 (t-3): move every copy one place back, then the newest goes to index 2
        var fresh = !X.backFilled;
        if (!fresh) for (var k = 0; k < 2; k++) bk[k].ctx.drawImage(bk[k + 1].c, 0, 0);
        var c2 = bk[2].c, x2 = bk[2].ctx;
        x2.drawImage(t.c, 0, 0, c2.width, c2.height);
        x2.fillStyle = "rgba(27,27,27,0.55)";            // dim() in the figure: blend 55% toward the card colour
        x2.fillRect(0, 0, c2.width, c2.height);
        if (fresh) for (k = 0; k < 2; k++) bk[k].ctx.drawImage(c2, 0, 0);
      }
    });
    if (X.haveFrame) X.backFilled = true;
    var lat = readLatents(n);
    VIEWS.forEach(function (v, vi) { X.rasters["lat-" + v].vals = lat[vi]; });
    X.dreamLat = lat[3];
    drawLatents(0);
    if (!X.target) newFlow(n);
    if (lastStateStep < 0) { lastStateStep = n; setState(frame); }
    // tokens: new random brightness for this step (the figure's look), lit in a cascade
    for (var i = 0; i < X.tokens.length; i++) { X.tokBase[i] = X.tokNext[i]; X.tokNext[i] = 0.35 + 0.55 * X.tokRand(); }
  }

  // a new flow sample: fresh noise, and as target the latent of the dream frame (top view, read at step start)
  function newFlow(n) {
    var nr = X.rasters.next;
    X.target = X.dreamLat || proceduralGrid(nr.nx, nr.ny, "top", "dream");
    var R = rng(1000 + n);
    X.noise = new Float32Array(nr.nx * nr.ny);
    for (var i = 0; i < X.noise.length; i++) X.noise[i] = R();
    X.euler = -1;
    paintCells(X.rasters.noise, X.noise, X.amberMap);
    setEuler(X.flowStep == null ? 8 : 0);
  }

  function drawLatents(shimmerSeed) {
    var R = rng(shimmerSeed * 977 + (X.step || 0) * 31 + 5);
    VIEWS.forEach(function (v) {
      var r = X.rasters["lat-" + v];
      if (!r.vals) return;
      var amp = 0.07;                                   // context noise: the past is shown slightly noised
      paintCells(r, r.vals, function (val) { return X.seq(val + (R() - 0.5) * amp); });
    });
  }

  function setEuler(k) {
    if (k === X.euler) return;
    X.euler = k;
    var a = k / 8, nr = X.rasters.next, T = X.target, N = X.noise;
    var amber = X.amberMap, seq = X.seq;
    paintCells(nr, N, function (val, x, y) {
      var i = y * nr.nx + x;
      var xn = (1 - a) * N[i] + a * T[i];               // x_t = (1 - k/8) noise + (k/8) target
      return mix(amber(xn), seq(xn), a);                 // colour moves from amber (noise) to teal (latent)
    });
  }

  function setState(frame) {
    var S = X.L.states, row = S[frame % S.length], r = X.rasters.state, vals = new Float32Array(15);
    for (var i = 0; i < 12; i++) vals[i] = row[i] / 100;
    vals[12] = vals[13] = vals[14] = 0.1;
    paintCells(r, vals, X.lavMap);
  }

  function setChunk(ci) {
    var ch = X.L.chunks[ci % X.L.chunks.length], r = X.rasters.chunk, vals = new Float32Array(32 * 12);
    for (var a = 0; a < 32; a++) for (var j = 0; j < 12; j++) vals[(11 - j) * 32 + a] = ch[a][j] / 100;
    paintCells(r, vals, X.chunkMap);
  }

  // ------------------------------------------------------------------ per-frame
  var lastStep = -1, lastChunk = -1, lastStateStep = -1, lastShimmer = -1;

  // do not show the figure before the opening seek has landed (no flash of frame 0)
  function firstFrameOk(v, now) {
    if (!X.seekDone || v.seeking) return false;
    if (X.debugU != null || !X.canSeek || v.currentTime >= START_T - 0.1) return true;
    if (!X.gateT0) X.gateT0 = now;
    return now - X.gateT0 > 1500;                // the seek never landed: give up waiting
  }

  function tick(now) {
    state.raf = requestAnimationFrame(tick);
    if (now - (X.lastTick || 0) < 30) return;      // ~30 updates per second is plenty
    X.lastTick = now;
    var v = X.video;
    var vt = v.currentTime || 0;
    var fr = Math.floor(vt * FPS + 1e-4);
    // video frames into the tiles (only when a new frame is out)
    if (v.readyState >= 2 && fr !== X.lastFrame && (X.haveFrame || firstFrameOk(v, now))) {
      X.lastFrame = fr;
      // the video frame is converted once (into X.frame); the six tiles are cheap canvas-to-canvas copies
      var F = X.frame;
      try { X.frameCtx.drawImage(v, 0, 0, F.width, F.height); } catch (e) { /* not ready */ }
      for (var i = 0; i < X.tiles.length; i++) {
        var t = X.tiles[i];
        t.ctx.drawImage(F, t.sx, t.sy, t.sw, t.sh, 0, 0, t.c.width, t.c.height);
      }
      if (!X.haveFrame) { X.haveFrame = true; root.classList.add("is-live"); lastStep = -1; }
    }
    var sp = vt * FPS / STEP_FRAMES, n = Math.floor(sp), u = sp - n;
    if (X.debugU != null) u = X.debugU;
    if (n !== lastStep) {
      if (n < lastStep) { lastChunk = -1; }
      lastStep = n; onStep(n, fr); lastShimmer = 0;
    }
    // context-noise shimmer on the past latents, a few times per step
    var sh = Math.floor(u * 4);
    if (sh !== lastShimmer) { lastShimmer = sh; drawLatents(sh + 1); }

    // flow sampling: 8 Euler steps; the ring hops from dot to dot, the "next" patch denoises on each arrival
    if (u >= FLOW0 && X.flowStep !== n) { X.flowStep = n; newFlow(n); }
    var fw = win(u, FLOW0, FLOW1), k, ring = null;
    if (fw >= 0) {
      var sub = Math.min(7.999, fw * 8), i0 = Math.floor(sub), f = smooth((sub - i0) / 0.4);
      k = i0 + (f >= 0.999 ? 1 : 0);
      var D = X.L.pts.dots, pa = D[i0], pb = D[i0 + 1];
      ring = [pa[0] + (pb[0] - pa[0]) * f, pa[1] + (pb[1] - pa[1]) * f];
    } else k = 8;                              // before the flow phase the previous sample is still shown
    setEuler(k);
    for (i = 0; i < 9; i++) {
      var d = X.dots[i]; if (!d) continue;
      var on = fw >= 0 ? (i <= k ? 1 : 0.3) : 1;
      if (d._on !== on) { d.style.opacity = on; d._on = on; }
    }
    if (ring) {
      att(X.eulerHalo, "cx", ring[0].toFixed(2)); att(X.eulerHalo, "cy", ring[1].toFixed(2));
      att(X.eulerHalo, "opacity", "0.85");
    } else {
      var ho = u > FLOW1 ? Math.max(0, 0.85 * (1 - (u - FLOW1) / 0.05)) : 0;
      att(X.eulerHalo, "opacity", ho.toFixed(3));
    }

    // joint state lands with the sample
    if (u >= FLOW0 - 0.04 && lastStateStep !== n) { lastStateStep = n; setState(fr); }

    // tokens: past tokens re-lit in a cascade; next tokens glow while the next step is generated
    var cas = win(u, 0.28, 0.44), nextGlow = fw >= 0 ? 0.55 + 0.45 * Math.sin(fw * Math.PI) : (u > FLOW1 ? Math.max(0, 1 - (u - FLOW1) / 0.08) * 0.55 : 0);
    for (i = 0; i < X.tokens.length; i++) {
      var o = X.tokens[i], tt = o.t, a;
      var yf = (tt.y - 62) / 116;                      // 0 at top of column, 1 at bottom
      var lit = cas >= 0 ? bump(cas, yf, 0.12) : 0;
      var base = (cas >= 0 && cas > yf) || u > 0.44 ? X.tokNext[i] : X.tokBase[i];
      a = tt.next ? Math.max(base, nextGlow) : Math.min(1, base + 0.6 * lit);
      if (Math.abs((o.last || 0) - a) > 0.01) { o.p.style.strokeOpacity = a.toFixed(3); o.last = a; }
    }
    var saPulse = bump(u, 0.41, 0.035);
    pulseStroke(X.tokSa, saPulse > 0.03 ? 0.9 * saPulse : 0);

    // transformer: attention shimmer, layer sweep, MLP pulse
    var tw = win(u, 0.44, 0.62);
    var attKey = tw >= 0 ? Math.floor(tw * 9) + n * 13 : -1;     // the shimmer changes 9 times per window
    if (attKey !== X.attKey) {
      X.attKey = attKey;
      var R = attKey >= 0 ? rng(attKey) : null;
      for (i = 0; i < X.att.length; i++) {
        var hot = R ? R() < 0.22 : false, at = X.att[i];
        css(at, "strokeOpacity", hot ? "0.9" : at._o.strokeOpacity);
        css(at, "stroke", hot ? CREAM : at._o.stroke);
        css(at, "strokeWidth", hot ? "0.5" : at._o.strokeWidth);
      }
    }
    var np = tw >= 0 ? Math.sin(tw * Math.PI) : 0;
    for (i = 0; i < X.nodes.length; i++) {
      var ph = tw >= 0 ? 0.5 + 0.5 * Math.sin(tw * 12 + i * 1.7) : 0;
      css(X.nodes[i], "strokeWidth", (0.55 + 0.45 * np * ph).toFixed(3));
    }
    for (i = 0; i < 3; i++) {
      var L_ = X.layers[2 - i]; if (!L_) continue;       // front-most stacked layer first
      var s = bump(u, 0.47 + i * 0.035, 0.025);
      css(L_, "stroke", s > 0.05 ? rgb(mix(H_GREY, H_CREAM, s * 0.8)) : L_._o.stroke);
    }
    var mp = bump(u, 0.585, 0.03);
    pulseStroke(X.mlpS, mp > 0.03 ? 1.1 * mp : 0);

    // conditioning circles t, s, a pulse in turn
    for (i = 0; i < 3; i++) {
      var c = X.cond[i].c; if (!c) continue;
      var p_ = bump(u, 0.44 + i * 0.03, 0.022);
      css(c, "strokeWidth", (0.6 + 0.6 * p_).toFixed(3));
      css(c, "fill", p_ > 0.05 ? rgb(mix(H_PANEL, i === 2 ? H_LAV : H_CREAM, 0.22 * p_)) : c._o.fill);
    }

    // marching dashes on the loop
    if (X.loopLine) X.loopLine.style.strokeDashoffset = (-(now / 1000) * 5).toFixed(2);

    // pulses along the arrows (current step and the tail of the previous one)
    var used = 0;
    for (i = 0; i < PULSES.length; i++) {
      var P = PULSES[i], path = X.paths[P[0]]; if (!path) continue;
      for (var pass = 0; pass < 2; pass++) {
        var uu = u + pass, w = win(uu, P[1], P[2]);
        if (w < 0) continue;
        var e = X.pulses[used] || (X.pulses[used] = pulseEl(P[3]));
        if (e.col !== P[3]) { e.h.setAttribute("fill", P[3]); e.d.setAttribute("fill", P[3]); e.col = P[3]; }
        var pt = along(path, smooth(w));
        e.g.setAttribute("transform", "translate(" + pt[0].toFixed(2) + " " + pt[1].toFixed(2) + ")");
        css(e.g, "display", "");
        css(e.g, "opacity", Math.min(1, Math.sin(w * Math.PI) * 1.6).toFixed(3));
        used++;
      }
    }
    for (i = used; i < X.pulses.length; i++) css(X.pulses[i].g, "display", "none");

    // dream tiles: amber flash as the sample lands
    var fl = bump(u + (u < 0.5 ? 1 : 0), 1.04, 0.035);
    for (i = 0; i < 3; i++) att(X.flash[i], "opacity", (0.75 * fl).toFixed(3));

    // action chunk: one action per dreamed frame; after 32, X-VLA emits a new chunk
    var ci = Math.floor(fr / 32) + 1, col = fr % 32, cb = X.L.boxes.chunk;   // +1: at 5 s it is the figure's chunk
    if (ci !== lastChunk) { lastChunk = ci; setChunk(ci); X.chunkT = now; }
    att(X.played, "width", (cb.w * col / 32).toFixed(3));
    att(X.playhead, "x", (cb.x + cb.w * col / 32).toFixed(3));
    var cf = X.chunkT ? Math.max(0, 1 - (now - X.chunkT) / 700) : 0;
    if (X.xvla) {
      css(X.xvla, "strokeWidth", (0.8 + 0.9 * cf).toFixed(3));
      css(X.xvla, "fill", cf > 0.02 ? rgb(mix(H_PANEL, H_LAV, 0.16 * cf)) : X.xvla._o.fill);
    }

    // offline data: the split bar grows in once
    if (X.splitT0 === null) X.splitT0 = now;
    var gt = (now - X.splitT0) / 1000;
    if (gt < 2.2) {
      var x0 = X.split[0].b.x;
      X.split.forEach(function (s, j) {
        var f = smooth((gt - 0.15 - j * 0.35) / 0.9);
        if (s.g) s.g.setAttribute("transform", "translate(" + x0 + " 0) scale(" + Math.max(0.0001, f) + " 1) translate(" + (-x0) + " 0)");
      });
    } else if (!X.splitDone) { X.split.forEach(function (s) { if (s.g) s.g.removeAttribute("transform"); }); X.splitDone = true; }
  }

  // ------------------------------------------------------------------ run / pause
  function update(userGesture) {
    if (!state.built || state.failed) return;
    var want = state.inView && state.pageVisible && !state.userPaused && !reduce;
    var v = X.video;
    if (want && !state.running) {
      state.running = true;
      v.playbackRate = PLAY_RATE;
      if (!X.started) {                       // open on the figure's own moment (step 75, 5 s into the replay)
        X.started = true;
        var m = /arch-u=([\d.]+)/.exec(location.hash);       // test hook: freeze the step phase
        if (m) X.debugU = parseFloat(m[1]);
        // only seek where the server allows it (byte ranges); otherwise just play from the start
        var seekStart = function () {
          try {
            X.canSeek = !!(v.seekable && v.seekable.length && v.seekable.end(0) > START_T + 1);
            if (X.canSeek) v.currentTime = START_T;
          } catch (e) { X.canSeek = false; }
          X.seekDone = true;
        };
        if (X.debugU != null) seekStart = function () { X.seekDone = true; };
        if (v.readyState >= 1) seekStart(); else v.addEventListener("loadedmetadata", seekStart, { once: true });
      }
      var pr = v.play();
      if (pr && pr.catch) pr.catch(function (e) {
        state.running = false; cancelAnimationFrame(state.raf);
        if (window.console) console.warn("[arch] autoplay blocked:", e && e.name);
        if (!X.haveFrame) goStatic(); else { state.userPaused = true; setBtn(false); }
      });
      v.playbackRate = PLAY_RATE;
      state.raf = requestAnimationFrame(tick);
      setBtn(true);
    } else if (!want && state.running) {
      state.running = false;
      v.pause();
      cancelAnimationFrame(state.raf);
      setBtn(!state.userPaused && !reduce);
      if (state.userPaused) setBtn(false);
    }
  }

  // within about one viewport: show the poster and fetch the SVG, layout and video (so a tap on play, or the
  // scroll into view, has everything at hand); in view: play
  function prepare() {
    if (reduce || state.failed) return;
    if (!root.classList.contains("is-live")) setStill("arch-poster.webp");
    ensureBuilt();
  }
  if ("IntersectionObserver" in window) {
    var near = new IntersectionObserver(function (entries) {
      if (entries[entries.length - 1].isIntersecting) { near.disconnect(); prepare(); }
    }, { rootMargin: "100% 0px" });
    near.observe(root);
    new IntersectionObserver(function (entries) {
      state.inView = entries[entries.length - 1].isIntersecting;
      if (state.inView && !reduce) ensureBuilt(); else update();
    }, { rootMargin: "80px 0px", threshold: 0.05 }).observe(root);
  } else { state.inView = true; prepare(); }
  document.addEventListener("visibilitychange", function () { state.pageVisible = !document.hidden; update(); });
})();
