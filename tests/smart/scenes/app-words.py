# SPDX-License-Identifier: GPL-3.0-or-later
"""The pages of a computer whose words app-words.mjs measures, and the panels it opens there."""
from scene import LOADED, scene


@scene("words/a computer", shelf="device")
def computer(s):
    s.door()
    app = LOADED["app"]
    app.bare()
    m = s.made()
    deck = "/exercises/deck/%(folder)s/%(slug)s/" % m["decks"]["en"]
    note, doc = app.note(s, m["readers"]["en"]), "/studio/doc/" + m["docs"][0]["id"]
    import settingspage
    s.note("at", {
        "the books": "/books/", "a reader": m["readers"]["en"], "a Persian reader": m["readers"]["fa"], "Add a book": "/books/add/",
        "the videos": "/youtube/", "the player": "/youtube/v/%s/" % m["video"], "Add a video": "/youtube/add/",
        "a note": note, "a note's editor": note + "/edit", "the documents": "/studio/", "a document": doc, "its editor": doc + "/edit", "a new one": "/studio/new", "the prompt page": "/studio/prompt",
        "the decks": "/exercises/", "a deck": deck, "studying": deck + "study", "cramming": deck + "cram", "the card store": "/anki/sync/",
        "the words": "/words/?all", "a pair of words": "/words/it-en/", "Your words": "/words/it-en/list", "a word": "/words/it-en/word/cane", "studying words": "/words/it-en/study",
        "Review later": "/later/", "the texts": "/texts/", "the dictionary": "/dictionary/fa/", "the licences": "/licences/", **{"Settings: " + d[0]: d[0] for d in settingspage.DOORS}})
    s.opens("/")
