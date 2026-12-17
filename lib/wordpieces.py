# SPDX-License-Identifier: GPL-3.0-or-later
"""A compound in the sentence of another word's card, as the study page draws it (a0.8.4, the Words alignment brief's
D4-D5, the pages' side; docs/words.md "A compound in a sentence").

The builder writes, per sentence, the table `compound` (sent, key, nth, at, len: a row per piece) and, in a help that
is a compound, `pieces` [[at, len], ...].  The page finds a word as lib/wordgen.py help_of finds a harder word: by
what is written, the side of the word asked it stands on ("before" / "after"), and which occurrence of it on that side
("nth"), so that neither offsets nor the renderer's spacing have to agree.  This module turns the pack's offsets into
that:

- helps(s, pieces): the sentence's helps for the page, a compound's with every piece:
  [{"key", "word", "gloss", "side", "nth", "pieces": [{"word", "side", "nth"}, ...]}] -- "word"/"side"/"nth" the
  first piece (what the page marked before), "pieces" every piece, the first included, only for a compound.  A help
  one of whose pieces is the word asked, or overlaps it, is left out, as help_of leaves out a word that does.
- compounds(pack, s, pieces): the compounds standing in the sentence other than the card's own word, for the tap
  after the answer: [{"key", "pieces": [{"word", "side", "nth"}, ...]}].  A pack without the table (built before
  a0.8.4) gives [] and the pieces open as words of their own, as before.

wordgen's exercise (wordgen.py, not this lane's file) calls these in place of help_of where the pack has them:
    ex["help"] = wordpieces.page_helps(wordpieces.helps(s, pieces))
    ex["compounds"] = wordpieces.compounds(pack, s, pieces)
"""
import json


def _side(s, at, ln, own):
    """(side, nth) of the text src[at:at+ln] as the page counts it, or None where it touches the word asked (its
    first piece or whole, s["at"]/s["len"], or any of `own`, the card's pieces)."""
    src = s["src"]
    for a, n in [(s["at"], s["len"])] + [tuple(p) for p in own or ()]:
        if at < a + n and at + ln > a:
            return None
    word = src[at:at + ln]
    end = s["at"] + s["len"]
    # EVERY PIECE OF THE WORD ASKED IS LEFT OUT OF THE COUNT (a0.8.5), as the page leaves it out: a blank has no text,
    # and a word in colour is not a word of the sentence there.  Counted with it, «etti» of «içine … etti» (the
    # card's own second piece, a blank) made dans etmek's «etti» the second one after the gap, and the page, which
    # sees one, found none
    gone = sorted([tuple(p) for p in own or ()])

    def seen(lo, hi):
        out, k = [], lo
        for a, n in gone:
            if a + n <= k or a >= hi:
                continue
            out.append(src[k:max(k, a)])
            k = max(k, a + n)
        out.append(src[k:hi])
        return "".join(out)
    if at + ln <= s["at"]:
        return "before", seen(0, at).count(word)
    if at >= end:
        return "after", seen(end, at).count(word)
    return None


def _piece(s, at, ln, own):
    got = _side(s, at, ln, own)
    if got is None:
        return None
    word = s["src"][at:at + ln]
    if not word.strip():
        return None
    return {"word": word, "side": got[0], "nth": got[1]}


def helps(s, pieces=()):
    """The sentence's helps for the page (module docstring).  `pieces`: the card's own word's pieces [(at, len)]."""
    try:
        hs = json.loads(s.get("help") or "[]")
    except ValueError:
        return []
    out = []
    for h in hs:
        if not h.get("gloss"):
            continue
        first = _piece(s, h["at"], h["len"], pieces)
        if first is None:
            continue
        row = {"key": h["key"], "word": first["word"], "gloss": h["gloss"], "side": first["side"], "nth": first["nth"]}
        if h.get("pieces"):
            ps = [_piece(s, a, n, pieces) for a, n in h["pieces"]]
            if any(p is None for p in ps):
                continue                  # a piece of it is the word asked: never shown, as a word that overlaps it
            row["pieces"] = ps
            # the first piece is what `word` names (where the pieces stand together, at/len is the whole: the page
            # marks each piece, so it names the first)
            row.update(word=ps[0]["word"], side=ps[0]["side"], nth=ps[0]["nth"])
        out.append(row)
    return out


def page_helps(hs):
    """What the exercise sends the page: a one-word help's key stays on the server (help_keys), as before; a compound's
    goes as `compound`, since after the answer a tap on any of its pieces opens its entry by that key (D5)."""
    return [dict({k: h[k] for k in ("word", "gloss", "side", "nth")},
                 **({"pieces": h["pieces"], "compound": h["key"]} if h.get("pieces") else {})) for h in hs]


def has_table(pack):
    try:
        return bool(pack.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'compound'").fetchone())
    except Exception:                                          # noqa: BLE001
        return False


def compounds(pack, s, pieces=()):
    """The compounds standing in the sentence, the card's own word left out (module docstring)."""
    if not s.get("id") or not has_table(pack):
        return []
    rows = pack.execute("SELECT key, nth, at, len FROM compound WHERE sent = ? ORDER BY key, nth, at",
                        (s["id"],)).fetchall()
    found = {}
    for key, nth, at, ln in rows:
        if key == s.get("key"):
            continue
        found.setdefault((key, nth), []).append((at, ln))
    out, placed = [], {}
    for (key, _nth), spans in sorted(found.items(), key=lambda kv: (kv[0][1], min(a for a, _n in kv[1]))):
        spans = sorted(spans)
        # THE SAME COMPOUND TWICE (a0.8.5): a pack of a0.8.4 writes the second place's rows at the first place's
        # offsets (nth 1 at nth 0's at/len), and the page found one group twice.  A group that repeats one already
        # placed is moved to the next place its pieces' words are written, each after its own piece's last place.
        prev = placed.get(key)
        if prev and spans in prev:
            last, moved = prev[-1], []
            for i, (a, n) in enumerate(spans):
                at = s["src"].find(s["src"][a:a + n], (last[i][0] + last[i][1]) if i < len(last) else a + n)
                if at < 0 or (moved and at < moved[-1][0] + moved[-1][1]):
                    moved = None
                    break
                moved.append((at, n))
            if not moved:
                continue
            spans = moved
        placed.setdefault(key, []).append(spans)
        ps = [_piece(s, a, n, pieces) for a, n in spans]
        if any(p is None for p in ps):
            continue                      # it overlaps the word asked: never offered (the builder keeps none such)
        out.append((spans[0][0], {"key": key, "pieces": ps}))
    return [x for _a, x in sorted(out, key=lambda t: t[0])]
