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
   a page opened before its drawings were tried shows the frames only then.

   ON A DEVICE (a0.7.1 4B, and fix B; docs/app-ui.md "The jobs a device sends"): the frame says who draws them, the
   kit's send sheet sends them (Devkit.sendJob), and every frame follows the one job (Devkit.job).  The same is
   window.ParsehLatexLend.attach(box, o) for the other places a drawing waits on a device -- the editor's preview
   (static/appedit.js) and the exercise form's preview (static/exform.js) -- whose text is not saved yet: they send
   the text itself (o.markdown(), POST /__jobs/draw) and, the job done, draw their preview again (o.onDone). */
(function () {
  "use strict";
  var SEL = '.latex-fail[data-latex-kind="compiler"], .latex-inline-fail[data-latex-kind="compiler"]';
  var K = document.documentElement.getAttribute("data-app") && window.Devkit && window.Devkit.sendJob ? window.Devkit : null;

  function jpost(url, body) {
    return fetch(url, {method: "POST", credentials: "same-origin", cache: "no-store",
                       headers: {"Content-Type": "application/json"}, body: JSON.stringify(body || {})})
      .then(function (r) { return r.json(); });
  }

  /* ---------------- a device: one function for every box whose frames wait for a partner ----------------
     o: {look() -> Promise<{send, missing}>, send(to, meta) -> Promise<answer>, link, thing,
         onDone(job), fresh: look again whenever the box is drawn again (a preview that follows the typing)} */
  function attach(sheet, o) {
    o = o || {};
    var partner = K.partnerSays();
    var looked = null, job = null, card = null, timer = null, sending = false, gone = false;
    function frames() {
      return Array.prototype.slice.call(sheet.querySelectorAll(SEL)).filter(function (f) { return f.classList.contains("latex-fail"); });
    }
    function button(n) {
      var p = document.createElement("p");
      p.className = "latex-lend";
      var b = document.createElement("button");
      b.type = "button";
      b.className = "dk-btn dk-primary";
      b.setAttribute("data-latex-lend", "");
      b.textContent = "Have " + (partner || "a computer") + " draw " + (n === 1 ? "it" : "them");
      b.addEventListener("click", function (e) { e.stopPropagation(); send(); });
      var s = document.createElement("span");
      s.className = "latex-lend-say dk-jobnote";
      s.setAttribute("role", "status");
      s.style.display = "block";
      s.textContent = n === 1 ? "The drawing on this page waits for it." : n + " drawings on this page wait for it.";
      p.appendChild(b);
      p.appendChild(s);
      return p;
    }
    function place(n) {
      var fs = frames();
      fs.forEach(function (f) {
        if (!f.querySelector("[data-latex-lend]")) f.insertBefore(button(n), f.querySelector(".latex-code") || null);
      });
      // drawings inside a line of text only: one bar above the box holds the button
      if (!fs.length && sheet.querySelector(SEL) && !sheet.querySelector(".latex-lend-bar")) {
        var bar = button(n);
        bar.classList.add("latex-lend-bar");
        sheet.insertBefore(bar, sheet.firstChild);
      }
    }
    function follow() {
      // every frame says it is being drawn with the others; the first carries the job's card.  Drawn again when the
      // frames are (a preview drawn again as the person types), the card follows the same job.
      var fs = frames();
      if (!fs.length || fs[0].querySelector(".latex-lend-job")) return;
      if (card) { card.stop(); card = null; }
      var who = job.taken_by_name || job.prefer_name || partner || "a computer", n = fs.length;
      fs.forEach(function (f, i) {
        var old = f.querySelector(".latex-lend"); if (old) old.remove();
        var box = document.createElement("div");
        box.className = "latex-lend latex-lend-job";
        f.insertBefore(box, f.querySelector(".latex-code") || null);
        if (i === 0) {
          card = K.job(box, {id: job.id, what: "The drawings",
            onDone: function (j) { var was = job; job = null; looked = null; if (card) { card.stop(); card = null; }
                                    (o.onDone || function () {})(j || was); },
            onCancelled: function () { job = null; looked = null; if (card) { card.stop(); card = null; } clean(); look(); },
            again: function () { job = null; looked = null; clean(); send(); }});
        } else {
          box.appendChild(Object.assign(document.createElement("p"), {className: "dk-jobnote",
            textContent: "Being drawn on " + who + ", with the page’s " + (n - 1 === 1 ? "other drawing" : (n - 1) + " other drawings") + "."}));
        }
      });
    }
    function clean() {
      Array.prototype.forEach.call(sheet.querySelectorAll(".latex-lend-job"), function (x) { x.remove(); });
    }
    function look() {
      timer = null;
      if (gone) return;
      if (job) { follow(); return; }
      if (sending || !sheet.querySelector(SEL)) return;
      if (!looked || o.fresh) {
        looked = Promise.resolve(o.look()).catch(function () { looked = null; return null; });
      }
      var mine = looked;
      mine.then(function (j) {
        if (mine !== looked && o.fresh) return;      // a newer look is on its way
        if (!(j && j.send && j.missing) || !partner || job) return;   // no partner paired: no button (the frame says why)
        place(j.missing);
      });
    }
    function send() {
      if (sending || job) return;
      sending = true;
      K.sendJob({kind: "latex-draw", thing: o.thing || "", link: o.link,
        send: function (to, extra) { return o.send(to, extra.meta); }})
        .then(function (j) { sending = false; if (j) { job = j; follow(); } },
              function () { sending = false; });
    }
    function resume() {
      // a job already sent from this place (a reload, a kill): its card again
      return fetch("/__jobs/list", {credentials: "same-origin", cache: "no-store"}).then(function (r) { return r.json(); }).then(function (L) {
        var j = (L.jobs || []).filter(function (x) { return x.kind === "latex-draw" && x.meta && x.meta.link === o.link &&
          (x.state === "waiting" || x.state === "taken"); })[0];
        if (j && !job) { job = j; follow(); }
      }).catch(function () {});
    }
    var mo = null;
    if (window.MutationObserver) {
      mo = new MutationObserver(function () { if (!timer) timer = setTimeout(look, 300); });
      mo.observe(sheet, {childList: true, subtree: true});
    }
    if (partner) resume().then(look); else look();
    return {look: function () { looked = null; look(); }, job: function () { return job; },
            stop: function () { gone = true; if (mo) mo.disconnect(); if (card) card.stop(); }};
  }
  // a text not saved anywhere (the editor's buffer, an exercise's form): its drawings sent as they are written
  function attachText(box, o) {
    return attach(box, {fresh: true, link: o.link, thing: o.thing, onDone: o.onDone,
      look: function () { return jpost("/__jobs/draw", {look: true, markdown: o.markdown()}); },
      send: function (to, meta) { return jpost("/__jobs/draw", {markdown: o.markdown(), send_to: to, job_meta: meta, title: o.thing}); }});
  }
  if (K) window.ParsehLatexLend = {attach: attach, attachText: attachText};

  /* ---------------- the document page (#sheet[data-drawings]) ---------------- */
  var sheet = document.getElementById("sheet");
  var base = sheet && sheet.getAttribute("data-drawings");
  if (!base || location.protocol === "file:") return;
  var url = base + "/lend";
  var here = location.pathname + location.search;
  if (K) {
    attach(sheet, {link: here, thing: (document.title || "").replace(/\s*[—|-]\s*Parseh.*$/, ""),
      onDone: function () { setTimeout(function () { location.reload(); }, 400); },
      look: function () { return jpost(url, {look: true}); },
      send: function (to, meta) { return jpost(url, {send_to: to, job_meta: meta}); }});
    return;
  }

  /* ---------------- a computer (a0.7.0, as it was) ---------------- */
  var looked = null, busy = false, bar = null, timer = null;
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
      place(j.missing);
    });
  }
  function send() {
    if (busy) return;
    busy = true;
    buttons().forEach(function (b) { b.disabled = true; });
    say("");
    var go = window.ParsehJobs ? window.ParsehJobs.fetch : fetch;       // the page loads lib/jobs.js before this file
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
        say("Parseh's computer cannot be reached.", true);
      });
  }
  if (window.MutationObserver) {
    new MutationObserver(function () { if (!timer) timer = setTimeout(look, 300); })
      .observe(sheet, {childList: true, subtree: true});
  }
  look();
})();
