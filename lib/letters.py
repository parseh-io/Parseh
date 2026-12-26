# SPDX-License-Identifier: GPL-3.0-or-later
"""THE ONE READER OF lib/letters.json (a0.8.7, the lookup mend; the contract is core's, the file the dict lane's).

    fold(code, word)     -> str                 `same`, then `drop`: idempotent, no case folding (the caller does,
                                                Turkish-aware).  It is applied to OUTPUT too (the meaning line as
                                                written), so it maps only letters never right in the language.
    variants(code, word) -> [(spelling, why)]   the other spellings to TRY, in the table's row order, each with its
                                                why; never fold(word) itself, never applied to output.

A variety ("ar-eg", "ar.egy") falls back to its base unless it has a block of its own; a language with no block has
fold = identity and no variants.  A row changes ONE place of the word at a time (موثر has one و to try as ؤ, not
every و of a longer word at once); a row with "both" is also tried from `to` back to `from`; "before" names a class
of letters that must follow the place; "at": "end" holds the row to the word's last letters.  A language's
"provider" (a name, or a list of names asked in order) answers by code: "bilingual_forms" (zh) gives the spellings
the installed bilingual dictionary pairs with the word in its form rows, traditional and simplified, word-level,
one-to-many as given; "unihan" (zh, after it) the word in the other script character by character, from Unicode's
Unihan table (lib/lang/zh.unihan.json; see _unihan for why it is a guess)."""
import json
import os

import langstamp   # noqa: F401  before the table is read: how each language file stands as this run begins

HERE = os.path.dirname(os.path.abspath(__file__))
PATH = os.path.join(HERE, "letters.json")
MAX_VARIANTS = 40           # a guard: variants() answers at most this many, the rest cut without a word (a long
#                             word with many places a row applies to); none of the measure's 2,000 forms a language
#                             comes near it
_DATA = None


def _data():
    global _DATA
    if _DATA is None:
        with open(PATH, encoding="utf-8") as fh:
            _DATA = json.load(fh)
    return _DATA


def _block(code):
    d = _data()
    code = (code or "").strip()
    for k in (code, code.replace("-", "."), code.split("-")[0].split(".")[0]):
        if k in d and isinstance(d[k], dict) and not k.startswith("_") and k != "classes":
            return d[k]
    return {}


def fold(code, word):
    """`word` in the language's canonical letters: its `same` letters mapped, its `drop` characters removed."""
    b = _block(code)
    w = word or ""
    same = b.get("same") or {}
    if same:
        w = "".join(same.get(ch, ch) for ch in w)
    for ch in b.get("drop") or ():
        w = w.replace(ch, "")
    return w


def _places(word, a, b, before, at):
    """Each spelling of `word` with ONE occurrence of `a` written `b` (where `before` and `at` allow)."""
    out, i = [], word.find(a) if a else -1
    while i >= 0:
        j = i + len(a)
        nxt = word[j:j + 1]
        if (before is None or (nxt and nxt in before)) and (at != "end" or j == len(word)):
            out.append(word[:i] + b + word[j:])
        i = word.find(a, i + 1)
    return out


def variants(code, word):
    """[(spelling, why)]: the other spellings of `word` to try, in the table's order, deduplicated; at most
    MAX_VARIANTS of them (the rest are cut, silently)."""
    b = _block(code)
    base = fold(code, word)
    classes = _data().get("classes") or {}
    out, seen = [], {base, word}
    for r in b.get("variants") or ():
        before = classes.get(r["before"]) if r.get("before") else None
        ways = [(r["from"], r["to"])] + ([(r["to"], r["from"])] if r.get("both") and r["to"] else [])
        for a, z in ways:
            for v in _places(base, a, z, before, r.get("at")):
                if v not in seen:
                    seen.add(v)
                    out.append((v, r["why"]))
    prov = b.get("provider") or ()
    for name in ([prov] if isinstance(prov, str) else prov):
        fn = {"bilingual_forms": _bilingual_pairs, "unihan": _unihan,
              "accents": lambda c, w: _accented(c.split("-")[0].split(".")[0], w)}.get(name)
        for v, why in (fn(code, base) if fn else ()):
            if v not in seen:
                seen.add(v)
                out.append((v, why))
    return out[:MAX_VARIANTS]


def _bilingual_pairs(code, word):
    """The bilingual dictionary's pairs, each checked against Unihan character by character: a pair whose every changed
    character Unihan gives as a plain counterpart stays as the dictionary says it; one Unihan does not make (zh.db
    pairs 球 with 毬, 停 with 仃: another word) is "unconfirmed", and a single character through a merged one "one of
    several" -- both a guess to the resolver (the read of 12-25: 3 of 60 such landings wrong).""" 
    t = _unihan_table()
    out = []
    for v, why in _bilingual_forms(code, word):
        note = ""
        if len(v) == len(word):
            for a, b in zip(word, v):
                if a == b:
                    continue
                to = (t["simplified"].get(a) or []) + (t["traditional"].get(a) or [])
                if b not in to:
                    note = ", unconfirmed: Unihan does not pair %s with %s" % (a, b)
                    break
                # a word of several characters is the dictionary's own choice among a merged character's words
                # (头发 -> 頭髮, not 頭發); a single character is not (後 -> 后, the queen's 后 too)
                if len(word) == 1 and (len(set(to)) > 1 or
                                       len(set(t["traditional"].get(b) or ()) | set(t["simplified"].get(b) or ())) > 1):
                    note = ", one of several: %s: %s" % (b, " ".join(dict.fromkeys(
                        (t["traditional"].get(b) or []) + (t["simplified"].get(b) or []))))
        else:
            note = ", unconfirmed: not character for character"
        out.append((v, why + note))
    return out


_UNIHAN = []


def _unihan_table():
    if not _UNIHAN:
        with open(os.path.join(HERE, "lang", "zh.unihan.json"), encoding="utf-8") as fh:
            _UNIHAN.append(json.load(fh))
    return _UNIHAN[0]


def _unihan(code, word):
    """The word written in the other script, character by character, from Unicode's Unihan table
    (lib/lang/zh.unihan.json, made by lib/unihantable.py): every traditional spelling of a simplified word and every
    simplified spelling of a traditional one, the table's first counterpart first.  A CANDIDATE STEP, AND A GUESS
    where a character has several counterparts (发 -> 發 / 髮, 干 -> 乾 / 幹 / 干): every combination is offered, up
    to MAX_VARIANTS, and the dictionary decides which exists -- but a combination that exists as a headword of ANOTHER
    meaning (頭發 beside 頭髮) is the risk, and the resolver's measure counts it.  A word with no character in the
    table gets nothing."""
    t = _unihan_table()
    out = []
    for table, back, why in (("traditional", "simplified", "script: the traditional spelling"),
                             ("simplified", "traditional", "script: the simplified spelling")):
        opts = [t[table].get(ch) or [ch] for ch in word]
        if all(len(o) == 1 and o[0] == ch for o, ch in zip(opts, word)):
            continue
        # ONE OF SEVERAL (the coordinator's ruling, 12-25): a character with several counterparts (发: 發 髮), or one
        # whose counterpart stands for several (後 -> 后, which is 後 and 后): the spelling is a guess, and says so
        several = []
        for ch, o in zip(word, opts):
            if len(o) > 1:
                several.append("%s: %s" % (ch, " ".join(o)))
            elif o[0] != ch and len(set(t[back].get(o[0]) or ())) > 1:
                several.append("%s: %s" % (o[0], " ".join(t[back][o[0]])))
        w = why + (", one of several: " + "; ".join(several) if several else "")
        spellings = [""]
        for o in opts:
            spellings = [s + ch for s in spellings for ch in o][:MAX_VARIANTS]
        out += [(v, w) for v in spellings if v != word]
    return out


_PAIRS = {}
_PAIRS_SEEN = {}


def _bilingual_forms(code, word):
    """The traditional and simplified spellings the installed bilingual dictionary pairs with `word` in its form rows
    (a form row noted "Simplified-Chinese" of a traditional headword, and the other way), cached per process."""
    k = (code, word)
    try:
        import lookup
        st = lookup._stamp(lookup.path_for(code.split("-")[0]))
    except Exception:            # noqa: BLE001
        st = None
    if _PAIRS_SEEN.get(code) != st:      # the bilingual dictionary installed or rebuilt while the server runs
        for x in [x for x in _PAIRS if x[0] == code]:
            del _PAIRS[x]
        _PAIRS_SEEN[code] = st
    if k in _PAIRS:
        return _PAIRS[k]
    got = []
    try:
        import lookup
        c = lookup._conn(code.split("-")[0]) if lookup.available(code.split("-")[0]) else None
    except Exception:            # noqa: BLE001  no bilingual dictionary: no pairs
        c = None
    if c is not None:
        for h, note in c.execute("SELECT e.headword, x.note FROM form x JOIN entry e ON e.id = x.entry_id "
                                 "WHERE x.form = ? AND (x.note LIKE '%Simplified-Chinese%' "
                                 "OR x.note LIKE '%Traditional-Chinese%')", (word,)):
            got.append((h, "the %s spelling of %s" % ("traditional" if "Simplified" in note else "simplified", word)))
        for f, note in c.execute("SELECT x.form, x.note FROM form x JOIN entry e ON e.id = x.entry_id "
                                 "WHERE e.headword = ? AND (x.note LIKE '%Simplified-Chinese%' "
                                 "OR x.note LIKE '%Traditional-Chinese%')", (word,)):
            got.append((f, "the %s spelling of %s" % ("simplified" if "Simplified" in note else "traditional", word)))
    if len(_PAIRS) > 20000:
        _PAIRS.clear()
    _PAIRS[k] = [g for i, g in enumerate(got) if g[0] != word and g[0] not in [x[0] for x in got[:i]]]
    return _PAIRS[k]


# THE ACCENTS (es, it, ca; the forms lane, 12-25; French read and left out: its landings were foreign words).  A form with an accent left off or mistyped (frances, perche,
# cafe, perchè) is offered the headwords of the language's dictionaries -- the bilingual dict/<code>.db and every own
# source -- whose letters agree once the vowels' accents are set aside, why "accent".  ONLY where the form as written
# is in no dictionary of the language (a headword, a form row, an own entry, form or redirect): many accent pairs are
# two words (a / à, mes / més, si / sí, e / è), and a word a dictionary holds is never offered as another.  ç and ñ
# are letters, not accents.  The index holds only the accented headwords (and is built again when a file changed:
# its stamp is each file's name, size, mtime and inode).
_PLAIN = str.maketrans("àáâäèéêëìíîïòóôöùúûüÿ", "aaaaeeeeiiiioooouuuuy")
_ACCENT_INDEX = {}


def _plain(word):
    return (word or "").casefold().translate(_PLAIN)


def _accent_sources(code):
    """[(path, kind, connection)]: the language's bilingual dictionary and its own sources, as installed."""
    out = []
    try:
        import lookup
        if lookup.available(code):
            out.append((lookup.path_for(code), "engine", lookup._conn(code)))
    except Exception:            # noqa: BLE001  no bilingual dictionary
        pass
    try:
        import owndict
        for x, c in owndict._open(code):
            out.append((x.get("path") or owndict.path_for("%s.%s" % (code, x["key"])), "own", c))
    except Exception:            # noqa: BLE001  no own source
        pass
    return [s for s in out if s[2] is not None]


def _stamp(paths):
    out = []
    for p in paths:
        try:
            st = os.stat(p)
            out.append((os.path.basename(p), st.st_size, st.st_mtime_ns, st.st_ino))
        except (OSError, TypeError):
            out.append((str(p), None))
    return tuple(out)


def _held(code, srcs, word):
    """Is `word`, as written, in any dictionary of the language?"""
    try:
        import owndict
        f = owndict.fold(word, code)
    except Exception:            # noqa: BLE001
        f = word.casefold()
    for _p, kind, c in srcs:
        try:
            if kind == "engine":
                if c.execute("SELECT 1 FROM entry WHERE headword = ? LIMIT 1", (word,)).fetchone() or \
                        c.execute("SELECT 1 FROM form WHERE form = ? LIMIT 1", (word,)).fetchone():
                    return True
            elif any(c.execute("SELECT 1 FROM %s WHERE folded = ? LIMIT 1" % t, (f,)).fetchone()
                     for t in ("entry", "form", "redirect")):
                return True
        except Exception:        # noqa: BLE001  a table it does not have
            continue
    return False


def _index(code, srcs):
    stamp = _stamp([p for p, _k, _c in srcs])
    got = _ACCENT_INDEX.get(code)
    if got is not None and got[0] == stamp:
        return got[1]
    idx = {}
    for _p, kind, c in srcs:
        sql = "SELECT headword FROM entry ORDER BY id" if kind == "engine" else "SELECT word FROM entry ORDER BY id"
        try:
            for (h,) in c.execute(sql):
                k = _plain(h)
                if k != (h or "").casefold():
                    lst = idx.setdefault(k, [])
                    if h not in lst:
                        lst.append(h)
        except Exception:        # noqa: BLE001
            continue
    _ACCENT_INDEX[code] = (stamp, idx)
    return idx


_RETYPE = set("àáèéìíòóùú")
ACCENT_MIN = 4          # a shorter form is as often another language's word (ke, che, jim) as an accent lost


def _keeps(word, head, umlaut_after=None):
    """Every accent `word` is written with is on the same vowel of `head` (any accent: perchè is perché), none is
    added to a form written with accents, and `head` is no name.  An accent written is meant: battè, appellé,
    eclipsé are their verbs' forms, never batte, appelle, éclipse."""
    w, h = word.casefold(), head.casefold()
    if len(w) != len(h):
        return False
    if word[:1].isupper():
        return False             # a capital: a name as often as a first word (Eugènie, Catón, Supermán)
    # written with accents, or with a capital (a name as often as a sentence's first word: Irene, Allen, Angela):
    # the accents written may be retyped, none added
    marked = w != w.translate(_PLAIN) or word[:1].isupper()
    for a, b in zip(w, h):
        if a != a.translate(_PLAIN) and b == b.translate(_PLAIN):
            return False
        if a != b and a != a.translate(_PLAIN) and not (a in _RETYPE and b in _RETYPE):
            return False         # only the acute and the grave are typed for each other (perchè); ü is not ú
        if marked and a == a.translate(_PLAIN) and b != b.translate(_PLAIN):
            return False         # pénétre is not pénétré
    if umlaut_after is not None:
        for i, (a, b) in enumerate(zip(w, h)):
            if b == "ü" and a != b and (i == 0 or h[i - 1] not in umlaut_after):
                return False     # the language writes ü only there (es güe, güi; ca also qü): freqüentemente is not
    return not head[:1].isupper()        # a name keeps its own spelling (Neville, Romeo): never offered


_ACCENTS_OF = {"a": "àáâä", "e": "èéêë", "i": "ìíîï", "o": "òóôö", "u": "ùúûü", "y": "ÿ"}


def _with_accents(code, word, most=2):
    """Every spelling of `word` with one or two of its plain letters written with an accent (or, by the block's
    "plain" table, as the letter it stands for: Turkish i as ı), each once."""
    back = {}
    for k, v in _ACCENTS_OF.items():
        back.setdefault(k, []).extend(v)
    for k, v in (_block(code).get("plain") or {}).items():
        back.setdefault(v, []).append(k)
    w = (word or "").casefold()
    spots = [(i, back[ch]) for i, ch in enumerate(w) if ch in back]
    out = []
    for a in range(len(spots)):
        i, alts = spots[a]
        for x in alts:
            one = w[:i] + x + w[i + 1:]
            out.append(one)
            if most > 1:
                for b in range(a + 1, len(spots)):
                    k, alts2 = spots[b]
                    out.extend(one[:k] + y + one[k + 1:] for y in alts2)
    return list(dict.fromkeys(out))


def accented_forms(code, word):
    """M36 (the dict lane, round four): [(form, "accent")]: the FORM ROWS of the language's own sources and of its
    bilingual dictionary (problèmes, sabéis, avrò, ışığa) written as `word` with one or two of its letters accented
    (or, by the block's "plain" table, the letter it stands for: Turkish i as ı), on the same terms as the
    headwords' (_keeps); where the block names a provider of accents, a "plain" table or "accent_forms" (French: the
    form rows only, its headwords' accents left out by the forms lane), and no dictionary holds `word` as written.
    Each spelling is asked of a table's index: no table is scanned."""
    b = _block(code)
    if len(word or "") < ACCENT_MIN or not (b.get("provider") == "accents" or b.get("plain") or b.get("accent_forms")):
        return []
    srcs = _accent_sources(code)
    if not srcs or _held(code, srcs, word):
        return []
    try:
        import owndict
        fold = lambda t: owndict.fold(t, code)
    except Exception:            # noqa: BLE001
        fold = lambda t: t.casefold()
    after = b.get("umlaut_after")
    extra = b.get("plain") or {}
    out = []
    for v in _with_accents(code, word):
        g = "".join(extra.get(ch, ch) for ch in v)
        if not _keeps(word, g if extra else v, after):
            continue
        for _p, kind, c in srcs:
            try:
                hit = c.execute("SELECT form FROM form WHERE form = ? LIMIT 1", (v,)).fetchone() if kind == "engine" \
                    else c.execute("SELECT form FROM form WHERE folded = ? LIMIT 1", (fold(v),)).fetchone()
            except Exception:    # noqa: BLE001  a source with no form table
                continue
            if hit and v not in out:
                out.append(v)
                break
    return [(f, "accent") for f in out]


def _accented(code, word):
    """[(headword, "accent")] for `word` with its accents set aside, where no dictionary holds `word` as written."""
    if len(word or "") < ACCENT_MIN:
        return []
    srcs = _accent_sources(code)
    if not srcs or _held(code, srcs, word):
        return []
    after = _block(code).get("umlaut_after")
    return [(h, "accent") for h in _index(code, srcs).get(_plain(word), ()) if h != word and _keeps(word, h, after)]
