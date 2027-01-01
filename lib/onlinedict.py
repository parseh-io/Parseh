#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""ONLINE DICTIONARIES IN THE DICTIONARY DOOR (a0.8.7; docs/dictionary.md "Online dictionaries").

The owner, 2026-12-25: a very good official dictionary that cannot be downloaded but can be searched online is
asked for one word, on the person's press, and what it answers is that word's entry in that dictionary: another
dictionary beside the installed ones, never a fallback.  Only the Dictionary door asks; never in a loop, for a
list, from the engine, the Words door or a build.

    rows  = onlinedict.rows(code)                      # the language's online dictionaries (lib/onlinedicts.json)
    got   = onlinedict.ask(code, key, word, path=None, again=False)
    kept  = onlinedict.kept(code, key, word)           # what was fetched before, or None; nothing is asked
    on    = onlinedict.switched_on() / set_switch(on)  # "Look words up in online dictionaries", on by default

An answer is one of
    {"state": "entry", "entries": [{"headword", "pos", "senses": [{"definition", "labels", "examples", "examples_by"?}]}], ...}
    {"state": "list", "list": [{"headword", "path"}], ...}   a press on one asks for that one (Doha's matches)
    {"state": "absent", ...}       the dictionary has no such word: said so, and remembered for a day
    {"state": "unreadable", ...}   an answer the reader cannot read: said so, with the link; never guessed at
    {"state": "offline", ...}      it cannot be reached now: said so at once (a short deadline), never a spinner
    {"state": "off", ...}          the switch is off: nothing left the install
each with "source" {key, name, by, credit}, "link" (the word's page on the site), "day" and "at".

READERS BY KIND, the site's particulars as data (a row's `read`): "json" (an answer of JSON: TDK), "page" (a page
with the entry in it, or in a JSON state inside it: TLFi, DCVB), "list" (a page that is either the entry or a list
of matching entries, each its own address: Doha).  What is fetched is kept on this install only
(<root>/dictionary/online/), in no pack, export, copy or sync.
"""
import hashlib
import html
import html.parser
import io
import json
import os
import re
import socket
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROWS = os.path.join(HERE, "onlinedicts.json")
STORE = None                    # <root>/dictionary/online, unless set (a harness)
SWITCH = None                   # <root>/config/online-dictionaries.json, unless set
SWITCH_FORMAT = 1               # {"on": bool}, written without a stamp (lib/version.py "parseh-online-dictionaries")
_AT = {"root": os.path.dirname(HERE)}
WAIT = 12                       # seconds a site has to answer: then it is "cannot be reached now"
ABSENT_FOR = 86400              # a word the site does not have is remembered for a day
MAX_BYTES = 4 << 20             # a page bigger than this is not read
_LOCK = threading.Lock()
FETCH = None                    # a harness's fetch(url) -> (status, bytes, charset); None: the network


def _rows():
    with io.open(ROWS, encoding="utf-8") as f:
        return json.load(f)["dicts"]


def rows(code):
    """The language's online dictionaries, in the file's order: [{key, name, by, credit, kind, page}]."""
    base = (code or "").split("-")[0].split(".")[0]
    return [{k: r.get(k) for k in ("key", "lang", "name", "by", "credit", "kind", "page")} for r in _rows()
            if r["lang"] == base]


def row(code, key):
    base = (code or "").split("-")[0].split(".")[0]
    return next((r for r in _rows() if r["lang"] == base and r["key"] == key), None)


# ---------------------------------------------------------------- the switch

def _switch_path():
    return SWITCH or os.path.join(_AT["root"], "config", "online-dictionaries.json")


def switched_on():
    """"Look words up in online dictionaries": on unless somebody switched it off."""
    try:
        with io.open(_switch_path(), encoding="utf-8") as f:
            return json.load(f).get("on") is not False
    except (OSError, ValueError, AttributeError):
        return True


def set_switch(on):
    p = _switch_path()
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with _LOCK, io.open(p + ".tmp", "w", encoding="utf-8") as f:
        json.dump({"on": bool(on)}, f)
    os.replace(p + ".tmp", p)
    return bool(on)


# ---------------------------------------------------------------- the store (this install only)

def _store():
    return STORE or os.path.join(_AT["root"], "dictionary", "online")


def _file(code, key, word, path=None):
    h = hashlib.sha256(("%s\n%s" % (word, path or "")).encode("utf-8")).hexdigest()[:24]
    return os.path.join(_store(), re.sub(r"[^a-z0-9.-]", "-", code), re.sub(r"[^a-z0-9-]", "-", key), h + ".json")


def kept(code, key, word, path=None):
    try:
        with io.open(_file(code, key, word, path), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return None
    if d.get("state") == "absent" and time.time() - d.get("at", 0) > ABSENT_FOR:
        return None                     # a day later the site is asked again
    return dict(d, kept=True)


def _keep(code, key, word, path, d):
    if d.get("state") not in ("entry", "list", "absent"):
        return                          # what could not be read or reached is never kept
    p = _file(code, key, word, path)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with _LOCK, io.open(p + ".tmp", "w", encoding="utf-8") as f:
        json.dump(dict(d, word=word, path=path or ""), f, ensure_ascii=False)
    os.replace(p + ".tmp", p)


def entry_id(code, key, word, path=None, k=0):
    """The door's id of a fetched entry: "online.<key>:<word>[|<path>][#k]", k the entry of the answer (a site's
    homographs are entries of their own, never merged); its Translate and Gloss are kept by it."""
    return "online.%s:%s%s%s" % (key, word, ("|" + path) if path else "", ("#%d" % k) if k else "")


def parse_id(eid):
    """-> (key, word, path, k) or None."""
    src, _, rest = (eid or "").partition(":")
    if not src.startswith("online.") or not rest:
        return None
    rest, _, k = rest.partition("#")
    word, _, path = rest.partition("|")
    return src[len("online."):], word, path or None, int(k) if k.isdigit() else 0


# ---------------------------------------------------------------- asking

def _agent():
    try:
        import project
        import version
        return project.agent(version.VERSION)
    except Exception:                   # noqa: BLE001
        return "Parseh"


def _fetch(url, charset=None):
    if FETCH is not None:
        return FETCH(url)
    req = urllib.request.Request(url, headers={"User-Agent": _agent(), "Accept-Language": "*"})
    try:
        with urllib.request.urlopen(req, timeout=WAIT) as r:
            body = r.read(MAX_BYTES + 1)
            return r.status, body, r.headers.get_content_charset()
    except urllib.error.HTTPError as e:
        return e.code, e.read(MAX_BYTES + 1) if e.fp else b"", None


def _url(tmpl, word, encoding=None):
    """The address for `word`, percent-encoded in the site's own encoding (the DCVB reads ISO-8859-1: mà is m%E0)."""
    return tmpl.replace("{word}", urllib.parse.quote(word, safe="", encoding=encoding or "utf-8", errors="strict"))


def ask(code, key, word, path=None, again=False):
    """Ask the online dictionary `key` for `word` (or, for a list's row, its `path`): one request, on a press."""
    r = row(code, key)
    if r is None:
        return {"state": "unknown", "said": "No such online dictionary here."}
    word = (word or "").strip()[:120]
    base = {"source": {k: r.get(k) for k in ("key", "name", "by", "credit")},
            "link": (r.get("base", "") + path) if path else _url(r.get("page") or r["ask"], word, r.get("encoding")),
            "day": time.strftime("%Y-%m-%d"), "at": int(time.time()), "word": word, "path": path or ""}
    if not word:
        return dict(base, state="unknown", said="Which word?")
    if r.get("kind") == "capture":
        # read only through the person's own browser (the extension or the app): the server never asks it
        return dict(base, state="unknown", said="%s is read in your own browser, never asked by Parseh." % r["name"])
    if not switched_on():
        return dict(base, state="off", said="Online dictionaries are switched off on this install: nothing was asked.")
    if not again:
        have = kept(code, key, word, path)
        if have is not None:
            return have
    try:
        url = (r.get("base", "") + path) if path else _url(r["ask"], word, r.get("encoding"))
    except UnicodeEncodeError:
        return dict(base, state="unknown", said="%s cannot be asked for a word written with these letters." % r["name"])
    if path and not (path.startswith(r.get("read", {}).get("list_link") or "/") and "//" not in path):
        return dict(base, state="unknown", said="That is not an address of %s." % r["name"])
    try:
        status, body, cs = _fetch(url)
    except (urllib.error.URLError, socket.timeout, TimeoutError, OSError):
        return dict(base, state="offline", said="%s is an online dictionary, and it cannot be reached now." % r["name"])
    if status == 404:
        d = dict(base, state="absent", said="%s has no entry for %s." % (r["name"], word))
        _keep(code, key, word, path, d)
        return d
    if status != 200 or len(body) > MAX_BYTES:
        return dict(base, state="unreadable", said="%s answered, but not with a page Parseh can read (%s)."
                    % (r["name"], status))
    text = body.decode(r.get("encoding") or cs or "utf-8", errors="replace")
    try:
        got = READERS[r["kind"]](text, r.get("read") or {})
    except Exception:                   # noqa: BLE001  fails closed: never a guess
        got = None
    if got is None:
        return dict(base, state="unreadable",
                    said="%s answered, but Parseh could not read the answer: open the page to read it there." % r["name"])
    return _finish(code, key, r, word, path, base, got)


def _finish(code, key, r, word, path, base, got):
    """A read answer as the door's answer, kept."""
    if got.get("absent"):
        d = dict(base, state="absent", said="%s has no entry for %s." % (r["name"], word))
    elif got.get("list"):
        d = dict(base, state="list", list=got["list"])
    else:
        es = got["entries"]
        # the entry spelled as asked first (MÀ before the seven MA of the DCVB), the site's order otherwise
        es = sorted(es, key=lambda e: 0 if e["headword"].strip().lower() == word.lower() else 1)
        d = dict(base, state="entry", entries=es)
        for k in ("others", "more", "truncated"):
            if got.get(k):
                d[k] = got[k]
    _keep(code, key, word, path, d)
    return d


# ---------------------------------------------------------------- a page read in the person's own browser

MAX_CAPTURE = 200000            # characters of a whole capture
MAX_BLOCKS = 100
_FIELDS = ("key", "dictionary", "headword", "pron", "source", "pos", "body")


def _capture_ok(r, word, c):
    """The checks before anything of a capture is kept (docs/dictionary.md, "Dehkhoda: the seam")."""
    if not isinstance(c, dict) or c.get("state") not in ("entry", "absent"):
        return False
    if c.get("source") != r["key"] or not isinstance(c.get("word"), str) or c["word"].strip() != word:
        return False
    if len(json.dumps(c, ensure_ascii=False)) > MAX_CAPTURE:
        return False
    u = urllib.parse.urlsplit(c.get("url") or "")
    want = urllib.parse.urlsplit(r["page"].replace("{word}", "W"))
    head, _, last = u.path.rpartition("/")
    if u.scheme not in ("https", "http") or u.hostname != want.hostname or u.query or u.fragment:
        return False
    if head + "/" != want.path[:-1] or urllib.parse.unquote(last) != word:
        return False
    content = c.get("content")
    if c["state"] == "absent":
        return content is None
    if not isinstance(content, dict) or not isinstance(content.get("blocks"), list):
        return False
    if not 0 < len(content["blocks"]) <= MAX_BLOCKS:
        return False
    for b in content["blocks"]:
        if not isinstance(b, dict) or any(not isinstance(b.get(f, ""), str) for f in _FIELDS):
            return False
    sm = content.get("summary")
    if sm is not None and not (isinstance(sm, dict) and all(isinstance(sm.get(k), int) for k in ("shown", "total"))):
        return False
    tr = c.get("truncated")             # whole blocks left out by the capturer, under its size: {kept, of}
    if tr is not None:
        if not (isinstance(tr, dict) and all(type(tr.get(k)) is int for k in ("kept", "of"))):
            return False
        if tr["kept"] != len(content["blocks"]) or tr["of"] <= tr["kept"]:
            return False
    return True


def read_capture(c, rd):
    """A capture's blocks as entries: one per block of the dictionary itself, its body split at the site's marks."""
    if c.get("state") == "absent":
        return {"absent": True}
    mine = [re.sub(r"[ۀة]", "ه", x) for x in rd.get("dictionary") or ()]
    out, others = [], 0
    for b in c["content"]["blocks"]:
        if mine and re.sub(r"[ۀة]", "ه", _clean(b.get("dictionary", "")).replace("\u200c", "")) not in \
                [m.replace("\u200c", "") for m in mine]:
            others += 1
            continue
        pron, pos = _clean(b.get("pron", "")), _clean(b.get("pos", ""))
        parts = [_clean(x) for x in (b.get("body") or "").split(rd.get("split") or "||")]
        if parts:
            first = parts[0]
            first = re.sub(r"^\[[^\]]{0,40}\]\s*", "", first)           # [ کِ ] repeats the pronunciation
            first = re.sub(r"^\([^)]{0,30}\)\s*", "", first)             # (ع مص) repeats the grammar
            parts[0] = first
        senses = [{"definition": x.rstrip(" ."), "labels": [], "examples": []} for x in parts if x.strip(" .")]
        if not senses:
            continue
        out.append({"headword": _clean(b.get("headword", "")), "pos": pos, "pron": pron.strip("[] "),
                    "senses": senses, "homograph": "", "key": _clean(b.get("key", ""))})
    if not out:
        return None if not others else {"absent": True, "others": others}
    sm = c["content"].get("summary") or {}
    more = max(0, (sm.get("total") or 0) - (sm.get("shown") or 0))
    if len(out) > 1:
        for i, e in enumerate(out):
            e["homograph"] = str(i + 1)
    return {"entries": out, "others": others, "more": more}


VIA = {"app": "the app", "ext": "your browser"}     # by whom a page was read: the app's own view, the browser's link


def captured(code, key, capture, by=""):
    """A page the person opened, read by the extension in their browser or by the app in its own view (`by`: "ext" |
    "app"), kept as that word's answer, which says which (`via`)."""
    r = row(code, key)
    if r is None or r.get("kind") != "capture":
        return {"state": "unknown", "said": "No such online dictionary here."}
    word = (capture.get("word") if isinstance(capture, dict) else "") or ""
    word = word.strip()[:64] if isinstance(word, str) else ""
    base = {"source": {k: r.get(k) for k in ("key", "name", "by", "credit")},
            "link": _url(r["page"], word) if word else r["page"].replace("{word}", ""),
            "day": time.strftime("%Y-%m-%d"), "at": int(time.time()), "word": word, "path": "",
            "via": VIA.get(by) or VIA["ext"]}
    if not switched_on():
        return dict(base, state="off", said="Online dictionaries are switched off on this install: nothing was kept.")
    if word and isinstance(capture, dict) and capture.get("state") == "unreadable" and capture.get("source") == key:
        # the capturer's own verdict: even the page's first entry is too long to hand over
        return dict(base, state="unreadable",
                    said="The %s entry is too long for Parseh to read: open the page to read it there." % r["name"])
    if not word or not _capture_ok(r, word, capture):
        return dict(base, state="unreadable",
                    said="Parseh could not read what the %s page gave: open the page to read it there." % r["name"])
    try:
        got = read_capture(capture, r.get("read") or {})
    except Exception:                   # noqa: BLE001  fails closed
        got = None
    if got is None:
        return dict(base, state="unreadable",
                    said="Parseh could not read what the %s page gave: open the page to read it there." % r["name"])
    if capture.get("truncated") and not got.get("absent"):
        got["truncated"] = {"kept": capture["truncated"]["kept"], "of": capture["truncated"]["of"]}
    d = _finish(code, key, r, word, None, base, got)
    if got.get("absent") and got.get("others"):
        d["said"] = "%s has no entry for %s; the site's page shows %d from other dictionaries." % (
            r["name"], word, got["others"])
    return d


# ---------------------------------------------------------------- readers, one per kind

def _clean(s):
    return re.sub(r"\s+", " ", html.unescape(s or "")).strip()


def _said_by(o, rd):
    """The author of one example, "" where none is named: the row's `example_by` holds a name, or a list of records
    each with its name under `example_by_name`."""
    v = o.get(rd.get("example_by") or "") or ()
    names = [(x.get(rd.get("example_by_name") or "") if isinstance(x, dict) else x) for x in (v if isinstance(v, (list, tuple)) else [v])]
    return ", ".join(x for x in (_clean(str(n or "")) for n in names) if x)


def read_json(text, rd):
    d = json.loads(text)
    if isinstance(d, dict) and rd.get("absent") in d:
        return {"absent": True}
    if not isinstance(d, list) or not d:
        return None
    out = []
    for m in d:
        hw = _clean(str(m.get(rd["headword"]) or ""))
        senses = []
        for a in m.get(rd["senses"]) or ():
            df = _clean(str(a.get(rd["definition"]) or ""))
            if not df:
                continue
            labels = [_clean(str(o.get(rd["label"]) or "")) for o in a.get(rd.get("labels") or "") or ()
                      if isinstance(o, dict)]
            exs, by = [], []
            for o in a.get(rd.get("examples") or "") or ():
                t = _clean(str(o.get(rd["example"]) or ""))
                if t:
                    exs.append(t)
                    by.append(_said_by(o, rd))
            senses.append({"definition": df, "labels": [x for x in labels if x], "examples": exs})
            if any(by):                     # who wrote each example, in the examples' order (a0.8.11)
                senses[-1]["examples_by"] = by
        if hw and senses:
            out.append({"headword": hw, "pos": "", "senses": senses})
    return {"entries": out} if out else None


class _Node:
    __slots__ = ("tag", "cls", "attrs", "kids", "parent")

    def __init__(self, tag, attrs, parent):
        self.tag, self.attrs, self.parent, self.kids = tag, dict(attrs), parent, []
        self.cls = set((self.attrs.get("class") or "").split())


_VOID = {"br", "img", "hr", "meta", "link", "input", "source", "area", "base", "col", "embed", "wbr"}


class _Tree(html.parser.HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = _Node("#root", [], None)
        self.at = self.root

    def handle_starttag(self, tag, attrs):
        n = _Node(tag, attrs, self.at)
        self.at.kids.append(n)
        if tag not in _VOID:
            self.at = n

    def handle_startendtag(self, tag, attrs):
        self.at.kids.append(_Node(tag, attrs, self.at))

    def handle_endtag(self, tag):
        n = self.at
        while n is not None and n.tag != tag:
            n = n.parent
        if n is not None and n.parent is not None:
            self.at = n.parent

    def handle_data(self, data):
        self.at.kids.append(data)


def _tree(text):
    t = _Tree()
    t.feed(text)
    t.close()
    return t.root


def _all(n, cls=None, tag=None):
    for k in n.kids:
        if isinstance(k, _Node):
            if (cls is None or cls in k.cls) and (tag is None or k.tag == tag):
                yield k
            yield from _all(k, cls, tag)


def _first(n, cls=None, tag=None):
    return next(_all(n, cls, tag), None)


def _text(n, skip=()):
    out = []
    for k in n.kids:
        if isinstance(k, str):
            out.append(k)
        elif k.tag in ("script", "style") or (k.cls & set(skip)):
            continue
        elif k.tag == "br":
            out.append(" ")
        else:
            out.append(_text(k, skip))
    return re.sub(r"\s+", " ", "".join(out)).strip()


def _embedded(text, em):
    i = text.find(em["after"])
    if i < 0:
        return None
    j = text.find(em["until"], i)
    d = json.loads(text[i + len(em["after"]):j].strip().rstrip(";"))
    xs = [d]
    for step in em["list"]:
        nxt = []
        for x in xs:
            if not isinstance(x, dict):
                continue
            nxt += list(x.values()) if step == "*" else [x[step]] if step in x else []
        xs = nxt
    htmls = []
    for x in xs:
        for y in x if isinstance(x, list) else [x]:
            if isinstance(y, dict) and all(y.get(k) == v for k, v in em["pick"].items()):
                c = y.get(em["html"])
                htmls += c if isinstance(c, list) else [c]
    return [h for h in htmls if isinstance(h, str)]


def read_page(text, rd):
    if rd.get("absent_text") and rd["absent_text"] in html.unescape(text):
        return {"absent": True}         # the site's own words for "no such entry"
    if rd.get("embedded"):
        parts = _embedded(text, rd["embedded"])
        if parts is None:
            return None
        if not parts:
            return {"absent": True}
        trees = [_tree(p) for p in parts]
    else:
        trees = [_tree(text)]
    out = []
    for t in trees:
        if rd.get("split"):
            out += _read_split(t, rd)
        else:
            out += _read_items(t, rd)
    if not out:
        return {"absent": True} if _absent_page(trees, rd) else None
    return {"entries": out}


def _absent_page(trees, rd):
    """No headword anywhere in a page that came whole: the site has no such word (fails closed otherwise)."""
    # only where the absence is structural (a JSON state that holds no entry of this dictionary); a page that merely
    # lacks its headword is not read as "no entry": it fails closed, unless the site's own words said so above
    return all(_first(t, rd["headword"]) is None for t in trees) and bool(rd.get("embedded"))


def _read_items(t, rd):
    hw = _first(t, rd["headword"])
    if hw is None:
        return []
    pos = _first(t, rd["pos"]) if rd.get("pos") else None
    senses = []
    for it in _all(t, rd["item"]):
        df = next((k for k in it.kids if isinstance(k, _Node) and rd["definition"] in k.cls), None)
        if df is None:
            continue
        exs = [_text(k) for k in it.kids if isinstance(k, _Node) and rd["example"] in k.cls]
        senses.append({"definition": _text(df), "labels": [], "examples": [x for x in exs if x]})
    if not senses:
        senses = [{"definition": _text(d), "labels": [], "examples": []} for d in _all(t, rd["definition"])]
    senses = [s for s in senses if s["definition"]]
    return [{"headword": _text(hw), "pos": _text(pos) if pos is not None else "", "senses": senses}] if senses else []


def _read_split(t, rd):
    """An entry written as one run (the DCVB): its senses cut at the sense marker ("||"), the part before the first
    marker its grammar, an example span with the reference after it, and a phrase span ("Casa de la vila:")
    beginning a sense of its own, labelled by the phrase."""
    out = []
    for e in _all(t, rd["entry"], rd.get("entry_tag")):
        titles = [k for k in e.kids if isinstance(k, _Node) and rd["headword"] in k.cls]
        words = [k for k in titles if not re.fullmatch(r"\d+\.?", _text(k))]
        if not words:
            continue
        hw = words[0]
        homograph = next((_text(k).rstrip(".") for k in titles if re.fullmatch(r"\d+\.?", _text(k))), "")
        segs = []
        state_end = {"done": False}
        cur = {"text": [], "examples": [], "label": ""}
        state = {"ref": False, "marked": False}

        def cut(label=""):
            segs.append(dict(cur))
            cur.update(text=[], examples=[], label=label)

        def walk(n):
            for k in n.kids:
                if state_end["done"]:
                    return
                if isinstance(k, str):
                    parts = k.split(rd["split"])
                    for m, p in enumerate(parts):
                        if m:
                            state["ref"] = False
                            state["marked"] = True
                            cut()
                        if state["ref"] and cur["examples"]:
                            # the run after an example, up to the next element, is that example's reference
                            ref = p.strip(" .,;")
                            if ref:
                                cur["examples"][-1] += " (" + ref + ")"
                            continue
                        cur["text"].append(p)
                elif k in titles or k.tag in ("script", "style", "a", "img"):
                    continue
                elif rd.get("notes") and rd["notes"] in k.cls and any(
                        _text(k).startswith(x) for x in rd.get("notes_from") or ()):
                    state_end["done"] = True        # Fon., Etim.: the notes after the senses, not a sense
                    return
                elif rd["example"] in k.cls:
                    x = _text(k).rstrip(" ,")
                    if x:
                        cur["examples"].append(x)
                        state["ref"] = True
                    continue
                elif rd.get("phrase") and rd["phrase"] in k.cls:
                    state["ref"] = False
                    cut(_text(k).rstrip(" :"))
                else:
                    if state["ref"] and k.tag not in ("i", "b", "em", "strong", "span"):
                        state["ref"] = False
                    walk(k)
        walk(e)
        segs.append(cur)
        # the run before the first sense marker is the grammar, where there is a marker; else every run is a sense
        marked = state["marked"]
        grammar = re.sub(r"\s+", " ", "".join(segs[0]["text"])).strip(" .;,") if marked else ""
        grammar = re.sub(r"\s*[IVX]+\.?$", "", grammar).strip(" .;,")
        senses = []
        for s_ in segs[1:] if marked else segs:
            df = re.sub(r"\s+", " ", "".join(s_["text"])).strip(" .;,")
            df = re.sub(r"^(?:[IVX]+\.\s*)?(?:\d+\.\s*)?", "", df).strip()
            if df:
                senses.append({"definition": df[:2000], "labels": [s_["label"]] if s_["label"] else [],
                               "examples": s_["examples"]})
        if senses:
            out.append({"headword": _text(hw), "pos": grammar[:200], "senses": senses,
                        "homograph": homograph})
    return out


def read_list(text, rd):
    t = _tree(text)
    e = _first(t, rd["entry"])
    if e is None:
        return None
    hw = _first(e, rd["headword"])
    head = _text(hw) if hw is not None else ""
    if rd.get("list_marker") and head.startswith(rd["list_marker"]):
        items = []
        for a in _all(e, tag="a"):
            href = a.attrs.get("href") or ""
            if href.startswith(rd["list_link"]):
                items.append({"headword": _text(a), "path": href})
        return {"list": items} if items else None
    if not head:
        return None
    root = _first(e, rd["pos"]) if rd.get("pos") else None
    senses = []
    box = _first(e, rd["item_in"])
    for li in (_all(box, tag="li") if box is not None else ()):
        lab = _first(li, tag=rd.get("label") or "strong")
        senses.append({"definition": _text(li, ()).replace(_text(lab), "", 1).strip() if lab is not None else _text(li),
                       "labels": [_text(lab).rstrip(": ")] if lab is not None else [], "examples": []})
    exs = []
    ex_box = _first(e, rd["example_in"]) if rd.get("example_in") else None
    for li in (_all(ex_box, tag="li") if ex_box is not None else ()):
        exs.append(_text(li))
    if senses and exs:
        senses[0]["examples"] = exs
    senses = [s for s in senses if s["definition"]]
    if not senses:
        return None
    return {"entries": [{"headword": head, "pos": _text(root) if root is not None else "", "senses": senses}]}


READERS = {"json": read_json, "page": read_page, "list": read_list}


def opening_run(text, rule):
    """A SENSE'S OPENING RUN (the coordinator, 12-26, on the proposal from Dehkhoda's ساختن): where the row's
    `senses_open` says its senses open with a run of short items followed by citations -> (the run, the rest), else
    (text, "").  The items are cut at the rule's `sep`; the run is the leading items of at most `short_most` words,
    and it is cut off only where an item of at least `citation_least` words follows it.  Nothing names a dictionary."""
    if not rule or not text:
        return text, ""
    sep = rule.get("sep") or "."
    most, least = int(rule.get("short_most") or 0), int(rule.get("citation_least") or 0)
    parts = [x for x in re.split(r"(?<=%s)\s+" % re.escape(sep), text.strip()) if x]
    words = [len(x.split()) for x in parts]
    run = 0
    while run < len(parts) and words[run] <= most:
        run += 1
    if not run or run == len(parts) or not any(w >= least for w in words[run:]):
        return text, ""
    return " ".join(parts[:run]), " ".join(parts[run:])


def as_entry(code, key, d, k=0):
    """Entry `k` of a fetched answer as the door's Entry (owndict's shape), for the entry page, Translate and Gloss.
    Where the row declares `senses_open`, each sense's definition is its opening run and `citations` the rest."""
    r = row(code, key) or {}
    senses, n = [], 0
    es = d.get("entries") or []
    first = es[k] if 0 <= k < len(es) else {}
    for e in [first] if first else ():
        for s in e["senses"]:
            n += 1
            run, rest = opening_run(s["definition"], r.get("senses_open"))
            senses.append({"n": n, "definition": run, "citations": rest, "labels": s.get("labels") or [], "gov": "",
                           "examples": s.get("examples") or [],
                           "cited": [{"text": x, "ref": (s.get("examples_by") or [""] * (m + 1))[m],
                                      "trans": ""} for m, x in enumerate(s.get("examples") or ())],
                           "synonyms": [], "antonyms": []})
    return {"id": entry_id(code, key, d.get("word") or "", d.get("path") or None, k),
            "headword": first.get("headword") or d.get("word") or "", "pos": first.get("pos") or "", "kind": "word",
            "pron": first.get("pron") or "",
            "hint": ("%s %s" % (r.get("name"), first.get("homograph"))) if first.get("homograph") else "",
            "senses": senses, "related": [], "prons": [], "labels": [], "page": "",
            "source": "online.%s" % key, "online": {"name": r.get("name"), "credit": r.get("credit"),
                                                    "link": d.get("link"), "day": d.get("day"), "at": d.get("at"),
                                                    "via": d.get("via") or "", "more": d.get("more") or 0,
                                                    "others": d.get("others") or 0}}
