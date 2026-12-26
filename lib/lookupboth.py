# SPDX-License-Identifier: GPL-3.0-or-later
"""BOTH LOOKUPS AT HAND, WHEREVER A LOOKUP ANSWERS (a0.8.7, the owner's order of 12-26).

A language's own dictionaries are read by one of two lookups (docs/lookup-by-language.md): the established one
(owndict's own reader) or the new one (lib/resolve.py).  A person chooses per language, in Settings, among three:
the established lookup, the new lookup, or both (prefs `dict_lookup:<code>`).

- WHERE AN ANSWER IS SHOWN to a person (a reader's or a player's word panel, the app's sheet, the Dictionary door,
  the Words door after an answer), "both" gives the other lookup's answer too, under its own name, where it
  differs; and whatever the choice, a page may ask what the OTHER lookup finds for the same text, on demand.
- WHERE ONE READING IS TAKEN (the glossing engine writing a gloss, the Words pack builder, a link's target),
  "both" is the language's default: resolve.new_lookup says so, and nothing here is in their way.

THE ONE PLACE in code that asks one lookup, the other or both: `answer`.  The other lookup is asked through
`asked`, an override held by this thread alone (resolve._ASKED), so a gloss written on another thread meanwhile
reads the choice exactly as it would have.  Nothing is stored.
"""

import contextlib
import os

import resolve

HERE = os.path.dirname(os.path.abspath(__file__))
WAYS = ("established", "new")
# what Settings calls them (lib/lookuppage.py, lib/appsettings.js)
NAMES = {"established": "the established lookup", "new": "the new lookup"}


# WHAT "THE SAME" MEANS: the same entries found, in the same order -- a lookup's trace (how it reached an entry: as
# written, a form, a lemma; the tags of the form) is never a different answer
def words_found(a):
    """A panel's answer (look_up's `words`): each word's place and the entries it found, its compounds' too."""
    return [(w.get("i"), w.get("word"), [h.get("entry", h.get("headword")) for h in w.get("hits") or ()],
             [(c.get("hit") or {}).get("entry") for c in w.get("compounds") or ()]) for w in a.get("words") or ()]


def entries_found(a):
    """The Dictionary door's answer: each dictionary's entries, its longer entries and the words beginning so."""
    return [(g.get("source"), [e.get("id") for e in g.get("entries") or ()],
             [str(u.get("id", u)) if isinstance(u, dict) else str(u) for u in g.get("units") or ()])
            for g in a.get("groups") or ()]


def _base(code):
    return (code or "").split("-")[0].split(".")[0]


def has_new(code):
    """Has the language any data for the new lookup (lib/lang/<code>.lookup.json)?  None: nothing to compare,
    and no page draws the control."""
    return os.path.isfile(os.path.join(HERE, "lang", "%s.lookup.json" % _base(code)))


@contextlib.contextmanager
def asked(code, which):
    """with lookupboth.asked("fa", "new"): this thread reads `code` by that lookup, whatever is chosen."""
    base = _base(code)
    codes = getattr(resolve._ASKED, "codes", None)
    if codes is None:
        codes = resolve._ASKED.codes = {}
    had, was = base in codes, codes.get(base)
    codes[base] = which == "new"
    try:
        yield
    finally:
        if had:
            codes[base] = was
        else:
            codes.pop(base, None)


@contextlib.contextmanager
def panel():
    """with lookupboth.panel(): a page's answer -- the translation dictionary's look-up of one word takes the lookup
    chosen (resolve.panel_new); outside it, that look-up stays as it always was (the engine, the builder)."""
    was = getattr(resolve._ASKED, "panel", False)
    resolve._ASKED.panel = True
    try:
        yield
    finally:
        resolve._ASKED.panel = was


def state(code, within=None):
    """What a page needs to draw the control: the choice, the default, the lookup an answer is given by now, the
    other one and their names; `has` false where the language has no new lookup to compare.  `within`: the answer's
    own frame (panel: a page's single word takes resolve.panel_new, whose default a row may hold back)."""
    import prefs
    base = _base(code)
    try:
        choice = prefs.lookup_choice(base)
    except Exception:           # noqa: BLE001
        choice = ""
    if within is not None:
        keep = getattr(resolve._ASKED, "read", False)
        with within():
            used = "new" if resolve.panel_new(base) else "established"
        resolve._ASKED.read = keep
    else:
        used = "new" if resolve.new_lookup(base) else "established"
    other = "established" if used == "new" else "new"
    return {"has": has_new(base), "choice": choice, "default": resolve.default_lookup(base),
            "used": used, "used_name": NAMES[used], "other": other, "other_name": NAMES[other]}


def answer(code, ask, run, part, found=words_found, within=None):
    """The answer `run()` gives as chosen, with `lookups` (state) and -- where the choice is "both" or the page
    asked {"lookup": "other"} -- `also`: the other lookup's `part` of it, {"lookup", "name", "same", <the part>}.
    `ask` may also be "established" or "new": the answer is then that lookup's alone (a test, a tool).
    `part(answer)` is a dict of what the lookup decides (a panel's `words`, the door's `groups` ...): it is what
    is what `also` carries; `found(part)` what is compared (words_found, entries_found).  A language with no new lookup data gets `lookups` and nothing else."""
    if within is not None:
        bare = run

        def run():
            with within():
                return bare()
    if ask in WAYS:
        with asked(code, ask):
            out = run()
        if isinstance(out, dict):
            out["lookups"] = dict(state(code, within), used=ask, used_name=NAMES[ask],
                                  other=WAYS[ask == "established"], other_name=NAMES[WAYS[ask == "established"]])
        return out
    resolve._ASKED.read = False
    out = run()
    read = bool(getattr(resolve._ASKED, "read", False))
    if not isinstance(out, dict):
        return out
    st = state(code, within)
    # A CONTROL THAT COULD ONLY SAY "THE SAME" IS NOT DRAWN (the coordinator's ruling of 12-26): `reads` says whether
    # this answer read the choice at all; where it did not, no control and nothing under "both"
    st["reads"] = read
    out["lookups"] = st
    if not st["has"] or not read or not (ask == "other" or st["choice"] == "both"):
        return out
    mine = part(out)
    if mine is None:                   # nothing the lookup decides in this answer (a question about what is here)
        return out
    with asked(code, st["other"]):
        theirs = part(run())
    same = found(theirs) == found(mine)
    out["also"] = dict({"lookup": st["other"], "name": st["other_name"], "same": same}, **({} if same else theirs))
    return out
