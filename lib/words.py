#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Cut a chunk's text into words, each with a proposed reading.

    words.propose("山へ柴刈りに、", "ja")  -> [("山", "やま"), ("へ", ""), ...]
    words.line("山へ柴刈りに、", "ja")     -> "山(やま) へ 柴刈り(しばかり) に 、"
    words.line("私は", "ja", "わたしは")   -> "私(わたし) は"
    words.lines_all([text, ...], "ja")     -> [line, ...]
    words.parsed(text, "ja")               -> [(word, [(morpheme, pos, lemma)]), ...]
    words.available("zh")                  -> can this Python cut Chinese?

Japanese is cut by SudachiPy and Chinese by spacy-pkuseg, read by pypinyin;
lib/lang/<code>.words.json says how.  What comes back is a PROPOSAL -- the
cut and the readings a person corrects in the word strip -- and nothing more:
a machine's reading is a dictionary's, not the sentence's (私 comes back
わたくし; a rule reads 很长 cháng, but no rule reads every sentence).  Given the chunk's own reading -- its kana, or its
pinyin -- each word takes its stretch of that instead, wherever the cut can
be laid over it (the section on the chunk's own reading, below).

THE INVARIANT.  Every proposal rejoins its text: the surfaces are slices of
it, whitespace is never a word, and a proposal that fails lib/wordline.py's
reproduction check is thrown away and [] returned rather than written.

Where the analyzers are not installed in the running Python, every function
answers [] or "" and the caller writes no words: a chunk without a word line
is legal forever, and lib/segmenter.py says what is missing.
"""
import functools
import json
import os
import re
import sys
import threading
import unicodedata

HERE = os.path.dirname(os.path.realpath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import appmode                                                # noqa: E402
import languages                                              # noqa: E402
import segmenter                                              # noqa: E402
import wordline                                               # noqa: E402

# SudachiPy refuses more than 49149 bytes in one call; a chunk never nears it,
# a whole transcript might.
_MAX_BYTES = 40000

# ONE PROPOSAL AT A TIME, for the whole process.  The analyzers are built once
# and shared, and SudachiPy's tokenizer is not safe to use from two threads at
# once: the second call raises "Already borrowed", which propose() -- rightly
# treating any analyzer failure as no proposal -- turned into a chunk silently
# drafted without its words.  serve.py answers every request on a thread of
# its own, so two drafts, or a draft and the word strip's propose button, did
# exactly that.  A proposal takes milliseconds; waiting for one is free.
_LOCK = threading.Lock()
_NUMERALS = "〇一二三四五六七八九十百千万"


@functools.lru_cache(maxsize=None)
def rules(code):
    try:
        with open(os.path.join(HERE, "lang", "%s.words.json" % code), encoding="utf-8") as f:
            got = json.load(f)
        return got if isinstance(got, dict) else {}
    except (OSError, ValueError):
        return {}


def available(code):
    return bool(rules(code)) and segmenter.available(code)


# --- Japanese --------------------------------------------------------------
@functools.lru_cache(maxsize=None)
def _sudachi():
    from sudachipy import Dictionary, SplitMode
    return Dictionary().create(), SplitMode


def _hiragana(s):
    return "".join(chr(ord(c) - 0x60) if 0x30A1 <= ord(c) <= 0x30F6 else c for c in s)


def _matches(pos, pairs):
    return any((a == "*" or a == pos[0]) and (b == "*" or b == pos[1]) for a, b in pairs)


def _pieces(text):
    """The text in slices Sudachi will take, cut after a full stop or a
    newline where it has to be cut at all."""
    if len(text.encode("utf-8")) <= _MAX_BYTES:
        return [text]
    out, cur = [], ""
    for part in re.split(r"(?<=[。！？\n])", text):
        if cur and len((cur + part).encode("utf-8")) > _MAX_BYTES:
            out.append(cur)
            cur = ""
        cur += part
    return out + ([cur] if cur else [])


def _japanese_words(text, R):
    """SudachiPy's morphemes merged into words: [[surface, reading, has_oov,
    [(morpheme, part_of_speech, dictionary_form), ...]], ...]."""
    tok, SplitMode = _sudachi()
    mode = getattr(SplitMode, R.get("split_mode") or "C")
    forward = set(R.get("attach_forward") or [])
    back = set(R.get("attach_back") or [])
    inflected = set(R.get("inflected") or [])
    tail = [tuple(p) for p in R.get("tail") or []]
    words = []
    head, glue = None, False
    run = 0                                     # where the words since the last whitespace begin
    for piece in _pieces(text):
        words[run:] = _ja_numbers(words[run:], R)
        run = len(words)
        for m in tok.tokenize(piece, mode):
            s = m.surface()
            if not s.strip():                   # whitespace is never a word,
                head, glue = None, False        # and nothing joins across it
                words[run:] = _ja_numbers(words[run:], R)
                run = len(words)
                continue
            pos = m.part_of_speech()
            # a0.8.5 (J2): a katakana morpheme keeps its katakana in the word's reading (スペイン語 スペインご)
            r = _ja_morph_reading(s, m.reading_form()) if RULE_JA_KATAKANA else _hiragana(m.reading_form())
            if RULE_JA_READINGS and pos[0] == "接尾辞" and s in (R.get("suffix_readings") or {}):
                r = R["suffix_readings"][s]                 # ニューヨーク行き ゆき
            said = (s, tuple(pos), m.dictionary_form())
            joins = words and (glue or pos[0] in back or
                               (head in inflected and _matches(pos, tail)))
            if joins:
                w = words[-1]
                w[0] += s
                w[1] += r
                w[2] = w[2] or m.is_oov()
                w[3].append(said)
            else:
                words.append([s, r, m.is_oov(), [said]])
                head = pos[0]
            glue = pos[0] in forward
    words[run:] = _ja_numbers(words[run:], R)
    return words


# --- Japanese: the line's reading (a0.8.5, the seven points: J1-J3) ---------------------------------------------
# Right for books and videos too: the word strip's proposal and the Words line read through these.
RULE_JA_KATAKANA = True   # J2: katakana kept as katakana inside a word's reading
RULE_JA_NUMBERS = True    # J3: numbers and counters read (ja.words.json `counters`)
RULE_JA_READINGS = True   # J1: readings Sudachi's costs choose wrongly (ja.words.json `readings`, `next_readings`)
_JA_KATA = re.compile(r"^[\u30a1-\u30fa\u30fc\uff66-\uff9f]+$")
_JA_FIG = re.compile(r"[0-9０-９]")
_JA_DIGIT = {"〇": 0, "零": 0, "一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
_JA_UNIT = {"十": 10, "百": 100, "千": 1000}
_JA_BIG = {"万": 10 ** 4, "億": 10 ** 8}
_JA_NUMBER_PREFIX = {"第": "だい", "約": "やく"}
_JA_SAY = {1: "いち", 2: "に", 3: "さん", 4: "よん", 5: "ご", 6: "ろく", 7: "なな", 8: "はち", 9: "きゅう"}


def _ja_morph_reading(surface, reading):
    """A morpheme's reading in hiragana, its katakana kept as written (J2): スペイン語 スペインご, the katakana at either
    end laid over the reading's own (katakana) start or end."""
    if _JA_KATA.match(surface):
        return surface
    head = re.match(r"[\u30a1-\u30fa\u30fc]*", surface).group(0)
    tail = re.search(r"[\u30a1-\u30fa\u30fc]*$", surface[len(head):]).group(0)
    mid = reading
    if head and mid.startswith(head):
        mid = mid[len(head):]
    else:
        head = ""
    if tail and mid.endswith(tail) and len(mid) > len(tail):
        mid = mid[:-len(tail)]
    else:
        tail = ""
    return head + _hiragana(mid) + tail


def ja_number(text):
    """The value of a Japanese number written in figures (half or full width) or kanji numerals (三百五十, 二〇二五,
    ２万), or None: a figure with a leading 0 (００２, a code) or anything else is no number."""
    t = unicodedata.normalize("NFKC", text or "").replace(",", "")
    if not t:
        return None
    if t.isdigit():
        return None if len(t) > 1 and t[0] == "0" else int(t)
    total = section = 0
    cur = None
    for ch in t:
        if ch.isdigit() or ch in _JA_DIGIT:
            d = int(ch) if ch.isdigit() else _JA_DIGIT[ch]
            cur = d if cur is None else cur * 10 + d
        elif ch in _JA_UNIT:
            section += (1 if cur is None else cur) * _JA_UNIT[ch]
            cur = None
        elif ch in _JA_BIG:
            total += (section + (cur or 0) or 1) * _JA_BIG[ch]
            section, cur = 0, None
        else:
            return None
    return total + section + (cur or 0)


def _ja_pieces(n):
    """A number's reading in pieces [(kana, kind, multiplier)], kind "1", "10", "100", "1000" or "big"."""
    out = []
    for big, kana in ((10 ** 8, "おく"), (10 ** 4, "まん")):
        if n >= big:
            out += _ja_pieces(n // big)
            out.append((kana, "big", 0))
            n %= big
    for unit, kind in ((1000, "1000"), (100, "100"), (10, "10")):
        m = n // unit
        n %= unit
        if not m:
            continue
        if unit == 1000:
            kana = {1: "せん", 3: "さんぜん", 8: "はっせん"}.get(m) or _JA_SAY[m] + "せん"
        elif unit == 100:
            kana = {1: "ひゃく", 3: "さんびゃく", 6: "ろっぴゃく", 8: "はっぴゃく"}.get(m) or _JA_SAY[m] + "ひゃく"
        else:
            kana = "じゅう" if m == 1 else _JA_SAY[m] + "じゅう"
        out.append((kana, kind, m))
    if n:
        out.append((_JA_SAY[n], "1", n))
    return out


def ja_counted(n, c=None, date=False):
    """How `n` is said before the counter `c` (a row of ja.words.json `counters`), or alone; None where the table
    cannot say it (つ past 10)."""
    if n == 0:
        return "ゼロ" + ((c or {}).get("plain") or "") if not c or c.get("plain") else None
    if n >= 10 ** 12:
        return None
    pieces = _ja_pieces(n)
    if not c:
        return "".join(p[0] for p in pieces)
    if date and str(n) in (c.get("date") or {}):
        return c["date"][str(n)]
    if str(n) in (c.get("special") or {}):
        return c["special"][str(n)]
    if n <= 10:
        return c.get(str(n))
    if "plain" in c and not c["plain"]:
        return None                                           # つ is not said past 10
    comp = c.get("compound") or {}
    kana, kind, m = pieces[-1]
    head = "".join(p[0] for p in pieces[:-1])
    if kind == "1":
        form = comp.get(str(m)) or c.get(str(m))
        return head + form if form else None
    if kind == "10":
        form = comp.get("10") or c.get("10")
        return head + ("" if m == 1 else _JA_SAY[m]) + form if form else None
    if kind in ("100", "1000") and m == 1 and c.get(kind):
        return head + c[kind]
    return "".join(p[0] for p in pieces) + c["plain"] if c.get("plain") else None


def _ja_numbers(words, R):
    """J3: a number and the counter after it as one word, read with the counter's sound changes (三人 さんにん, ９月
    くがつ, ２つ ふたつ, 一本 いっぽん); a kanji numeral alone read (十 じゅう). `words`: _japanese_words', between two
    stretches of whitespace (nothing joins across one)."""
    if not RULE_JA_NUMBERS or not words:
        return words
    counters = R.get("counters") or {}
    out, i = [], 0
    while i < len(words):
        w = words[i]
        ms = w[3]
        pre = _JA_NUMBER_PREFIX.get(ms[0][0], "") if ms else ""   # 第三 だいさん, 約300台 やくさんびゃくだい
        k = 1 if pre else 0
        j = k
        while j < len(ms) and len(ms[j][1]) > 1 and ms[j][1][1] == "数詞":
            j += 1
        n = ja_number("".join(m[0] for m in ms[k:j])) if j > k else None
        if n is None:
            out.append(w)
            i += 1
            continue
        rest = "".join(m[0] for m in ms[j:])
        take, counter = 0, None
        if not rest and i + 1 < len(words) and words[i + 1][0] in counters:
            counter, take = words[i + 1][0], 1
        elif rest in counters:
            counter = rest
        elif rest:
            out.append(w)
            i += 1
            continue
        date = bool(out) and out[-1][0].endswith("月")
        if counter:
            said = ja_counted(n, counters[counter], date)
        elif _JA_FIG.search(w[0]):
            said = None                                       # a figure alone stays a figure
        elif not pre and i + 1 < len(words) and wordline.HAN.search(words[i + 1][0][:1]):
            said = None                                       # 一|晩中, 一|等賞: no counter the table holds
        else:
            said = ja_counted(n)                              # 十 じゅう
        if said is None:                                      # a number the table cannot say keeps the analyzer's
            out.append(w)
            i += 1
            continue
        surface = w[0] + (words[i + 1][0] if take else "")
        morphs = list(ms) + (list(words[i + 1][3]) if take else [])
        out.append([surface, pre + said, False, morphs])
        i += 1 + take
    return out


def _japanese(text, R):
    # A WORD STANDING ALONE THAT THE ANALYZER READS IN ANOTHER REGISTER (fixes.md 3 translit): SudachiPy's lexicon
    # files 私 as three pronouns, アタシ, ワタクシ and ワタシ, with nothing that says which is the everyday one, and
    # its costs pick the formal ワタクシ every time (私たち it reads ワタシタチ).  No rule of the lexicon tells the
    # everyday reading from the others, so the language's file names it (`alone`, lib/lang/ja.words.json): a table,
    # used only where the whole word is the entry -- 私たち, 私的 and the rest keep the analyzer's own reading.
    alone = R.get("alone") or {}
    words = _japanese_words(text, R)
    out = []
    for k, (s, r, oov, said) in enumerate(words):
        has_han = bool(wordline.HAN.search(s))
        counted = RULE_JA_NUMBERS and _JA_FIG.search(s) and not oov and r != s and (
            len(said) > 1 or has_han)                           # ２つ ふたつ, ９月 くがつ: a figure with its counter
        keep = (has_han or counted) and not (oov and not R.get("oov_reading"))
        if keep and s in alone:
            r = alone[s]
        if keep and RULE_JA_READINGS:
            r = _ja_reading(words, k, r, R)
        out.append((s, r if keep else ""))
    return out


def _ja_reading(words, k, r, R):
    """J1: the reading of words[k] where Sudachi's costs choose another here (ja.words.json `readings`,
    `prefix_readings`, `next_readings`)."""
    s = words[k][0]
    nxt = words[k + 1] if k + 1 < len(words) else None
    rule = (R.get("next_readings") or {}).get(s)
    if rule:
        if nxt and (nxt[0] in rule.get("next", ()) or (nxt[3] and nxt[3][0][1][0] in rule.get("next_pos", ()))):
            return rule["reading"]
        return r
    if s == "一日" and k and words[k - 1][0].endswith("月"):
        return "ついたち"                                       # 五月一日: the first of the month
    got = (R.get("readings") or {}).get(s)
    if isinstance(got, dict):
        got = None if k and words[k - 1][0] in got.get("not_after", ()) else got["reading"]
    if got:
        return got
    for p in R.get("prefix_readings") or ():
        if s.startswith(p["surface"]) and r.startswith(p["from"]) and s not in p.get("keep", ()):
            return p["to"] + r[len(p["from"]):]
    return r


# --- Chinese ---------------------------------------------------------------
@functools.lru_cache(maxsize=None)
def _pkuseg(model, tagged=False):
    import spacy_pkuseg
    return spacy_pkuseg.pkuseg(model_name=model, postag=tagged)


@functools.lru_cache(maxsize=1)
def _device_tagger(home):
    # pkuseg's POS weights are separate from its word model. Only a request for parts of speech
    # needs them. The default segmenter uses no custom word tags (see pkuseg.cut).
    from spacy_pkuseg.postag import Postag
    return Postag(os.path.join(home, "postag"))


def tagger_available(code):
    """Can this Python name the parts of speech of `code`'s words, with
    nothing to download first?  Japanese: whenever SudachiPy is here, since it
    names them as it cuts.  Chinese: when pkuseg's part-of-speech model is on
    disk (lib/segmenter.py) -- spacy_pkuseg fetches it, about 41 MB, the first
    time one is asked for, and a request of this server must never be what
    fetches it; the installers and Settings > Reading help (lib/getwords.py) do."""
    if not available(code):
        return False
    analyzer = rules(code).get("analyzer")
    if analyzer == "sudachipy":
        return True
    return analyzer == "spacy_pkuseg" and segmenter.model_ready(code, "postag")


def _chinese_words(text, R, tagged=False):
    """[(word, tag)] as pkuseg cuts `text`, the tag "" without the
    part-of-speech model.  The tagging instance cuts with the same model as
    the plain one, so a Python that has the tagger loads one instance only."""
    device = appmode.on()
    seg = _pkuseg(R.get("model") or "spacy_ontonotes", tagged and not device)
    tagger = _device_tagger(segmenter.pkuseg_home()) if device and tagged else None
    out = []
    for run in text.split():                    # pkuseg drops whitespace itself
        twin = zh_twin(run, cut=True) if RULE_ZH_TWIN else run
        parts = seg.cut(twin)
        if twin != run:
            parts = _zh_back(run, parts)        # the cut of the simplified twin, laid on the text as written
        if tagger and parts:
            parts = zip(parts, tagger.tag(parts.copy()))
        for w in parts:
            word, tag = (w, "") if isinstance(w, str) else (w[0], w[1])
            if word:
                if (RULE_ZH_ERHUA and word in ("儿", "兒") and out and out[-1][0][-1:]
                        and zh_twin(out[-1][0][-1]) in _ZH_ERHUA_JOIN and run.find(out[-1][0] + word) >= 0):
                    out[-1] = (out[-1][0] + word, out[-1][1])   # 那|儿 is one word, nàr
                    continue
                out.append((word, tag))
    return out


# --- Chinese: the line's reading (a0.8.5, the seven points: Z1-Z5) ---------------------------------------------
# Every switch is on; each is right for books and videos too, so the word strip's proposal (_chinese) and the Words
# door's line (wordsound.zh_tones) read through the same zh_syllables.
RULE_ZH_TWIN = True       # Z4: a traditional sentence cut and read through its simplified twin (lib/lang/zh.simplified.json)
RULE_ZH_LONE = True       # Z1: a lone character read by its neighbours (zh.words.json `lone`)
RULE_ZH_ERHUA = True      # Z3: 这儿 zhèr, 一会儿 yíhuìr
RULE_ZH_NEUTRAL = True    # Z5: the neutral tones (zh.words.json `neutral`, and the dictionary's where it is installed)
_ZH_ERHUA_JOIN = set("这那哪点会块边些玩事")


@functools.lru_cache(maxsize=1)
def _zh_ts():
    try:
        with open(os.path.join(HERE, "lang", "zh.simplified.json"), encoding="utf-8") as f:
            return json.load(f).get("chars") or {}
    except (OSError, ValueError):
        return {}


def zh_twin(text, cut=False):
    """The simplified twin of a Chinese text, character for character (the same length, so every offset stands):
    OpenCC's traditional characters replaced, everything else as written.  `cut`: the twin the cutter is given, which
    keeps a character whose twin reads otherwise (那隻好 is not 那|只好)."""
    ts = _zh_ts()
    if not ts:
        return text
    if cut:
        return "".join(_ZH_CUT_AS.get(c) or (ts.get(c, c) if c not in ts or _zh_same_default(c) else c) for c in text)
    return "".join(ts.get(c, c) for c in text)


@functools.lru_cache(maxsize=1)
def zh_back_chars():
    """{simplified character: its traditional ones}: the twins' table read backwards (后: 後; 干: 乾 幹)."""
    out = {}
    for t, s in _zh_ts().items():
        if t != s:
            out.setdefault(s, []).append(t)
    return {s: tuple(ts) for s, ts in out.items()}


def zh_simple_only(ch):
    """Is this a character only a simplified text writes (说, 气; not 后, 家 or 只)?"""
    try:
        return ch in zh_back_chars() and not ch.encode("big5")
    except UnicodeEncodeError:
        return True


def zh_traditional(text):
    """Is this Chinese text written in traditional characters?  By the characters only one of the two scripts writes
    (後 against 说; 家, 千 and 后 are written in both, and Big5, the traditional character set, has them); a text with
    none of either (山上有人) is no evidence, and is not."""
    trad = sum(_zh_ts().get(ch, ch) != ch for ch in text or "")
    return trad > sum(map(zh_simple_only, text or "")) if trad else False


@functools.lru_cache(maxsize=None)
def _zh_same_default(t):
    """For the cut: does the twin's commonest reading match the character's (裡 里 lǐ yes; 隻 zhī against 只 zhǐ no)?"""
    from pypinyin import Style, pinyin
    s = _zh_ts().get(t)
    if not s or t in _ZH_CUT_KEEP:
        return False
    return pinyin(t, style=Style.TONE3)[0][:1] == pinyin(s, style=Style.TONE3)[0][:1]


# the characters whose twin is another word's character, zh-ja.md's list: the cut keeps them as written; 隻, the
# measure word, is cut as the measure word 个 (那隻|好, not 那|只好; 是|隻|螢火蟲)
_ZH_CUT_KEEP = set("隻乾髒髮")
_ZH_CUT_AS = {"隻": "个"}


def _zh_back(run, parts):
    """The twin's cut, as slices of the text as written (pkuseg gives back what it was given, whitespace aside)."""
    out, at = [], 0
    for p in parts:
        w = p if isinstance(p, str) else p[0]                 # the tagging cutter gives (word, tag)
        out.append(run[at:at + len(w)] if isinstance(p, str) else (run[at:at + len(w)],) + tuple(p[1:]))
        at += len(w)
    return out if at == len(run) else list(parts)


@functools.lru_cache(maxsize=None)
def _zh_same_sound(t):
    """Does a traditional character's simplified form read as it does?  覺 觉 jué/jiào yes; 髮 fà against 发 fā/fà,
    著 zhù against 着 zhe, 隻 zhī against 只 zhǐ: no -- such a character is read as written."""
    from pypinyin import Style, pinyin
    s = _zh_ts().get(t)
    if not s:
        return False
    a = pinyin(t, style=Style.TONE3, heteronym=True)[0]
    b = pinyin(s, style=Style.TONE3, heteronym=True)[0]
    return a[:1] == b[:1] and set(b) <= set(a)


def _zh_read_as(word):
    """What pypinyin is asked to read for one word: the simplified twin where its phrase list holds it (睡覺 as 睡觉
    shuìjiào), else each character's twin where the two sound alike."""
    from pypinyin.constants import PHRASES_DICT
    twin = zh_twin(word)
    if twin == word:
        return word
    if len(word) > 1 and twin in PHRASES_DICT:
        return twin
    return "".join(zh_twin(c) if _zh_same_sound(c) else c for c in word)


def _zh_pinyin_parts(marked, toned3):
    """The syllables of a dictionary's pinyin (`marked`, tone marks: péngyou) laid over pypinyin's for the same word
    (TONE3: peng2 you3), each as TONE3 with a toneless one where the dictionary writes none; None where they do not
    match letter for letter."""
    from pypinyin.contrib.tone_convert import to_tone3
    bare = [re.sub(r"\d", "", x) for x in toned3]
    m = unicodedata.normalize("NFC", marked or "").lower().replace("'", "").replace(" ", "").replace("-", "")
    out, at = [], 0
    for b, t in zip(bare, toned3):
        piece = m[at:at + len(b)]
        if len(piece) != len(b) or re.sub(r"\d", "", to_tone3(piece, neutral_tone_with_five=False)) != b:
            return None
        got = to_tone3(piece, neutral_tone_with_five=False)
        out.append(got)
        at += len(b)
    return out if at == len(m) else None


def _zh_dictionary_pinyins(word):
    """The pinyin the installed Chinese dictionary gives `word` (either script), with the first meaning of each, or []."""
    try:
        import lookup
        if not lookup.available("zh"):
            return []
        got = []
        for w in (lookup.look_up("zh", word) or {}).get("words") or ():
            if w.get("word") != word:
                continue
            for h in w.get("hits") or ():
                hw = h.get("headword") or ""
                if (hw == word or zh_twin(hw) == zh_twin(word)) and h.get("translit"):
                    got.append((h["translit"], (h.get("senses") or [""])[0]))
        return got
    except Exception:                                         # a reading is a help, never a fault
        return []


_zh_dict_cache = {}


def _zh_neutral(word, sylls, R, dictionary=True):
    """Z5: (`sylls` with the neutral syllables of `word` toneless, [the dictionary's toned reading as an alternative])."""
    twin = zh_twin(word)
    table = R.get("neutral") or {}
    listed = table.get(twin)
    if not listed and twin.endswith("们") and table.get(twin[:-1]):
        listed = table[twin[:-1]] + "men"                       # 朋友们 péngyoumen
    found = [(listed, "")] if listed else []
    if dictionary and not found:
        try:
            import lookup
            at = lookup.path_for("zh")
            key = (at, os.path.getmtime(at) if os.path.exists(at) else 0, twin)   # a dictionary installed later
        except Exception:
            key = ("", 0, twin)
        if key not in _zh_dict_cache:
            if len(_zh_dict_cache) > 50000:
                _zh_dict_cache.clear()
            _zh_dict_cache[key] = _zh_dictionary_pinyins(word)
        found = _zh_dict_cache[key]
    # the FIRST reading the dictionary gives decides (朋友 péngyou before péngyǒu; 女人 nǚrén before nǚren), the
    # first of the other kind is kept as the alternative the popover shows
    first, other = None, None
    for marked, meaning in found:
        parts = _zh_pinyin_parts(marked, sylls)
        if parts is None:
            continue
        neutral = any(not p[-1:].isdigit() and s[-1:].isdigit() for p, s in zip(parts, sylls))
        if first is None:
            first = (neutral, parts, marked)
        elif other is None and neutral != first[0]:
            other = (marked, meaning)
    if first is None or not first[0]:
        return sylls, ([{"sound": other[0], "pos": "", "meaning": other[1]}] if other else [])
    said = [p if not p[-1:].isdigit() else s for p, s in zip(first[1], sylls)]
    return said, ([{"sound": other[0], "pos": "", "meaning": other[1]}] if other else [])


def _zh_lone_rule(rules, ch, prv, nxt, R):
    """Z1: the TONE3 sound a rule of zh.words.json `lone` gives `ch` with the words beside it (`prv`, `nxt`: the
    simplified twin of each, "" where none), or None."""
    cls = R.get("classes") or {}

    def words(v):
        out = set()
        for x in v:
            out |= set(cls.get(x[1:], ())) if x.startswith("@") else {x}
        return out

    def chars(v):
        return "".join(cls.get(v[1:], "")) if v.startswith("@") else v
    for r in rules:
        if "prev" in r and prv not in words(r["prev"]):
            continue
        if "prev_end" in r and not (prv and (wordline.HAN.search(prv[-1]) if r["prev_end"] == "@han"
                                             else prv[-1] in chars(r["prev_end"]))):
            continue
        if "next" in r and nxt not in words(r["next"]):
            continue
        if "not_next" in r and nxt in words(r["not_next"]):
            continue
        if "next_start" in r and not (nxt and nxt[0] in chars(r["next_start"])):
            continue
        if r.get("first") and prv:
            continue
        if r.get("last") and nxt:
            continue
        if r.get("prev_any") and not prv:
            continue
        if r.get("next_any") and not nxt:
            continue
        return r["sound"]
    return None


def _zh_is_word(w):
    return bool(w) and any(unicodedata.category(c)[0] in "LN" for c in w)


def zh_syllables(surfaces, R=None, dictionary=True):
    """(per character of "".join(surfaces): its syllable in TONE3, "" for a character that is not read, and per word
    [the other readings the line's popover may show]): pypinyin's reading of the cut, mended -- the traditional words
    read through their twins (Z4), a lone character by its neighbours (Z1), erhua as -r (Z3), the neutral tones (Z5).
    None where pypinyin's answer cannot be laid over the characters."""
    from pypinyin import Style, pinyin
    from pypinyin.constants import PHRASES_DICT
    R = R if R is not None else rules("zh")
    asked = [_zh_read_as(w) for w in surfaces] if RULE_ZH_TWIN else list(surfaces)
    chars = list("".join(surfaces))
    got = pinyin(asked, style=Style.TONE3, errors=lambda cs: list(cs), neutral_tone_with_five=False) if asked else []
    if len(got) != len(chars):
        return None
    sylls = [e[0] if (wordline.HAN.search(c) or c == "〇") else "" for c, e in zip(chars, got)]   # 二〇二五
    twins = [zh_twin(w) for w in surfaces]
    alts = [[] for _w in surfaces]
    lone = R.get("lone") or {}
    i = 0
    for k, w in enumerate(surfaces):
        n, tw = len(w), twins[k]
        if RULE_ZH_LONE and lone:
            # a character alone, or one of a word pypinyin does not hold (read a character at a time): its neighbours
            pieces = [tw] if n == 1 else (list(tw) if tw not in PHRASES_DICT and asked[k] not in PHRASES_DICT else [])
            for j, ch in enumerate(pieces):
                if ch not in lone or not sylls[i + j]:
                    continue
                if n == 1:
                    prv = next((twins[x] for x in range(k - 1, -1, -1) if surfaces[x].strip()), "")
                    nxt = next((twins[x] for x in range(k + 1, len(surfaces)) if surfaces[x].strip()), "")
                else:
                    prv = tw[j - 1] if j else next((twins[x] for x in range(k - 1, -1, -1) if surfaces[x].strip()), "")
                    nxt = tw[j + 1] if j + 1 < n else next((twins[x] for x in range(k + 1, len(surfaces))
                                                            if surfaces[x].strip()), "")
                prv, nxt = (prv if _zh_is_word(prv) else ""), (nxt if _zh_is_word(nxt) else "")
                # inside a word only a rule about the character beside it (这只 zhī): pypinyin's list leaves out the
                # words read as their characters are (教授 jiàoshòu), so a word's own rule would misread them
                inside = {"prev_end", "next_start", "inside", "word_end"}
                rules_ = [r for r in lone[ch] if not r.get("inside")] if n == 1 else \
                    [r for r in lone[ch] if set(r) - {"sound"} and set(r) - {"sound"} <= inside
                     and (not r.get("word_end") or j == n - 1)]
                snd = _zh_lone_rule(rules_, ch, prv, nxt, R)
                if snd:
                    sylls[i + j] = snd
        if RULE_ZH_NEUTRAL and n > 1 and all(sylls[i:i + n]):
            sylls[i:i + n], alts[k] = _zh_neutral(w, sylls[i:i + n], R, dictionary)
        if RULE_ZH_ERHUA and n > 1 and tw[-1] == "儿" and tw not in set((R.get("erhua") or {}).get("not") or ()) \
                and sylls[i + n - 2] and sylls[i + n - 1]:
            before = sylls[i + n - 2]
            sylls[i + n - 2] = re.sub(r"(\d?)$", r"r\1", before, count=1)
            sylls[i + n - 1] = ""
        i += n
    return sylls, alts


def _tone(syllable):
    return int(syllable[-1]) if syllable[-1:].isdigit() else 5


def _changed(chars, sylls, i):
    """The tone docs/lang/zh.md writes for 一 or 不 at position i, or None."""
    c, nxt = chars[i], None
    for j in range(i + 1, len(chars)):
        if sylls[j]:
            nxt = sylls[j]
            break
        if not chars[j].isspace():
            break
    if c == "不":
        return "bu2" if nxt and _tone(nxt) == 4 else "bu4"
    if c == "一":
        prev = chars[i - 1] if i else ""
        after = chars[i + 1] if i + 1 < len(chars) else ""
        if not nxt or prev == "第" or after in _NUMERALS:
            return "yi1"
        return "yi2" if _tone(nxt) == 4 else "yi4"
    return None


def _chinese(text, R, tagged=False):
    from pypinyin.contrib.tone_convert import to_tone
    surfaces = [w for w, _tag in _chinese_words(text, R, tagged)]
    chars = list("".join(surfaces))
    got = zh_syllables(surfaces, R)
    if got is None:
        return []                               # alignment lost: propose nothing
    sylls = got[0]
    changes = set(R.get("tone_change") or [])
    for i, c in enumerate(chars):
        if c in changes and sylls[i]:
            sylls[i] = _changed(chars, sylls, i) or sylls[i]
    out, i = [], 0
    for w in surfaces:
        parts = [to_tone(x) for x in sylls[i:i + len(w)] if x]
        reading = ""
        for k, p in enumerate(parts):
            if k and p[:1] in "aoeāáǎàōóǒòēéěè":
                reading += "'"
            reading += p
        out.append((w, reading))
        i += len(w)
    return out


# --- the chunk's own reading, laid over its words ----------------------------
# A machine reads a word the way a dictionary does -- 私 わたくし, 早上
# zǎoshàng, 十 not at all -- and furigana set from that contradict the chunk's
# own kana or pinyin, which somebody wrote for THIS sentence.  So a proposal
# for a chunk that already has its reading cuts that reading into one stretch
# per word and gives each word its own.  What holds the cut in place is what
# the words are written with: in Japanese the kana of a word (okurigana,
# particles, katakana), which the reading must spell at that very place; in
# Chinese the syllables, one to a character, a syllable never running across a
# space or an apostrophe.  Where several cuts fit, the one nearest the
# machine's own readings is taken.  Where none fits -- the reading is of
# another text, or spells a word some way the cut cannot follow -- the
# machine's readings stand, as they do for a chunk not yet read.  Only a word
# with a Han character is given a reading, as before.

def _distance(a, b):
    """The edit distance between two strings: how far a cut's reading of a
    word is from the machine's."""
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def _is_kana(c):
    """Kana a word is written with, and so a reading must spell: not ヵ ヶ,
    which are read か が こ and stand for a character."""
    o = ord(c)
    return (0x3041 <= o <= 0x3096 or o in (0x309D, 0x309E)
            or 0x30A1 <= o <= 0x30F4 or 0x30FC <= o <= 0x30FE)


def _kana_key(c):
    """c as a Japanese reading is compared: katakana as hiragana, a Latin
    letter in lower case, and "" for what a reading may leave out or put in
    (punctuation, spaces)."""
    if _is_kana(c):
        o = ord(c)
        return chr(o - 0x60) if 0x30A1 <= o <= 0x30F4 or o in (0x30FD, 0x30FE) else c
    return c.lower() if c.isalnum() else ""


# the most kana one character is ever read with (承 うけたまわ), and some over
_KANA_PER_CHAR = 6


def _given_japanese(pairs, reading):
    key = "".join(_kana_key(c) for c in reading)
    shapes = []                                 # per word: its pattern, shortest, longest
    for s, _r in pairs:
        parts, lo, hi, run = [], 0, 0, 0
        for c in s:
            if not _is_kana(c) and _kana_key(c):
                run += 1                        # a character the reading reads
                continue
            if run:
                parts.append("(.{1,%d})" % (run * _KANA_PER_CHAR))
                lo, hi, run = lo + 1, hi + run * _KANA_PER_CHAR, 0
            if _is_kana(c):
                parts.append(re.escape(_kana_key(c)))
                lo, hi = lo + 1, hi + 1
        if run:
            parts.append("(.{1,%d})" % (run * _KANA_PER_CHAR))
            lo, hi = lo + 1, hi + run * _KANA_PER_CHAR
        shapes.append((re.compile("".join(parts)), lo, hi))
    size = len(key)
    best = [{} for _ in range(len(pairs) + 1)]  # best[i][at] = (cost, where word i began)
    best[0][0] = (0, None)
    for i, (s, r) in enumerate(pairs):
        rx, lo, hi = shapes[i]
        han = len(wordline.HAN.findall(s))
        hint = _hiragana(r)
        for at in sorted(best[i]):
            cost = best[i][at][0]
            for end in range(at + lo, min(size, at + hi) + 1):
                span = key[at:end]
                if not rx.fullmatch(span):
                    continue
                if not han:
                    extra = 0
                elif hint:
                    extra = _distance(span, hint)
                else:                           # no machine reading to go by:
                    extra = abs(len(span) - 2 * han) / 100.0   # two kana a character
                if end not in best[i + 1] or cost + extra < best[i + 1][end][0]:
                    best[i + 1][end] = (cost + extra, at)
    if size not in best[-1]:
        return pairs
    cuts, end = [], size
    for i in range(len(pairs), 0, -1):
        at = best[i][end][1]
        cuts.append((at, end))
        end = at
    cuts.reverse()
    return [(s, key[a:b] if wordline.HAN.search(s) else "")
            for (s, _r), (a, b) in zip(pairs, cuts)]


_TONE_MARKS = frozenset("\u0304\u0301\u030c\u0300")   # the four tone marks, combining


@functools.lru_cache(maxsize=None)
def _syllables():
    """Every toneless syllable pypinyin reads a character with, ü as ü."""
    from pypinyin import pinyin_dict
    out = set()
    for v in pinyin_dict.pinyin_dict.values():
        for p in v.split(","):
            bare = "".join(c for c in unicodedata.normalize("NFD", p) if c not in _TONE_MARKS)
            out.add(unicodedata.normalize("NFC", bare).lower())
    return frozenset(out)


def _pinyin_letters(reading):
    """A pinyin text as ([(key, text)], walls): a letter's key is the letter
    toneless and in lower case (ü as ü) and its text is as written, tone mark
    and capital and all; walls are the letter positions a syllable may not
    run across -- after a space, an apostrophe, a mark."""
    letters, walls, gap = [], set(), False
    clusters = []
    for c in unicodedata.normalize("NFD", reading or ""):
        if clusters and unicodedata.combining(c):
            clusters[-1] += c
        else:
            clusters.append(c)
    for cl in clusters:
        if cl[0].isalnum() and not wordline.HAN.search(cl[0]):
            if gap and letters:
                walls.add(len(letters))
            gap = False
            bare = "".join(c for c in cl if c not in _TONE_MARKS)
            letters.append((unicodedata.normalize("NFC", bare).lower(),
                            unicodedata.normalize("NFC", cl)))
        else:
            gap = True
    return letters, walls


def _elements(surface):
    """What a Chinese word is read with, in order: "syl" a syllable for a
    character, "er" for an 儿 that may be its own syllable or an r on the one
    before, ("lit", text) for a Latin word or a figure spelled as it stands."""
    out, run = [], ""
    for c in surface:
        if wordline.HAN.search(c):
            if run:
                out.append(("lit", run.lower()))
                run = ""
            out.append(("er", None) if c == "儿" and out else ("syl", None))
        elif c.isalnum():
            run += c
        elif run:
            out.append(("lit", run.lower()))
            run = ""
    if run:
        out.append(("lit", run.lower()))
    return out


def _word_cuts(elements, keys, walls, at, syllables):
    """Every way a word's elements can be read off keys from at: [(end, pieces)],
    a piece (start, end, kind)."""
    states = [(at, [])]
    for kind, lit in elements:
        nxt = []
        for pos, got in states:
            if kind == "lit":
                if "".join(keys[pos:pos + len(lit)]) == lit:
                    nxt.append((pos + len(lit), got + [(pos, pos + len(lit), "lit")]))
                continue
            if kind == "er" and got and pos < len(keys) and keys[pos] == "r" and pos not in walls:
                nxt.append((pos + 1, got + [(pos, pos + 1, "r")]))
            for end in range(pos + 1, min(len(keys), pos + 6) + 1):
                if end - 1 > pos and (end - 1) in walls:
                    break
                if "".join(keys[pos:end]) in syllables:
                    nxt.append((end, got + [(pos, end, "syl")]))
        states = nxt
        if not states:
            break
    return states


def _given_chinese(pairs, reading):
    letters, walls = _pinyin_letters(reading)
    keys = [k for k, _ in letters]
    syllables = _syllables()
    size = len(keys)
    best = [{} for _ in range(len(pairs) + 1)]  # best[i][at] = (cost, began, pieces)
    best[0][0] = (0, None, None)
    for i, (s, r) in enumerate(pairs):
        elements = _elements(s)
        hint = "".join(k for k, _ in _pinyin_letters(r)[0])
        for at in sorted(best[i]):
            cost = best[i][at][0]
            for end, pieces in _word_cuts(elements, keys, walls, at, syllables):
                said = "".join("".join(keys[a:b]) for a, b, kind in pieces if kind != "lit")
                extra = _distance(said, hint) if hint else 0
                if end not in best[i + 1] or cost + extra < best[i + 1][end][0]:
                    best[i + 1][end] = (cost + extra, at, pieces)
    if size not in best[-1]:
        return pairs
    out, end = [], size
    for i in range(len(pairs), 0, -1):
        _cost, at, pieces = best[i][end]
        s = pairs[i - 1][0]
        text = ""
        for a, b, kind in pieces:
            if kind == "lit":
                continue
            if kind == "syl" and text and keys[a] in ("a", "o", "e"):
                text += "'"
            text += "".join(t for _k, t in letters[a:b])
        out.append((s, text if wordline.HAN.search(s) else ""))
        end = at
    out.reverse()
    return out


# --- the public shape ------------------------------------------------------
def propose(text, lang, reading=""):
    """[(surface, reading)] for one chunk's text, or [] where nothing can be
    proposed.  Always rejoins the text when it answers at all.  `reading`,
    the chunk's own kana (or pinyin) where it has one, is laid over the words
    (above); it never changes where they are cut."""
    L = languages.get_or_default(lang)
    text = text or ""                           # sliced as given: wordline compares code points
    if not text.strip() or not L.words or not available(L.code):
        return []
    R = rules(L.code)
    try:
        with _LOCK:
            pairs = (_japanese(text, R) if R.get("analyzer") == "sudachipy"
                     else _chinese(text, R, not appmode.on() and tagger_available(L.code)))
    except Exception as e:                      # an analyzer's own failure is a
        sys.stderr.write("words: %s: %s\n" % (L.code, e))  # proposal not made
        return []
    if wordline.norm("".join(s for s, _ in pairs), L) != wordline.norm(text, L):
        return []
    if isinstance(reading, str) and reading.strip():
        try:
            pairs = (_given_japanese(pairs, reading) if R.get("analyzer") == "sudachipy"
                     else _given_chinese(pairs, reading))
        except Exception as e:                  # a reading that will not lay over
            sys.stderr.write("words: %s: the chunk's reading: %s\n" % (L.code, e))
    return pairs


def parsed(text, lang):
    """The words propose() divides `text` into, each with what the analyzer
    said of its pieces: [(surface, [(morpheme, part_of_speech,
    dictionary_form), ...])].  A part of speech is SudachiPy's six fields for
    Japanese, and for Chinese the one tag pkuseg gives the word (the PKU
    set), as a tuple of one.

    [] where the analyzer here names no parts of speech -- Chinese without
    its part-of-speech model (tagger_available) -- or can say nothing.
    lib/chunker.py cuts a sentence between these words, so a chunk never ends
    inside one."""
    L = languages.get_or_default(lang)
    text = text or ""
    if not text.strip() or not L.words or not tagger_available(L.code):
        return []
    R = rules(L.code)
    try:
        with _LOCK:
            if R.get("analyzer") == "sudachipy":
                got = [(w[0], w[3]) for w in _japanese_words(text, R)]
            else:
                got = [(w, [(w, (tag,), w)]) for w, tag in _chinese_words(text, R, True)]
    except Exception as e:                      # as in propose(): no answer
        sys.stderr.write("words: %s: %s\n" % (L.code, e))
        return []
    if wordline.norm("".join(w for w, _ in got), L) != wordline.norm(text, L):
        return []
    return got


def line(text, lang, reading=""):
    """The word line for one chunk's text, or "" where none is proposed."""
    pairs = propose(text, lang, reading)
    try:
        return wordline.render(pairs) if pairs else ""
    except wordline.WordsError:
        return ""


def lines_all(texts, lang):
    return [line(t, lang) for t in (texts or [])]


def fetch_models(code, say=print):
    """Download what `code`'s analyzer would otherwise fetch for itself the
    first time it is asked (lib/segmenter.py MODELS) -> True when every model
    is on disk afterwards.  The installers call this, so that no request of
    the server is ever the one that waits for forty megabytes.  The packages are
    asked, not available(): in the app mode that is False until the word model is
    here, the very thing this fetches (a0.8.3, TO-DO §4)."""
    if not (rules(code) and segmenter.installed(code)):
        say("no analyzer for %s in %s: pip install %s"
            % (code, sys.executable, segmenter.about(code).get("packages", "")))
        return False
    lacking = [m for m in segmenter.models(code) if not m["have"]]
    if not lacking:
        return True
    say("fetching for %s: %s" % (code, ", ".join("%s (%d MB)" % (m["what"], m["size_mb"])
                                                for m in lacking)))
    R = rules(code)
    try:
        with _LOCK:
            if R.get("analyzer") == "spacy_pkuseg":
                # the part-of-speech model too, where it is one of this Parseh's (never in the app)
                _pkuseg(R.get("model") or "spacy_ontonotes",
                        any(m["name"] == "postag" for m in segmenter.models(code)))
    except Exception as e:                      # the network, most likely
        say("could not fetch them: %s" % e)
        return False
    return all(m["have"] for m in segmenter.models(code))


def _cli(argv):
    if argv[:1] == ["--fetch"]:
        results = [fetch_models(c) for c in (argv[1:] or ["ja", "zh"])]
        return 0 if all(results) else 1
    if len(argv) < 2:
        print(__doc__.strip().split("\n\n")[0])
        print("\n  python3 lib/words.py <ja|zh> <text>")
        print("  python3 lib/words.py --fetch [ja zh]   download the models an analyzer needs")
        return 2
    code, text = argv[0], " ".join(argv[1:])
    if not available(code):
        print("no analyzer for %s in %s: pip install %s"
              % (code, sys.executable, segmenter.about(code).get("packages", "")))
        return 1
    print(line(text, code))
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli(sys.argv[1:]))
