(function () {
  "use strict";

  // 首页：搜索与“只看新手能做的”
  var q = document.getElementById("q");
  var easy = document.getElementById("easy");
  if (q && easy) {
    var kind = "";
    var kindBtns = document.querySelectorAll("[data-kind]");
    var filter = function () {
      var words = q.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
      var shown = 0;
      document.querySelectorAll(".cuisine").forEach(function (sec) {
        var n = 0;
        sec.querySelectorAll(".card").forEach(function (c) {
          var ok = (!easy.checked || +c.dataset.diff <= 2) &&
            (!kind || (" " + c.dataset.kinds + " ").indexOf(" " + kind + " ") >= 0) &&
            words.every(function (w) { return c.dataset.words.indexOf(w) >= 0; });
          c.hidden = !ok;
          if (ok) n++;
        });
        sec.hidden = n === 0;
        shown += n;
      });
      document.getElementById("empty").hidden = shown > 0;
    };
    q.addEventListener("input", filter);
    easy.addEventListener("change", filter);
    kindBtns.forEach(function (b) {
      b.addEventListener("click", function () {
        kind = b.dataset.kind;
        kindBtns.forEach(function (x) { x.setAttribute("aria-pressed", x === b ? "true" : "false"); });
        filter();
      });
    });
  }

  // 食材勾选，按菜保存在本机
  var ingr = document.getElementById("ingredients");
  if (ingr) {
    var key = "cb-ingr-" + ingr.dataset.rid;
    var saved = {};
    try { saved = JSON.parse(localStorage.getItem(key) || "{}"); } catch (e) { /* 隐私模式 */ }
    ingr.querySelectorAll("input[data-k]").forEach(function (box) {
      box.checked = !!saved[box.dataset.k];
      box.addEventListener("change", function () {
        saved[box.dataset.k] = box.checked;
        try { localStorage.setItem(key, JSON.stringify(saved)); } catch (e) { /* 忽略 */ }
      });
    });
  }

  // 视频：点击后才加载 YouTube 播放器
  document.querySelectorAll("button.yt").forEach(function (b) {
    b.addEventListener("click", function () {
      var f = document.createElement("iframe");
      f.src = "https://www.youtube-nocookie.com/embed/" + b.dataset.yt + "?autoplay=1&rel=0";
      f.title = b.getAttribute("aria-label");
      f.allow = "autoplay; encrypted-media; picture-in-picture; fullscreen";
      f.allowFullscreen = true;
      b.replaceWith(f);
    });
  });

  // 跟做模式：一次一步，大字大图，方向键/滑动翻页，屏幕常亮
  var cook = document.getElementById("cook");
  if (!cook) return;
  var steps = Array.prototype.slice.call(document.querySelectorAll(".step"));
  var stage = document.getElementById("cook-stage");
  var pos = document.getElementById("cook-pos");
  var prev = document.getElementById("cook-prev");
  var next = document.getElementById("cook-next");
  var dots = document.getElementById("cook-dots");
  var cur = 0, lock = null, opener = null;

  steps.forEach(function (_, i) {
    var d = document.createElement("button");
    d.type = "button";
    d.setAttribute("aria-label", "第 " + (i + 1) + " 步");
    d.addEventListener("click", function () { show(i); });
    dots.appendChild(d);
  });

  function show(i) {
    cur = Math.max(0, Math.min(steps.length - 1, i));
    var s = steps[cur];
    stage.innerHTML = "";
    stage.appendChild(s.querySelector(".step-img").cloneNode(true));
    stage.appendChild(s.querySelector(".step-text").cloneNode(true));
    stage.querySelector("img").removeAttribute("loading");
    stage.scrollTop = 0;
    pos.textContent = "第 " + (cur + 1) + " 步，共 " + steps.length + " 步";
    prev.disabled = cur === 0;
    next.textContent = cur === steps.length - 1 ? "做好了" : "下一步";
    Array.prototype.forEach.call(dots.children, function (d, j) {
      if (j === cur) d.setAttribute("aria-current", "step"); else d.removeAttribute("aria-current");
    });
    try { history.replaceState(null, "", "#step-" + (cur + 1)); } catch (e) { /* file:// */ }
  }

  function keepAwake() {
    if (navigator.wakeLock && document.visibilityState === "visible") {
      navigator.wakeLock.request("screen").then(function (l) { lock = l; }).catch(function () {});
    }
  }

  function open(e) {
    opener = e && e.currentTarget;
    var m = location.hash.match(/^#step-(\d+)$/);
    cook.hidden = false;
    document.body.classList.add("cooking");
    show(m ? +m[1] - 1 : 0);
    next.focus();
    keepAwake();
  }

  function close() {
    cook.hidden = true;
    document.body.classList.remove("cooking");
    if (lock) { lock.release().catch(function () {}); lock = null; }
    steps[cur].scrollIntoView({ block: "start" });
    if (opener) opener.focus();
  }

  document.querySelectorAll("[data-open-cook]").forEach(function (b) { b.addEventListener("click", open); });
  cook.querySelector("[data-close-cook]").addEventListener("click", close);
  prev.addEventListener("click", function () { show(cur - 1); });
  next.addEventListener("click", function () { if (cur === steps.length - 1) close(); else show(cur + 1); });
  document.addEventListener("visibilitychange", function () { if (!cook.hidden) keepAwake(); });
  document.addEventListener("keydown", function (e) {
    if (cook.hidden) return;
    if (e.key === "ArrowRight" || e.key === "PageDown") { e.preventDefault(); show(cur + 1); }
    else if (e.key === "ArrowLeft" || e.key === "PageUp") { e.preventDefault(); show(cur - 1); }
    else if (e.key === "Escape") close();
    else if (e.key === "Tab") {
      // 焦点留在跟做层内
      var f = cook.querySelectorAll("button:not([disabled]), a[href]");
      if (!f.length) return;
      var first = f[0], last = f[f.length - 1];
      if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
    }
  });
  var x0 = null;
  stage.addEventListener("touchstart", function (e) { x0 = e.touches[0].clientX; }, { passive: true });
  stage.addEventListener("touchend", function (e) {
    if (x0 === null) return;
    var dx = e.changedTouches[0].clientX - x0;
    if (Math.abs(dx) > 60) show(cur + (dx < 0 ? 1 : -1));
    x0 = null;
  });
})();
