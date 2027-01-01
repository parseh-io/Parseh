#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The translators: ONE SEAM for everything in Parseh that translates (a0.8.0).

Everything that translates a line goes through here and through the page's one
function (lib/mt.js `ParsehMT.reading`): the reading help's translation of a
chunk, Settings' door (what there is, the sizes, get, remove), the licences
page, the fault log, the Words door's machine's reading of a sentence nobody
translated.  None of them names an engine, a service or a model's maker: a
PROVIDER does, in its own module, and this registry lists the providers.

THE REGISTRY is ORDER below: the providers' modules, in the order they are
asked.  A provider is a module of lib/ that has

    PROVIDER = {
      "id":      "a short id, letters only",      what the page and a preference name it by
      "name":    "what a person reads",           shown under every machine's reading it makes
      "source":  "whose models",  "licence": "their licence",
      "licence_note": "...",                      optional: what the licence asks, in a sentence, said beside it
                                                  wherever it is ("For non-commercial use only.")
      "engine":  "the engine's id",               which adapter of lib/mt.js runs it
      "engine_name": "the engine, its version",  "engine_licence": "...",
      "runs":    "page" | "server",               in the page (a worker), or through this server
      "script":  "lib/....js",                    runs == "page": the adapter the page loads
      "reliability": "a short line",              what a reader should know of how far its readings can be
                                                  trusted, shown under every reading it makes (the Words door's
                                                  line under a machine's reading); measured, not hoped for
      "reliability_card": "...",                  optional: the same said as a sentence, on the Words pair's card
      "reliability_credit": "...",                optional: the same, beside its name on the Words ⓘ sheet
      "sentences": True,                          optional: it translates one sentence at a time, so the seam
                                                  cuts a text into sentences before it and joins them after
                                                  (draft.sentences, the cutter the books are cut with)
      "shared": True,                             optional: ONE download serves every direction it can (a
                                                  multilingual model): got once, listed under each pair as the
                                                  same download, removed everywhere at once
      "needs": "app",                             optional: what the PAGE must have to run it -- "app": the app's
                                                  translator (window.ParsehApp.translator, docs/app.md); a page
                                                  without it passes this translator by
      "memory": 0,                                optional: bytes of memory it needs while it works, said on
                                                  the page before a get
    }

A provider that says nothing of its reliability is not refused: the page shows RELIABILITY_UNKNOWN, a line that
claims nothing of how often it is wrong.  The two optional ones fall back to `reliability`.

and the functions

    can(a, b)              could a model for a -> b exist at all (no request)
    installed()            [(a, b)] every direction installed here
    available(a, b)        is a -> b installed and usable
    about(a, b)            {"version", "built", ...} of an installed direction
    size(a, b)             bytes it keeps
    plan(a, b, probe=True) lib/download.py's plan() of getting it
    build(a, b, say, progress, cancel)   get it
    discard(a, b)          throw away an interrupted get
    remove(a, b)           throw away an installed direction
    engine()               {"have", "name", "version", "size", "licence"} or None (no files of its own)
    files(a, b)            {"model": url, "engine": url} the page-side adapter reads (runs == "page")
    translate(a, b, texts) [str]  (runs == "server")
    why_none(a, b)         the sentence a page shows where can() is False (optional)
    present()              does this translator exist on this machine at all (optional, default True): one
                           that runs a program of its own is not there in the app mode, one the app runs is
                           there only in it.  A provider that is not present is not listed, not offered, not
                           credited on this machine
    kept()                 bytes it keeps here (optional): for a provider one of whose downloads serves SOME of
                           its directions (a model for French, Italian and Catalan into English), each download
                           counted once; without it, `shared` counts the largest once and the others add up
                           direction by direction
    shares(a, b)           [(x, y)] the other directions installed here that the same download serves (optional,
                           with kept()): removing a -> b keeps the files for them, and the page says so
    licences()             [(title, what, whose, licence)] one licences-page entry per model (optional), for a
                           provider whose models are under different licences; else PROVIDER's one entry

The first one, lib/getmt.py, has shipped since a0.3.2; lib/getquickmt.py and lib/getnllb.py (a0.8.3) run in
CTranslate2 on a computer (lib/ct2translate.py).  ADDING ONE is docs/languages.md's "Adding a
translator": its module, its line in ORDER, its adapter if it runs in the page,
its licence entry (lib/notices.py reads credits() here) -- and nothing else.

WHICH PROVIDER SERVES A DIRECTION (a0.8.3: more than one, and a choice): the one
the person chose for that direction on the Reading help page (prefer(),
set_prefer()), where it has the direction installed; else the one got LAST
among those that have it installed (got(), written when a get ends); else the
first in ORDER that has it.  Removing the one in use leaves the next of that
order serving.  Both the choice and the order of getting are written in
mt/translators.json.

A TRANSLATOR THAT FAILS gives way: describe() names, after the one that serves,
every other installed one for the direction (`fallbacks`), and the page's seam
(lib/mt.js) asks them in that order when one fails; the line names the one that
made it, and the failure is written in this run's log (POST /mt/api/fault, and
translate() here) -- the fault log a person can report from.

MORE PROVIDERS FROM OUTSIDE lib/: the environment variable PARSEH_TRANSLATORS
names provider modules by path (os.pathsep between them), registered after
ORDER.  That is how a provider is tried before it is added, and how the tests
register their made-up one without changing a
file of Parseh.

ON DISK.  mt/ has shipped since a0.3.2 with the first provider's files at its
root (mt/engine/, mt/<a>-<b>/), and they stay there: an install that holds
models keeps translating without fetching anything again.  Every other provider
gets a folder of its own, mt/<id>/.  The aligner's synonym table
(mt/synonyms.en.json, lib/getsyn.py) belongs to no provider.
"""
import importlib
import importlib.util
import io
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

# THE REGISTRY: the providers' modules, in the order they are asked
ORDER = ("getmt", "getquickmt", "getnllb", "getopusmt")
ENV = "PARSEH_TRANSLATORS"

MT_DIR = os.path.join(ROOT, "mt")
PREFS = "translators.json"          # in MT_DIR: {"prefer": {"<a>-<b>": "<provider id>"}, "got": {"<provider id>": n}}
URL = "/mt/"                        # where mt/ is served (serve.py STATIC_PREFIXES)

_EXTRA = {}                         # path -> module, loaded once

# WHAT IS SAID OF A TRANSLATOR THAT SAYS NOTHING OF ITS RELIABILITY (the owner's answers of 2026-12-11, workstream
# D): no size of its faults, since nobody measured them -- only that a machine made it and no person checked it
RELIABILITY_UNKNOWN = "A machine made it, and no person checked it."


def _extra():
    out = []
    for path in [p for p in (os.environ.get(ENV) or "").split(os.pathsep) if p.strip()]:
        path = os.path.abspath(path)
        mod = _EXTRA.get(path)
        if mod is None:
            name = "translator_" + os.path.splitext(os.path.basename(path))[0]
            spec = importlib.util.spec_from_file_location(name, path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            _EXTRA[path] = mod
        out.append(mod)
    return out


def every():
    """Every provider Parseh knows, present on this machine or not, in the registry's order: ORDER's, then
    PARSEH_TRANSLATORS's."""
    return [importlib.import_module(n) for n in ORDER] + _extra()


def present(p):
    """Does this provider exist on this machine (its `present()`, True where it has none)?"""
    f = getattr(p, "present", None)
    if f is None:
        return True
    try:
        return bool(f())
    except Exception:
        return False


def providers():
    """The providers this machine has, in the registry's order."""
    return [p for p in every() if present(p)]


def get(pid):
    """The provider of this id on this machine, or None."""
    for p in providers():
        if p.PROVIDER["id"] == pid:
            return p
    return None


def pid(p):
    return p.PROVIDER["id"]


# ---------------------------------------------------------------- which one serves

def _prefs_path():
    return os.path.join(MT_DIR, PREFS)


def _read_prefs():
    try:
        with io.open(_prefs_path(), encoding="utf-8") as f:
            got = json.load(f)
        return got if isinstance(got, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_prefs(data):
    """Written whole and moved into place."""
    os.makedirs(MT_DIR, exist_ok=True)
    tmp = _prefs_path() + ".part"
    with io.open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, sort_keys=True)
    os.replace(tmp, _prefs_path())


def preferences():
    """{"<a>-<b>": provider id}: the direction's chosen provider, where one was chosen."""
    got = _read_prefs().get("prefer") or {}
    if not isinstance(got, dict):
        return {}
    return {k: v for k, v in got.items() if isinstance(k, str) and isinstance(v, str)}


def got():
    """{provider id: n}: the order the providers' gets ended in, the higher the later (n counts up)."""
    out = _read_prefs().get("got") or {}
    if not isinstance(out, dict):
        return {}
    return {k: v for k, v in out.items() if isinstance(k, str) and isinstance(v, int)}


def note_got(provider_id):
    """A get of this provider ended: it becomes the last got, and so the one in use for the directions it has
    where nobody chose (the brief's default 2)."""
    data = _read_prefs()
    g = got()
    g[provider_id] = max(g.values(), default=0) + 1
    data["got"] = g
    data.setdefault("prefer", preferences())
    _write_prefs(data)


def prefer(a, b):
    """The provider id chosen for a -> b, or ""."""
    return preferences().get("%s-%s" % (a, b), "")


def set_prefer(a, b, provider_id):
    """Choose a provider for a -> b ("" forgets the choice): the Reading help page's choice.  Refused
    (ValueError) for a provider this machine does not have, or that cannot have the direction."""
    data = _read_prefs()
    chosen = preferences()
    key = "%s-%s" % (a, b)
    if provider_id:
        p = get(provider_id)
        if p is None:
            raise ValueError("no translator %r here" % provider_id)
        if not _safe(p.can, a, b):
            raise ValueError("%s has no %s-to-%s model" % (p.PROVIDER["name"], a, b))
        chosen[key] = provider_id
    else:
        chosen.pop(key, None)
    data["prefer"] = chosen
    _write_prefs(data)


def _ordered(a, b):
    """The providers in the order they are asked for a -> b: the chosen one first, then the ones got later
    before the ones got earlier, then the registry's order (a provider never got: after every one got)."""
    ps = providers()
    want = prefer(a, b)
    when = got()
    return sorted(ps, key=lambda p: (0 if pid(p) == want else 1, -when.get(pid(p), 0)))     # stable otherwise


def _safe(fn, *args, default=False):
    try:
        return fn(*args)
    except Exception:                       # one provider that cannot answer does not stop the others
        return default


def serving(a, b):
    """The provider that translates a -> b here: the preferred one if it has it installed, else the first in
    the registry's order that has it installed.  None: nothing here translates it."""
    if not a or not b or a == b:
        return None
    for p in _ordered(a, b):
        if _safe(p.can, a, b) and _safe(p.available, a, b):
            return p
    return None


def offering(a, b):
    """The provider a get of a -> b fetches from: the one that serves it, else the preferred one that could
    have it, else the first in the registry's order that could.  None: no translator has this direction (a
    page then offers nothing and says nothing)."""
    if not a or not b or a == b:
        return None
    here = serving(a, b)
    if here is not None:
        return here
    for p in _ordered(a, b):
        if _safe(p.can, a, b):
            return p
    return None


def can(a, b):
    return offering(a, b) is not None


def available(a, b):
    return serving(a, b) is not None


def installed():
    """Every direction installed here, by any provider: [(a, b)], each once."""
    out = []
    for p in providers():
        for d in _safe(p.installed, default=[]):
            if tuple(d) not in out:
                out.append(tuple(d))
    return sorted(out)


def why_none(a, b):
    """Why no translator has a -> b, in the words of the providers that could have said: "" where none says."""
    for p in providers():
        f = getattr(p, "why_none", None)
        if f:
            said = _safe(f, a, b, default="")
            if said:
                return said
    return ""


# ---------------------------------------------------------------- what a page is told

def reliability(p):
    """{"reliability", "reliability_card", "reliability_credit"}: what a reader is told of how far this provider's
    readings can be trusted, each its own sentence where the provider gives one, else its `reliability`, else
    RELIABILITY_UNKNOWN."""
    P = p.PROVIDER
    line = str(P.get("reliability") or "").strip() or RELIABILITY_UNKNOWN
    return {"reliability": line,
            "reliability_card": str(P.get("reliability_card") or "").strip() or line,
            "reliability_credit": str(P.get("reliability_credit") or "").strip() or line}


def credit(p):
    """{"provider", "name", "source", "licence", "licence_note", "engine", "engine_licence", "reliability", "reliability_card",
    "reliability_credit"} of one provider."""
    P = p.PROVIDER
    return dict({"provider": P["id"], "name": P["name"], "source": P.get("source", ""), "licence": P.get("licence", ""),
                 "licence_note": P.get("licence_note", ""),
                 "engine": P.get("engine_name", ""), "engine_licence": P.get("engine_licence", "")}, **reliability(p))


def _descriptor(p, a, b):
    P = p.PROVIDER
    m = _safe(p.about, a, b, default={}) or {}
    out = dict(credit(p), runs=P.get("runs", "page"), engine_id=P.get("engine", ""), **{"from": a, "to": b})
    out["model"] = "%s-%s%s" % (a, b, (" " + str(m["version"])) if m.get("version") else "")
    out["built"] = m.get("built", "")
    out["sentences"] = bool(P.get("sentences"))
    out["needs"] = str(P.get("needs") or "")
    out["join"] = ("" if join(b, ["a", "b"]) == "ab" else " ")
    if out["runs"] == "page":
        out["script"] = URL + "api/adapter/" + P["id"] + ".js"
        out["files"] = _safe(p.files, a, b, default={}) or {}
    return out


def installed_for(a, b):
    """Every provider here that has a -> b installed, in the order they are asked (the one in use first)."""
    if not a or not b or a == b:
        return []
    return [p for p in _ordered(a, b) if _safe(p.can, a, b) and _safe(p.available, a, b)]


def describe(a, b):
    """What the page's seam needs to translate a -> b, or None where nothing here does: who (provider, name,
    model, source, licence, engine) and how (runs: "page" with its adapter's address and files, or "server").
    `source` and `engine` are the very keys a model's meta.json gave the readers before a0.8.0 (lib/tex2html.py
    and youtube/lib/player.js draw "source · engine" under a machine's reading), so a reader built before the
    seam draws the provider's name too."""
    ps = installed_for(a, b)
    if not ps:
        return None
    out = _descriptor(ps[0], a, b)
    # the ones that make the reading when this one fails (lib/mt.js), in the order they are asked
    out["fallbacks"] = [_descriptor(p, a, b) for p in ps[1:]]
    return out


def adapter_path(provider_id):
    """The file of a provider's page-side adapter, or None (no such provider, or it runs on the server)."""
    p = get(provider_id)
    if p is None or p.PROVIDER.get("runs", "page") != "page" or not p.PROVIDER.get("script"):
        return None
    path = os.path.join(ROOT, p.PROVIDER["script"])
    return path if os.path.isfile(path) else None


def translate(provider_id, a, b, texts):
    """Translate through a provider that runs on this server: [str] -> [str].  Refused (ValueError) for one that
    runs in the page, for a direction it has not installed, and for anything that is not a list of strings."""
    p = get(provider_id)
    if p is None:
        raise ValueError("no such translator")
    if p.PROVIDER.get("runs", "page") != "server":
        raise ValueError("this translator runs in the page")
    if not isinstance(texts, list) or not all(isinstance(t, str) for t in texts):
        raise ValueError("texts must be a list of strings")
    if not (p.can(a, b) and p.available(a, b)):
        raise ValueError("%s has no %s-%s model here" % (p.PROVIDER["name"], a, b))
    if not p.PROVIDER.get("sentences"):
        out = p.translate(a, b, texts)
        return [str(x or "") for x in out]
    pieces = cut(a, texts)
    flat = [s for ps in pieces for s in ps]
    said = [str(x or "") for x in (p.translate(a, b, flat) if flat else [])]
    out, at = [], 0
    for ps in pieces:
        out.append(join(b, said[at:at + len(ps)]))
        at += len(ps)
    return out


# ---------------------------------------------------------------- sentences, and what failed

def cut(lang, texts):
    """[[sentence, ...] per text]: each text cut into sentences by the cutter the books are cut with
    (lib/draft.py `sentences`, with the language's own abbreviations), for a translator that takes one sentence at a time.
    A text with nothing in it is no sentence."""
    import draft
    return [draft.sentences(t or "", lang) for t in texts]


def join(lang, sentences):
    """The translations of one text's sentences, as one line again."""
    try:
        import languages
        spaced = languages.get_or_default(lang).spaced
    except Exception:
        spaced = True
    return ("" if spaced is False else " ").join(s.strip() for s in sentences if s.strip())


def fault(provider_id, a, b, error):
    """A translator failed: one line in this run's log (lib/faultlog.py reads it into the report a person sends).
    Never the text that was being translated."""
    sys.stderr.write("[translators] %s failed on %s-%s: %s\n" % (
        str(provider_id)[:40], str(a)[:12], str(b)[:12], " ".join(str(error).split())[:300]))
    sys.stderr.flush()


# ---------------------------------------------------------------- the reading help's door (Settings)

def _which(a, b, provider_id=None):
    """The provider a get, a plan or a discard is for: the one named (refused where it cannot have a -> b
    here), else offering()."""
    if provider_id:
        p = get(provider_id)
        if p is None or not _safe(p.can, a, b):
            raise SystemExit("no translator %r has a %s-to-%s model here" % (provider_id, a, b))
        return p
    p = offering(a, b)
    if p is None:
        raise SystemExit("no translator has a %s-to-%s model" % (a, b))
    return p


def plan(a, b, probe=True, provider_id=None):
    return _which(a, b, provider_id).plan(a, b, probe=probe)


def build(a, b, say=print, progress=None, cancel=None, provider_id=None):
    p = _which(a, b, provider_id)
    out = p.build(a, b, say=say, progress=progress, cancel=cancel)
    if _safe(p.available, a, b):
        note_got(pid(p))
    return out


def discard(a, b, provider_id=None):
    try:
        p = _which(a, b, provider_id)
    except SystemExit:
        return 0
    return p.discard(a, b) or 0


def remove(a, b, provider_id=None):
    """Throw away a -> b: the one translator named, or every one's ("no model for this direction here").  A
    provider whose one download serves every direction (`shared`) throws it away everywhere."""
    freed = 0
    for p in providers():
        if provider_id and pid(p) != provider_id:
            continue
        if _safe(p.available, a, b):
            freed += p.remove(a, b) or 0
    return freed


def rows(a, b):
    """What the Reading help page shows for a -> b, one row per translator this machine has:
    [{"provider", "name", "source", "licence", "runs", "needs", "shared", "memory", "can", "why_none",
    "installed", "size", "in_use", "chosen", "noncommercial", "reliability"...}], in the registry's order.
    "in_use": the one that makes the line today; "chosen": the person chose it for this direction;
    "keeps_for": the other directions got here whose model is this direction's too (its `shares(a, b)`), for which
    a removal keeps the files;
    "noncommercial": its licence allows non-commercial use only (said plainly on the row);
    "asks": the bytes it asks to find free before it starts (its memory and the rule's margin: the figure its
    refusal names, lib/ct2translate.py memory_check), for the same ones, else None;
    "free": for one that runs on this server and says the memory it needs, the bytes this computer has free now
    (lib/ct2translate.py free_memory, what its memory rule compares), else None -- the row says it beside the need, so
    the choice is made before the press and not after a refusal (a0.8.4)."""
    use = serving(a, b)
    want = prefer(a, b)
    out = []
    free = []                         # asked once, and only where a row needs it
    for p in providers():
        P = p.PROVIDER
        ok = bool(a and b and a != b and _safe(p.can, a, b))
        have = ok and _safe(p.available, a, b)
        f = getattr(p, "why_none", None)
        sh = getattr(p, "shares", None)
        keeps = ["%s-%s" % d for d in (_safe(sh, a, b, default=[]) or [])] if (have and sh) else []
        out.append(dict(credit(p), runs=P.get("runs", "page"), needs=str(P.get("needs") or ""), keeps_for=keeps,
                        shared=bool(P.get("shared")), memory=int(P.get("memory") or 0), can=ok,
                        why_none="" if ok else (_safe(f, a, b, default="") if f else ""),
                        installed=bool(have), size=_safe(p.size, a, b, default=0) if have else 0,
                        in_use=use is p, chosen=bool(want) and want == pid(p),
                        noncommercial=noncommercial(P.get("licence", "")),
                        free=_free(free) if (P.get("memory") and P.get("runs", "page") == "server") else None,
                        asks=_asks(P)))
    return out


def _asks(P):
    if not (P.get("memory") and P.get("runs", "page") == "server"):
        return None
    try:
        import ct2translate
        return int(P["memory"]) + int(ct2translate.MEMORY_MARGIN)
    except Exception:                                          # noqa: BLE001
        return None


def _free(cache):
    if not cache:
        try:
            import ct2translate
            cache.append(ct2translate.free_memory())
        except Exception:                                      # noqa: BLE001 -- not said, never a failure
            cache.append(None)
    return cache[0]


# A LICENCE THAT ALLOWS NON-COMMERCIAL USE ONLY (CC BY-NC and its kin): the Reading help says so plainly on the row,
# as the pictograms' page does for ARASAAC.  Read from the licence's own name, so a provider declares nothing more
_NC = re.compile(r"(?<![A-Za-z])NC(?![A-Za-z])|non-?commercial", re.I)


def noncommercial(licence):
    return bool(_NC.search(str(licence or "")))


def kept():
    """Bytes every translator keeps here, each download counted once: a provider whose one download serves every
    direction (`shared`) is counted once however many directions it has, the others direction by direction."""
    total = 0
    for p in providers():
        own = getattr(p, "kept", None)
        if own is not None:
            total += _safe(own, default=0) or 0
            continue
        sizes = [_safe(p.size, a, b, default=0) or 0 for a, b in _safe(p.installed, default=[])]
        total += (max(sizes) if sizes else 0) if p.PROVIDER.get("shared") else sum(sizes)
    return total


def size(a, b):
    p = serving(a, b)
    return _safe(p.size, a, b, default=0) if p is not None else 0


def models():
    """{code: [{"gloss", "size", "source", "licence", "built", "provider", "name"}]}: what is installed, per
    language read."""
    out = {}
    for p in providers():
        for a, b in _safe(p.installed, default=[]):
            if serving(a, b) is not p:
                continue
            m = _safe(p.about, a, b, default={}) or {}
            P = p.PROVIDER
            out.setdefault(a, []).append({"gloss": b, "size": _safe(p.size, a, b, default=0),
                                          "source": P.get("source", ""), "licence": P.get("licence", ""),
                                          "built": m.get("built", ""), "provider": P["id"], "name": P["name"]})
    return out


def engines():
    """Every provider's engine that has files of its own: [{"provider", "name", "version", "have", "size",
    "licence", "source"}]."""
    out = []
    for p in providers():
        e = _safe(p.engine, default=None)
        if e:
            out.append(dict(e, provider=pid(p), source=p.PROVIDER.get("engine_name", "")))
    return out


def engine_ready():
    """Is any engine here that a page could run a model in? (True where every provider runs on the server.)"""
    es = engines()
    return any(e.get("have") for e in es) if es else True


def credits():
    """[(provider id, what, whose, licence)]: the models' and the engines' -- the licences page reads this."""
    out = []
    for p in providers():
        P = p.PROVIDER
        out.append((P["id"], "model", P.get("source", ""), P.get("licence", "")))
        if P.get("engine_name"):
            out.append((P["id"], "engine", P["engine_name"], P.get("engine_licence", "")))
    return out
