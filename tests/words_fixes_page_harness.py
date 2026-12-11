#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The tree tests/words_fixes_page.mjs drives (a0.8.3, the page's side of the Words evaluation's fixes):
tests/words_f_harness.py's tree -- the real hub, the Spanish pack of tests/words_f_fixture.py with its pictograms --
and in that pack two words more: `tilo` ("lime tree", level 3), whose one sentence is an example of its Wiktionary
entry: the credit line of such a sentence names the entry, which is the missing word (fixes.md 18 `source-note`);
and `hablar` ("to speak", level 3), with 125 forms, whose typed word card accepts more answers than the judge door
took before the marker's bound; and `rizo` and `lumo`, two other words of mama's meaning (the other words that fit
a typed gap).

    python3 tests/words_fixes_page_harness.py build <tmp>
    python3 tests/words_fixes_page_harness.py serve <tmp> <port>

Never touches the checkout's words/, corpus/, dict/, books/, videos/ or config/ (words_harness.point)."""
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests"))
import words_f_harness                                       # noqa: E402
import words_harness                                         # noqa: E402

TILO = "tilo"
# a word of 125 forms besides its headword (a verb's, as a real pack lists them): its "Type the word" card accepts all
# of them (fixes.md 12 (A)), more than the 50 the judge door took until the marker's bound (wordgen.JUDGE_MAX_*)
HABLAR = "hablar"
HABLAR_FORMS = tuple(pre + "habl" + end for pre in ("", "re", "des", "co", "pre") for end in (
    "o", "as", "a", "amos", "áis", "an", "é", "aste", "ó", "asteis", "aron", "aba", "abas", "ábamos", "abais", "aban",
    "aré", "arás", "ará", "aremos", "aréis", "arán", "aría", "arías", "aríamos"))


# mama's synonyms (words_f_fixture's word 1, "meaning 1"): the pack's `syn` joins them to it
OTHERS = (("rizo", 390), ("lumo", 395))


def build(tmp):
    words_f_harness.build(tmp)
    import wordpack
    import words_f_fixture
    from words_fixture import S, W, make
    words = words_f_fixture.spanish_words() + [
        W(TILO, 370, [("lime tree", "lime tree", 1)], pos="noun", gloss="lime tree", level=3, sents=[
            S("El tilo da sombra en verano.", "The lime tree gives shade in summer.", TILO, "lime tree", "lime tree",
              source=2, ref="wiktionary:%s:0:0" % TILO,
              origin={"source": "wiktionary", "licence": "CC BY-SA 4.0", "entry": TILO, "ref": ""})]),
        W(HABLAR, 380, [("speak", "to speak", 1)], pos="verb", gloss="to speak", level=3,
          forms=(HABLAR,) + HABLAR_FORMS)] + [
        # the owner's answers of 2026-12-11, workstream B: two other words of mama's meaning, beginning with other
        # letters than its hint's, offered after its typed gap (no sentence of their own: never a gap themselves)
        W(w, rank, [("meaning 1", "meaning 1", 2)], pos="noun", gloss="meaning 1", level=3, forms=(w, w + "s"))
        for w, rank in OTHERS]
    path = wordpack.path_for("es", "en")
    import os
    os.remove(path)
    c = make(path, "es", "en", words,
             bands=[{"level": lv, "words": 12 + 4 * (lv == 3), "usable": 12 + 4 * (lv == 3), "ready": True}
                    for lv in (1, 2, 3)])
    c.executemany("INSERT INTO syn VALUES (?,?)", [(a, b) for w, _r in OTHERS for a, b in (("mama", w), (w, "mama"))])
    import json
    c.execute("INSERT OR REPLACE INTO meta VALUES ('shelf', ?)", (json.dumps({"video:v1": "Mi vídeo"}),))
    c.execute("INSERT OR REPLACE INTO meta VALUES ('rules', ?)", (str(wordpack.PACK_RULES),))
    c.commit()
    c.close()


if __name__ == "__main__":
    what, tmp = sys.argv[1], Path(sys.argv[2])
    if what == "build":
        words_harness.point(tmp)
        build(tmp)
    else:
        words_f_harness.shelf(tmp)
        words_harness.serve_it(tmp, int(sys.argv[3]))
