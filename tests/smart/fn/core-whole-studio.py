# SPDX-License-Identifier: GPL-3.0-or-later
"""The studio's documents, in every language.
(The old sweep's section, as it stood: tests/smart/whole.py.)"""
import glob
import os
import re

import whole as W
from fn import test
from whole import bad, check, FIX, fixture_books, load_studio, para_json_from_tex, ROOT, skip, STUDIO


def occurrence_drift(md, html):
    """Runs the page numbers differently from the way the store finds them.

    The hover palette addresses a run by (text, occurrence), so the moment the
    page's list and the source's list differ an edit lands on the wrong copy
    of the word.  Used on the example documents and on every starter."""
    import html as _html
    import store as _store
    _store._target_of(md)
    occs = {}
    for fa_t, occ in re.findall(r'data-fa="([^"]*)" data-occ="(\d+)"', html):
        occs.setdefault(_html.unescape(fa_t), []).append(int(occ))
    out = []
    for fa_t, lst in occs.items():
        hits = _store._run_matches(md, fa_t)
        if len(hits) != len(lst) or sorted(lst) != list(range(len(lst))):
            out.append("%s: page %s, source %d hits" % (fa_t, lst, len(hits)))
    return out


def test_studio():
    studio = load_studio()
    import htmlgen
    import texgen
    import mdparser
    import languages
    # The +New button opens on the target language's own starting document.
    # Every registry language must have one that parses, declares itself, and
    # is written in English prose -- and must use the marks its language
    # actually has, or the starter is the generic one wearing a name.
    import server as _srv
    for L in languages.LANGS.values():
        md = _srv.new_template(L.code)
        fm, blocks = mdparser.parse(md)
        check(fm.get("target") == L.code,
              "the %s starter declares target: %s" % (L.name, L.code), repr(fm.get("target")))
        check(fm.get("lang") == "en",
              "the %s starter is written in English prose" % L.name, repr(fm.get("lang")))
        doc = htmlgen.render_document(md)
        check(doc.get("target") == L.code, "the %s starter renders" % L.name)
        tex = texgen.generate(*mdparser.parse(md))
        check("exlex-target: %s" % L.code in tex,
              "the %s starter's .tex carries the target marker" % L.name)
        # what makes it that language's own, rather than one file with the
        # code swapped: a script the toolbox can recognise needs no mark, a
        # Latin one marks every run, Japanese carries its reading
        if L.chars:
            check('dir="%s"' % L.dir in doc["html"],
                  "the %s starter has a run in its own script" % L.name)
        else:
            check('class="fa' in doc["html"],
                  "the %s starter marks its runs by hand" % L.name)
        if L.reading:
            check("data-kana" in doc["html"] and "voce-kana" in doc["html"],
                  "the %s starter shows the reading" % L.name)
            # the gloss harvester is a path of its own, not the page's: a
            # lemma whose reading renders but does not survive harvesting
            # leaves the glossary and the flashcards without it.  Asked of
            # the starter because the example document that used to be
            # asked is gone, and the starter is per-language anyway
            check(any(g.get("kana") for g in htmlgen.glosses(md)),
                  "the %s starter's glosses carry the reading" % L.name)
        if L.vertical:
            check("tl-vertical" in doc["html"] and "\\tlvertical" in tex,
                  "the %s starter sets a block vertically" % L.name)
        # A marked run is addressed by (text, occurrence), and the starter is
        # the document a language is met in first, so its runs must number the
        # same on the page as in the source.  English is where this stops
        # being obvious: prose and target are one language there, so a run is
        # a run only because a bracket says so, and _run_matches has nothing
        # else to go on.
        try:
            drifted = occurrence_drift(md, doc["html"])
            check(not drifted, "the %s starter's runs number the same on the page "
                               "as in the source" % L.name, "; ".join(drifted)[:400])
        except Exception as e:
            bad("the %s starter's occurrence sync" % L.name, repr(e))

    # The prose language (`lang:`) and the target (`target:`) may be the same
    # language, and English is the first that is: a note written in English
    # about English asks texgen's prose table for its hyphenation and the
    # registry for the reading edition's, and two different pattern names
    # would break one word one way on screen and another in print
    # (docs/languages.md section 1, and the rule texgen states over
    # _HYPHEN_PROSE).  Every code both tables know must name the same set.
    # English is the one that could have drifted: its prose row was written
    # when nobody studied English here, and it is the only row of a registry
    # language that names its patterns instead of deferring to `tex.hyphen`.
    shared = [c for c in languages.CODES if c in texgen.HYPHEN_LANGS]
    drift = ["%s: the studio says %r, lib/languages.json says %r"
             % (c, texgen.hyphenation_for(c)[0], languages.get(c).tex.get("hyphen"))
             for c in shared
             if texgen.hyphenation_for(c)[0] != languages.get(c).tex.get("hyphen")]
    check(not drift, "the studio and the reading editions hyphenate alike (%s)"
          % ", ".join("%s %s" % (c, texgen.hyphenation_for(c)[0]) for c in shared),
          "; ".join(drift))

    # Every studio document the repository has: the examples in
    # exlex/examples/, which are whatever has been written -- the four that
    # shipped were the studio's Persian-for-Italians era and are gone, and the
    # languages they covered are met below through their fixture editions
    # instead -- and the regression fixture under tests/fixtures/studio/.  The
    # target expected of each is the one its own front matter declares, read
    # by mdparser, so what this proves is that the parser and both generators
    # agree, on whatever is actually on disk.
    # An example may be absent: it is prose somebody has to write, and there
    # are none just now.  The regression fixture may NOT be -- section 11 of
    # docs/languages.md pins it at 186/186, and a glob cannot tell a document
    # deleted from one not written yet.  So it is named here, once, and its
    # 186 check further down can be reached by nothing else.
    check(os.path.isfile(os.path.join(FIX, "studio", "persiano", "persiano.md")),
          "the studio regression fixture is on disk "
          "(tests/fixtures/studio/persiano/, section 11)")
    ex = os.path.join(STUDIO, "exlex", "examples")
    want = {}
    for path in sorted(glob.glob(os.path.join(ex, "*.md"))) \
            + sorted(glob.glob(os.path.join(FIX, "studio", "*", "*.md"))):
        fm, _ = mdparser.parse(open(path, encoding="utf-8").read())
        want[os.path.relpath(path, ROOT)] = fm.get("target") or ""
    if not glob.glob(os.path.join(ex, "*.md")):
        skip("no example document in exlex/examples/: the studio door is "
             "tried on the fixtures under tests/fixtures/studio/ and on the "
             "fixture editions")
    for name, code in want.items():
        base = os.path.basename(name)
        path = os.path.join(ROOT, name)
        md = open(path, encoding="utf-8").read()
        try:
            doc = htmlgen.render_document(md)
            check(doc.get("target") == code, "%s renders (target %s)" % (name, doc.get("target")))
            fm, blocks = mdparser.parse(md)
            tex = texgen.generate(fm, blocks)
            check("exlex-target: %s" % code in tex, "%s: the .tex carries the target marker" % name)
            if code == "ja":
                check("tl-vertical" in doc["html"] and "--tl-vh" in doc["html"], "%s: a vertical block" % name)
                check("data-kana" in doc["html"], "%s: kana marks" % name)
                check("voce-kana" in doc["html"], "%s: a lemma with a reading" % name)
                gl = htmlgen.glosses(md)
                check(any(g.get("kana") for g in gl), "%s: glosses carry kana" % name)
                check("\\tlvertical" in tex, "%s: the .tex has the vertical macro" % name)
            body = tex[tex.index("\\begin{document}"):]
            if code == "it":
                check('class="fa' in doc["html"] and 'dir="ltr"' in doc["html"], "%s: marked runs render LTR" % name)
                check("\\beginR" not in body, "%s: no RTL primitives in an LTR document's body" % name)
            if code == "ar":
                check('dir="rtl"' in doc["html"] and 'lang="ar"' in doc["html"], "%s: RTL Arabic runs" % name)
            # the hover palette addresses a run by (text, occurrence): the
            # occurrences the page numbers and the ones the store finds in
            # the source must be the same list, or an edit lands elsewhere
            try:
                bad_runs = occurrence_drift(md, doc["html"])
                check(not bad_runs, "%s: page occurrences match the store's" % name, "; ".join(bad_runs)[:500])
            except Exception as e:
                bad("%s: occurrence sync" % name, repr(e))
            if code == "fa" and base == "persiano.md":
                check('lang="fa"' in doc["html"] and ("\\pe{" in body or "\\pel{" in body)
                      and "exlex-target: fa rtl" in tex, "%s: Persian unchanged in kind" % name)
        except Exception as e:
            import traceback
            bad("%s renders" % name, traceback.format_exc()[-800:])
    # Every other registry language, through the same two renderers.  The
    # document is built from that language's fixture edition -- its own first
    # chunk, marked as a target run -- so no sample text of any language is
    # written into this file, and a language is covered here the moment it
    # has an edition, without an example document being written for it.
    import languages
    covered = set(want.values())
    for b in fixture_books():
        L = b.lang
        if L.code in covered:
            continue
        try:
            c = para_json_from_tex(b, 0)["ann"]["sentences"][0]["chunks"][0]
        except Exception as e:
            bad("%s: reading a chunk for the studio" % L.code, repr(e))
            continue
        md = "---\ntitle: %s fixture\ntarget: %s\n---\n\n[%s]{tl} = *%s*\n" % (
            L.name, L.code, c["fa"], c["en"].rstrip(".,"))
        try:
            doc = htmlgen.render_document(md)
            fm, blocks = mdparser.parse(md)
            tex = texgen.generate(fm, blocks)
            check(doc.get("target") == L.code and "exlex-target: %s" % L.code in tex,
                  "a document in %s renders and carries its target" % L.name)
            check('class="fa' in doc["html"] and 'lang="%s"' % L.code in doc["html"]
                  and 'dir="%s"' % L.dir in doc["html"],
                  "%s: the marked run carries lang and dir" % L.name)
            body = tex[tex.index("\\begin{document}"):]
            check(("\\beginR" in body) == L.rtl,
                  "%s: RTL primitives only in an RTL document's body" % L.name)
        except Exception:
            import traceback
            bad("a document in %s renders" % L.name, traceback.format_exc()[-800:])
    # the library ships empty as well: the studio is proved on the examples
    # above, and on whatever documents happen to be filed
    docs = studio.store.list_docs()
    if docs:
        check(all(d.get("target") for d in docs), "library documents carry a target (%s)"
              % ", ".join("%s:%s" % (d["id"], d.get("target")) for d in docs))
    else:
        skip("the library is empty: the studio is tried on the documents "
             "under exlex/examples/ and tests/fixtures/studio/ alone")
    for d in docs:
        folder = os.path.basename(os.path.dirname(str(studio.store._doc_dir(d["id"]))))
        import languages
        check(languages.by_folder(folder) is not None and languages.by_folder(folder).code == d.get("target"),
              "%s sits under library/%s" % (d["id"], folder))
    css = studio.languages.css() if hasattr(studio, "languages") else None
    check(css is None or "--tl-font-ja" in css, "the studio can serve langs.css")


@test("the studio's documents, in every language")
def _(t):
    W.use(t)
    test_studio()
