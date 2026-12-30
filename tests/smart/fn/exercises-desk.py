# SPDX-License-Identifier: GPL-3.0-or-later
"""THE DOORS OF A DECK that its pages press but do not read (markdown/app/deckroutes.py): the deck's file, with and without
its scheduling, and the exercises to be crammed.  The pages: page/exercises-*.mjs; the store's own rules: fn/exercises-store.py."""
import io
import json
import zipfile
from types import SimpleNamespace

import scene as S
from fn import test

X = S.LOADED["exercises-desk"]


def here(t, exercises):
    s = SimpleNamespace(tree=t.tmp, notes={}, door=t.door)
    s.note = lambda k, v: s.notes.__setitem__(k, v) or v
    s.doors = t.door()
    path = X.deck(s, "Italian drills", "it", exercises)
    return s.doors, "/exercises/api/decks/" + path, s.notes["deck-ids"]


@test("a deck's file")
def _(t):
    d, at, ids = here(t, [X.MATCH, X.FLASH])
    for rating in ("again", "easy"):
        reps = d.get("%s/items/%s" % (at, ids[0])).json["item"]["reps"]
        d.post(at + "/review", {"item": ids[0], "rating": rating, "result": rating == "easy", "reps": reps})
    deck = d.get(at).json["deck"]

    def file(scheduling):
        r = d.get("%s/export?scheduling=%d" % (at, scheduling))
        z = zipfile.ZipFile(io.BytesIO(r.body))
        return r.headers["content-disposition"], {n: json.loads(z.read(n)) for n in z.namelist()}
    said, inside = file(1)
    t.has(said, "exercises-Italian%20drills-with-scheduling.zip", "with its scheduling, its name says so")
    t.eq(sorted(inside), sorted(["parseh-exercise-deck.json"] + ["items/%s.json" % i for i in ids] + ["schedule/%s.json" % ids[0]]), "it holds the exercises, and the scheduling of those answered")
    m = inside["parseh-exercise-deck.json"]
    t.eq([m["format"], m["scheduling"], m["deck"]["name"], m["deck"]["lang"], m["deck"]["id"]], ["parseh-exercise-deck/2", True, "Italian drills", "it", deck["id"]], "and says what it is, and of which deck")
    kept = inside["schedule/%s.json" % ids[0]]
    t.eq([kept["state"]["state"], [h["rating"] for h in kept["history"]]], ["review", ["again", "easy"]], "a schedule holds where the exercise is, and every answer")
    t.eq(inside["items/%s.json" % ids[0]]["markdown"], X.MATCH, "an exercise is there as it was written")
    said, inside = file(0)
    t.ok("exercises-Italian%20drills.zip" in said, "without its scheduling, the name says nothing of it", said)
    t.eq([sorted(inside), inside["parseh-exercise-deck.json"]["scheduling"]], [sorted(["parseh-exercise-deck.json"] + ["items/%s.json" % i for i in ids]), False], "and it holds none")


@test("the exercises to be crammed, asked for by a page that may be away from the computer")
def _(t):
    # a page kept on a device can only find again what it asked for with a GET at one address, so the whole deck has one
    d, at, ids = here(t, [X.FRUIT, X.MOON, X.SKY])
    post, whole, one, none = d.post(at + "/cram", {"ids": ids[:2]}), d.get(at + "/cram"), d.get(at + "/cram?ids=" + ids[0]), d.get(at + "/cram?ids=nothing-like-an-id")
    t.eq([r.status for r in (post, whole, one, none)], [200] * 4, "they can be asked for either way")
    of = lambda r: {c["item"]["id"]: c for c in r.json["cards"]}  # noqa: E731
    t.eq([sorted(of(whole)), sorted(of(post))], [sorted(ids), sorted(ids[:2])], "with none named, the whole deck comes")
    t.eq([of(whole)[i] for i in ids[:2]], [of(post)[i] for i in ids[:2]], "and each is the same, whichever way it was asked for")
    t.eq([list(of(one)), sorted(of(none))], [[ids[0]], sorted(ids)], "one named comes alone; names that name nothing bring the whole deck")
    t.eq(d.get("/exercises/api/decks/english/no-such-deck/cram").status, 404, "a deck that is not there is not found")
