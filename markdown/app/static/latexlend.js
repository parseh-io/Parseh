// SPDX-License-Identifier: GPL-3.0-or-later
/* THE DRAWINGS THIS COMPUTER CANNOT MAKE, MADE ON A PAIRED ONE (a0.7.0 lane J;
   docs/sync.md "Jobs").  A LaTeX block whose theme's compiler this computer
   lacks, and that no paired computer has drawn yet, stands as a frame that
   says so ("This drawing is made with …, which this computer does not have").
   When "send heavy jobs to paired computers" is on, each such frame gets a
   button, and pressing any of them sends ALL of this page's missing drawings
   as one job (lib/jobs.js: "Send to <partner>", then "waiting for a
   computer", "on <partner>", "done").  The drawings come back filed by their
   content, and the page is opened again to show them.  With "send" off
   nothing is added: the frames say what they said before.

   It looks again whenever latexwait.js swaps drawings into the sheet, since
   a page opened before its drawings were tried shows the frames only then. */
(function () {
  "use strict";
  var sheet = document.getElementById("sheet");
  var base = sheet && sheet.getAttribute("data-drawings");
  if (!base || location.protocol === "file:") return;
  var url = base + "/lend";
  var SEL = '.latex-fail[data-latex-kind="compiler"], .latex-inline-fail[data-latex-kind="compiler"]';
  var looked = null, busy = false, bar = null, timer = null;
  // A DEVICE (a0.7.1 4B; docs/app-ui.md "The jobs a device sends", a drawing): the frame says who draws them, the
  // kit's send sheet sends them (Devkit.sendJob), and every frame of the page follows the one job (Devkit.job)
  var K = document.documentElement.getAttribute("data-app") && window.Devkit && window.Devkit.sendJob ? window.Devkit : null;
  var partner = K ? K.partnerSays() : "";
  var here = location.pathname + location.search;

  function post(body) {
    return fetch(url, {method: "POST", credentials: "same-origin", cache: "no-store",
                       headers: {"Content-Type": "application/json"}, body: JSON.stringify(body || {})});
  }
  function buttons() { return Array.prototype.slice.call(document.querySelectorAll("[data-latex-lend]")); }
  function say(text, bad) {
    buttons().forEach(function (b) {
      var p = b.parentNode && b.parentNode.querySelector(".latex-lend-say");
      if (p) { p.textContent = text; p.style.color = bad ? "var(--danger,#b00)" : ""; }
    });
  }
  function label(n) {
    if (K) return "Have " + (partner || "a computer") + " draw " + (n === 1 ? "it" : "them");
    return n === 1 ? "Have a paired computer draw it" : "Have a paired computer draw these " + n;
  }
  function button(n) {
    var p = document.createElement("p");
    p.className = "latex-lend";
    var b = document.createElement("button");
    b.type = "button";
    b.className = "btn";
    b.setAttribute("data-latex-lend", "");
    b.textContent = label(n);
    b.addEventListener("click", send);
    var s = document.createElement("span");
    s.className = "latex-lend-say";
    s.setAttribute("role", "status");
    s.style.marginInlineStart = ".6em";
    p.appendChild(b);
    p.appendChild(s);
    if (K) {
      b.className = "dk-btn dk-primary";
      s.textContent = n === 1 ? "The drawing on this page waits for it." : n + " drawings on this page wait for it.";
      s.className = "latex-lend-say dk-jobnote";
      s.style.display = "block";
      s.style.marginInlineStart = "0";
    }
    return p;
  }
  function place(n) {
    var frames = sheet.querySelectorAll(SEL);
    if (!frames.length) return;
    var blocks = 0;
    Array.prototype.forEach.call(frames, function (f) {
      if (!f.classList.contains("latex-fail")) return;
      blocks++;
      if (!f.querySelector("[data-latex-lend]")) {
        var code = f.querySelector(".latex-code");
        f.insertBefore(button(n), code || null);
      }
    });
    // drawings inside a line of text only: one bar above the page holds the button
    if (!blocks && !bar) {
      bar = button(n);
      bar.classList.add("latex-lend-bar");
      sheet.parentNode.insertBefore(bar, sheet);
    }
  }
  function look() {
    timer = null;
    if (busy || !sheet.querySelector(SEL)) return;
    if (!looked) {
      looked = post({look: true}).then(function (r) { return r.json(); })
        .catch(function () { looked = null; return null; });
    }
    looked.then(function (j) {
      if (!(j && j.send && j.missing)) return;
      if (K && !partner) return;      // no partner paired: no button (the frame says why in words)
      place(j.missing);
      if (K && !resume.done) { resume.done = true; resume(); }
    });
  }
  function follow(j) {
    // every frame says it is being drawn with the others; the first carries the job's card
    var frames = Array.prototype.slice.call(sheet.querySelectorAll(SEL)).filter(function (f) { return f.classList.contains("latex-fail"); });
    var who = j.taken_by_name || j.prefer_name || partner || "a computer";
    var n = frames.length;
    frames.forEach(function (f, i) {
      var old = f.querySelector(".latex-lend"); if (old) old.remove();
      var box = document.createElement("div");
      box.className = "latex-lend latex-lend-job";
      f.insertBefore(box, f.querySelector(".latex-code") || null);
      if (i === 0) K.job(box, {id: j.id, what: "The drawings", onDone: function () { setTimeout(function () { location.reload(); }, 400); },
                              onCancelled: function () { location.reload(); }, again: function () { busy = false; send(); }});
      else box.appendChild(Object.assign(document.createElement("p"), {className: "dk-jobnote",
        textContent: "Being drawn on " + who + ", with the page’s " + (n - 1 === 1 ? "other drawing" : (n - 1) + " other drawings") + "."}));
    });
  }
  function resume() {
    // a job already sent from this page (a reload, a kill): its card again
    fetch("/__jobs/list", {credentials: "same-origin", cache: "no-store"}).then(function (r) { return r.json(); }).then(function (L) {
      var j = (L.jobs || []).filter(function (x) { return x.kind === "latex-draw" && x.meta && x.meta.link === here &&
        (x.state === "waiting" || x.state === "taken"); })[0];
      if (j) { busy = true; follow(j); }
    }).catch(function () {});
  }
  function sendApp() {
    busy = true;
    K.sendJob({kind: "latex-draw", thing: (document.title || "").replace(/\s*[—|-]\s*Parseh.*$/, ""), link: here,
      send: function (to, extra) {
        return post({send_to: to, job_meta: extra.meta}).then(function (r) { return r.json(); });
      }}).then(function (j) { if (j) follow(j); else busy = false; }, function () { busy = false; });
  }
  function send() {
    if (K && !busy) return sendApp();
    if (busy) return;
    busy = true;
    buttons().forEach(function (b) { b.disabled = true; });
    say("");
    var go = window.ParsehJobs ? window.ParsehJobs.fetch : fetch;
    go(url, {method: "POST", headers: {"Content-Type": "application/json"}, body: "{}"})
      .then(function (r) {
        return r.json().catch(function () { return {}; }).then(function (j) { return {ok: r.ok, j: j}; });
      })
      .then(function (res) {
        if (res.ok) {
          say("Drawn. Showing them…");
          setTimeout(function () { location.reload(); }, 600);
          return;
        }
        busy = false;
        buttons().forEach(function (b) { b.disabled = false; });
        // "Not now" answers the door's own refusal, which only says why: nothing to show then
        if (!(res.j && res.j.jobs)) say(res.j.error || "It was refused.", true);
      }, function () {
        busy = false;
        buttons().forEach(function (b) { b.disabled = false; });
        say("Parseh's computer cannot be reached from here.", true);
      });
  }
  if (window.MutationObserver) {
    new MutationObserver(function () { if (!timer) timer = setTimeout(look, 300); })
      .observe(sheet, {childList: true, subtree: true});
  }
  look();
})();
