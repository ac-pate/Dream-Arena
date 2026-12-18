/* Dream Arena project page: video playback, nav highlighting, checkpoint selector, lightbox. */
(function () {
  "use strict";
  var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var videos = Array.prototype.slice.call(document.querySelectorAll("video[data-autoplay]"));

  // ---------- posters: set shortly before a video scrolls into view ----------
  function setPoster(v) { if (v.dataset.poster && !v.getAttribute("poster")) v.poster = v.dataset.poster; }
  if ("IntersectionObserver" in window) {
    var posterIO = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) { if (e.isIntersecting) { setPoster(e.target); posterIO.unobserve(e.target); } });
    }, { rootMargin: "1200px 0px" });
    videos.forEach(function (v) { posterIO.observe(v); });
  } else {
    videos.forEach(setPoster);
  }

  // ---------- play only while in view ----------
  // preload stays "none"; a video loads only when play() is called, i.e. once it has been in view for a moment.
  // At most MAX_PLAYING clips play at once (the most visible ones).
  var MAX_PLAYING = 4, DWELL_MS = 250, lbOpen = false;
  var ratio = typeof Map === "function" ? new Map() : null;
  function tryPlay(v) {
    var p = v.play();
    if (p && typeof p.catch === "function") p.catch(function () { /* autoplay blocked: leave poster */ });
  }
  function visible(v) { return ratio && (ratio.get(v) || 0) >= 0.3; }
  function reconcile() {
    if (lbOpen || document.hidden || !ratio) return;
    var want = videos.filter(function (v) { return visible(v) && !v.dataset.userPaused; })
      .sort(function (a, b) { return ratio.get(b) - ratio.get(a); }).slice(0, MAX_PLAYING);
    videos.forEach(function (v) {
      if (want.indexOf(v) >= 0) { if (v.paused) { setPoster(v); tryPlay(v); } }
      else if (!v.paused) v.pause();
    });
  }
  var dwell = null;
  function schedule() { clearTimeout(dwell); dwell = setTimeout(reconcile, DWELL_MS); }
  if (reduce) {
    videos.forEach(function (v) { v.controls = true; v.removeAttribute("autoplay"); setPoster(v); });
  } else if ("IntersectionObserver" in window && ratio) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        var v = e.target;
        ratio.set(v, e.isIntersecting ? e.intersectionRatio : 0);
        if (!visible(v) && !v.paused) v.pause();   // leaving: pause at once
      });
      schedule();                                   // arriving: play after a short dwell
    }, { threshold: [0, 0.3, 0.6, 0.9] });
    videos.forEach(function (v) { io.observe(v); });
  } else {
    videos.forEach(function (v) { setPoster(v); tryPlay(v); });
  }
  document.addEventListener("visibilitychange", function () {
    if (document.hidden) videos.forEach(function (v) { if (!v.paused) v.pause(); });
    else reconcile();
  });

  // ---------- task line under a clip: the part of the task playing now is lit ----------
  // data-at holds the clip time (s) at which each part starts; the last part stays lit until the loop restarts
  Array.prototype.slice.call(document.querySelectorAll(".clip-steps[data-at]")).forEach(function (line) {
    var fig = line.closest && line.closest("figure");
    var vid = fig && fig.querySelector("video");
    var parts = Array.prototype.slice.call(line.querySelectorAll("span"));
    var at = line.getAttribute("data-at").trim().split(/\s+/).map(parseFloat);
    if (!vid || parts.length !== at.length) return;
    var cur = -1;
    function update() {
      var t = vid.currentTime || 0, i = 0;
      while (i + 1 < at.length && t >= at[i + 1]) i++;
      if (i === cur) return;
      cur = i;
      parts.forEach(function (s, k) { s.classList.toggle("on", k === i); });
    }
    vid.addEventListener("timeupdate", update);
    vid.addEventListener("seeked", update);
    update();
  });

  // ---------- nav: highlight current section ----------
  var links = Array.prototype.slice.call(document.querySelectorAll(".nav-links a[href^='#']"));
  var byId = {};
  links.forEach(function (a) { byId[a.getAttribute("href").slice(1)] = a; });
  var secs = links.map(function (a) { return document.getElementById(a.getAttribute("href").slice(1)); }).filter(Boolean);
  function setActive(id) {
    links.forEach(function (a) { a.classList.toggle("active", a === byId[id]); });
    var a = byId[id];
    if (a && a.parentNode && a.parentNode.parentNode) {
      var bar = a.parentNode.parentNode;
      var l = a.offsetLeft, r = l + a.offsetWidth;
      if (l < bar.scrollLeft || r > bar.scrollLeft + bar.clientWidth) bar.scrollLeft = Math.max(0, l - 24);
    }
  }
  if ("IntersectionObserver" in window && secs.length) {
    var navIO = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) { if (e.isIntersecting) setActive(e.target.id); });
    }, { rootMargin: "-45% 0px -50% 0px" });
    secs.forEach(function (s) { navIO.observe(s); });
  }

  // ---------- checkpoint selector ("learning to dream") ----------
  Array.prototype.slice.call(document.querySelectorAll("[data-ckpt]")).forEach(function (box) {
    var vid = box.querySelector("video");
    var btns = Array.prototype.slice.call(box.querySelectorAll(".ckpt-btn"));
    var fill = box.querySelector(".fill"), val = box.querySelector(".val"), base = box.querySelector(".base");
    var autoBtn = box.querySelector(".ckpt-auto");
    var maxV = parseFloat(box.getAttribute("data-max") || "0.55");
    var auto = !reduce, idx = btns.length - 1;
    if (base) base.style.left = (100 * parseFloat(box.getAttribute("data-baseline")) / maxV) + "%";
    function show(i, keepTime) {
      idx = i;
      var b = btns[i];
      btns.forEach(function (x) { x.setAttribute("aria-pressed", x === b ? "true" : "false"); });
      var t = keepTime ? vid.currentTime : 0;
      var wasPlaying = !vid.paused;
      vid.poster = b.dataset.poster;
      vid.src = b.dataset.src;
      // clips differ in length (4 s early checkpoints, about 20 s later ones): keep the time only if it fits
      if (t) {
        vid.addEventListener("loadedmetadata", function once() {
          vid.removeEventListener("loadedmetadata", once);
          if (t < vid.duration - 0.3) { try { vid.currentTime = t; } catch (e) { /* not seekable yet */ } }
        });
      }
      if (wasPlaying || (auto && box.dataset.inview)) tryPlay(vid);
      var v = parseFloat(b.dataset.lpips);
      if (fill) fill.style.width = Math.min(100, 100 * v / maxV) + "%";
      if (val) val.textContent = v.toFixed(2);
    }
    btns.forEach(function (b, i) {
      b.addEventListener("click", function () {
        auto = false; if (autoBtn) autoBtn.textContent = "Cycle through checkpoints";
        show(i, true);
      });
    });
    if (autoBtn) {
      autoBtn.textContent = auto ? "Stop cycling" : "Cycle through checkpoints";
      autoBtn.addEventListener("click", function () {
        auto = !auto;
        autoBtn.textContent = auto ? "Stop cycling" : "Cycle through checkpoints";
        if (auto) { show((idx + 1) % btns.length, false); }
      });
    }
    // advance when the current clip ends (no fixed timer); a clicked checkpoint loops instead
    vid.loop = false; vid.removeAttribute("loop");
    vid.addEventListener("ended", function () {
      if (auto) show((idx + 1) % btns.length, false);
      else { vid.currentTime = 0; tryPlay(vid); }
    });
    if ("IntersectionObserver" in window) {
      new IntersectionObserver(function (es) {
        es.forEach(function (e) { if (e.isIntersecting) box.dataset.inview = "1"; else delete box.dataset.inview; });
      }).observe(box);
    }
    show(auto ? 0 : btns.length - 1, false);
  });

  // ---------- lightbox: click a clip or an image to enlarge ----------
  var lb = document.createElement("div");
  lb.className = "lb"; lb.setAttribute("role", "dialog"); lb.setAttribute("aria-modal", "true"); lb.setAttribute("aria-label", "Enlarged media");
  var close = document.createElement("button");
  close.className = "lb-close"; close.type = "button"; close.textContent = "Close";
  lb.appendChild(close);
  document.body.appendChild(lb);
  var hint = document.createElement("span");
  hint.className = "lb-hint"; hint.textContent = "Drag to pan";
  lb.appendChild(hint);
  var lastFocus = null, resumeAfter = [];
  function openLb(node) {
    lastFocus = document.activeElement;
    var old = lb.querySelector("video,img"); if (old) lb.removeChild(old);
    lb.appendChild(node);
    var isImg = node.tagName === "IMG";
    lb.classList.toggle("lb-pan", isImg);
    lb.classList.toggle("lb-tall", isImg && node.naturalHeight > node.naturalWidth);
    if (isImg && !node.complete) node.addEventListener("load", function () {
      lb.classList.toggle("lb-tall", node.naturalHeight > node.naturalWidth);
    });
    lb.classList.add("open"); document.body.classList.add("lb-lock");
    lb.scrollTop = 0; lb.scrollLeft = 0;
    // pause every page clip while the lightbox is up; resume the ones in view on close
    lbOpen = true;
    videos.forEach(function (v) { if (!v.paused) v.pause(); });
    document.dispatchEvent(new CustomEvent("lightbox:open"));
    close.focus();
  }
  function closeLb() {
    var m = lb.querySelector("video");
    if (m) { m.pause(); }
    lb.classList.remove("open", "lb-pan", "lb-tall"); document.body.classList.remove("lb-lock");
    var old = lb.querySelector("video,img"); if (old) lb.removeChild(old);
    lbOpen = false;
    document.dispatchEvent(new CustomEvent("lightbox:close"));
    if (!reduce) { if (ratio) reconcile(); }
    if (lastFocus) lastFocus.focus();
  }
  close.addEventListener("click", closeLb);
  lb.addEventListener("click", function (e) { if (e.target === lb) closeLb(); });
  document.addEventListener("keydown", function (e) {
    if (!lb.classList.contains("open")) return;
    if (e.key === "Escape") { closeLb(); return; }
    if (e.key === "Tab") {   // keep focus inside the dialog
      var f = Array.prototype.slice.call(lb.querySelectorAll("button, video[controls]"));
      var i = f.indexOf(document.activeElement);
      e.preventDefault();
      f[(i + (e.shiftKey ? f.length - 1 : 1)) % f.length].focus();
    }
  });
  function asButton(el, label, go) {
    el.setAttribute("tabindex", "0");
    el.setAttribute("role", "button");
    if (label) el.setAttribute("aria-label", label);
    el.addEventListener("keydown", function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); go(); } });
  }
  Array.prototype.slice.call(document.querySelectorAll(".clip-media")).forEach(function (m) {
    var v = m.querySelector("video");
    if (!v) return;
    function go() {
      var big = document.createElement("video");
      big.src = v.currentSrc || v.src; big.poster = v.poster || v.dataset.poster || "";
      big.controls = true; big.muted = true; big.loop = true; big.playsInline = true;
      big.setAttribute("playsinline", "");
      var t = v.currentTime || 0;
      big.addEventListener("loadedmetadata", function () { try { big.currentTime = t; } catch (e) { /* ignore */ } });
      openLb(big);
      if (!reduce) tryPlay(big);
    }
    asButton(m, "Enlarge video" + (v.getAttribute("aria-label") ? ": " + v.getAttribute("aria-label") : ""), go);
    m.addEventListener("click", function (e) { if (e.target.closest && e.target.closest("button,a")) return; if (v.controls && reduce) return; go(); });
  });
  function openImage(src, alt) {
    var big = document.createElement("img"); big.src = src; big.alt = alt || "";
    openLb(big);
  }
  Array.prototype.slice.call(document.querySelectorAll("img[data-zoom]")).forEach(function (img) {
    img.style.cursor = "zoom-in";
    function go() { openImage(img.currentSrc || img.src, img.alt); }
    asButton(img, null, go);
    img.addEventListener("click", go);
  });

  // ---------- "View full size": static version of a figure in the lightbox (mainly for phones) ----------
  var fullIcon = '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true">' +
    '<path d="M9.5 2.5h4v4M13.5 2.5 9 7M6.5 13.5h-4v-4M2.5 13.5 7 9"/></svg>';
  Array.prototype.slice.call(document.querySelectorAll("figure.fig")).forEach(function (fig) {
    var img = fig.querySelector("img[data-zoom]");
    var name = fig.getAttribute("data-fig");
    var src = fig.getAttribute("data-full") || (img && img.getAttribute("src")) || (name ? "assets/img/" + name + ".png" : null);
    if (!src) return;
    var b = document.createElement("button");
    b.type = "button"; b.className = "fig-full";
    b.innerHTML = fullIcon + "View full size";
    var cap = fig.querySelector("figcaption");
    b.setAttribute("aria-label", "View the figure full size");
    b.addEventListener("click", function () { openImage(src, (img && img.alt) || (cap ? cap.textContent.trim() : "")); });
    if (cap) fig.insertBefore(b, cap); else fig.appendChild(b);
  });
})();
