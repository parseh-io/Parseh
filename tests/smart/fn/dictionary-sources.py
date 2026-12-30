# SPDX-License-Identifier: GPL-3.0-or-later
"""EVERY DICTIONARY IN ITS OWN RIGHT (the owner, 2026-12-25; docs/dictionary.md): two invented Turkish dictionaries,
Wiktionary and KeNet, both holding ev.  A search shows each under its own name in the registry's order, none merged
and none hidden; a dictionary is read by form even when another has the word as written; the headwords that begin
with the word and the longer entries are listed for each dictionary; an entry's page names the same word in the other."""
import os

import dictdoor
import dictdoor_harness
from fn import test
import lookup
import owndict
import scene

back, Look = scene.LOADED["dictionary-fn"].back, scene.LOADED["dictionary-fn"].Look


def build(d):
    w = owndict.Writer(os.path.join(d, "tr.own.wiktionary.db"), "tr")
    w.add({"word": "ev", "pos": "noun", "page": "ev", "senses": [{"gloss": "İçinde oturulan yapı."}],
           "related": [("idiom", "ev bark")]})
    w.add({"word": "ev bark", "kind": "idiom", "page": "ev bark", "senses": [{"gloss": "Aile ve yuva."}]})
    w.add({"word": "evli", "pos": "adj", "page": "evli", "senses": [{"gloss": "Evlenmiş olan."}]})
    w.form("evler", "ev", ["plural"])
    w.close(dictdoor_harness._meta("tr.wiktionary", "Turkish Wiktionary"))
    w = owndict.Writer(os.path.join(d, "tr.own.kenet.db"), "tr")
    w.add({"word": "ev", "pos": "noun", "page": "ev", "senses": [{"gloss": "Bir ailenin yaşadığı yer."}]})
    w.add({"word": "evli", "pos": "adj", "page": "evli", "senses": [{"gloss": "Eşi olan kimse."}]})
    w.add({"word": "ev kadını", "kind": "phrase", "page": "ev kadını", "senses": [{"gloss": "Evde çalışan kadın."}]})
    w.close(dictdoor_harness._meta("tr.kenet", "KeNet"))


class EachInItsOwnRight:

    def __init__(self, t):
        back(dictdoor, dictdoor_harness, lookup, owndict)
        t.door()
        self.tmp = str(t.tmp)
        self.dicts = os.path.join(self.tmp, 'dict')
        os.makedirs(self.dicts, exist_ok=True)
        build(self.dicts)
        lookup.DICT_DIR = self.dicts
        dictdoor.STORE = os.path.join(self.tmp, 'kept')

    def groups(self, q):
        r = dictdoor.search('tr', q)
        return (r, {g['source']: g for g in r.get('groups') or ()})


@test("dictionary: each source: both dictionaries under their names in the registry's order")
def _(t):
    me = EachInItsOwnRight(t)
    look = Look()
    r, g = me.groups('ev')
    order = [s['id'] for s in dictdoor.sources('tr') if s['installed']]
    look.eq([x['source'] for x in r['groups']], order)
    look.eq(set(g), {'tr.wiktionary', 'tr.kenet'})
    for sid in g:
        look.eq([(e['headword'], e['via']) for e in g[sid]['entries']], [('ev', '')])
        look.ok(all((e['source'] == sid for e in g[sid]['entries'])))
        look.ok(g[sid]['name'])
    look.said(t, "both dictionaries under their names in the registry's order")


@test("dictionary: each source: a form in one does not hide the other")
def _(t):
    me = EachInItsOwnRight(t)
    look = Look()
    _r, g = me.groups('evler')
    look.eq([e['via'] for e in g['tr.wiktionary']['entries']], ['form'])
    t.eq([e['headword'] for e in g['tr.kenet']['entries']], ['ev'], "KeNet has no form row: its ev is found by the endings, beside Wiktionary's form")
    look.said(t, "a form in one does not hide the other")


@test("dictionary: each source: beginning and longer entries for each")
def _(t):
    me = EachInItsOwnRight(t)
    look = Look()
    _r, g = me.groups('ev')
    look.has('evli', [x['headword'] for x in g['tr.wiktionary']['starting']])
    look.has('evli', [x['headword'] for x in g['tr.kenet']['starting']])
    look.eq([u['headword'] for u in g['tr.wiktionary']['units']], ['ev bark'])
    look.eq([u['headword'] for u in g['tr.kenet']['units']], ['ev kadını'])
    look.said(t, "beginning and longer entries for each")


@test("dictionary: each source: the entry names the word in the other dictionary")
def _(t):
    me = EachInItsOwnRight(t)
    look = Look()
    _r, g = me.groups('ev')
    e = dictdoor.entry('tr', g['tr.wiktionary']['entries'][0]['id'])
    look.eq([x['source'] for x in e['elsewhere']], ['tr.kenet'])
    look.eq(e['elsewhere'][0]['entries'][0]['first'], 'Bir ailenin yaşadığı yer.')
    t.eq([u['headword'] for u in e['units']], ['ev bark'], "another dictionary's units mixed in")
    look.said(t, "the entry names the word in the other dictionary")
