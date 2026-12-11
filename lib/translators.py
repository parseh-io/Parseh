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
      "engine":  "the engine's id",               which adapter of lib/mt.js runs it
      "engine_name": "the engine, its version",  "engine_licence": "...",
      "runs":    "page" | "server",               in the page (a worker), or through this server
      "script":  "lib/....js",                    runs == "page": the adapter the page loads
      "reliability": "a short line",              what a reader should know of how far its readings can be
                                                  trusted, shown under every reading it makes (the Words door's
                                                  line under a machine's reading); measured, not hoped for
      "reliability_card": "...",                  optional: the same said as a sentence, on the Words pair's card
      "reliability_credit": "...",                optional: the same, beside its name on the Words ⓘ sheet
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

Today there is one, lib/getmt.py.  ADDING ONE is docs/languages.md's "Adding a
translator": its module, its line in ORDER, its adapter if it runs in the page,
its licence entry (lib/notices.py reads credits() here) -- and nothing else.

WHICH PROVIDER SERVES A DIRECTION: the first in ORDER that has it installed --
unless a preference for that direction names another one that has it
(prefer()).  There is no control for the preference: with one provider there is
nothing to choose.  It is written in mt/translators.json.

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
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

# THE REGISTRY: the providers' modules, in the order they are asked
ORDER = ("getmt",)
ENV = "PARSEH_TRANSLATORS"

MT_DIR = os.path.join(ROOT, "mt")
PREFS = "translators.json"          # in MT_DIR: {"prefer": {"<a>-<b>": "<provider id>"}}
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


def providers():
    """Every provider, in the registry's order: ORDER's, then PARSEH_TRANSLATORS's."""
    return [importlib.import_module(n) for n in ORDER] + _extra()


def get(pid):
    """The provider of this id, or None."""
    for p in providers():
        if p.PROVIDER["id"] == pid:
            return p
    return None


def pid(p):
    return p.PROVIDER["id"]


# ---------------------------------------------------------------- which one serves

def _prefs_path():
    return os.path.join(MT_DIR, PREFS)


def preferences():
    """{"<a>-<b>": provider id}: the direction's chosen provider, where one was chosen."""
    try:
        with io.open(_prefs_path(), encoding="utf-8") as f:
            got = json.load(f).get("prefer") or {}
        return {k: v for k, v in got.items() if isinstance(k, str) and isinstance(v, str)}
    except (OSError, ValueError, AttributeError):
        return {}


def prefer(a, b):
    """The provider id chosen for a -> b, or ""."""
    return preferences().get("%s-%s" % (a, b), "")


def set_prefer(a, b, provider_id):
    """Choose a provider for a -> b ("" forgets the choice).  No page calls it yet: with one provider there is
    nothing to choose.  Written whole and moved into place."""
    got = preferences()
    key = "%s-%s" % (a, b)
    if provider_id:
        if get(provider_id) is None:
            raise ValueError("no translator %r" % provider_id)
        got[key] = provider_id
    else:
        got.pop(key, None)
    os.makedirs(MT_DIR, exist_ok=True)
    tmp = _prefs_path() + ".part"
    with io.open(tmp, "w", encoding="utf-8") as f:
        json.dump({"prefer": got}, f, indent=1, sort_keys=True)
    os.replace(tmp, _prefs_path())


def _ordered(a, b):
    """The providers in the order they are asked for a -> b: the preferred one first, then the registry's."""
    ps = providers()
    want = prefer(a, b)
    return sorted(ps, key=lambda p: 0 if pid(p) == want else 1)      # stable: the registry's order otherwise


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
    """{"provider", "name", "source", "licence", "engine", "engine_licence", "reliability", "reliability_card",
    "reliability_credit"} of one provider."""
    P = p.PROVIDER
    return dict({"provider": P["id"], "name": P["name"], "source": P.get("source", ""), "licence": P.get("licence", ""),
                 "engine": P.get("engine_name", ""), "engine_licence": P.get("engine_licence", "")}, **reliability(p))


def describe(a, b):
    """What the page's seam needs to translate a -> b, or None where nothing here does: who (provider, name,
    model, source, licence, engine) and how (runs: "page" with its adapter's address and files, or "server").
    `source` and `engine` are the very keys a model's meta.json gave the readers before a0.8.0 (lib/tex2html.py
    and youtube/lib/player.js draw "source · engine" under a machine's reading), so a reader built before the
    seam draws the provider's name too."""
    p = serving(a, b)
    if p is None:
        return None
    P = p.PROVIDER
    m = _safe(p.about, a, b, default={}) or {}
    out = dict(credit(p), runs=P.get("runs", "page"), engine_id=P.get("engine", ""), **{"from": a, "to": b})
    out["model"] = "%s-%s%s" % (a, b, (" " + str(m["version"])) if m.get("version") else "")
    out["built"] = m.get("built", "")
    if out["runs"] == "page":
        out["script"] = URL + "api/adapter/" + P["id"] + ".js"
        out["files"] = _safe(p.files, a, b, default={}) or {}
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
    out = p.translate(a, b, texts)
    return [str(x or "") for x in out]


# ---------------------------------------------------------------- the reading help's door (Settings)

def plan(a, b, probe=True):
    p = offering(a, b)
    if p is None:
        raise SystemExit("no translator has a %s-to-%s model" % (a, b))
    return p.plan(a, b, probe=probe)


def build(a, b, say=print, progress=None, cancel=None):
    p = offering(a, b)
    if p is None:
        raise SystemExit("no translator has a %s-to-%s model" % (a, b))
    return p.build(a, b, say=say, progress=progress, cancel=cancel)


def discard(a, b):
    p = offering(a, b)
    return p.discard(a, b) if p is not None else 0


def remove(a, b):
    """Throw away every provider's a -> b: the door's Remove means "no model for this direction here"."""
    freed = 0
    for p in providers():
        if _safe(p.available, a, b):
            freed += p.remove(a, b) or 0
    return freed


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
