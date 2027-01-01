# SPDX-License-Identifier: GPL-3.0-or-later
"""The licences page, /licences/: what Parseh is under, and what it carries
and fetches of other people's work under theirs.

The GPL asks a program with an interactive interface to show "Appropriate
Legal Notices" -- the copyright, that there is no warranty, the licence and
how to read it (GPL-3.0, section 0).  This page is where the toolbox shows
them, linked from the foot of the hub in both of its layouts.  It carries
both layouts itself, the way the hub does (docs/mobile.md): one column that
reads on a phone, and nothing on it that edits.

WHAT IT LISTS IS NAMED ONCE.  The licences of what the reading help
downloads are read from the downloaders themselves (getdict, getcorpus,
the translators of lib/translators.py, getsyn, and decomposition's PACKS), which also write them into the
file each builds -- so this page cannot say one thing while the file says
another.  The fonts are FONTS below, which tests/smart/fn/install-licences.py holds to
what lib/fonts/ holds, to its README and to OFL.txt.
"""
import html
import json
import os
import sys

LIB = os.path.dirname(os.path.realpath(__file__))
ROOT = os.path.dirname(LIB)
if LIB not in sys.path:
    sys.path.insert(0, LIB)
import mobile                                                  # noqa: E402
import author                                                  # noqa: E402

# Parseh's own licence, as SPDX names it (every source file's header says the
# same), and the file with its text, at the top of the checkout
LICENCE = "GPL-3.0-or-later"
LICENCE_FILE = os.path.join(ROOT, "LICENSE")

# The fonts in lib/fonts/: (family, version, the copyright notice exactly as
# the font carries it, its files, where it comes from).  All under the SIL Open
# Font License 1.1, whose text is lib/fonts/OFL.txt; each file also carries its
# notice and the licence's name in its own name table, so a face packed into
# an Anki deck goes with its licence.
FONTS = (
    ("Noto Naskh Arabic", "2.004",
     "Copyright 2019-2020 Google LLC. All Rights Reserved.",
     ("NotoNaskhArabic-Regular.ttf", "NotoNaskhArabic-Bold.ttf", "NotoNaskhArabic.woff2"),
     "https://notofonts.github.io"),
    ("Noto Nastaliq Urdu", "20.0d1e3",
     "Copyright 2014 Google Inc. All Rights Reserved.",
     ("NotoNastaliqUrdu-Regular.ttf", "NotoNastaliqUrdu.woff2"),
     "https://notofonts.github.io"),
    # nine words of Parseh's own pages drawn from Noto Nastaliq Urdu (lib/nastaliqwords.py): its glyphs, its licence
    ("Parseh Nastaliq Words", "20.0d1e3",
     "Copyright 2014 Google Inc. All Rights Reserved. Words drawn from it by Parseh (lib/nastaliqwords.py).",
     ("ParsehNastaliqWords.woff2",),
     "https://notofonts.github.io"),
    ("Noto Serif Devanagari", "2.001",
     "Copyright 2019 Google Inc. All Rights Reserved.",
     ("NotoSerifDevanagari-Regular.ttf", "NotoSerifDevanagari-Bold.ttf",
      "NotoSerifDevanagari.woff2"),
     "https://notofonts.github.io"),
    ("Vazirmatn", "33.003",
     "Copyright 2015 The Vazirmatn Project Authors (https://github.com/rastikerdar/vazirmatn)",
     ("Vazirmatn-Regular.ttf", "Vazirmatn-Bold.ttf", "Vazirmatn.woff2"),
     "https://github.com/rastikerdar/vazirmatn"),
)
# THE FACES THE STUDIO AND THE GUIDE ARE SET IN, which now travel with Parseh
# rather than being copied out of a TeX installation (TO-DO §2.23: on a
# machine without TeX the compile used to drop them, and the seven tracked
# files vanished from the compiled guide).  They are under the GUST Font
# License, whose text is lib/fonts/GUST-FONT-LICENSE.txt -- one text for the
# whole family rather than a copyright line per font, which is why they are a
# tuple of their own and not part of FONTS above.
GUST_FONTS = (
    ("TeX Gyre Pagella", "2.501",
     "\u00a9 B. Jackowski, J. M. Nowacki and the TeX users groups (GUST)",
     ("texgyrepagella-regular.otf", "texgyrepagella-bold.otf",
      "texgyrepagella-italic.otf", "texgyrepagella-bolditalic.otf"),
     "https://www.gust.org.pl/projects/e-foundry/tex-gyre"),
    ("TeX Gyre Heros", "2.004",
     "\u00a9 B. Jackowski, J. M. Nowacki and the TeX users groups (GUST)",
     ("texgyreheros-regular.otf", "texgyreheros-bold.otf", "texgyreheros-italic.otf"),
     "https://www.gust.org.pl/projects/e-foundry/tex-gyre"),
    ("TeX Gyre Chorus", "2.003",
     "\u00a9 B. Jackowski, J. M. Nowacki and the TeX users groups (GUST)",
     ("texgyrechorus-mediumitalic.otf",),
     "https://www.gust.org.pl/projects/e-foundry/tex-gyre"),
)
# the licence files that travel beside the fonts, served from the same folder
FONT_LICENCE_FILES = ("OFL.txt", "GUST-FONT-LICENSE.txt")

# Where each licence can be read.  A local copy where the toolbox has one; the
# licence's own page otherwise.  A downloader that starts naming a licence
# not here fails tests/smart/fn/install-licences.py, rather than drawing it with no link.
LICENCE_URLS = {
    "GPL-3.0-or-later": "/licences/LICENSE",
    "OFL-1.1": "/lib/fonts/OFL.txt",
    "GUST": "/lib/fonts/GUST-FONT-LICENSE.txt",
    "Apache-2.0": "/lib/mathjax/LICENSE",
    "LPPL-1.3": "https://www.latex-project.org/lppl/",
    "MIT": "https://opensource.org/license/mit",
    "CC BY-SA 4.0": "https://creativecommons.org/licenses/by-sa/4.0/",
    "CC-BY-4.0": "https://creativecommons.org/licenses/by/4.0/",
    "CC-BY-NC-SA-4.0": "https://creativecommons.org/licenses/by-nc-sa/4.0/",
    # a translator's model for non-commercial use only (lib/getnllb.py)
    "CC-BY-NC-4.0": "https://creativecommons.org/licenses/by-nc/4.0/",
    "CC BY-SA 3.0": "https://creativecommons.org/licenses/by-sa/3.0/",
    "CC BY 2.0 FR": "https://creativecommons.org/licenses/by/2.0/fr/deed.en",
    "MPL 2.0": "https://www.mozilla.org/MPL/2.0/",
    "WordNet": "https://wordnet.princeton.edu/license-and-commercial-use",
    "LGPL-3.0-or-later": "https://www.gnu.org/licenses/lgpl-3.0.html",
    "GPL-2.0": "https://www.gnu.org/licenses/old-licenses/gpl-2.0.html",
    # PyAV, which speech to text's program carries (lib/getstt.py)
    "BSD-3-Clause": "https://opensource.org/license/bsd-3-clause",
    # the ARASAAC pictograms (lib/getarasaac.py): the deed ARASAAC's own terms page links
    "CC BY-NC-SA 4.0": "https://creativecommons.org/licenses/by-nc-sa/4.0/",
    # the collections from outside Tatoeba (lib/outside/, the Words door)
    "CC0": "https://creativecommons.org/publicdomain/zero/1.0/",
    "CC BY 3.0": "https://creativecommons.org/licenses/by/3.0/",
    "CC BY 4.0": "https://creativecommons.org/licenses/by/4.0/",
    # Unicode's Unihan table (lib/lang/zh.unihan.json)
    "Unicode-3.0": "https://www.unicode.org/license.txt",
}


def esc(s):
    return html.escape(str(s), quote=True)


def licence_link(name, key=None):
    """A licence's name, linked to where it can be read."""
    url = LICENCE_URLS.get(key or name)
    if not url:
        return esc(name)
    ext = "" if url.startswith("/") else ' rel="noopener" target="_blank"'
    return '<a href="%s"%s>%s</a>' % (esc(url), ext, esc(name))


def licence_links(text):
    """licence_link for a text that may name more than one licence ("CC-BY-4.0 or Apache-2.0, by model", OPUS-MT's):
    each licence named in it linked, so that no translator's licence is plain text beside another's link."""
    if text in LICENCE_URLS:
        return licence_link(text)
    names = sorted((n for n in LICENCE_URLS if n in text), key=len, reverse=True)
    # only where it names two or more ("… or …"): one licence with words of its own around it stays as it was
    if len(names) < 2:
        return licence_link(text)
    import re
    parts = re.split("(%s)" % "|".join(re.escape(n) for n in names), text)
    return "".join(licence_link(x) if x in LICENCE_URLS else esc(x) for x in parts)


def work(title, what, who, licence):
    """One work: its name, what it is to Parseh, whose it is, its licence --
    `licence` already HTML."""
    return ('<section class="work">\n  <h3>%s</h3>\n  <p class="what">%s</p>\n'
            '%s  <p class="lic">%s</p>\n</section>\n'
            % (esc(title), what, ('  <p class="who">%s</p>\n' % who) if who else "", licence))


def carried():
    """What travels in the repository that is not Parseh's own work."""
    out = []
    for family, version, notice, files, home in FONTS:
        out.append(work(
            "%s %s" % (family, version),
            "A font, in <code>lib/fonts/</code>: %s. From <a href=\"%s\" rel=\"noopener\" "
            "target=\"_blank\">%s</a>." % (", ".join("<code>%s</code>" % esc(f) for f in files),
                                           esc(home), esc(home.split("//", 1)[1])),
            esc(notice),
            "SIL Open Font License 1.1 &mdash; " + licence_link("its text, and every font's notice",
                                                               "OFL-1.1")))
    out.append(work(
        "TeX Gyre Pagella, TeX Gyre Heros and TeX Gyre Chorus",
        "The fonts the studio&rsquo;s and the guide&rsquo;s pages are set in, in "
        "<code>lib/fonts/</code>: %s. They travel with Parseh, so a machine with no TeX "
        "installation still has them; the studio copies them into its own static folder "
        "when it starts, and the guide&rsquo;s build into its site, with their licence "
        "beside them. (Chorus is the odd one out: no document is set in it, only the name "
        "Parseh, in the bar of every page of Parseh and in the hub&rsquo;s title, as on "
        "the website.) From "
        "<a href=\"https://www.gust.org.pl/projects/e-foundry/tex-gyre\" "
        "rel=\"noopener\" target=\"_blank\">gust.org.pl</a>."
        % ", ".join("<code>%s</code>" % esc(f) for fam in GUST_FONTS for f in fam[3]),
        "&copy; B. Jackowski, J. M. Nowacki and the TeX users groups (GUST)",
        "GUST Font License &mdash; the LaTeX Project Public License 1.3c or later, with a "
        "request to rename a modified font; " + licence_link("its text", "GUST")))
    out.append(work(
        "MathJax 3.2.2",
        "What draws a formula, in <code>lib/mathjax/</code>.",
        "&copy; The MathJax Consortium",
        "Apache License 2.0 &mdash; " + licence_link("its text", "Apache-2.0")))
    out.append(work(
        "Italian hyphenation patterns",
        "<code>hyph-it.tex</code>, from the hyph-utf8 project: where the studio&rsquo;s "
        "PDFs may break an Italian word.",
        "&copy; 2008&ndash;2011 Claudio Beccari",
        "The LaTeX Project Public License 1.3 or later, or the MIT licence, whichever "
        "you choose (the file&rsquo;s own header says so, and carries the MIT text): "
        + licence_link("LPPL", "LPPL-1.3") + ", " + licence_link("MIT")))
    out.append(work(
        "Hazm's list of informal Persian words",
        "Pairs of a spoken Persian word and its formal word, from Hazm&rsquo;s <code>iwords.dat</code>, and the "
        "spoken stems of verbs, from its <code>iverbs.dat</code>, checked one by one and written in Parseh&rsquo;s own "
        "format in <code>lib/lang/fa.spoken.words.tsv</code> and <code>lib/lang/fa.spoken.verbs.tsv</code> "
        "(the rows whose last column says <code>hazm</code>): they let the dictionary panel read a spoken word "
        "back to the formal word it is. From <a href=\"https://github.com/roshan-research/hazm\" "
        "rel=\"noopener\" target=\"_blank\">github.com/roshan-research/hazm</a>.",
        "&copy; 2013 Alireza Nourian",
        "MIT licence &mdash; its text, with the copyright line, is <code>lib/lang/fa.spoken.HAZM-LICENSE.txt</code>, "
        "beside the table: " + licence_link("MIT")))
    out.append(work(
        "OpenCC's table of traditional and simplified Chinese characters",
        "Each traditional character and its simplified form, from OpenCC&rsquo;s <code>TSCharacters.txt</code> "
        "(release ver.1.4.2), in <code>lib/lang/zh.simplified.json</code>: a sentence in traditional characters is cut "
        "and read through its simplified twin, so its words and their pinyin are those of the same sentence written "
        "simplified, and it is still shown as written. Changed by Parseh: turned into JSON, each row&rsquo;s first "
        "candidate only. From <a href=\"https://github.com/BYVoid/OpenCC\" rel=\"noopener\" "
        "target=\"_blank\">github.com/BYVoid/OpenCC</a>.",
        "&copy; Carbo Kuo (BYVoid) and the OpenCC contributors",
        "Apache License 2.0 &mdash; its text is <code>lib/lang/zh.simplified.OPENCC-LICENSE.txt</code>, beside the "
        "table: " + licence_link("its text", "Apache-2.0")))
    out.append(work(
        "Unicode's Unihan table of traditional and simplified Chinese characters",
        "Each Chinese character&rsquo;s counterparts in the other script, from the Unihan database&rsquo;s "
        "<code>Unihan_Variants.txt</code> (Unicode 18.0.0, the fields kSimplifiedVariant and kTraditionalVariant), "
        "in <code>lib/lang/zh.unihan.json</code>: a Chinese word no dictionary holds as written is looked for in "
        "the other script, and the dictionary decides which spelling exists; nothing is shown in a spelling the text "
        "did not write. Changed by Parseh: the two fields only, as JSON "
        "(made by <code>lib/unihantable.py</code>). From <a href=\"https://www.unicode.org/charts/unihan.html\" "
        "rel=\"noopener\" target=\"_blank\">unicode.org</a>.",
        "&copy; 1991&ndash;2026 Unicode, Inc.",
        "Unicode License v3 &mdash; its text is <code>lib/lang/zh.unihan.UNICODE-LICENSE.txt</code>, beside the "
        "table: " + licence_link("its text", "Unicode-3.0")))
    out.append(work(
        "The Swadesh list of basic concepts",
        "The 207 meanings of Wiktionary&rsquo;s <a href=\"https://en.wiktionary.org/wiki/Appendix:English_Swadesh_list\" "
        "rel=\"noopener\" target=\"_blank\">Appendix:English Swadesh list</a>, with their English words, in "
        "<code>lib/lang/en.concepts.json</code>: the Words door checks which of them the first levels of a practice "
        "pack have no word for.",
        "Wiktionary&rsquo;s contributors",
        "Creative Commons Attribution-ShareAlike 4.0: " + licence_link("CC BY-SA 4.0")))
    out.append(work(
        "The written entries' example sentences",
        "In <code>data/written/</code>: meanings in English of Persian, Arabic, Turkish, Hindi and Japanese words, "
        "phrases and compound verbs, written for %s by an AI model (Claude Sonnet) and checked by a second (Claude "
        "Opus); not a published dictionary. The entries are %s&rsquo;s own, under its licence and "
        "under CC BY-SA 4.0 as well. Each quotes one "
        "example sentence, with its translation, from a collection of human translations, named in the entry and "
        "kept under that collection&rsquo;s licence. The Dictionary door, the readers&rsquo; dictionary panel and "
        "Vocabulary list show them as written entries, never as a dictionary&rsquo;s."
        % (mobile.APP_NAME, mobile.APP_NAME),
        "CoVoST 2 (Common Voice&rsquo;s contributors), Mizan (Kashefi, 2018), Tatoeba&rsquo;s contributors, Global "
        "Voices, African Storybook, StoryWeaver",
        licence_link("CC0") + " (CoVoST 2), " + licence_link("CC BY 4.0") + " (Mizan, StoryWeaver), "
        + licence_link("CC BY 2.0 FR") + " (Tatoeba), " + licence_link("CC BY 3.0")
        + " (Global Voices, African Storybook)"))
    out.append(work(
        "Excerpts in the tests' data",
        "In <code>tests/fixtures/</code>, beside the texts written for the tests: conjugation "
        "rows cut from Wiktionary, and sentences from Tatoeba with their machine translations. "
        "<code>tests/fixtures/README.md</code> says where every text there comes from.",
        "Wiktionary&rsquo;s contributors, Tatoeba&rsquo;s contributors",
        licence_link("CC BY-SA 4.0") + " (Wiktionary), " + licence_link("CC BY 2.0 FR")
        + " (Tatoeba)"))
    return "".join(out)


def speech_credits():
    """Whose work speech to text is: {"speech:runtime": (whose, the licences as
    HTML), "speech:<model>": ...} for the program and for each catalogue
    model.  Read from lib/getstt.py's constants, so the licence beside a part
    on its page is the one named on the Licences page.

    THE PROGRAM CARRIES SEVERAL LICENCES, and each is said with what carries
    it: faster-whisper, CTranslate2 and onnxruntime are MIT, PyAV is
    BSD-3-Clause, and the FFmpeg libraries inside PyAV's wheels report
    LGPL-3.0-or-later while the codec libraries beside them keep their own;
    the other packages of the list, and the Intel MKL and oneDNN in
    CTranslate2's Linux wheel, are said in one sentence (getstt.RUNTIME_REST).
    None of it is in Parseh's folder: a person's own press of a button fetches
    it from PyPI, under a hash Parseh ships."""
    import getstt
    also = ["%s (%s)" % (licence_link(lic), esc(what)) for what, lic in getstt.RUNTIME_LICENCES]
    licence = (licence_link(getstt.LICENCE) + ", " + (", ".join(also[:-1]) + " and " if len(also) > 1 else "")
               + also[-1] + "; the codecs inside those libraries keep their own; "
               + esc(getstt.RUNTIME_REST))
    out = {"speech:runtime": (esc(getstt.SOURCE), licence)}
    for model in getstt.MODELS:
        info = getstt.MODEL_INFO[model]
        source = info.get('source', getstt.MODEL_SOURCE)
        model_licence = info.get('licence', getstt.MODEL_LICENCE)
        package = getstt.MODEL_PINS.get(model, {})
        package_source = package.get('repo')
        package_licence = info.get('package_licence') or model_licence
        attribution = esc(source)
        if package_source and package_source != source:
            attribution += ' (CTranslate2 package: %s)' % esc(package_source)
        licence = licence_link(model_licence)
        if package_licence != model_licence:
            licence += ' (source); %s (CTranslate2 package)' % licence_link(package_licence)
        out["speech:" + model] = (attribution, licence)
    for code, pin in getstt.ALIGN_PINS.items():
        out["speech:align-" + code] = (
            esc("Parseh %s CTC alignment network" % code), licence_link(pin["licence"]))
    return out


def arasaac_credits():
    """Whose work the pictograms are: {"arasaac": (whose, the licence as HTML)}.  Read from
    lib/getarasaac.py's constants, so the credit beside the pictograms on their page, in the
    folder (LICENSE-ARASAAC.txt) and here is the same words.

    THE LICENCE IS SAID WITH ITS TERMS, because it is the one licence here that asks something
    of what a person makes with the files: a credit wherever they are used, nothing sold, and
    the same licence for what is shared."""
    import getarasaac
    return {"arasaac": (esc(getarasaac.CREDIT),
                        licence_link(getarasaac.LICENCE) + " &mdash; free for non-profit use, with a credit "
                        "wherever the pictograms are used, never for commercial use, and what is made with "
                        "them shared on the same licence; <a href=\"%s\" rel=\"noopener\" target=\"_blank\">"
                        "ARASAAC&rsquo;s terms of use</a>" % esc(getarasaac.TERMS))}


def words_credits():
    """Whose work an exercise of the Words door is made of (a0.8.0): {"words": (whose, the licences as HTML)}.
    The door ships nothing and distributes nothing by itself; each source is the download it came in, under
    that download's licence, and each exercise's ⓘ names the one it was made from."""
    import getarasaac
    import getcorpus
    import getdict
    import getsyn
    who = ("Tatoeba&rsquo;s contributors, named with each sentence&rsquo;s number; Wiktionary&rsquo;s contributors, "
           "named by the entry; %s; %s; and you, or the authors of your books and videos"
           % (esc(getsyn.SOURCE), esc(getarasaac.SOURCE)))
    lic = "; ".join((licence_link(getcorpus.LICENCE) + " (Tatoeba)",
                     licence_link(getdict.LICENCE) + " (Wiktionary&rsquo;s examples and topic labels)",
                     licence_link(getsyn.LICENCE, "WordNet") + " (WordNet&rsquo;s classes of words)",
                     licence_link(getarasaac.LICENCE) + " (the pictograms: never for commercial use, "
                     "and shared on the same licence)",
                     "your own chunks are yours, and the book&rsquo;s or the video&rsquo;s"))
    return {"words": (who, lic)}


def sound_list_credits():
    """{"sounds:<code>.<list>": (whose, licence)} for each list of sounds a language declares (lib/soundlist.py)."""
    import soundlist
    out = {}
    for code in soundlist.languages_with():
        for x in soundlist.lists(code):
            cr = x.get("credit") or {}
            out["sounds:%s.%s" % (code, x["key"])] = (
                "%s, by %s" % (esc(x.get("name") or x["key"]), esc(cr.get("by", ""))),
                licence_link(cr.get("licence", "")))
    return out


def sound_list_works(who):
    """The licences page's entry of each list of sounds: name, authors, paper, licence as its card names it, its own
    sentence about its sources quoted, the address it is fetched from."""
    import soundlist
    import languages
    out = []
    for code in soundlist.languages_with():
        for x in soundlist.lists(code):
            cr = x.get("credit") or {}
            key = "sounds:%s.%s" % (code, x["key"])
            what = ("A list of how %s words are said, in <code>dict/</code>, fetched when you ask for it on "
                    "<a href=\"/settings/reading-help/\">Reading help</a>: the sound of a word %s&rsquo;s dictionary "
                    "gives no sound, in a book&rsquo;s or a video&rsquo;s dictionary panel, the Vocabulary list and the "
                    "Words door&rsquo;s line. It has no meanings. Paper: %s. Gathered from %s. Its card says%s: "
                    "&ldquo;%s&rdquo; %sFetched from <code>%s</code>, checked against its sha256 <code>%s</code>."
                    % (esc(languages.get_or_default(code).name), esc(languages.get_or_default(code).name),
                       esc(cr.get("paper", "")), esc(cr.get("sources", "")),
                       " (read on %s)" % esc(cr["read"]) if cr.get("read") else "", esc(cr.get("said", "")),
                       esc(cr["note"]) + " " if cr.get("note") else "",
                       esc(x.get("url", "")), esc(x.get("sha256", ""))))
            out.append(work("%s: %s" % (x.get("name") or x["key"], x.get("what") or "a list of sounds"), what, *who[key]))
    return out


def note_html(text):
    """A credit's note as HTML: escaped, and each web address in it a link whose text may break after a slash, so
    a long address (zh.moe's terms of use, 89 characters) never draws a phone's page wider than its screen."""
    import re
    out, at = [], 0
    for m in re.finditer(r"https?://[^\s<>\"]+[^\s<>\".,;:)]", text):
        u = m.group(0)
        out.append(esc(text[at:m.start()]))
        out.append('<a href="%s" rel="noopener" target="_blank">%s</a>' % (esc(u), "/<wbr>".join(esc(x) for x in u.split("/"))))
        at = m.end()
    return "".join(out) + esc(text[at:])


def own_dict_credits():
    """{"own:<code>.<key>": (whose, licence)} for each dictionary in its own language a language declares
    (lib/owndict.py, a0.8.7)."""
    import owndict
    out = {}
    for code in owndict.languages_with():
        for x in owndict.fetched(code):
            cr = x.get("credit") or {}
            # a note beside the credit: KeNet's two licence statements, both shown
            out["own:%s.%s" % (code, x["key"])] = (
                "%s, by %s%s" % (esc(x.get("name") or x["key"]), esc(cr.get("by", "")),
                                 (" (%s)" % note_html(cr["note"])) if cr.get("note") else ""),
                licence_link(cr.get("licence", "")))
    return out


def own_dict_works(who):
    """The licences page's entry of each dictionary in its own language: what it is, whose, where it is fetched
    from and how it is checked."""
    import owndict
    import languages
    out = []
    for code in owndict.languages_with():
        name = esc(languages.get_or_default(code).name)
        for x in owndict.fetched(code):
            key = "own:%s.%s" % (code, x["key"])
            if x.get("format") == "wikimedia-dump":
                where = ("the Wikimedia dump of %s, <code>%s</code>, checked against its sha256 <code>%s</code> "
                         "(where that dump is no longer served, the newest one, checked against the SHA-1 Wikimedia "
                         "publishes), and read by Parseh&rsquo;s own parser"
                         % (esc(x.get("revision", "")), esc(owndict._dump_url(x, x.get("revision", ""))),
                            esc(x.get("sha256", ""))))
            elif x.get("format") == "wikidata-lexemes":
                where = ("Wikidata&rsquo;s dump of its lexemes of %s, <code>%s</code> (every language&rsquo;s; only "
                         "the lexemes of this one are read, and of them only the senses glossed in it), checked "
                         "against its sha256 <code>%s</code> (where that dump is no longer served, the newest one, "
                         "checked against the SHA-1 Wikimedia publishes)"
                         % (esc(x.get("revision", "")), esc(owndict._dump_url(x, x.get("revision", ""))),
                            esc(x.get("sha256", ""))))
            elif x.get("format") == "wordnet-lmf":
                where = ("<code>%s</code> (the repository&rsquo;s data files are under CC BY-SA 4.0, its code under "
                         "GPL-3.0; only the data is fetched), checked against its sha256 <code>%s</code>"
                         % (esc(x.get("url", "")), esc(x.get("sha256", ""))))
            elif x.get("format") == "kaikki-native":
                where = "<code>%s</code>, rebuilt by kaikki.org every week" % esc(x.get("url", ""))
            else:
                # any other file: who publishes it, as its own row says (the Ministry's zip), never kaikki's sentence
                where = "<code>%s</code>, published by %s%s" % (
                    esc(x.get("url", "")), esc((x.get("credit") or {}).get("by", "")),
                    (", checked against its sha256 <code>%s</code>" % esc(x["sha256"])) if x.get("sha256") else "")
            if owndict.whole_only("%s.%s" % (code, x["key"])):
                # "derive": false -- shown whole and credited on the Dictionary door; Parseh never takes a meaning
                # from it, nor puts anything of it into its own files
                use = ("shown whole, as its authors wrote it and with their credit, on the Dictionary door. Parseh "
                       "never chooses a word&rsquo;s meaning from it and never puts any of it into what it builds")
            else:
                use = ("the senses, idioms, compound verbs and proverbs Parseh chooses a word&rsquo;s meaning from, "
                       "with their examples and synonyms. Its translations into other languages are not read")
            what = ("%s words explained in %s, in <code>dict/</code>, fetched when you ask for it on "
                    "<a href=\"/settings/reading-help/\">Reading help</a>: %s. Fetched from %s.%s"
                    % (name, name, use, where,
                       (" " + note_html((x.get("credit") or {})["note"])) if (x.get("credit") or {}).get("note") else ""))
            out.append(work("%s: %s" % (x.get("name") or x["key"], x.get("what") or "a dictionary"), what, *who[key]))
    return out


def credits():
    """Whose work each download of the reading help is, and under which
    licence: {what: (whose, the licence as HTML)} -- "dict", "corpus",
    "model", "engine", "synonyms", and "components:<pack>" for each component
    pack, and speech to text's parts (speech_credits).  Read from the
    downloaders themselves, and used twice: by this
    page, and on each row of the reading help (lib/lookuppage.py), so that
    the licence beside a download is the licence named here."""
    import getdict
    import getcorpus
    import getsyn
    import getfreq
    import decomposition
    out = {"dict": (esc(getdict.SOURCE), licence_link(getdict.LICENCE)),
           "corpus": (esc(getcorpus.SOURCE), licence_link(getcorpus.LICENCE)),
           "synonyms": (esc(getsyn.SOURCE), licence_link(getsyn.LICENCE, "WordNet")),
           "freq": (esc(getfreq.SOURCE), licence_link(getfreq.LICENCE))}
    out.update(translator_credits())
    out.update(sound_list_credits())
    out.update(own_dict_credits())
    for key, pack in decomposition.PACKS.items():
        out["components:" + key] = (esc(pack["attribution"]), licence_link(pack["licence"]))
    out.update(speech_credits())
    out.update(arasaac_credits())
    out.update(words_credits())
    import analysispins
    out["analysis"] = (esc(analysispins.MODEL_CREDIT),
                       licence_link(analysispins.MODEL_LICENCE) + " &mdash; the UDPipe models: free for non-commercial use")
    out["vocaliser"] = (esc(analysispins.VOCALISER["credit"]), licence_link(analysispins.VOCALISER["licence"]))
    import sentmodelpins
    out["sentmodel"] = (esc(sentmodelpins.MODEL_CREDIT), licence_link(sentmodelpins.MODEL_LICENCE))
    for name, lic, _url in sentmodelpins.PROGRAM_LICENCES:
        out["sentmodel:" + name.lower()] = ("", licence_link(lic))
    import llamapins
    out["llama"] = (esc(llamapins.CREDIT), licence_link(llamapins.LICENCE))
    return out


def translator_credits():
    """The translators' models and engines, READ FROM THE REGISTRY (lib/translators.py credits): "model:<id>" and
    "engine:<id>" for each provider, and "model" and "engine" for the first in the registry's order."""
    import translators
    out = {}
    notes = {p.PROVIDER["id"]: p.PROVIDER.get("licence_note", "") for p in translators.providers()}
    for pid, what, whose, licence in translators.credits():
        key = "%s:%s" % (what, pid)
        note = notes.get(pid) if what == "model" else ""
        out[key] = (esc(whose), licence_links(licence) + (" &mdash; %s" % esc(note[:1].lower() + note[1:]) if note else ""))
        out.setdefault(what, out[key])
    return out


def _translator_works(who):
    """The licences page's rows for every translator: its models, and its engine where it has one."""
    import translators
    out = []
    many = len(translators.providers()) > 1
    for p in translators.providers():
        P = p.PROVIDER
        # ON DISK (lib/translators.py): the first provider's files at mt/'s root, as since a0.3.2; every other one's
        # in a folder of its own
        first = bool(translators.ORDER) and p.__name__ == translators.ORDER[0]
        folder = "<code>mt/</code>" if first else "<code>mt/%s/</code>" % esc(P["id"])
        each = ("One for every pair of languages it translates" if P.get("shared")
                else "One per pair of languages")
        runs = "in the Parseh app" if P.get("needs") == "app" else "inside the page"
        # the title is escaped by work(): the name goes in as it is written (it was escaped twice, and read
        # "&middot;" and an escaped apostrophe on the page, once there were two translators)
        own = getattr(p, "licences", None)
        if own is not None:
            # A PROVIDER WHOSE MODELS ARE UNDER DIFFERENT LICENCES names each (lib/translators.py licences())
            for title, what, whose, licence in translators._safe(own, default=[]) or []:
                out.append(work(title, what + " What translates a chunk, or a sentence of the Words door nobody "
                                "translated, when you ask.", esc(whose), licence_link(licence)))
            continue
        out.append(work("Translation models" + (" \u00b7 %s" % P["name"] if many else ""),
                        "%s, in %s: what translates a chunk, or a sentence of the Words door nobody "
                        "translated, when you ask." % (each, folder), *who["model:" + P["id"]]))
        if "engine:" + P["id"] in who:
            said = ("In a program of its own, beside Parseh: what runs the models." if P.get("runs") == "server"
                    and P.get("needs") != "app" else "In %s: what runs the models, %s." % (folder, runs))
            out.append(work("The translation engine" + (" \u00b7 %s" % P["name"] if many else ""),
                            said, *who["engine:" + P["id"]]))
    return out


def fetched():
    """What the reading help downloads when somebody asks it to, each with the
    licence its downloader records in the file it builds."""
    import decomposition
    import getfreq
    import getstt
    who = credits()
    out = [work("Dictionaries", "One per language, in <code>dict/</code>: what the words of "
                "a chunk nobody has glossed mean.", *who["dict"]),
           work("Sentences people translated", "One file per pair of languages, in "
                "<code>corpus/</code>: a word shown in use; and one per Arabic dialect Tatoeba has enough of "
                "(Egyptian and Levantine Arabic, translated into English).", *who["corpus"]),
           *_translator_works(who),
           work("English synonyms", "One file in <code>mt/</code>: how a machine translation "
                "is matched word by word to the chunk it translates.", *who["synonyms"]),
           *sound_list_works(who), *own_dict_works(who)]
    for key, pack in decomposition.PACKS.items():
        out.append(work(
            "Character components: " + pack["name"],
            "In <code>components/</code>: how a %s character is built from its parts." % " or ".join(
                {"ja": "Japanese", "zh": "Chinese"}.get(c, c) for c in pack["languages"]),
            *who["components:" + key]))
    out.append(work(
        "Speech to text: the program",
        "In <code>stt/runtime/</code>: what runs the speech models &mdash; faster-whisper, "
        "CTranslate2, PyAV and what they need &mdash; installed by pip from PyPI when you ask for "
        "it under <a href=\"/settings/speech/\">Speech to text</a>, in Settings. Every package "
        "is checked against a hash that travels with Parseh.", *who["speech:runtime"]))
    model_notices = ''.join('<dt>%s</dt><dd>%s &mdash; %s</dd>\n' %
                            (esc(getstt.MODEL_INFO[model]['label']), *who['speech:' + model])
                            for model in getstt.MODELS)
    out.append('<section class="work">\n<h3>Speech to text: the models</h3>\n'
               '<p class="what">In <code>stt/models/</code>: OpenAI Whisper large-v3-turbo '
               'and large-v3, and language-specific Whisper models, in CTranslate2&rsquo;s '
               'format. Available packages are fetched from Hugging Face at a fixed '
               'version when you ask for them under <a href="/settings/speech/">Speech '
               'to text</a>. Every file is checked against its own hash. Sources and '
               'converted packages keep their own licences, listed below.</p>\n'
               '<dl>%s</dl>\n</section>\n' % model_notices)
    out.append(work(
        "ARASAAC pictograms",
        "In <code>arasaac/</code>: some fourteen thousand pictograms and the words that name them in "
        "each language you ask for, fetched from <code>api.arasaac.org</code> and "
        "<code>static.arasaac.org</code> when you ask for them under "
        "<a href=\"/settings/arasaac/\">Pictograms (ARASAAC)</a>, in Settings. The credit "
        "ARASAAC asks for is written beside them, in <code>arasaac/LICENSE-ARASAAC.txt</code>.",
        *who["arasaac"]))
    out.append(work(
        "Words: the practice packs",
        "One small file per pair of languages, in <code>corpus/</code> beside the sentences "
        "(<code>it-en.words.db</code>), made on this computer or device from what is installed &mdash; or "
        "made by a paired computer and fetched &mdash; and never synced. Every exercise the Words door draws "
        "from it says where its sentence came from: Tatoeba&rsquo;s sentence numbers and authors, the "
        "Wiktionary entry an example or a topic label is from, WordNet&rsquo;s classes of words, ARASAAC&rsquo;s "
        "pictograms in ARASAAC&rsquo;s own words, or the book or video one of your own chunks is from. An "
        "exercise kept into a deck keeps its source, and the deck&rsquo;s export carries that licence with it.",
        *who["words"]))
    out.append(work(
        "Words: frequency lists",
        "One file per language, in <code>corpus/</code> (<code>it.freq.txt</code>): the words of a language in the "
        "order film and television subtitles say them most, counted by Hermit Dave from the OpenSubtitles 2018 "
        "corpus of OPUS (the subtitles of <a href=\"http://www.opensubtitles.org/\" rel=\"noopener\" "
        "target=\"_blank\">www.opensubtitles.org</a>; %s) and fetched from <a href=\"https://github.com/hermitdave/FrequencyWords\" rel=\"noopener\" "
        "target=\"_blank\">github.com/hermitdave/FrequencyWords</a> when you ask for one under Reading help, in "
        "Settings, or on a pair&rsquo;s page of the Words door. Only the words are kept, in their order; the Words "
        "door ranks a language&rsquo;s words by it rather than by Tatoeba&rsquo;s sentences. Never synced."
        % esc(getfreq.OPENSUBTITLES_CITE),
        *who["freq"]))
    out.append(work(
        "The optional linguistic analyzers",
        "In <code>analysis/</code>, when you ask for them under <a href=\"/settings/analysis/\">Linguistic "
        "analysis</a>, in Settings: UDPipe (MPL-2.0) by Milan Straka and Jana Strakov&aacute; with its models, "
        "Farahidi (GPL-3.0-or-later) by Wael Tellat, a port of AlKhalil Morpho Sys 2, and Starlang&rsquo;s "
        "Turkish morphological analysis (GPL-3.0) by Olcay Taner Y&#305;ld&#305;z. A note of whose the "
        "models are is written beside them, in <code>analysis/models/LICENSE-MODELS.txt</code>.",
        *who["analysis"]))
    import analysispins
    out.append(work(
        "The optional Arabic vocaliser: rawi-ensemble",
        "In <code>analysis/models/rawi-ensemble/</code>, when you ask for it under <a href=\"/settings/analysis/\">"
        "Linguistic analysis</a>, in Settings: the model&rsquo;s two files at one pinned revision, fetched from "
        "<a href=\"%s\" rel=\"noopener\" target=\"_blank\">%s</a>, and run by onnxruntime (MIT, Microsoft), "
        "installed with it in <code>analysis/runtime/</code>. Its vowels are one witness of the Arabic line of "
        "sounds. A note of whose it is is written beside it, in <code>LICENSE.txt</code>. Never synced."
        % (esc(analysispins.VOCALISER["page"]), esc(analysispins.VOCALISER["page"].split("//", 1)[1])),
        *who["vocaliser"]))
    out.append(work(
        "The optional sentence model: LaBSE",
        "In <code>sentmodel/models/</code>, when you ask for it under <a href=\"/settings/sentence-model/\">Sentence "
        "model</a>, in Settings, on a computer: the model&rsquo;s files at one pinned revision, fetched from "
        "<a href=\"https://huggingface.co/sentence-transformers/LaBSE\" rel=\"noopener\" target=\"_blank\">"
        "huggingface.co/sentence-transformers/LaBSE</a>. The Words builder uses it to check that the two sides of a "
        "pair of sentences say the same thing. Never synced.",
        *who["sentmodel"]))
    out.append(work(
        "The optional sentence model: PyTorch",
        "In <code>sentmodel/runtime/</code>, installed with the sentence model from wheels fetched from "
        "<a href=\"https://download.pytorch.org/whl/cpu\" rel=\"noopener\" target=\"_blank\">download.pytorch.org</a> "
        "(on a Mac, from PyPI), each checked against its pinned digest: the program that runs the model, its build for the processor only.",
        "&copy; Meta Platforms, Inc. and the PyTorch contributors",
        who["sentmodel:pytorch"][1]))
    out.append(work(
        "The optional sentence model: transformers",
        "In <code>sentmodel/runtime/</code>, installed with the sentence model from wheels fetched from "
        "<a href=\"https://pypi.org/project/transformers/\" rel=\"noopener\" target=\"_blank\">PyPI</a>, each "
        "checked against its pinned digest: Hugging Face&rsquo;s library that reads the model&rsquo;s files and its "
        "tokenizer.",
        "&copy; The Hugging Face team",
        who["sentmodel:transformers"][1]))
    import llamapins
    out.append(work(
        "The optional writing model: the program it runs in (llama.cpp)",
        "In <code>llm-scoring/runtime/</code>, installed with the writing model under <a href=\"/settings/reading-help/\">"
        "Reading help</a> or <a href=\"/settings/sentence-model/\">Models</a>, in Settings: llama.cpp "
        "with its Python library, llama-cpp-python, fetched ready-made from "
        "<a href=\"%s\" rel=\"noopener\" target=\"_blank\">%s</a>, with the libraries it needs from PyPI, each checked "
        "against its pinned digest and under its own licence; where no ready-made one fits, it is built from its source, "
        "from PyPI." % (esc(llamapins.PROJECT), esc(llamapins.PROJECT.split("//", 1)[1])),
        *who["llama"]))
    out.append(outside_collections())
    out.append(work(
        "The Parquet library (pyarrow)",
        "In Parseh&rsquo;s own Python environment, which the installers make and Settings &rsaquo; "
        "<a href=\"/settings/update/\">Updating Parseh</a> completes: the Apache Arrow project&rsquo;s "
        "Python library. Parseh uses it for one thing, reading the sentences of CoVoST 2 out of the "
        "Parquet files they are published in, a column at a time, so that the recordings stored beside "
        "them are never downloaded. From <a href=\"https://pypi.org/project/pyarrow/\" rel=\"noopener\" "
        "target=\"_blank\">PyPI</a>.",
        "&copy; The Apache Software Foundation",
        "Apache License 2.0 &mdash; " + licence_link("its text", "Apache-2.0")))
    return "".join(out)


def collection_credits():
    """THE COLLECTIONS FROM OUTSIDE TATOEBA, EACH AS IT IS CREDITED (lib/outside/; a0.8.5, the new-collections brief
    E1): [{key, name, what (HTML, the licences page's sentence), licence, cite (the citation it asks for, or "")}], in
    lib/outside's words.  ONE SOURCE for the licences page (outside_collections) and for every "Sentences people
    translated" row of Settings -> Reading help, on the computer and in the app (sentence_credits), so the three can
    never disagree."""
    from outside import covost, globalvoices, mizan, storybooks, storyweaver, commonvoice, treebank
    rows = [
        ("covost", "CoVoST 2", "pairs of Persian, Catalan and Arabic with English: the translation from CoVoST 2 (Wang, "
         "Wu, Pino, 2020), CC0; the sentence from Mozilla Common Voice, CC0. Read from the copy "
         "<code>fixie-ai/covost2</code> on Hugging Face, its sentences only: its recordings are never "
         "downloaded. Not an endorsement by either.", covost.LICENCE, ""),
        ("storybooks", "African Storybook", "stories of Global Storybooks (<code>global-asp</code> on GitHub), those "
         "marked CC BY only, page by page: each sentence names its story&rsquo;s title, author and translator.",
         storybooks.LICENCE, ""),
        ("storyweaver", "StoryWeaver", "Pratham Books&rsquo; Hindi stories and their English, from the public snapshot "
         "<code>global-asp/pb-source</code>: each names its title, author, illustrator, translator, the "
         "publisher, StoryWeaver and the year.", storyweaver.LICENCE, ""),
        ("globalvoices", "Global Voices", "news stories and their volunteers&rsquo; translations, from OPUS (%s): each "
         "sentence names both stories, their author and translators, with both links. OPUS: %s."
         % (esc(globalvoices.RELEASE), esc(globalvoices.OPUS_CITE)), globalvoices.LICENCE, ""),
        ("mizan", "Mizan", "English novels and their published Persian translations, from OPUS (%s), for Persian with "
         "English: each sentence names Mizan, its paper and OPUS. Asks to be cited: %s. %s."
         % (esc(mizan.RELEASE), esc(mizan.CITE), esc(mizan.OPUS_THANKS)), mizan.LICENCE, mizan.CITE),
        ("commonvoice", "Mozilla Common Voice", "the sentences its contributors wrote (the sentence collector&rsquo;s "
         "file of each language, on GitHub), with no translation.", commonvoice.LICENCE, ""),
    ]
    for name, (code, lic, paper, _commit, _files) in treebank.TREEBANKS.items():
        rows.append((name, name, "a treebank of Universal Dependencies (%s): sentences with each word&rsquo;s lemma "
                     "and part of speech, checked by hand, with no translation. Asks to be cited: %s."
                     % (esc(treebank.RELEASE), esc(paper)), lic, paper))
    return [{"key": k, "name": n, "what": w, "licence": lic, "cite": cite} for k, n, w, lic, cite in rows]


def sentence_credits(code, gloss):
    """WHOSE SENTENCES A PAIR'S "SENTENCES PEOPLE TRANSLATED" HOLDS, OR WILL HOLD (the new-collections brief E1):
    [{key, name, licence, licence_html, cite}], Tatoeba first.  Installed: each collection its recorded state says
    was taken (meta `outside`); not yet got: each the pair's kept choice ticks (getcorpus.collections_for).  Read by
    Settings -> Reading help on the computer (lib/lookuppage.py) and in the app (lib/appsettings.js), from
    collection_credits, which the licences page reads too."""
    import corpus
    import getcorpus
    out = [{"key": "tatoeba", "name": getcorpus.SOURCE, "licence": getcorpus.LICENCE,
            "licence_html": licence_link(getcorpus.LICENCE), "cite": ""}]
    if corpus.available(code, gloss):
        try:
            state = json.loads((corpus.about(code, gloss) or {}).get("outside") or "{}")
        except ValueError:
            state = {}
        keys = {k for k, v in (state if isinstance(state, dict) else {}).items()
                if isinstance(v, dict) and v.get("state") == "taken"}
    else:
        try:
            keys = {c["key"] for c in getcorpus.collections_for(code, gloss) if c["ticked"]}
        except SystemExit:
            keys = set()
    for c in collection_credits():
        if c["key"] in keys:
            out.append({"key": c["key"], "name": c["name"], "licence": c["licence"],
                        "licence_html": licence_link(c["licence"]), "cite": c["cite"]})
    return out


def outside_collections():
    """THE SEVEN COLLECTIONS FROM OUTSIDE TATOEBA (lib/outside/, the a0.8.0 words improvements, 6.1 to
    6.7): each named with its licence and the credit it asks for, in the words of lib/outside's readers
    (collection_credits, which Settings -> Reading help reads too)."""
    items = "".join("<dt>%s</dt><dd>%s &mdash; %s</dd>\n" % (esc(c["name"]), c["what"], licence_link(c["licence"]))
                    for c in collection_credits())
    return ('<section class="work" id="outside">\n<h3>Words: sentences from other collections</h3>\n'
            '<p class="what">Fetched by each computer with a pair&rsquo;s sentences from Tatoeba, when the pair '
            'has them, and kept in <code>corpus/</code> beside Tatoeba&rsquo;s, for the Words door only (the '
            'reading help never shows them); each can be left out on the pair&rsquo;s page of the Words door or where '
            'the sentences are got in Settings &rarr; Reading help. Every one comes from '
            'a fixed address, checked against its digest. An exercise made from one says on its &#9432; which '
            'collection, and what that collection asks to be named.</p>\n'
            '<dl>%s</dl>\n</section>\n' % items)


def page():
    """/licences/, the whole page."""
    return """<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Licences &mdash; %(app)s</title>
%(apphead)s
<link rel="stylesheet" href="/lib/parseh.css">
<link rel="stylesheet" href="/lib/langs.css">
<link rel="stylesheet" href="/lib/mobile.css">
<script src="/lib/parseh.js"></script>
</head><body class="index" data-mobile-page>
<div class="parseh-bar" data-layout="browser">
  <a class="home" href="/"><span class="glyph" lang="fa">&#x67E;</span><span class="word">%(app)s</span></a>
  <span class="where">licences</span>
  <span class="sp"></span>
  %(modes)s
  <a class="parseh-btn" href="/guide/" title="the guide: how to use Parseh">guide</a>
  <button type="button" data-parseh-theme title="theme">&#9680;</button>
</div>
<div class="parseh-bar m-bar" data-layout="mobile">
  <a class="home" href="/"><span class="glyph" lang="fa">&#x67E;</span><span class="word">%(app)s</span></a>
  <span class="m-where">Licences</span>
  <span class="sp"></span>
  %(modes)s
  <button type="button" data-parseh-theme title="theme">&#9680;</button>
</div>
<main class="notices">
<h1 class="idx">licences</h1>
<p class="sub">What %(app)s is under, and the other people&rsquo;s work it carries and
fetches, under theirs.</p>

<h2>%(app)s</h2>
<p class="by">%(notice)s</p>
<p>%(app)s is free software: you can redistribute it and/or modify it under the terms
of the GNU General Public License as published by the Free Software Foundation, either
version 3 of the License, or (at your option) any later version
(<code>%(spdx)s</code>).</p>
<p>It is distributed in the hope that it will be useful, but <b>without any
warranty</b>; without even the implied warranty of merchantability or fitness for a
particular purpose. See the GNU General Public License for more details:
<a href="/licences/LICENSE">its text</a>, the file <code>LICENSE</code> at the top of
the %(app)s folder.</p>
<p>The source is that folder: this server runs from it, as it is.</p>

<h2>What it carries</h2>
<p class="intro">In the %(app)s folder, and not %(app)s&rsquo;s own work: each is under
its own licence, which travels with it.</p>
%(carried)s
<h2>What it fetches when you ask</h2>
<p class="intro">Not in the %(app)s folder: each is downloaded from its source when you
ask for it (<a href="/settings/reading-help/">reading help</a>, <a
href="/settings/speech/">speech to text</a> and <a
href="/settings/arasaac/">pictograms</a>, in Settings), and keeps its own
licence, which %(app)s writes into the file it builds from it. So do the programs the
installer fetches &mdash; micromamba, Python and the packages <code>environment.yml</code>
lists &mdash; each under the licence it comes with.</p>
%(fetched)s
<h2>What you read with it</h2>
<p>The books, videos, documents and decks are yours, or their authors&rsquo;:
%(app)s ships none of them, and its licence says nothing about them.</p>
</main>
</body></html>
""" % {"app": mobile.APP_NAME, "apphead": mobile.app_head(), "modes": mobile.mode_switch(),
       "spdx": LICENCE, "carried": carried(), "fetched": fetched(),
       # whose Parseh is: his name, and where to find him (lib/author.py)
       "notice": author.notice(mobile.APP_NAME)}


def licence_text():
    """The GPL's text, from the file at the top of the checkout."""
    with open(LICENCE_FILE, "rb") as f:
        return f.read()
