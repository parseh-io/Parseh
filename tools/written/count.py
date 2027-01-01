# SPDX-License-Identifier: GPL-3.0-or-later
"""The gap count, without tokens: which heads the database is written for, in what order.
    count.py <code> [<out.json>] [max_pairs]

Over the pair's own collections of human translations (pair = Tatoeba, xpair = the other collections; read-only), IBM
Model 1 both ways (the Words door's own lib/wordalign.py, its train and links) says which English words a word of the
sentence went to. An occurrence is a GAP when those English words (content words, by keys.ekeys) are
among none of the dictionary's senses for the word: glosslexicon.senses of the form and of the headwords the app's own
look-up answers with (headwords.py); for a word it finds nothing for, of its lemma(s) by the own dictionary's form table. A word with no sense at all counts its every aligned occurrence as a gap.
A headword that is ALSO a form of another word (Catalan sap, a heather, and "knows", of saber) is tested against both,
and counted under the other where its sentences mean the other more often (form_lemmas).
The own-language dictionary's definitions are no English: they answer no gap (the lexicon holds them since a0.8.10).
Counts are kept per lemma (the form table's; else the form), with the forms met and the gap sentences.

Then the pilot's development glosses (rare-<pair>.entries.jsonl: the pilot's LLM meaning matched against the same
dictionary, its prose and its Tatoeba half; already paid for, no new tokens) add the units and expressions alignment
cannot see: an entry the dictionary lacks counts one gap.

Order: gaps per 1,000 sentences of their own source (alignment over its pairs; pilot over its sentences), largest first.
Kept: alignment heads with gaps >= 3 and gap share >= 0.15 of their aligned occurrences; pilot heads with gaps >= 1
that are units (two words or more) or that alignment did not meet at all. Nothing from the owner's shelf, his videos
or any held-out list enters: the collections are public pairs, the pilot's prose was checked against eval-a's list."""
import array, collections, functools, json, multiprocessing, os, random, re, sqlite3, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402  (puts the repository's lib/ on the path)
import glosslexicon  # noqa: E402
import lookup  # noqa: E402
import wordalign  # noqa: E402
import words as wordslib  # noqa: E402
import keys as rare  # noqa: E402
import forms as formsof  # noqa: E402
import examples  # noqa: E402
import expressions  # noqa: E402
import headwords  # noqa: E402
lookup.DICT_DIR = common.DICT_DIR

code = sys.argv[1]
common.need_dictionaries(code)
rare.load_english(os.path.join(common.DICT_DIR, "en.db"))
out = sys.argv[2] if len(sys.argv) > 2 and not sys.argv[2].isdigit() else os.path.join(common.work(code), "count-%s.json" % code)
MAXP = int(sys.argv[-1]) if len(sys.argv) > 2 and sys.argv[-1].isdigit() else 10 ** 9   # the whole of each collection
if code in common.CUTTER:             # a language the line's cutter cuts (DATA): its own count, the rest of this file's not run
    import cutcount
    cutcount.main(code, out, MAXP)
    sys.exit(0)
glosslexicon.LEXICON_DIR = os.path.join(common.work(code), "lex")   # compiled here, from DICT_DIR's dictionaries
SKIP_COLL = set(common.SKIP_COLL.get(code, ()))
UNSPACED = code in common.UNSPACED
DBN = common.corpus(code)
OWN = common.own_paths(code)
own = [sqlite3.connect("file:%s?mode=ro" % p, uri=True) for p in OWN if os.path.exists(p)]
OWNFORM = formsof.table(own)   # form -> its first lemmas in each own dictionary
# aligned English: only words that name no meaning are set aside (not, will, can are kept: they are meanings)
# aligned English made only of auxiliaries is the grammar of a tense, not a meaning the dictionary lacks
AUX = set("be is are was were been being am have has had having do does did will would shall should can could may might "
          "must".split())
STOP = rare.STOP
NEG = {"don": "do", "didn": "do", "doesn": "do", "isn": "be", "wasn": "be", "weren": "be", "aren": "be", "ain": "be",
       "won": "will", "wouldn": "will", "couldn": "can", "shouldn": "shall", "haven": "have", "hasn": "have",
       "hadn": "have", "mustn": "must", "needn": "need"}   # "didn't" is not + do
WORD = re.compile(r"[^\W\d_](?:[^\W\d_]|[\u200c\u00b7\u0900-\u0963\u0966-\u097f\u064b-\u0652])*")
SCRIPT = {"tr": re.compile(r"^[a-zçğıöşüâîû]+$"), "fa": re.compile(r"^[\u0600-\u06ff\u200c]+$"),
          "hi": re.compile(r"^[\u0900-\u097f]+$"), "ar": re.compile(r"^[\u0621-\u064a\u0671-\u06d3]+$"),
          "ca": re.compile(r"^[a-zàèéíïòóúüç·]+$"),
          "ja": re.compile(r"^[\u3041-\u30ff\u3400-\u9fff\uf900-\ufaff\u30fc々]+$"),
          "zh": re.compile(r"^[\u3400-\u9fff\uf900-\ufaff]+$")}[code]
MINLEN = 1 if UNSPACED else 2
# pieces a spaced writing leaves alone that are no word (Persian ها, می written apart): DATA per language
FRAG = {"fa": set("ها های هایی هایم هایت هایش می نمی ام ای اند ایم اید ات اش".split())}.get(code, set())
_segc = None
if UNSPACED:
    import languages   # noqa: E402
    _L = languages.get_or_default(code)
    _segc = lookup._conn(code)


HARAKAT = re.compile(r"[\u064b-\u0652\u0640]")


def src_words(s):
    if code == "tr":
        s = re.sub(r"(\w)['’]\w+", r"\1", s).replace("I", "ı").replace("İ", "i")
    if code == "ar":
        s = HARAKAT.sub("", s)
    if UNSPACED:
        out = []
        for run in WORD.findall(s):
            out += [w for w in lookup._segment(_segc, run, _L) if w]
        return out
    return [w.lower().strip("\u200c") for w in WORD.findall(s)]


c = sqlite3.connect("file:%s?mode=ro" % DBN, uri=True)
rows = [("tatoeba:pair:%d" % i, s, t) for i, s, t in c.execute("SELECT id, src, dst FROM pair")]
rows += [("%s:xpair:%d" % (k, i), s, t) for i, s, t, k in c.execute("SELECT id, src, dst, coll FROM xpair")
         if k not in SKIP_COLL]
rnd = random.Random(8721)
rnd.shuffle(rows)
rows = rows[:MAXP]
print(code, "pairs", len(rows), flush=True)

S = [src_words(s) for _i, s, _t in rows]
# a name of the language's side: written with a capital mid-sentence in at least 90% of its uses (no capitals: none)
_smid, _scap = collections.Counter(), collections.Counter()
for _i, s0, _t in rows:
    if code == "tr":
        s0 = re.sub(r"(\w)['’]\w+", r"\1", s0)
    for w0 in WORD.findall(s0)[1:]:
        f0 = (w0.replace("I", "ı").replace("İ", "i") if code == "tr" else w0).lower()
        _smid[f0] += 1
        _scap[f0] += w0[:1].isupper()
SNAME = {w for w, k in _smid.items() if k >= 2 and _scap[w] >= 0.9 * k}
RAW = [re.findall(r"[^\W\d_]+", t) for _i, _s, t in rows]   # the translation's words as written (a name: capital)
T = [[rare.fold(w) for w in x] for x in RAW]
_mid, _cap = collections.Counter(), collections.Counter()
for x in RAW:
    for w in x[1:]:
        _mid[rare.fold(w)] += 1
        _cap[rare.fold(w)] += w[:1].isupper()
NAMEW = {w for w, k in _mid.items() if k >= 2 and _cap[w] >= 0.9 * k}   # English written with a capital mid-sentence
fs, ft = collections.Counter(w for x in S for w in x), collections.Counter(w for x in T for w in x)
vs = {w: n for n, w in enumerate(w for w, k in fs.items() if k >= 2)}
vt = {w: n for n, w in enumerate(w for w, k in ft.items() if k >= 2)}
US, UT = len(vs), len(vt)
NS, NT = US + 1, UT + 1      # one UNK each side
P = [([vs.get(w, US) for w in a], [vt.get(w, UT) for w in b]) for a, b in zip(S, T)]
if os.environ.get("FREQONLY"):   # running-text counts only (the second source, the frequency list): no alignment
    wordalign.train = lambda *a, **k: None
    wordalign.links = lambda *a, **k: []
fwd = wordalign.train(P, NS, NT)
bwd = wordalign.train([(b, a) for a, b in P], NT, NS)
print("trained", __import__("time").strftime("%H:%M:%S"), flush=True)

_lem = {}
# A light, dictionary-gated lemmatiser (DATA per language): an ending off, a lemma ending on, kept only where the
# pair's dictionary has that head. The engine's analyzer does this at gloss time; without it a plain inflected
# form (Hindi कहा "said", of कहना) would count as a gap the dictionary does not have.
# a head the bilingual dictionary gives senses for (its own source, not the lexicon compiled so far)
LEXH = {r[0].lower() for r in common.ro(os.path.join(common.DICT_DIR, "%s.db" % code)).execute(
    "SELECT headword FROM entry WHERE sense != ''")}
if code == "ar":
    LEXH = {HARAKAT.sub("", h) for h in LEXH}
ENDS = {"hi": ("ूँगा ूँगी ेंगे ेंगी ेगा ेगी ोगे ोगी ाएगा ाएगी ाएँगे ता ती ते तीं ना नी ने या यी ये ईं ए ा ी े ीं ो ूँ ों ें ओ "
               "कर के").split(),
        "fa": ("هایمان هایتان هایشان هایم هایت هایش ها های ان ات یم ید ند ام اش ای ست ه ی م ت ش").split(),
        "tr": [], "ar": "هما كما ها هم هن كم كن نا ني ه ك ي ة ات ون ين ان".split(), "ca": ["s", "es"], "ja": [], "zh": []}
LEMEND = {"hi": ["ना", ""], "fa": ["ن", ""], "tr": ["mak", "mek", ""], "ar": [""], "ca": [""], "ja": [""], "zh": [""]}
IRREG = {"hi": dict([(f, "जाना") for f in "गया गई गए गयी गये गईं".split()] + [(f, "देना") for f in "दिया दी दिए दिये दीं".split()]
                    + [(f, "लेना") for f in "लिया ली लिए लिये लीं".split()] + [(f, "करना") for f in "किया की किए किये कीं".split()]
                    + [(f, "होना") for f in "हुआ हुई हुए हुईं था थी थे थीं है हैं हूँ हो".split()]),
         # Persian present stems of the commonest irregular verbs, with می/نمی/ب taken off before
         "fa": {"کن": "کردن", "رو": "رفتن", "گو": "گفتن", "گوی": "گفتن", "بین": "دیدن", "ده": "دادن", "دان": "دانستن",
                "خواه": "خواستن", "توان": "توانستن", "آی": "آمدن", "آ": "آمدن", "شو": "شدن", "گیر": "گرفتن",
                "نویس": "نوشتن", "خور": "خوردن", "زن": "زدن", "یاب": "یافتن", "نشین": "نشستن", "پرس": "پرسیدن",
                "دار": "داشتن", "گذار": "گذاشتن", "آور": "آوردن", "بر": "بردن", "ساز": "ساختن", "شناس": "شناختن",
                "فروش": "فروختن", "خر": "خریدن", "کش": "کشیدن", "باش": "بودن", "هست": "بودن", "است": "بودن"},
         "tr": dict((f, "mi") for f in ("mi mı mu mü misin mısın musun müsün miyim mıyım muyum müyüm miyiz mıyız "
                                       "muyuz müyüz misiniz mısınız musunuz müsünüz midir mıdır mudur müdür "
                                       "miydi mıydı muydu müydü").split()), "ar": {}, "ca": {}, "ja": {}, "zh": {}}
PREF = {"fa": ["نمی", "می"], "hi": [], "tr": [], "ca": [], "ja": [], "zh": [],
        "ar": ["وال", "بال", "فال", "كال", "لل", "ال", "و", "ف", "ب", "ل", "ك", "س"]}   # ب- and ن- alone are too often a word's own first letter


def lemmas(w):
    a = headwords.answers(code, w, fs)
    shown = a[1] if a and not a[2] else []
    if w not in _lem and a and not a[2] and (a[0] or code not in headwords.OWN_ENDINGS_FIRST):
        _lem[w] = [] if a[0] else shown     # the words the app's own look-up answers with (headwords.py)
    if w not in _lem and w in LEXH:
        _lem[w] = []   # a word the dictionary gives senses for keeps itself (var is not varmak, زن is not زدن)
    if w not in _lem:
        ls = []
        if w not in LEXH:
            ls += formsof.lemmas(w, OWNFORM, LEXH)
        stems = {w}
        for p in PREF[code]:
            if w.startswith(p) and len(w) - len(p) >= 2:
                stems.add(w[len(p):].lstrip("\u200c"))
        cands = set(stems)
        for st in stems:
            if code == "tr" and st not in LEXH:   # Turkish: prefixes, longest first, for a word the dictionary lacks
                cands |= {st[:k] for k in range(2, len(st))}
            elif st not in LEXH:   # an ending off only for a word the dictionary has no sense for (انجام is not انجا)
                cands |= {st[:-len(e)].rstrip("\u200c") for e in ENDS[code] if st.endswith(e) and len(st) - len(e) >= 2}
        found = []
        for st in stems | ({w[1:]} if code == "fa" and w.startswith("ب") and len(w) > 2 else set()):   # بگو: the subjunctive ب-
            for e in [""] + (ENDS[code] if code == "fa" else []):
                base = st[:-len(e)] if e and st.endswith(e) else (st if not e else None)
                if base and base in IRREG[code] and (w not in LEXH or w == base and base not in LEXH):
                    found.append(IRREG[code][base])
        if w in IRREG[code] and w not in LEXH:
            found.insert(0, IRREG[code][w])
        for cnd in sorted(cands, key=len, reverse=True):
            for e in LEMEND[code]:
                if code == "tr" and len(cnd) < 3 and (not e or len(w) > 5):
                    continue          # a two-letter stem only as a short verb form: ol-du, de-di, ye-di
                if code == "fa" and e == "ن" and cnd[-1:] not in ("د", "ت"):
                    continue          # an infinitive is a past stem in -د/-ت plus -ن (کرد-ن); present stems: IRREG
                if cnd + e != w and (cnd + e) in LEXH:
                    found.append(cnd + e)
            if len(found) >= 3:
                break
        if not a and fs[w] > 1:
            ls = headwords.bare(code, w, fs) or ls
        _lem[w] = [l for l in dict.fromkeys(ls + found + shown) if l and l != w][:4]
    return _lem[w]


_keys, _closed = {}, {}
CLOSED = set("adp postp prep particle part conj cconj sconj pron det".split())
FORMOF = re.compile(r"(?:form|plural|spelling|inflection|participle|stem|case|tense|singular|imperative) of ([^\s(),;“]+)")


def english(ss):
    """the senses that say something in English: one of the language's own dictionary counts by its equivalents alone"""
    return [dict(s, definition="") if s.get("origin") == "own" else s for s in ss
            if s.get("origin") != "own" or s.get("equivalents")]


def dict_keys(w):
    if w not in _keys:
        pool, have, closed = set(), False, False
        a = headwords.answers(code, w, fs) or (False, [], False)
        for h in [w] + lemmas(w) + (a[1] if a[2] else []):     # a guess of the look-up's is shown to the reader too
            try:
                ss = glosslexicon.senses(code, "en", h)
            except Exception:  # noqa: BLE001
                ss = []
            ss = english(ss)
            have = have or bool(ss)
            closed = closed or any((x.get("pos") or "") in CLOSED for x in ss)
            for s0 in list(ss):   # "nuqtaless form of मौक़ा", "plural of …": the senses of the word it names
                m = FORMOF.search(s0.get("definition") or "")
                if m and m.group(1) != h:
                    try:
                        ss = ss + english(glosslexicon.senses(code, "en", m.group(1)))
                    except Exception:  # noqa: BLE001
                        pass
            for s in ss:
                for q in s.get("equivalents") or []:
                    pool |= rare.text_keys(q.get("text"))
                pool |= rare.text_keys(s.get("definition"))
        _keys[w] = (have, pool)
        _closed[w] = closed
    return _keys[w]


# A CUT, NOT A WORD (common.CUTS): a head of a grammar word and a dictionary's word side by side (我每 before 天, 在地
# before 板), whose gap's English is that other word's: counted here per gap (`cut_gaps`), judged by clean.py
CUTS = code in common.CUTS
if CUTS:
    import clean  # noqa: E402
    GRAMMAR, ENTRIES = clean.grammar_words(code), clean.entries_of(code)
_rest = {}


@functools.lru_cache(None)
def closed_in_english(g):
    """is `g`, in either script, what the English dictionary gives for a preposition, a particle, ... (里 and 裡: "in")?
    Asked of it directly: the lexicon drops its row where the word's own dictionary says the same"""
    both = {g, *wordslib.zh_back_chars().get(g, ())}
    c = common.ro(os.path.join(common.DICT_DIR, "en.db"))
    return any(c.execute("SELECT 1 FROM translation t JOIN entry e ON e.id = t.entry_id WHERE t.lang = ? AND t.folded = ? AND e.pos IN (%s) LIMIT 1"
                         % ",".join("?" * len(CLOSED)), (code, x, *sorted(CLOSED))).fetchone() for x in both)


def rests(w):
    """the dictionary words left of `w` when a grammar word is taken off its start or its end"""
    if w not in _rest:
        gr = lambda g: g in GRAMMAR or len(g) == 1 and (dict_keys(g) and _closed.get(g) or closed_in_english(g))  # noqa: E731
        _rest[w] = [x for i in range(1, len(w)) for g, x in ((w[:i], w[i:]), (w[i:], w[:i])) if x in ENTRIES and gr(g)]
    return _rest[w]


cut = collections.Counter()


def form_lemmas(w):
    """the other words a headword is a form of, as the app's look-up lists them beside it, where the dictionary has senses
    for them too; none for a language written without spaces (its cut already chose the word)"""
    a = headwords.answers(code, w, fs)
    return [l for l in a[1] if dict_keys(l)[0]] if a and a[0] and not a[2] else []


own_hit, lem_hit = collections.Counter(), collections.defaultdict(collections.Counter)   # which reading the sentences mean
occ, gap, name = collections.Counter(), collections.Counter(), collections.Counter()
RUN = 0                               # running words of the language's side, every token of its script
seen = collections.Counter()          # the second source: heads met in running text, aligned or not
forms = collections.defaultdict(collections.Counter)
eng = collections.defaultdict(collections.Counter)
ex = collections.defaultdict(dict)     # head -> the English its gap went to -> sentences (examples.py)
import time as _time
_T0 = _time.time()


def _linked(k):
    """the links of the pairs k..k+LOT, each as i, j, i, j (16 bits): worked in a few processes, the slow part of a count"""
    return [array.array("H", [x for ij in wordalign.links(a, b, fwd, bwd, NS, NT) for x in ij]).tobytes() for a, b in P[k:k + LOT]]


LOT = 2000
with multiprocessing.get_context("fork").Pool(common.LINKERS) as _pool:
    LINKS = [x for part in _pool.imap(_linked, range(0, len(P), LOT)) for x in part]
print("linked", _time.strftime("%H:%M:%S"), flush=True)


def said(n, js):
    """the English words a word went to, less those that name no meaning"""
    en = []
    for j in js:
        x = T[n][j]
        en += ["not", NEG[x]] if x in NEG else ([] if x in STOP else [x])
    return en


SEVERAL = collections.defaultdict(collections.Counter)   # a form that can be of several words -> how often each is meant
for n, (ids, _idt) in enumerate(P):
    for_i = collections.defaultdict(set)
    for i, j in zip(*[iter(array.array("H", LINKS[n]))] * 2):
        for_i[i].add(j)
    for i, js in for_i.items():
        w = S[n][i]
        if len(w) < MINLEN or not SCRIPT.match(w) or w in FRAG or w in SNAME or len(lemmas(w)) < 2:
            continue
        ks = {k for x in said(n, sorted(js)) for k in rare.ekeys(x)}
        for l in lemmas(w):
            SEVERAL[w][l] += bool(ks & dict_keys(l)[1])
turned = 0
for w, met_by in SEVERAL.items():
    ls = formsof.by_meaning(_lem[w], met_by)
    turned += ls[0] != _lem[w][0]
    _lem[w] = ls
print(code, "forms of several words", len(SEVERAL), "counted under another than the first", turned, _time.strftime("%H:%M:%S"), flush=True)
_T0 = _time.time()
for n, ((ids, idt), (ref, s, t)) in enumerate(zip(P, rows)):
    if n and n % 5000 == 0:   # a line every 5,000 pairs: a count that crawls is seen in minutes
        _dt = _time.time() - _T0
        print("link", n, "of", len(rows), _time.strftime("%H:%M:%S"), "%.1f s per 1,000 pairs" % (1000 * _dt / n), flush=True)
    L = array.array("H", LINKS[n])
    L = zip(L[::2], L[1::2])
    by = collections.defaultdict(set)
    for i, j in L:
        by[i].add(j)
    for i, w in enumerate(S[n]):
        if len(w) < MINLEN or not SCRIPT.match(w) or w in FRAG:
            continue
        RUN += 1
        if w in SNAME:
            continue
        ls0 = lemmas(w)
        seen[ls0[0] if ls0 else w] += 1
        if ids[i] == US:
            continue
        js = sorted(by.get(i, ()))
        en = said(n, js)
        if not en or all(x in AUX or x == "not" for x in en):
            continue
        caps = [j for j in js if T[n][j] in NAMEW]
        ls = lemmas(w)
        head = ls[0] if ls else w   # counts per lemma; the writer is given the forms met
        occ[head] += 1
        name[head] += bool(caps) and len(caps) == len([j for j in js if T[n][j] not in STOP])
        forms[head][w] += 1
        have, pool = dict_keys(w)
        ks = {k for x in en for k in rare.ekeys(x)}
        met = have and bool(ks & pool)
        fl = form_lemmas(w)
        if fl:
            own_hit[w] += met
            for l in fl:
                if ks & dict_keys(l)[1]:
                    lem_hit[w][l] += 1
                    met = True
        if not met:
            gap[head] += 1
            if CUTS and len(w) > 1:
                cut[head] += any(ks & dict_keys(x)[1] for x in rests(w))
            eng[head][" ".join(en)] += 1
            examples.add(ex[head], " ".join(en), ref, s, t)
moved = []
for w in list(occ):                   # a form whose sentences mean the other word more often than itself: counted there
    l = formsof.meant(own_hit[w], lem_hit[w], occ[w]) if w in lem_hit else None
    if l:
        moved.append((w, l, gap[w]))
        for cn in (occ, gap, name):
            cn[l] += cn.pop(w, 0)
        for cn in (forms, eng):
            cn[l].update(cn.pop(w, {}))
        examples.merge(ex[l], ex.pop(w, {}))
print(code, "headwords counted under the word they are a form of", len(moved), "with gaps", sum(g for _w, _l, g in moved), flush=True)
NA = len(rows)
heads, noise = {}, []
for h, g in gap.items():
    if g >= 3 and g / occ[h] >= 0.15 and name[h] < 0.5 * occ[h]:
        dict_keys(h)
        top = eng[h].most_common(1)[0][1] if eng[h] else 0
        if (_closed.get(h) or any(_closed.get(f) for f in forms[h])) and top < 0.3 * g:
            noise.append(h)   # a grammar word whose English is scattered: the alignment's noise, not a missing sense
            continue
        heads[h] = {"head": h, "source": "alignment", "gaps": g, "occ": occ[h], "per1000": 1000.0 * g / NA,
                    "forms": [f for f, _k in forms[h].most_common(5)], "english": [e for e, _k in eng[h].most_common(5)],
                    "examples": examples.pick(ex[h], eng[h], rare.base), "dict_any": dict_keys(h)[0]}
        if CUTS:
            heads[h]["cut_gaps"] = cut[h]
added = [headwords.names(globals())]             # names no dictionary has, out (headwords.py)
heads.update(expressions.add(globals()))         # expressions a dictionary names with no English, by the same measure
added = [x for x in added + [EXPRESSIONS] if x]
# the pilot's development glosses: units and expressions, and heads alignment never met
# the pilot's heads as the first count took them in (state/<code>-en.pilot.tsv: head, gaps, sentences), kept so a
# recount adds the same ones; the pilot's sentences and translators' text are not kept (no example from them)
_pf = os.path.join(common.STATE, "%s-en.pilot.tsv" % code)
pg, NPS = collections.Counter(), 1
if os.path.exists(_pf):
    for _l in open(_pf, encoding="utf-8").read().splitlines()[1:]:
        _h, _g, _n = _l.split("\t")[:3]
        pg[_h] = int(_g)
        NPS = int(_n)
pex = collections.defaultdict(list)
units = 0
for h, g in pg.items():
    unit = " " in h.strip()
    if re.search(r"[A-ZÇĞİÖŞÜ]|['’]", h):
        continue   # a name (Mary'nin, Boston'a)
    if h in heads or (not unit and (occ[h] or g < 2)):
        continue
    units += unit
    heads[h] = {"head": h, "source": "pilot", "gaps": g, "occ": g, "per1000": 1000.0 * g / NPS, "unit": unit,
                "forms": [h], "english": [], "examples": pex[h], "dict_any": dict_keys(h)[0] if not unit else False}
L = sorted(heads.values(), key=lambda x: (-x["per1000"], -x["gaps"], x["head"]))
# THE SECOND SOURCE: a head met in running text that the language's own dictionary has and no English store has
own_has = {}


def own_entry(h):
    if h not in own_has:
        own_has[h] = any(oc.execute("SELECT 1 FROM entry WHERE folded=? OR word=? LIMIT 1", (h, h)).fetchone() for oc in own)
    return own_has[h]


second = []
for h, k in seen.most_common():
    if k < 5:
        break
    if not dict_keys(h)[0] and not any(dict_keys(f)[0] for f in forms.get(h, {})) and own_entry(h):
        second.append({"head": h, "met": k})
json.dump({"code": code, "pairs": len(rows), "running_words": RUN,
           "gap_occurrences_all": sum(gap.values()), "gap_occurrences_listed": sum(x["gaps"] for x in L if x["source"] == "alignment"),
           "gap_by_head": dict(gap.most_common()), "occ_by_head": {h: occ[h] for h in gap}, "seen_by_head": {h: seen[h] for h in gap}, "seen_top": seen.most_common(20000),
           "listed": [x["head"] for x in L if x["source"] == "alignment"],
           # the English each head's gaps went to, whole (coverage.py: what an entry's meanings explain)
           "english_by_head": dict({h: dict(eng[h]) for h in gap if gap[h] >= 3}, **EXPR_ENGLISH),
           "second_source": second}, open(out.replace(".json", ".stats.json"), "w", encoding="utf-8"), ensure_ascii=False)
for r, x in enumerate(L, 1):
    x["rank"] = r
steps = [{"step": "align"}, {"step": "English words met by the English dictionary's forms (keys.ekeys)"},
         {"step": "the words tried for a form are the app's own look-up's (headwords.answers)"},
         {"step": "a form of several words counted under the one its sentences mean (forms.by_meaning)", "forms": len(SEVERAL), "changed": turned},
         {"step": "a headword that is another word's form tested against both, counted where its sentences mean it", "changed": len(moved)},
         {"step": "keep rule: gaps >= 3, gap share >= 0.15, a name in under half"}, {"step": "closed-class noise", "removed": len(noise)}] + added
json.dump({"code": code, "closed_noise": noise, "pairs": NA, "pilot_sentences": NPS, "steps": steps,
           "dictionaries": common.dictionaries(code), "heads": L}, open(out, "w", encoding="utf-8"),
          ensure_ascii=False, indent=0)
print(code, "gap list", len(L), "alignment", sum(1 for x in L if x["source"] == "alignment"), "expressions", sum(1 for x in L if x["source"] == "expression"), "pilot", sum(1 for x in L if x["source"] == "pilot"),
      "pilot units", units, "closed-class noise set aside", len(noise), "dict-silent", sum(1 for x in L if not x["dict_any"]))
