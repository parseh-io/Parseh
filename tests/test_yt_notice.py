# SPDX-License-Identifier: GPL-3.0-or-later
"""The notice under the embedded player (a0.8.3, yt-notice): its words are fixed and in one place.

    python3 -B -m unittest tests.test_yt_notice

What the door does with them is driven in a browser (tests/gear_player.mjs, part o); this holds the words still:
  * the line, the link and the "why?" text are exactly the owner's, written once in the page scripts
    (youtube/lib/player.js's YT_NOTICE) and nowhere else;
  * "shown or not" is one function, asked only where the door builds YouTube's embedded player;
  * the guide quotes the same words.
"""
import glob
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLAYER = os.path.join(ROOT, "youtube", "lib", "player.js")

LEAD = "Plays here most likely earn this video’s maker nothing."
WHY = ("YouTube pays a video’s maker from the ads it shows. In its player outside YouTube, it shows ads only on sites "
       "it has reviewed, and in Parseh, which runs on your own computer, it showed none when we tested (December 2026). "
       "So a play here most likely earns the maker nothing, while a viewing on YouTube itself can. We think that is "
       "wrong, and we are still looking for a way around it inside Parseh.")


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def js_strings(src):
    """The words of YT_NOTICE as the page will have them: its string literals, joined as the script joins them."""
    block = src[src.index("var YT_NOTICE = {"):]
    block = block[:block.index("};") + 2]

    def lit(s):
        return "".join(m.group(1).replace("\\'", "'") for m in re.finditer(r"'((?:[^'\\]|\\.)*)'", s))
    fields = {}
    for key in ("lead", "link", "why", "hide", "tail"):
        m = re.search(r"\b%s: ((?:'(?:[^'\\]|\\.)*'\s*\+?\s*)+)" % key, block)
        fields[key] = lit(m.group(1))
    text = block[block.index("text: [") + 7:block.index("],", block.index("text: ["))]
    items = [""]
    for m in re.finditer(r"'((?:[^'\\]|\\.)*)'|(,)", text):
        if m.group(2):
            items.append("")
        else:
            items[-1] += m.group(1).replace("\\'", "'")
    fields["text"] = items
    return fields


class Words(unittest.TestCase):
    def test_the_owners_words_exactly(self):
        w = js_strings(read(PLAYER))
        self.assertEqual(w["lead"], LEAD)
        self.assertEqual(w["link"], "Watch it on YouTube ↗")
        self.assertEqual(w["why"], "why?")
        self.assertEqual(" ".join(w["text"] + [w["tail"]]), WHY)
        self.assertEqual(w["tail"], "We think that is wrong, and we are still looking for a way around it inside Parseh.",
                         "the last sentence is the tail, the one a later version replaces")

    def test_written_once_in_the_page_scripts(self):
        hits = []
        for path in glob.glob(os.path.join(ROOT, "youtube", "lib", "*.js")) + glob.glob(os.path.join(ROOT, "lib", "*.js")):
            src = read(path)
            for needle in (LEAD.replace("'", "\\'"), "shows ads only on sites"):
                if needle in src:
                    hits.append((os.path.relpath(path, ROOT), needle, src.count(needle)))
        self.assertEqual(sorted(hits), sorted([("youtube/lib/player.js", LEAD.replace("'", "\\'"), 1),
                                               ("youtube/lib/player.js", "shows ads only on sites", 1)]))

    def test_one_decision_asked_where_the_embed_is_built(self):
        src = read(PLAYER)
        self.assertEqual(src.count("function ytNoticeWanted("), 1)
        # the notice is built only by the builder; the one other reader of the decision is the gear's "This video"
        # caption, which only names the note where there is one (a0.8.3 look, 4133bbc1) and builds nothing
        self.assertEqual(len(re.findall(r"(?<!function )\bytNoticeWanted\(\)", src)), 2,
                         "asked by the builder, and read by the caption")
        self.assertEqual(src.count("if (ytNote || !ytNoticeWanted()) return;"), 1, "the builder asks it")
        self.assertEqual(src.count("caption: ytNoticeWanted() ? "), 1, "the caption reads it, and builds nothing")
        # a0.8.8: there while the door with the Parseh link extension decides, unless the last video went to a YouTube
        # tab; taken off if it decides on the tab, and built if it decides on the embed after all
        self.assertEqual(len(re.findall(r"\bytNoticeBuild\(\);", src)), 3,
                         "built in the embed's branch, again on Show, and where the link's door chooses the embed")
        self.assertRegex(src, r"LINK\.start\(\{embed: function \(\) \{ ytNoticeBuild\(\);.*tab: function \(\) \{\s+if \(ytNote && ytNote\.el\) ytNote\.el\.remove\(\);")
        embed = src.index("window.onYouTubeIframeAPIReady = function () {")
        build = src.index("    if (!(LINK && LINK.likely())) ytNoticeBuild();\n    // The IFrame API calls a global")
        self.assertLess(build, embed)
        self.assertGreater(build, src.index("} else if (CFG.local) {"), "in the branch that builds YouTube's player")
        self.assertIn("if (!CFG.id || CFG.local || CFG.media) return false;", src)
        self.assertIn("getAttribute('data-app') && !YT_NOTICE.inApp", src)

    def test_never_on_the_whole_screen_and_never_counted(self):
        self.assertIn("html.m-player.m-vfullon[data-mode=mobile] body #ytnote{display:none}",
                      read(os.path.join(ROOT, "lib", "mobile.css")))
        src = read(PLAYER)
        block = src[src.index("var YT_NOTICE = {"):src.index("window.ParsehYtNotice = {")]
        for word in ("fetch(", "XMLHttpRequest", "sendBeacon", "/api/"):
            self.assertNotIn(word, block, "nothing about the notice is sent anywhere")

    def test_the_guide_quotes_the_same_words(self):
        md = read(os.path.join(ROOT, "html-guide", "markdown", "videos", "the-player.md"))
        sec = md[md.index("## Watch it on YouTube"):md.index("## When the video cannot play")]
        self.assertIn("> **%s** Watch it on YouTube ↗ · why?" % LEAD, sec)
        quoted = " ".join(line[2:] for line in sec.splitlines() if line.startswith("> ") and "**" not in line)
        self.assertEqual(quoted, WHY)


if __name__ == "__main__":
    unittest.main()
