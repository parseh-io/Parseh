# SPDX-License-Identifier: GPL-3.0-or-later
"""The gap count, without tokens: which heads the database is written for, in what order.
    count.py <code> [<out.json>] [max_pairs]

Over the pair's own collections of human translations (pair = Tatoeba, xpair = the other collections; read-only), IBM
Model 1 both ways (the Words door's own lib/wordalign.py, its train and links) says which English words a word of the
sentence went to. An occurrence is a GAP when those English words (content words, 5-letter stems as rare.py) are
among none of the dictionary's senses for the word: glosslexicon.senses of the form and of its lemma(s) by the own
dictionary's form table. A word with no sense at all counts its every aligned occurrence as a gap.
Counts are kept per lemma (the form table's; else the form), with the forms met and the gap sentences.

Then the pilot's development glosses (rare-<pair>.entries.jsonl: the pilot's LLM meaning matched against the same
dictionary, its prose and its Tatoeba half; already paid for, no new tokens) add the units and expressions alignment
cannot see: an entry the dictionary lacks counts one gap.

Order: gaps per 1,000 sentences of their own source (alignment over its pairs; pilot over its sentences), largest first.
Kept: alignment heads with gaps >= 3 and gap share >= 0.15 of their aligned occurrences; pilot heads with gaps >= 1
that are units (two words or more) or that alignment did not meet at all. Nothing from the owner's shelf, his videos
or any held-out list enters: the collections are public pairs, the pilot's prose was checked against eval-a's list."""
import collections, json, os, random, re, sqlite3, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402  (puts the repository's lib/ on the path)
import glosslexicon  # noqa: E402
import lookup  # noqa: E402
import wordalign  # noqa: E402
import keys as rare  # noqa: E402
lookup.DICT_DIR = common.DICT_DIR

code = sys.argv[1]
out = sys.argv[2] if len(sys.argv) > 2 and not sys.argv[2].isdigit() else os.path.join(common.work(code), "count-%s.json" % code)
MAXP = int(sys.argv[-1]) if len(sys.argv) > 2 and sys.argv[-1].isdigit() else 10 ** 9   # the whole of each collection
glosslexicon.LEXICON_DIR = os.path.join(common.work(code), "lex")   # compiled here, from DICT_DIR's dictionaries
SKIP_COLL = set(common.SKIP_COLL.get(code, ()))
UNSPACED = code in common.UNSPACED
KEYS2 = code in common.KEYS2
DBN = common.corpus(code)
OWN = common.own_paths(code)
own = [sqlite3.connect("file:%s?mode=ro" % p, uri=True) for p in OWN if os.path.exists(p)]
OWNFORM = {}   # form -> its first 4 lemmas in each own dictionary, read once (the form column has no index: a query a word scanned the table)
for _oc in own:
    _seen = collections.Counter()
    for _f, _l in _oc.execute("SELECT form, lemma FROM form"):
        if _seen[_f] < 4:
            OWNFORM.setdefault(_f, []).append(_l); _seen[_f] += 1
# aligned English: only words that name no meaning are set aside (not, will, can are kept: they are meanings)
# aligned English made only of auxiliaries is the grammar of a tense, not a meaning the dictionary lacks
AUX = set("be is are was were been being am have has had having do does did will would shall should can could may might "
          "must".split())
STOP = set("the a an of to in on at by for with from is are was were be been am it its this that these those and or "
           "but as so if than then there here he she they we you i me him her them us my your his our their s t d ll "
           "m re ve".split())
IRR_EN = {}
for base, forms in [("say", "said says"), ("tell", "told"), ("go", "went gone goes"), ("do", "did done does"),
                    ("give", "gave given"), ("come", "came"), ("see", "saw seen"), ("know", "knew known"),
                    ("buy", "bought"), ("think", "thought"), ("take", "took taken"), ("make", "made"),
                    ("get", "got gotten"), ("find", "found"), ("leave", "left"), ("feel", "felt"), ("bring", "brought"),
                    ("begin", "began begun"), ("keep", "kept"), ("hold", "held"), ("write", "wrote written"),
                    ("stand", "stood"), ("hear", "heard"), ("let", "lets"), ("mean", "meant"), ("meet", "met"),
                    ("run", "ran"), ("pay", "paid"), ("sit", "sat"), ("speak", "spoke spoken"), ("lie", "lay lain"),
                    ("lead", "led"), ("read", "reads"), ("grow", "grew grown"), ("lose", "lost"), ("fall", "fell fallen"),
                    ("send", "sent"), ("build", "built"), ("understand", "understood"), ("draw", "drew drawn"),
                    ("break", "broke broken"), ("spend", "spent"), ("rise", "rose risen"), ("drive", "drove driven"),
                    ("wear", "wore worn"), ("choose", "chose chosen"), ("eat", "ate eaten"), ("drink", "drank drunk"),
                    ("sing", "sang sung"), ("swim", "swam swum"), ("fly", "flew flown"), ("forget", "forgot forgotten"),
                    ("sell", "sold"), ("teach", "taught"), ("catch", "caught"), ("fight", "fought"), ("win", "won"),
                    ("sleep", "slept"), ("hang", "hung"), ("shoot", "shot"), ("throw", "threw thrown"),
                    ("wake", "woke woken"), ("steal", "stole stolen"), ("hide", "hid hidden"), ("bite", "bit bitten"),
                    ("ride", "rode ridden"), ("be", "was were been is are am"), ("have", "had has"),
                    ("can", "could"), ("will", "would"), ("shall", "should"), ("may", "might"),
                    ("child", "children"), ("man", "men"), ("woman", "women"), ("person", "people"), ("foot", "feet"),
                    ("tooth", "teeth"), ("mouse", "mice")]:
    for f in forms.split():
        IRR_EN[f] = base


def ekey(w):
    """an English word's key: its base if irregular, then rare.key's 5-letter stem"""
    return rare.key2(IRR_EN.get(w, w)) if KEYS2 else rare.key(IRR_EN.get(w, w))


def meets(en, pool):
    """do the aligned English words meet the dictionary's"""
    ks = {ekey(x) for x in en}
    return rare.same2(ks, pool) if KEYS2 else bool(ks & pool)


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
    if w not in _lem and w in LEXH:
        _lem[w] = []   # a word the dictionary gives senses for keeps itself (var is not varmak, زن is not زدن)
    if w not in _lem:
        ls = []
        if w not in LEXH:
            ls += OWNFORM.get(w, [])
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
        _lem[w] = [l for l in dict.fromkeys(ls + found) if l and l != w][:4]
    return _lem[w]


_keys, _closed = {}, {}
CLOSED = set("adp postp prep particle part conj cconj sconj pron det".split())
FORMOF = re.compile(r"(?:form|plural|spelling|inflection|participle|stem|case|tense|singular|imperative) of ([^\s(),;“]+)")


def dict_keys(w):
    if w not in _keys:
        pool, have, closed = set(), False, False
        for h in [w] + lemmas(w):
            try:
                ss = glosslexicon.senses(code, "en", h)
            except Exception:  # noqa: BLE001
                ss = []
            have = have or bool(ss)
            closed = closed or any((x.get("pos") or "") in CLOSED for x in ss)
            for s0 in list(ss):   # "nuqtaless form of मौक़ा", "plural of …": the senses of the word it names
                m = FORMOF.search(s0.get("definition") or "")
                if m and m.group(1) != h:
                    try:
                        ss = ss + glosslexicon.senses(code, "en", m.group(1))
                    except Exception:  # noqa: BLE001
                        pass
            for s in ss:
                for q in s.get("equivalents") or []:
                    pool |= {ekey(x) for x in rare.words(q.get("text"))}
                pool |= {ekey(x) for x in rare.words(s.get("definition"))}
                if KEYS2:
                    for t in [s.get("definition")] + [q.get("text") for q in s.get("equivalents") or []]:
                        pool |= rare.joined2(t)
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


def rests(w):
    """the dictionary words left of `w` when a grammar word is taken off its start or its end"""
    if w not in _rest:
        gr = lambda g: g in GRAMMAR or len(g) == 1 and (dict_keys(g) and _closed.get(g))  # noqa: E731
        _rest[w] = [x for i in range(1, len(w)) for g, x in ((w[:i], w[i:]), (w[i:], w[:i])) if x in ENTRIES and gr(g)]
    return _rest[w]


cut = collections.Counter()
occ, gap, name = collections.Counter(), collections.Counter(), collections.Counter()
RUN = 0                               # running words of the language's side, every token of its script
seen = collections.Counter()          # the second source: heads met in running text, aligned or not
forms = collections.defaultdict(collections.Counter)
eng = collections.defaultdict(collections.Counter)
ex = collections.defaultdict(list)
import time as _time
_T0 = _time.time()
for n, ((ids, idt), (ref, s, t)) in enumerate(zip(P, rows)):
    if n and n % 5000 == 0:   # a line every 5,000 pairs: a count that crawls is seen in minutes
        _dt = _time.time() - _T0
        print("link", n, "of", len(rows), _time.strftime("%H:%M:%S"), "%.1f s per 1,000 pairs" % (1000 * _dt / n), flush=True)
    L = wordalign.links(ids, idt, fwd, bwd, NS, NT)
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
        en = []
        for j in js:
            x = T[n][j]
            en += ["not", NEG[x]] if x in NEG else ([] if x in STOP else [x])
        if not en or all(x in AUX or x == "not" for x in en):
            continue
        caps = [j for j in js if T[n][j] in NAMEW]
        ls = lemmas(w)
        head = ls[0] if ls else w   # counts per lemma; the writer is given the forms met
        occ[head] += 1
        name[head] += bool(caps) and len(caps) == len([j for j in js if T[n][j] not in STOP])
        forms[head][w] += 1
        have, pool = dict_keys(w)
        if not have or not meets(en, pool):
            gap[head] += 1
            if CUTS and len(w) > 1:
                cut[head] += any(meets(en, dict_keys(x)[1]) for x in rests(w))
            eng[head][" ".join(en)] += 1
            if len(ex[head]) < 6:
                ex[head].append({"id": ref, "text": s, "trans": t})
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
                    "examples": sorted(ex[h], key=lambda x: len(x["text"]))[:3], "dict_any": dict_keys(h)[0]}
        if CUTS:
            heads[h]["cut_gaps"] = cut[h]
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
           "second_source": second}, open(out.replace(".json", ".stats.json"), "w", encoding="utf-8"), ensure_ascii=False)
for r, x in enumerate(L, 1):
    x["rank"] = r
json.dump({"code": code, "closed_noise": noise, "pairs": NA, "pilot_sentences": NPS, "heads": L, **({"steps": [{"step": "align"}, {"step": "the second English key (keys.py key2): a word and its regular forms meet"}]} if KEYS2 else {})}, open(out, "w", encoding="utf-8"),
          ensure_ascii=False, indent=0)
print(code, "gap list", len(L), "alignment", sum(1 for x in L if x["source"] == "alignment"), "pilot", sum(1 for x in L if x["source"] == "pilot"),
      "pilot units", units, "closed-class noise set aside", len(noise), "dict-silent", sum(1 for x in L if not x["dict_any"]))
