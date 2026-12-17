# SPDX-License-Identifier: GPL-3.0-or-later
"""Settings -> Sentence model: installing and removing the optional sentence model (LaBSE on PyTorch) that the Words
builder uses when it is here (lib/getsentmodel.py, lib/sentmodel.py).

Who may press what is lib/settingspage.py's table, as for every page of settings.  The page draws from one answer,
`view`, on opening and each time it asks how things stand; nothing about it loads the model.

A COMPUTER'S DOOR.  A device never runs the model: a pack carries what it gave.  In the app mode the hub has no
door and this page says so, with no button; the phone form of the computer's pages hides the door as it hides the
other heavy installs (lib/settingspage.py settings_doors).
"""
import html

import download
import getsentmodel
import languages
import sentmodel
import sentmodelpins as pins
import settingspage

PAGE = "/settings/sentence-model/"
GUIDE = "/guide/site/words/sentence-model.html"
KEYS = ("sentmodel.get", "sentmodel.remove")


def esc(s):
    return html.escape(str(s), quote=True)


def _app():
    try:
        import appmode
        return appmode.on()
    except Exception:
        return False


def door_tags():
    """What the Settings hub says under this door, from file names alone."""
    if getsentmodel.installed():
        return '<span class="tag on">installed</span><span class="tag">%s on disk</span>' % esc(
            download.size_text(getsentmodel._tree_size(getsentmodel.FOLDER)))
    if getsentmodel.running():
        return '<span class="tag on">being installed</span>'
    return '<span class="tag">not installed</span>'


def _languages():
    """Every language of this Parseh, and whether the model knows it: the added ones it does not are named."""
    out = []
    for code in languages.CODES:
        out.append({"code": code, "name": languages.get_or_default(code).name, "known": sentmodel.knows(code)})
    return out


def view(where="", device=""):
    st = getsentmodel.status()
    langs = _languages()
    return {"ok": True, "model": st, "app": _app(),
            "languages": langs, "unknown": [x["name"] for x in langs if not x["known"]],
            "credit": pins.MODEL_CREDIT, "licence": pins.MODEL_LICENCE, "licence_url": pins.MODEL_LICENCE_URL,
            "model_page": pins.MODEL_PAGE,
            "programs": [{"name": n, "licence": lic, "url": u} for n, lic, u in pins.PROGRAM_LICENCES],
            "where": where or "", "device": device or "",
            "may": {k: settingspage.may(k, where) for k in KEYS}}


def api(what, body, where=""):
    """One route's work -> (status, answer).  Who may was asked first, of lib/settingspage.py ROUTES."""
    body = body if isinstance(body, dict) else {}
    if _app() and what != "state":
        return 400, {"ok": False, "error": "The sentence model is installed on a computer, never on a device."}
    try:
        if what == "state":
            return 200, view(where, body.get("device") or "")
        if what == "get":
            answer, status = getsentmodel.start()
            return status, answer
        if what == "stop":
            return 200, {"ok": True, "stopped": getsentmodel.stop()}
        if what == "remove":
            getsentmodel.remove()
            return 200, {"ok": True}
    except (getsentmodel.ModelError, ValueError) as e:
        return 400, {"ok": False, "error": str(e)}
    return 404, {"ok": False, "error": "%s has no such request." % settingspage.NAME}


def page(where="", device=""):
    v = view(where, device)
    main = """<main class="settings rh sm">
%(doors)s
<h1 class="idx">sentence model</h1>
<p class="whomay">%(gate)s <span>LaBSE, a model that reads a sentence in any of 109 languages and says how close it is in
meaning to another. When it is on this computer, a Words practice pack is built with it: it leaves out sentence pairs
joined through a third language that do not mean the same, draws the most faithful translations first, and finds which
word translates which. Without it, a pack is built exactly as before.</span></p>
<div id="sm-say" role="status"></div>
<div id="sm-left" data-tasks-left hidden></div>
<div id="sm"><p class="rh-wait">Reading what is here&hellip;</p></div>
<p class="foot">What is fetched here lives in the <code>sentmodel/</code> folder, kept by every update and left out of
backups, books and exports. It runs on this computer, only while a pack is being built, and asks nobody else anything
once it is here. Every licence is also on the <a href="/licences/">licences</a> page. <a href="%(guide)s" data-guide>What
the sentence model does</a>, in the guide.</p>
</main>""" % {"doors": settingspage.settings_doors(PAGE), "gate": settingspage.gate(KEYS), "guide": esc(GUIDE)}
    script = ('<script id="sm-state" type="application/json">%s</script>\n<script>%s</script>\n'
              '<script src="/lib/tasklist.js"></script>\n'
              '<script>ParsehTasks.mount(document.getElementById("sm-left"), ["%s"], '
              '{only: function (t) { var j = (window.SentModelPage && SentModelPage.job()) || {}; return t.id !== j.task; }, '
              'acted: function () { location.reload(); }});</script>'
              % (settingspage._in_script(v), SCRIPT, getsentmodel.KIND))
    import lookuppage
    return settingspage.frame("Sentence model &mdash; %s settings" % settingspage.NAME,
                              '<a href="/settings/">settings</a> &middot; sentence model',
                              "Sentence model", GUIDE, main, style=lookuppage.STYLE + STYLE, script=script)


STYLE = r"""
.sm .whomay{display:flex;gap:8px 10px;align-items:baseline;flex-wrap:wrap;margin:.2rem 0 1rem;font-size:13.5px;color:var(--dim)}
.sm .whomay .gate{flex:none}
.sm section{padding:12px 16px 14px;margin:0 0 14px}
.sm h3{font:600 15px/1.3 inherit;margin:.2rem 0 .35rem}
.sm .lead{font-size:13.5px;color:var(--dim);margin:0 0 .6rem}
.sm a{color:var(--accent)}
.sm .say{margin:0 0 14px;padding:8px 12px;border-radius:8px;border:1px solid var(--danger);color:var(--danger);font-size:14px}
.sm .err{color:var(--danger);font-size:13.5px;margin:.4rem 0}
.sm .credit{margin:.5rem 0 .7rem;padding:8px 12px;border-inline-start:3px solid var(--accent);background:var(--boxbg);
  border-radius:0 8px 8px 0;font-size:13px}
.sm .facts{display:grid;grid-template-columns:minmax(8rem,max-content) minmax(0,1fr);gap:4px 16px;font-size:14px;margin:.3rem 0 .6rem}
.sm .facts dt{color:var(--dim)}
.sm .facts dd{margin:0}
.sm .state{font-size:14.5px;margin:.2rem 0 .5rem}
.sm .state b{color:var(--ok)}
.sm .go-row{display:flex;gap:8px 14px;align-items:center;flex-wrap:wrap;margin-top:.7rem}
.sm .ask{display:flex;gap:8px 12px;align-items:center;flex-wrap:wrap;margin-top:.6rem}
.sm details{margin-top:.8rem;font-size:13.5px}
.sm summary{cursor:pointer;min-height:28px;color:var(--dim)}
.sm code{overflow-wrap:anywhere}
.sm ul.uses{margin:.2rem 0 .4rem;padding-inline-start:1.2rem;font-size:14px}
.sm ul.uses li{margin:.15rem 0}
@media (max-width:640px){
  .sm .facts{grid-template-columns:minmax(0,1fr)}
  .sm .facts dd{margin-bottom:.3rem}
}
@media (pointer:coarse),(max-width:640px){
  main.sm button,main.sm :is(button,a).go,main.sm :is(button,a).plain{min-height:44px}
}
"""

SCRIPT = r"""
(function () {
  var st = JSON.parse(document.getElementById('sm-state').textContent), box = document.getElementById('sm');
  var sayBox = document.getElementById('sm-say'), timer = null, asking = false, misses = 0;
  var GONE = 'Parseh did not answer. Is it still running on the computer?';
  function esc(s) { var d = document.createElement('div'); d.textContent = s == null ? '' : s; return d.innerHTML.replace(/"/g, '&quot;'); }
  function post(path, body) {
    return fetch('/settings/api/sentence-model/' + path, {method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(body || {})}).then(function (r) { return r.json(); });
  }
  function say(text) { sayBox.className = text ? 'say' : ''; sayBox.textContent = text || ''; }
  var asked = 0;
  function refresh() {
    var n = ++asked;
    return post('state').then(function (v) { if (n !== asked) return; misses = 0; st = v; draw(); }, function () {
      if (n !== asked) return;
      misses++;
      clearTimeout(timer);
      timer = setTimeout(refresh, 2500);
      if (misses > 3) say(GONE);
    });
  }
  function act(path, body) {
    return post(path, body).then(function (r) {
      say(r.ok ? '' : (r.error || 'That could not be done.'));
      return refresh();
    }, function () { say(GONE); draw(); });
  }
  function size(n) {
    if (n == null) return '?';
    return n >= 1e9 ? (n / 1e9).toFixed(1) + ' GB' : Math.max(1, Math.round(n / 1e6)) + ' MB';
  }
  function sentence(t) { t = String(t || '').trim(); return t && !/[.!?]$/.test(t) ? t + '.' : t; }
  function listed(names) { return names.length > 1 ? names.slice(0, -1).join(', ') + ' and ' + names[names.length - 1] : names.join(''); }
  function facts(m) {
    var s = m.sizes, kept = s.kept || s.kept_fallback;
    var h = '<dl class="facts">';
    if (!m.installed) {
      h += '<dt>Download</dt><dd data-sm-download>' + size(s.download) + ': PyTorch and transformers ' + size(s.runtime_download) +
           ', the model ' + size(s.model_download) + (s.have ? ' · ' + size(s.have) + ' of it already here' : '') + '</dd>';
      h += '<dt>Kept on disk</dt><dd data-sm-kept>' + (kept ? (s.kept ? '' : 'about ') + size(kept) +
           (s.kept ? '' : ' (measured on Linux)') : '?') + '</dd>';
    } else {
      h += '<dt>On disk</dt><dd data-sm-kept>' + size(m.on_disk) + '</dd>';
    }
    h += '<dt>Memory</dt><dd>About 2 GB more while a pack is being built with it; nothing at any other time.</dd>';
    h += '<dt>Languages</dt><dd>' + (st.unknown.length ? 'Every language of yours but ' + esc(listed(st.unknown)) +
         ': for a pair with ' + (st.unknown.length > 1 ? 'one of them' : 'it') + ' the pack is built without the model, and the pair’s page says so.'
         : 'Every language of yours. An Arabic variety is read as Arabic.') + '</dd>';
    return h + '</dl>';
  }
  function credit() {
    return '<p class="credit">' + esc(st.credit) + ', under <a href="' + esc(st.licence_url) + '" rel="noopener" target="_blank">' +
      esc(st.licence) + '</a>, from <a href="' + esc(st.model_page) + '" rel="noopener" target="_blank">Hugging Face</a>; it runs on ' +
      st.programs.map(function (p) { return esc(p.name) + ' (<a href="' + esc(p.url) + '" rel="noopener" target="_blank">' + esc(p.licence) + '</a>)'; }).join(' and ') +
      '. None of them is part of Parseh, and a Words pack carries the scores and links they gave, no part of the model.</p>';
  }
  function body(m, job, busy) {
    var h = '<section class="box"><h3>LaBSE on this computer</h3>';
    if (m.cannot) return h + '<p class="err" data-sm-cannot>' + esc(m.cannot) + '</p>' + facts(m) + credit() + '</section>';
    if (m.installed) {
      h += '<p class="state" data-sm-state="installed"><b>✓ Installed.</b> Every Words pack built on this computer uses it, unless the ' +
           'pair’s page is told not to.' + (m.in_use ? ' A pack is being built with it now.' : '') + '</p>';
    } else if (busy) {
      var pc = job.total ? Math.min(100, Math.round(100 * job.done / job.total)) : 0;
      h += '<div class="go-row"><div style="flex:1 1 14rem"><div data-sm-getting>' + esc(job.now || 'Starting') + '</div>' +
           '<div class="bar' + (pc ? '' : ' loose') + '" role="progressbar" aria-label="installing the sentence model"' +
           (pc ? ' aria-valuenow="' + pc + '"' : '') + '><i' + (pc ? ' style="width:' + pc + '%"' : '') + '></i></div></div>' +
           '<button class="plain" type="button" id="sm-stop">Stop</button></div>';
    } else {
      var goOn = job.state === 'failed' || job.state === 'stopped' || (m.sizes.have > 0);
      if (job.state === 'failed') h += '<p class="err" data-sm-failed>' + esc(sentence(job.error)) + '</p>';
      else if (job.state === 'stopped') h += '<p class="lead" data-sm-stopped>Stopped. What arrived is kept: Go on fetches the rest.</p>';
      else h += '<p class="state" data-sm-state="absent">Not installed.</p>';
      h += '<div class="go-row"><button class="go" type="button" id="sm-get"' + (st.may['sentmodel.get'] ? '' : ' disabled') + '>' +
           (goOn ? 'Go on' : 'Install') + ': ' + size(Math.max(0, m.sizes.download - m.sizes.have)) + ' to fetch</button></div>';
    }
    h += facts(m) + credit();
    if (m.installed && st.may['sentmodel.remove'] && !busy)
      h += asking ? '<div class="ask"><span class="said">Remove the sentence model? Packs already built keep what it gave them, and ' +
                    'you can install it again.</span><button class="danger" type="button" id="sm-remove">Remove</button>' +
                    '<button class="plain" type="button" id="sm-keep">Keep it</button></div>'
                  : '<div class="go-row"><button class="plain" type="button" id="sm-ask">Remove…</button></div>';
    else if (!m.installed && !busy && m.sizes.have > 0 && st.may['sentmodel.remove'])
      h += '<div class="go-row"><button class="plain" type="button" id="sm-ask">Throw away what arrived…</button></div>' +
           (asking ? '<div class="ask"><span class="said">Throw away the ' + size(m.on_disk) + ' fetched so far?</span>' +
            '<button class="danger" type="button" id="sm-remove">Throw it away</button><button class="plain" type="button" id="sm-keep">Keep it</button></div>' : '');
    return h + '</section>';
  }
  function details(m) {
    return '<details><summary>Where it is on this computer</summary><p class="lead"><code>' + esc(m.folder) + '</code><br>' +
      'LaBSE <code>' + esc(m.model_id) + '</code> at revision <code>' + esc(m.revision.slice(0, 12)) + '</code>, PyTorch ' + esc(m.torch) +
      ' (the CPU build) and transformers ' + esc(m.transformers) + ', in an environment of their own made from <code>' + esc(m.serving_python) + '</code>.' +
      (m.worker_running ? ' Its program is running now, for a pack being built.' : '') + '</p></details>';
  }
  function draw() {
    if (st.app) {
      box.innerHTML = '<section class="box"><p class="lead" data-sm-app>The sentence model is installed on a computer, never on a device: ' +
        'a Words pack built on a computer carries what it gave, and comes here through the usual sync.</p></section>';
      return;
    }
    var m = st.model, job = m.job || {}, busy = job.state === 'running';
    box.innerHTML = body(m, job, busy) + details(m);
    clearTimeout(timer);
    if (busy) timer = setTimeout(refresh, 1000);
  }
  box.addEventListener('click', function (e) {
    var t = e.target.closest('button');
    if (!t) return;
    if (t.id === 'sm-stop') return act('stop');
    if (t.id === 'sm-get') { say(''); return act('get'); }
    if (t.id === 'sm-ask') { asking = true; draw(); return; }
    if (t.id === 'sm-keep') { asking = false; draw(); return; }
    if (t.id === 'sm-remove') { asking = false; return act('remove'); }
  });
  window.SentModelPage = {job: function () { return st.model.job || {}; }};
  draw();
})();
"""
