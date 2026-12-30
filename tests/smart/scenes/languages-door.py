# SPDX-License-Identifier: GPL-3.0-or-later
"""SETTINGS -> LANGUAGES (lib/languagespage.py, lib/newlang.py), all that it writes in the scene's tree: the language files are
copies of Parseh's own, and this computer has no program to ask of a font, of a character class or of babel; the studio, a
deck, a video and a book beside it, for what is said in a variety ("languages-door/varieties")."""
import json
import shutil

import scene as sc
from scene import scene, shelf


@shelf("languages-door")
def files(tree):
    from pathlib import Path
    root = Path(__file__).resolve().parents[3]
    shutil.copytree(root / "lib/lang", tree / "lib-lang")
    shutil.copytree(root / "docs/lang", tree / "docs-lang")
    shutil.copytree(root / "markdown/exlex/starters", tree / "starters")


def here(s, let=False):
    import langfeatures
    import langprompts
    import languages
    import langstamp
    import newlang
    s.door()
    t = s.tree
    languages.PERSONAL = newlang.PERSONAL = langstamp.PERSONAL = str(t / "config/languages.json")
    lang, docs, starters = str(t / "lib-lang"), str(t / "docs-lang"), str(t / "starters")
    newlang.LANG_TEX, newlang.LANG_DOCS = lang, docs
    langprompts.LANG_FILES, langprompts.LANG_DOCS, langprompts.STARTERS = lang, docs, starters
    langfeatures.LANG_FILES, langfeatures.LANG_DOCS, langfeatures.STARTERS = lang, docs, starters
    newlang.content_dirs = lambda folder: [str(t / door / folder) for door in ("books", "videos", "library")]
    languages.write_css = lambda path=None: str(t / "langs.css")
    newlang.families, newlang.js_regex, newlang.has_babel = set, (lambda _chars: (True, "read", "")), (lambda _locale: None)
    s.note("shipped", json.loads((sc.Path(newlang.ROOT) / "lib/languages.json").read_text(encoding="utf-8"))["_shipped"])
    if let:
        sc.LOADED["settings"].let_in()
    s.opens("/settings/languages/")


@scene("languages-door", shelf="languages-door")
def computer(s):
    here(s)


@scene("languages-door/let in", shelf="languages-door")
def let_in(s):
    here(s, True)


for at in (computer, let_in):
    @at.later("the files of Basque")
    def written(s):
        import langfeatures
        import languages
        from pathlib import Path
        root = Path(__file__).resolve().parents[3]
        row = "eu" in languages.read_store(languages.PERSONAL)
        return {"row": row, "files": [(s.tree / f).is_file() for f in ("lib-lang/eu.tex", "docs-lang/eu.md", "lib-lang/eu.chunk.json")],
                "checkout": (root / "lib/lang/eu.tex").exists() or (root / "docs/lang/eu.md").exists(),
                "conventions": next(f.as_json()["state"] for f in langfeatures.features("eu") if f.key == "conventions") if row else None}
