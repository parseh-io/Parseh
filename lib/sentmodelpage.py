# SPDX-License-Identifier: GPL-3.0-or-later
"""Settings -> Models: installing and removing the optional models of reading help, each on its own (a0.8.7):

  * the light sentence model on ONNX Runtime (lib/glossmodelsent.py), a few hundred MB, no PyTorch;
  * LaBSE on PyTorch (lib/getsentmodel.py, lib/sentmodel.py), as a0.8.5 made it, for the Words builder and for who
    has it;
  * a writing model, a GGUF file in three sizes or one of the person's own (lib/glossmodelwriteget.py), with what it
    EARNED on this computer per language, and the program it runs in (lib/llamaruntime.py), which the same press
    installs where it is not here.

The routes are the sentence model's four (state, get, stop, remove); a request's `model` says which of the three it
is about ("light", "writing", none for LaBSE), so no route was added.

Who may press what is lib/settingspage.py's table, as for every page of settings.  The page draws from one answer,
`view`, on opening and each time it asks how things stand; nothing about it loads the model.

A COMPUTER'S DOOR.  A device never runs the model: a pack carries what it gave.  The app mode serves none of the
computer's Settings pages, and its routes here refuse every change; the phone form of the computer's pages hides the
door as it hides LM likelihood's (lib/settingspage.py settings_doors).
"""
import html
import os

import download
import getsentmodel
import languages
import llamapins
import sentmodel
import sentmodelpins as pins
import settingspage

PAGE = "/settings/sentence-model/"
GUIDE = "/guide/site/words/sentence-model.html"
KEYS = ("sentmodel.get", "sentmodel.remove", "glossmodel.own", "glossmodel.build")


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
    tags = []
    try:
        import glossmodelsent
        if glossmodelsent.installed():
            tags.append('<span class="tag on">light sentence model</span>')
    except Exception:
        pass
    try:
        import glossmodel
        rec = glossmodel.writing_record()
        if rec and rec.get("path"):
            tags.append('<span class="tag on">writing model: %s</span>' % esc(rec.get("size") or rec.get("name")))
    except Exception:
        pass
    if getsentmodel.installed():
        tags.append('<span class="tag on">LaBSE installed</span><span class="tag">%s on disk</span>' % esc(
            download.size_text(getsentmodel._tree_size(getsentmodel.FOLDER))))
    elif getsentmodel.running():
        tags.append('<span class="tag on">LaBSE being installed</span>')
    return "".join(tags) or '<span class="tag">none installed</span>'


def _languages():
    """Every language of this Parseh, and whether the model knows it: the added ones it does not are named."""
    out = []
    for code in languages.CODES:
        out.append({"code": code, "name": languages.get_or_default(code).name, "known": sentmodel.knows(code)})
    return out


def _light():
    import glossmodelsent
    st = glossmodelsent.status()
    st["known"] = [x["name"] for x in _languages_of(glossmodelsent.knows)]
    st["unknown"] = [x["name"] for x in _languages_of(lambda c: not glossmodelsent.knows(c))]
    return st


def _languages_of(test):
    return [{"code": c, "name": languages.get_or_default(c).name} for c in languages.CODES if test(c)]


def _writing():
    import glossmodel
    import glossmodelwriteget
    st = glossmodelwriteget.status()
    rec = st.get("record") or {}
    if (st.get("job") or {}).get("failed_at") == "program":
        import llamaruntime
        st["program"]["log_text"] = llamaruntime.log_text()
    names = {c: languages.get_or_default(c).name for c in languages.CODES}
    # what it earned, in words: the reasons (how many right) stay in writing.json, never on the page
    st["earned_list"] = [{"code": c, "name": names.get(c, c), "jobs": v,
                          "against": names.get((v.get("pick") or {}).get("against") or "", "")}
                         for c, v in sorted((rec.get("earned") or {}).items())]
    # smoothing, per source where it was asked so: "Phrases in English, from Persian"
    st["smooth_list"] = []
    for c, v in sorted((rec.get("earned_smooth") or {}).items()):
        for src, one in sorted((v.get("sources") or {None: v}).items(), key=lambda x: x[0] or ""):
            st["smooth_list"].append({"code": c, "name": names.get(c, c), "ok": bool(one.get("ok")),
                                      "source": src or "", "from": names.get(src, src) if src else ""})
    # per source and learner's language, ONE row: what the writing model does for that pair here (a gloss written,
    # with a translation or without one; the translation shared out among the parts of a sentence)
    pairs = {}
    for c, v in (rec.get("earned_write") or {}).items():
        for src, one in (v.get("sources") or {}).items():
            pairs.setdefault((c, src), {})["with"] = bool((one.get("write") or {}).get("ok"))
            pairs[(c, src)]["alone"] = bool((one.get("write_alone") or {}).get("ok"))
            pairs[(c, src)]["instead"] = glossmodel.write_question_of(one) == "write_alone" and \
                bool((one.get("write") or {}).get("ok") or (one.get("write_alone") or {}).get("ok"))
    for c, v in (rec.get("earned_divide") or {}).items():
        for src, one in (v.get("sources") or {}).items():
            pairs.setdefault((c, src), {})["divide"] = bool(one.get("ok"))
    # a language with a dictionary here and no sentences people translated for the pair was asked nothing (the
    # earning asks from those sentences): its row says so, and where they are fetched
    if rec.get("path"):
        import corpus
        import lookup
        glosses = set((rec.get("earned_write") or {}).keys()) | set((rec.get("earned_divide") or {}).keys()) | {"en"}
        for c in languages.CODES:
            try:
                if not os.path.isfile(lookup.path_for(c)):
                    continue
            except Exception:           # noqa: BLE001  a language the dictionary door cannot name
                continue
            for g in sorted(glosses):
                if g == c or (g, c) in pairs:
                    continue
                if not (os.path.isfile(corpus.path_for(c, g)) or os.path.isfile(corpus.path_for(g, c))):
                    pairs[(g, c)] = {"untested": True}
    st["write_list"] = [{"code": c, "name": names.get(c, c), "source": src, "from": names.get(src, src),
                         "with": x.get("with", False), "alone": x.get("alone", False), "divide": x.get("divide", False),
                         "untested": x.get("untested", False), "instead": x.get("instead", False)}
                        for (c, src), x in sorted(pairs.items())]
    return st


def view(where="", device=""):
    st = getsentmodel.status()
    langs = _languages()
    writing = _writing()
    return {"ok": True, "model": st, "light": _light(), "writing": writing,
            "languages": langs, "unknown": [x["name"] for x in langs if not x["known"]],
            "credit": pins.MODEL_CREDIT, "licence": pins.MODEL_LICENCE, "licence_url": pins.MODEL_LICENCE_URL,
            "model_page": pins.MODEL_PAGE,
            "programs": [{"name": n, "licence": lic, "url": u} for n, lic, u in pins.PROGRAM_LICENCES],
            "where": where or "", "device": device or "",
            "may": dict({k: settingspage.may(k, where) for k in KEYS},
                        **{"program": glossladder_may(where)}),
            "program_credit": {"page": llamapins.PROJECT, "licence": llamapins.LICENCE}}


def glossladder_may(where):
    """May this browser remove the program: only who could install it again (lib/glossladder.py)."""
    import glossladder
    import llamaruntime
    return glossladder.may_install_program({"plan": llamaruntime.plan()}, where)


def api(what, body, where=""):
    """One route's work -> (status, answer).  Who may was asked first, of lib/settingspage.py ROUTES."""
    body = body if isinstance(body, dict) else {}
    if _app() and what != "state":
        return 400, {"ok": False, "error": "The sentence model is installed on a computer, never on a device."}
    which = body.get("model")
    try:
        if what == "state":
            return 200, view(where, body.get("device") or "")
        if which == "light":
            import glossmodelsent as m
            if what == "get":
                answer, status = m.start()
                return status, answer
            if what == "stop":
                return 200, {"ok": True, "stopped": m.stop()}
            if what == "remove":
                m.remove()
                return 200, {"ok": True}
        elif which == "writing":
            import glossmodelwriteget as m
            if what == "get":
                if not m.has_program():     # this press installs the program too: may this browser start that?
                    if not glossladder_may(where):
                        return 403, {"ok": False, "error": settingspage.refusal("glossmodel.build")}
                if body.get("program"):
                    answer, status = m.get_program()
                elif body.get("again"):
                    answer, status = m.again()
                elif body.get("path"):
                    if not settingspage.may("glossmodel.own", where):
                        return 403, {"ok": False, "error": settingspage.refusal("glossmodel.own")}
                    answer, status = m.use_own(body.get("path"))
                else:
                    answer, status = m.get(str(body.get("size") or ""))
                return status, answer
            if what == "stop":
                return 200, {"ok": True, "stopped": m.stop()}
            if what == "remove":
                if body.get("program"):
                    if not m.has_program() or not glossladder_may(where):
                        return 403, {"ok": False, "error": settingspage.refusal("glossmodel.build")}
                    m.remove_program()
                else:
                    m.remove()
                return 200, {"ok": True}
        elif what == "get":
            answer, status = getsentmodel.start()
            return status, answer
        if what == "stop":
            return 200, {"ok": True, "stopped": getsentmodel.stop()}
        if what == "remove":
            getsentmodel.remove()
            return 200, {"ok": True}
    except (getsentmodel.ModelError, ValueError, SystemExit) as e:
        return 400, {"ok": False, "error": str(e)}
    return 404, {"ok": False, "error": "%s has no such request." % settingspage.NAME}


def page(where="", device=""):
    v = view(where, device)
    main = """<main class="settings rh sm">
%(doors)s
<h1 class="idx">models</h1>
<p class="whomay">%(gate)s <span>Models that make Parseh's own reading help better, each optional and each on its own. Nothing
needs them: without any, the glossing works from the dictionaries, and some of what it does is exact already. LaBSE also
builds the Words practice packs, as before: it leaves out sentence pairs joined through a third language that do not mean
the same, draws the most faithful translations first, and finds which word translates which.</span></p>
<div id="sm-say" role="status"></div>
<div id="sm-left" data-tasks-left hidden></div>
<div id="sm"><p class="rh-wait">Reading what is here&hellip;</p></div>
<p class="foot">What is fetched here lives in the <code>glossmodel/</code> and <code>sentmodel/</code> folders, kept by every
update and left out of backups, books and exports. Each runs on this computer, only while it is used, and asks nobody else
anything once it is here. Every licence is also on the <a href="/licences/">licences</a> page. <a href="%(guide)s" data-guide>What
the sentence model does</a>, in the guide.</p>
</main>""" % {"doors": settingspage.settings_doors(PAGE), "gate": settingspage.gate(KEYS), "guide": esc(GUIDE)}
    script = ('<script id="sm-state" type="application/json">%s</script>\n<script>%s</script>\n'
              '<script src="/lib/tasklist.js"></script>\n'
              '<script>ParsehTasks.mount(document.getElementById("sm-left"), ["%s"], '
              '{only: function (t) { var j = (window.SentModelPage && SentModelPage.job()) || {}; return t.id !== j.task; }, '
              'acted: function () { location.reload(); }});</script>'
              % (settingspage._in_script(v), SCRIPT, getsentmodel.KIND))
    import lookuppage
    return settingspage.frame("Models &mdash; %s settings" % settingspage.NAME,
                              '<a href="/settings/">settings</a> &middot; models',
                              "Models", GUIDE, main, style=lookuppage.STYLE + STYLE, script=script)


STYLE = r"""
.sm .whomay{display:flex;gap:8px 10px;align-items:baseline;flex-wrap:wrap;margin:.2rem 0 1rem;font-size:13.5px;color:var(--dim)}
.sm .whomay .gate{flex:none}
.sm section{padding:12px 16px 14px;margin:0 0 14px}
.sm h3{font:600 15px/1.3 inherit;margin:.2rem 0 .35rem}
.sm .lead{font-size:13.5px;color:var(--dim);margin:0 0 .6rem}
.sm a{color:var(--link,var(--accent,#be3455))}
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
.sm .why{color:var(--dim);font-size:12.5px}
.sm .sizes{display:grid;grid-template-columns:repeat(auto-fill,minmax(14rem,1fr));gap:10px;margin:.6rem 0}
.sm .size{border:1px solid var(--line,#ccc);border-radius:8px;padding:8px 10px;font-size:13.5px}
.sm .size button{margin-top:.4rem}
.sm .needs{margin:.3rem 0 .5rem;padding-inline-start:1.4rem;font-size:14px}
.sm .needs li{margin:.35rem 0}
.sm .needs .in b{color:var(--ok)}
.sm pre.log{max-height:16rem;overflow:auto;font-size:12px;white-space:pre-wrap;overflow-wrap:anywhere;margin:.5rem 0}
.sm h4{font:600 14px/1.3 inherit;margin:.9rem 0 .2rem}
.sm input[type=text]{min-height:32px;font:inherit;padding:2px 8px}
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
      h += '<dt>Download</dt><dd data-sm-download>' + size(s.download) + ': ' + (s.runtime_download ? 'PyTorch and transformers ' +
           size(s.runtime_download) + ', the model ' + size(s.model_download) : 'the model (PyTorch is installed)') + (s.have ? ' · ' + size(s.have) + ' of it already here' : '') + '</dd>';
      h += '<dt>Kept on disk</dt><dd data-sm-kept>' + (kept ? (s.kept ? '' : 'about ') + size(kept) +
           (s.kept ? '' : ' (measured on Linux)') : '?') + '</dd>';
    } else {
      h += '<dt>On disk</dt><dd data-sm-kept>' + size(m.on_disk) + '</dd>';
    }
    h += '<dt>Memory</dt><dd>About 1.2 GB more while a pack is being built with it; nothing at any other time.</dd>';
    h += '<dt>Languages</dt><dd>' + (st.unknown.length ? 'Every language of yours but ' + esc(listed(st.unknown)) +
         ': for a pair with ' + (st.unknown.length > 1 ? 'one of them' : 'it') + ' the pack is built without the model, and the pair’s page says so.'
         : 'Every language of yours. An Arabic variety is read as Arabic.') + '</dd>';
    return h + '</dl>';
  }
  function credit() {
    return '<p class="credit" data-sm-credit>' + esc(st.credit) + ', under <a href="' + esc(st.licence_url) + '" rel="noopener" target="_blank">' +
      esc(st.licence) + '</a>, from <a href="' + esc(st.model_page) + '" rel="noopener" target="_blank">Hugging Face</a>; it runs on ' +
      st.programs.map(function (p) { return esc(p.name) + ' (<a href="' + esc(p.url) + '" rel="noopener" target="_blank">' + esc(p.licence) + '</a>)'; }).join(' and ') +
      '. None of them is part of Parseh, and a Words pack carries the scores and links they gave, no part of the model.</p>';
  }
  function body(m, job, busy) {
    var h = '<section class="box"><h3>LaBSE on this computer</h3><p class="lead">The larger sentence model, on PyTorch: the Words ' +
            'builder uses it when it is here, and the glossing too where the light one is not.</p>';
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

  // ---- the light sentence model (a0.8.7) and the writing model, each on its own
  function bar(job, label, stopId) {
    var pc = job.total ? Math.min(100, Math.round(100 * job.done / job.total)) : 0;
    return '<div class="go-row"><div style="flex:1 1 14rem"><div data-' + stopId + '-getting>' + esc(job.now || 'Starting') + '</div>' +
      '<div class="bar' + (pc ? '' : ' loose') + '" role="progressbar" aria-label="' + esc(label) + '"' +
      (pc ? ' aria-valuenow="' + pc + '"' : '') + '><i' + (pc ? ' style="width:' + pc + '%"' : '') + '></i></div></div>' +
      '<button class="plain" type="button" id="' + stopId + '-stop">Stop</button></div>';
  }
  var askingLight = false, askingWriting = false, askingProgram = false;
  function lightBox() {
    var L = st.light || {}, job = L.job || {}, busy = job.state === 'running', me = L.measured || {};
    var h = '<section class="box" data-lm><h3>The light sentence model' + (L.name ? ' (' + esc(L.name) + ')' : '') + '</h3>';
    h += '<p class="lead">Reads a sentence in any of ' + (L.known ? L.known.length : '?') + ' of your languages and says how near it is to a ' +
         'translation, or to a meaning’s definition and examples in its own language. With it, Parseh’s own glossing weighs which ' +
         'meaning a sentence is nearest to, and finds which word of a translation answers which. It runs on the computer’s processor, ' +
         'with no PyTorch and no graphics card.</p>';
    if (!L.name) return h + '<p class="err">This Parseh names no light sentence model.</p></section>';
    if (L.installed) {
      h += '<p class="state" data-lm-state="installed"><b>✓ Installed.</b>' + (L.in_use ? ' It is in use now.' : '') + '</p>';
    } else if (busy) {
      h += bar(job, 'installing the light sentence model', 'lm');
    } else {
      if (job.state === 'failed') h += '<p class="err" data-lm-failed>' + esc(sentence(job.error)) + '</p>';
      else if (job.state === 'stopped') h += '<p class="lead" data-lm-stopped>Stopped. Install again goes on from what arrived.</p>';
      else h += '<p class="state" data-lm-state="absent">Not installed.</p>';
      var dl = (L.download || 0) + (L.runtime_download || 0);
      h += '<div class="go-row"><button class="go" type="button" id="lm-get"' + (st.may['sentmodel.get'] && L.runtime_download !== null ? '' : ' disabled') + '>' +
           'Install: ' + size(dl) + ' to fetch</button></div>';
    }
    h += '<dl class="facts">';
    h += '<dt>Download</dt><dd data-lm-download>' + size(L.download) + (L.runtime_download ? ', and ' + size(L.runtime_download) +
         ' for the program it runs in (the one speech to text and the translators use)' : L.runtime_download === 0 ? ' (the program it runs in is here)' : '') + '</dd>';
    h += '<dt>On disk</dt><dd data-lm-kept>' + size(L.installed ? L.on_disk : L.size) + '</dd>';
    if (me.memory) h += '<dt>Memory</dt><dd>' + esc(me.memory) + '</dd>';
    if (L.page_here != null)
      h += '<dt>A page of a book</dt><dd data-lm-page data-lm-here>About ' + (L.page_here < 10 ? L.page_here.toFixed(1) : Math.round(L.page_here)) + ' seconds on this computer, measured when it was ' +
           'installed: each sentence of a page of 250 words weighed against every meaning of its words, and its words linked.</dd>';
    else if (me.page) h += '<dt>A page of a book</dt><dd data-lm-page>' + esc(me.page) + '</dd>';
    h += '<dt>What it adds</dt><dd>' + esc(me.gain || '') + '</dd>';
    if (L.unknown && L.unknown.length) h += '<dt>Languages</dt><dd>Every language of yours but ' + esc(listed(L.unknown)) + '.</dd>';
    h += '</dl>';
    if (L.credit) h += '<p class="credit" data-lm-credit>' + esc(L.credit) + '</p>';
    if (L.installed && st.may['sentmodel.remove'] && !busy)
      h += askingLight ? '<div class="ask"><span class="said">Remove the light sentence model? You can install it again.</span>' +
                         '<button class="danger" type="button" id="lm-remove">Remove</button><button class="plain" type="button" id="lm-keep">Keep it</button></div>'
                       : '<div class="go-row"><button class="plain" type="button" id="lm-ask">Remove…</button></div>';
    return h + '</section>';
  }
  function jobsWord(v) {
    var j = [];
    if (v.pick && v.pick.ok) j.push('choosing a meaning');
    if (v.order && v.order.ok) j.push('ordering meanings');
    return j.length ? listed(j) : 'nothing';
  }
  function writingBox() {
    var W = st.writing || {}, rec = W.record || {}, job = W.job || {}, busy = job.state === 'running';
    var sizes = W.sizes || {}, keys = ['small', 'medium', 'large'].filter(function (k) { return sizes[k]; });
    var P = W.program || {}, plan = P.plan || {}, may = st.may.program, whole = rec.path && P.here, ready = P.here || (may && !P.cannot);
    // a size whose file is here whole with no record (placed by hand, say): here, as Reading help says, and not yet tried
    var found = rec.path ? [] : keys.filter(function (k) { return W.have && W.have[k]; }), prog = size(plan.download || 0);
    var h = '<section class="box" data-wm id="wm"><h3>The writing model</h3>';
    h += '<p class="lead" data-wm-lead>A small language model that runs on this computer. Where Parseh’s dictionaries and translators ' +
         'hesitate, its own glossing asks this model which meaning fits the sentence, and how a phrase would read naturally. It is ' +
         'optional: without it, Parseh takes the commonest meaning there. With it, glossing takes some seconds more a sentence.</p>';
    // WHAT IT IS MADE OF: two things, each here or not (the program: lib/llamaruntime.py)
    h += '<h4>What it needs on this computer</h4><ol class="needs" data-wm-needs>';
    h += '<li' + (P.here ? ' class="in"' : '') + ' data-wm-program="' + (P.here ? 'here' : 'absent') + '"><b>' + (P.here ? '✓ ' : '') +
         'The program a model runs in</b> (it is called llama.cpp): ' + (P.here ? 'installed, ' + size(P.on_disk) + ' on disk.' :
         'not installed. A model is only a file; this program reads it.') + ' <span class="why" data-wm-program-credit>' +
         '<a href="' + esc(st.program_credit.page) + '" target="_blank" rel="noopener">llama-cpp-python</a>, ' + esc(st.program_credit.licence) + ' licence.</span></li>';
    h += '<li' + (rec.path || found.length ? ' class="in"' : '') + ' data-wm-model="' + (rec.path || found.length ? 'here' : 'absent') + '"><b>' + (rec.path || found.length ? '✓ ' : '') +
         'A model</b>, one file' + (rec.path ? ': ' + esc(rec.name) + '.' : found.length ? ': ' + found.map(function (k) {
           return esc(sizes[k].name) + ' (' + k + '), here already, ' + size(sizes[k].size); }).join('; ') + '. Not tried yet, so not in use.' : ', in one of three sizes: not installed. Small is the one to take.') + '</li></ol>';
    if (job.state === 'stopped') h += '<p class="lead" data-wm-stopped>' + esc(job.said || 'Stopped.') + '</p>';
    if (busy) h += bar(job, 'the writing model', 'wm') + '<p class="why">You can leave this page: it goes on.</p>';
    else if (job.state === 'failed') h += '<p class="err" data-wm-failed>' + esc(sentence(job.error)) + '</p>' +
      (P.log_text ? '<details class="said-by" id="wm-log"><summary>What the install said</summary><pre class="log" data-wm-log tabindex="0">' + esc(P.log_text) + '</pre></details>' : '');
    if (!busy && !P.here) {
      if (P.cannot) h += job.state === 'failed' ? '' : '<p class="err" data-wm-cannot>' + esc(P.cannot) +
        (P.link ? ' <a href="' + esc(P.link.href) + '" target="_blank" rel="noopener">' + esc(P.link.text) + '</a>.' : '') + '</p>';
      else if (!may) h += '<p class="err" data-wm-elsewhere>The program has to be built from its source there, so it is installed at the computer ' +
        'Parseh runs on: open this page there.</p>';
      else if (rec.path) h += '<p class="err" data-wm-noprogram>The model is here and its program is not, so Parseh does not use it now.</p>' +
        '<div class="go-row"><button class="go" type="button" id="wm-program">Install its program: about ' + size(plan.download) + ' to fetch</button></div>';
      if (!P.cannot && may) h += '<p class="lead" data-wm-press>' + (plan.because ? esc(plan.because) + ' So it is built from its source here. ' : '') + (rec.path ? 'This press' : (found.length ? 'Press Use on the size that is here, once.' : 'Press Install on a size below, once.') + ' Parseh then') +
        ' fetches the program, about ' + size(plan.download) + ', from ' + esc(plan.from) + (plan.road === 'build' ? ' and builds it on this computer: ' + esc(plan.time) : '') +
        '.' + (rec.path ? '' : ' After that it ' + (found.length ? 'tries the model' : 'fetches the model from Hugging Face, and tries it') + ': it asks questions whose ' +
        'answers it knows, in each of your languages, and lets the model do only what it got right. That takes some minutes. Then there is nothing ' +
        'more to press: Parseh’s glossing uses it.') + '</p>';
    } else if (!busy && !rec.path && st.may['sentmodel.get']) {
      h += '<p class="lead" data-wm-press>' + (found.length ? 'Press Use on the size that is here. Parseh tries it' :
           'Press Install on a size below. Parseh fetches the model from Hugging Face, then tries it') + ': it asks questions ' +
           'whose answers it knows, in each of your languages, and lets the model do only what it got right. That takes some minutes. Then there is ' +
           'nothing more to press: Parseh’s glossing uses it.</p>';
    }
    if (rec.path && !busy) {
      h += '<p class="state" data-wm-state="installed"><b>' + (whole ? '✓ In use: ' : '') + esc(rec.name) + '</b> (' + esc(rec.size === 'own' ? 'your own file' : rec.size) + ')' +
           (rec.earning ? ': the questions were not finished.' : '') + '</p>';
      var rows = (W.earned_list || []).map(function (x) { return '<dt>' + esc(x.name) + (x.against ? ', meanings in ' + esc(x.against) : '') +
        '</dt><dd data-wm-earned="' + esc(x.code) + '">' + esc(jobsWord(x.jobs)) + '</dd>'; });
      rows = rows.concat((W.smooth_list || []).map(function (x) { return '<dt>Phrases in ' + esc(x.name) + (x.from ? ', from ' + esc(x.from) : '') +
        '</dt><dd data-wm-smooth="' + esc(x.code) + '" data-wm-from="' + esc(x.source) + '">' + (x.ok ? 'made natural' : 'left as they are') + '</dd>'; }));
      rows = rows.concat((W.write_list || []).map(function (x) {
        var did = [];
        if (x.instead) did.push('glosses written without the translation, even where one is there: so it kept more');
        else if (x['with'] && x.alone) did.push('glosses written, with a translation or without one');
        else if (x['with']) did.push('glosses written where a translation is there');
        else if (x.alone) did.push('glosses written where no translation is there');
        if (x.divide) did.push('the translation shared out among the parts of a sentence');
        return '<dt>Glosses in ' + esc(x.name) + ', from ' + esc(x.from) + '</dt><dd data-wm-write="' + esc(x.code) +
          '" data-wm-from="' + esc(x.source) + '"' + (x.divide ? ' data-wm-divide' : '') + '>' +
          (x.untested ? 'not tested: no sentences people translated are here for this pair, so it was asked nothing ' +
           'and the gloss is made word by word. Fetch them in <a href="' + (document.documentElement.getAttribute('data-app') ? '/m/settings/reading/' : '/settings/reading-help/') + '#sentences-' + esc(x.source) + '-' + esc(x.code) + '">Settings → Reading help</a>' +
           ', then ask it again.'
           : did.length ? did.join('; ') + '; the rest made word by word' : 'nothing: made word by word') + '</dd>'; }));
      h += '<dl class="facts">' + (rows.length ? rows.join('') : '<dt>Earned</dt><dd>nothing: no language here has a dictionary and a corpus to ask it about</dd>');
      var sec = rec.seconds || {};
      if (sec.pick) h += '<dt>A page of a book</dt><dd data-wm-page>up to ' + Math.round(sec.pick * (W.asked_per_page || 170)) + ' s more on this computer (' +
                         sec.pick.toFixed(1) + ' s a question, asked only where nothing else decided)</dd>';
      h += '</dl>';
      if (st.may['sentmodel.get']) h += '<div class="go-row">' + (P.here ? '<button class="plain" type="button" id="wm-again">Ask it again</button>' : '') +
        (st.may['sentmodel.remove'] ? (askingWriting ? '<span class="said">Remove the model? The program stays.' + (rec.size === 'own' ? ' So does your own file, where it is.' : '') + '</span>' +
          '<button class="danger" type="button" id="wm-remove">Remove</button><button class="plain" type="button" id="wm-keep">Keep it</button>'
          : '<button class="plain" type="button" id="wm-ask">Remove the model…</button>') : '') + '</div>';
    }
    if (!busy) {
      h += '<h4>' + (rec.path ? 'Another size' : 'The three sizes') + '</h4><div class="sizes">' + keys.map(function (k) {
        var z = sizes[k];
        var ms = (W.measured || {})[k];
        return '<div class="size" data-wm-size="' + k + '"><b>' + esc(k) + '</b>' + (z.recommended ? ' <span class="state" data-wm-recommended>(recommended)</span>' : '') +
          ' · ' + esc(z.name) + ' · ' + size(z.size) + ' · ' + esc(z.licence) +
          '<br><span class="why">' + esc(z.note || '') + '</span>' +
          '<br><span class="why" data-wm-measured="' + k + '">' + (ms && ms.sentence ? 'On this computer: up to ' + ms.sentence + ' s a sentence of 15 words' +
            (ms.phrase ? ', ' + ms.phrase + ' s a phrase made natural' : '') + (ms.chunk ? ', ' + ms.chunk + ' s a part of a sentence glossed' : '') +
            ', measured when it was asked its questions.' :
            'How long a sentence takes with it is measured on this computer when it is installed.') + '</span>' +
          (z.credit ? '<br><span class="why" data-wm-credit="' + k + '">' + esc(z.credit) + (z.licence_url ? ' (<a href="' + esc(z.licence_url) +
            '" rel="noopener" target="_blank">its licence</a>)' : '') + '.</span>' : '') +
          (rec.path && rec.size === k ? '<br><span class="state" data-wm-inuse="' + k + '">✓ In use</span></div>' :
          '<br><button class="' + (!rec.path && (found.length ? found[0] === k : z.recommended) ? 'go' : 'plain') + '" type="button" data-wm-get="' + k + '"' +
          (ready && st.may['sentmodel.get'] ? '' : ' disabled') + '>' + (W.have && W.have[k] ? 'Use' + (P.here ? '' : ' it and install its program: ' + prog) :
           W.part && W.part[k] ? 'Go on: ' + size(W.part[k]) + ' of ' + size(z.size) + ' fetched' + (P.here ? '' : ', and its program: ' + prog) :
           'Install' + (P.here ? '' : ' it and its program') + ': ' + size(z.size + (P.here ? 0 : plan.download || 0))) + '</button></div>');
      }).join('') + '</div>';
      h += '<div class="go-row"><label for="wm-path">Or a model file of your own, already on this computer (its name ends in .gguf)</label>' +
           '<input id="wm-path" type="text" placeholder="/path/to/model.gguf" spellcheck="false" style="flex:1 1 16rem">' +
           '<button class="plain" type="button" id="wm-own"' + (ready && st.may['glossmodel.own'] ? '' : ' disabled') + '>Try it</button></div>';
      if (P.here && may && st.may['sentmodel.remove'])
        h += askingProgram ? '<div class="ask"><span class="said">Remove the program (' + size(P.on_disk) + ')? ' + (rec.path ? 'The model stays, and is not used ' +
          'until the program is installed again. ' : '') + 'A review of transcripts by a language model, if you use it, needs this program too.</span>' +
          '<button class="danger" type="button" id="wm-program-remove">Remove</button><button class="plain" type="button" id="wm-program-keep">Keep it</button></div>'
          : '<div class="go-row"><button class="plain" type="button" id="wm-program-ask">Remove the program…</button></div>';
    }
    h += '<details id="wm-asked"><summary>What it is asked, and what Parseh does with its answers</summary><p class="lead">Four things: which of these ' +
         'meanings is meant here; these meanings in order; this phrase made natural without a word of meaning added; and the gloss of a part of a ' +
         'sentence the translation did not give. What it writes there is kept only where every word of meaning in it is one Parseh’s dictionaries or ' +
         'the translation give; else the gloss made word by word stays. What it did not earn when it was tried, it is not asked.</p></details>';
    return h + '</section>';
  }
  var draw = Parseh.unpressed(box, function () {
    var m = st.model, job = m.job || {}, busy = job.state === 'running';
    var lb = ((st.light || {}).job || {}).state === 'running', wb = ((st.writing || {}).job || {}).state === 'running';
    var kept = document.getElementById('wm-path'), typed = kept ? kept.value : '';
    var open = Array.prototype.map.call(box.querySelectorAll('details[id][open]'), function (d) { return d.id; });
    var at = box.contains(document.activeElement) && document.activeElement, caret = at && at.selectionStart;
    box.innerHTML = lightBox() + writingBox() + body(m, job, busy) + details(m);
    if (typed && document.getElementById('wm-path')) document.getElementById('wm-path').value = typed;
    var back = at && at.id && document.getElementById(at.id);       // the keyboard stays on its button, or in its box
    if (back) { back.focus({preventScroll: true}); if (caret != null) back.setSelectionRange(caret, at.selectionEnd); }
    open.forEach(function (id) { var d = document.getElementById(id); if (d) d.open = true; });
    clearTimeout(timer);
    if (busy || lb || wb) timer = setTimeout(refresh, 1000);
  });
  // the log opens at its end: what stopped the install is there
  box.addEventListener('toggle', function (e) {
    var log = e.target.id === 'wm-log' && e.target.open && e.target.querySelector('pre');
    if (log) log.scrollTop = log.scrollHeight;
  }, true);
  box.addEventListener('click', function (e) {
    var t = e.target.closest('button');
    if (!t) return;
    if (t.id === 'lm-get') { say(''); return act('get', {model: 'light'}); }
    if (t.id === 'lm-stop') return act('stop', {model: 'light'});
    if (t.id === 'lm-ask') { askingLight = true; draw(); return; }
    if (t.id === 'lm-keep') { askingLight = false; draw(); return; }
    if (t.id === 'lm-remove') { askingLight = false; return act('remove', {model: 'light'}); }
    if (t.dataset.wmGet) { say(''); return act('get', {model: 'writing', size: t.dataset.wmGet}); }
    if (t.id === 'wm-own') { say(''); return act('get', {model: 'writing', path: document.getElementById('wm-path').value}); }
    if (t.id === 'wm-again') { say(''); return act('get', {model: 'writing', again: true}); }
    if (t.id === 'wm-program') { say(''); return act('get', {model: 'writing', program: true}); }
    if (t.id === 'wm-program-ask') { askingProgram = true; draw(); return; }
    if (t.id === 'wm-program-keep') { askingProgram = false; draw(); return; }
    if (t.id === 'wm-program-remove') { askingProgram = false; return act('remove', {model: 'writing', program: true}); }
    if (t.id === 'wm-stop') return act('stop', {model: 'writing'});
    if (t.id === 'wm-ask') { askingWriting = true; draw(); return; }
    if (t.id === 'wm-keep') { askingWriting = false; draw(); return; }
    if (t.id === 'wm-remove') { askingWriting = false; return act('remove', {model: 'writing'}); }
    if (t.id === 'sm-stop') return act('stop');
    if (t.id === 'sm-get') { say(''); return act('get'); }
    if (t.id === 'sm-ask') { asking = true; draw(); return; }
    if (t.id === 'sm-keep') { asking = false; draw(); return; }
    if (t.id === 'sm-remove') { asking = false; return act('remove'); }
  });
  window.SentModelPage = {job: function () { return st.model.job || {}; }};
  draw();
  // the way here from Reading help (#wm, #wm-log): what it names is drawn only now
  var named = /^#wm(-log)?$/.test(location.hash) && (document.getElementById(location.hash.slice(1)) || document.getElementById('wm'));
  if (named) { if (named.tagName === 'DETAILS') named.open = true; named.scrollIntoView({block: 'start'}); }
})();
"""
