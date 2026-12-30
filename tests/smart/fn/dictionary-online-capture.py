# SPDX-License-Identifier: GPL-3.0-or-later
"""Dehkhoda in the Dictionary door (a0.8.7, docs/dictionary.md "Dehkhoda: the seam"): a dictionary read in the
person's own browser.  The server never asks the site; the extension or the app hands over the page the person
opened, in ONE capture shape; the door checks it before keeping anything, reads it with one reader, and keeps it
on the install like every online answer.  Fixtures are INVENTED, in the structure of the site's pages."""
import json
import os
import urllib.parse

import dictdoor
import dictdoor_harness
import door
from fn import test
import lookup
import onlinedict
import scene

back, Look = scene.LOADED["dictionary-fn"].back, scene.LOADED["dictionary-fn"].Look
HERE = str(door.ROOT / 'tests')


WORD = "قلمک"


URL = "https://dehkhoda.ut.ac.ir/en/dictionary/" + urllib.parse.quote(WORD)


DH = "لغت‌نامۀ دهخدا"


def block(key, body, dictionary=DH, pron="[ قَ لَ مَ ]", pos="اِ مصغر"):
    return {"key": key, "dictionary": dictionary, "headword": WORD, "pron": pron, "source": "لغت‌نامه دهخدا",
            "pos": pos, "body": body}


def capture(blocks=None, state="entry", word=WORD, url=URL, summary=None):
    c = {"state": state, "source": "dehkhoda", "word": word, "url": url, "content": None}
    if state == "entry":
        c["content"] = {"summary": summary, "blocks": blocks or []}
    return c


ONE = capture([block("900001", "[ قَ لَ مَ ] (اِ مصغر) قلمی خرد که بدان نویسند. (فرهنگ ساختگی). || "
                              "نامی ساختگی برای گیاهی. (یادداشت ساختگی). || هر چیز باریک و دراز.")],
              summary={"shown": 1, "total": 1})


class Handler:
    """Just what dictdoor._api reads and answers through."""
    def __init__(self, body):
        self.path, self.body, self.out = "/dictionary/api/captured", body, None

    def _json_body(self):
        return self.body

    def send_json(self, d, status=200):
        self.out = (status, d)

    def _method_not_allowed(self):
        self.out = (405, None)


class Capture:

    def __init__(self, t):
        back(dictdoor, dictdoor_harness, lookup, onlinedict)
        t.door()
        self.tmp = str(t.tmp)
        self.dicts = os.path.join(self.tmp, 'dict')
        dictdoor_harness.fixture(self.dicts)
        self.was = (lookup.DICT_DIR, dictdoor.STORE, onlinedict.STORE, onlinedict.SWITCH, onlinedict.FETCH)
        lookup.DICT_DIR = self.dicts
        dictdoor.STORE = os.path.join(self.tmp, 'kept')
        onlinedict.STORE = os.path.join(self.tmp, 'online')
        onlinedict.SWITCH = os.path.join(self.tmp, 'config', 'online-dictionaries.json')
        self.asked = []
        onlinedict.FETCH = lambda url: self.asked.append(url) or (500, b'', None)

    def post(self, body):
        h = Handler(body)
        dictdoor._api(h, 'POST', 'captured', lambda: set())
        return h.out


@test("dictionary: captured: the row is read in the persons browser never asked")
def _(t):
    me = Capture(t)
    look = Look()
    r = onlinedict.row('fa', 'dehkhoda')
    t.ok(r is not None, 'no Dehkhoda row')
    look.eq(r['kind'], 'capture')
    look.eq(r['page'], 'https://dehkhoda.ut.ac.ir/en/dictionary/{word}')
    d = onlinedict.ask('fa', 'dehkhoda', WORD)
    t.eq(me.asked, [], 'the server asked Dehkhoda')
    look.lacks(d['state'], ('entry', 'absent', 'list'))
    look.said(t, "the row is read in the persons browser never asked")


@test("dictionary: captured: a capture is read kept and an entry of its own")
def _(t):
    me = Capture(t)
    look = Look()
    status, d = me.post({'lang': 'fa', 'key': 'dehkhoda', 'capture': ONE})
    look.eq(status, 200)
    look.eq(d['state'], 'entry')
    look.eq(me.asked, [])
    e = d['entries'][0]
    look.eq(e['headword'], WORD)
    look.eq(e['pos'], 'اِ مصغر')
    t.eq([s['definition'] for s in e['senses']], ['قلمی خرد که بدان نویسند. (فرهنگ ساختگی)', 'نامی ساختگی برای گیاهی. (یادداشت ساختگی)', 'هر چیز باریک و دراز'], 'the senses not split at || or the repeated [pron] (pos) kept')
    look.eq(d['via'], 'your browser')
    look.eq(d['link'], URL)
    look.eq(d['ids'], ['online.dehkhoda:' + WORD])
    t.eq(onlinedict.kept('fa', 'dehkhoda', WORD)['state'], 'entry', 'not kept')
    x = dictdoor.entry('fa', d['ids'][0])
    look.eq(x['source']['name'], 'لغت\u200cنامهٔ دهخدا (online)')
    look.eq(len(x['senses']), 3)
    t.eq(x['source']['via'], 'your browser', "the entry page would say 'asked'")
    look.said(t, "a capture is read kept and an entry of its own")


@test("dictionary: captured: an entry read in the app says so")
def _(t):
    me = Capture(t)
    look = Look()
    for by, via in (('app', 'the app'), ('ext', 'your browser'), ('<b>', 'your browser')):
        _status, d = me.post({'lang': 'fa', 'key': 'dehkhoda', 'capture': ONE, 'by': by})
        look.eq((d['state'], d['via']), ('entry', via))
        look.eq(dictdoor.entry('fa', d['ids'][0])['source']['via'], via)
    look.said(t, "an entry read in the app says so")


@test("dictionary: captured: a senses opening run first its citations on request")
def _(t):
    me = Capture(t)
    look = Look()
    body = '[ قَ لَ مَ ] (اِ مصغر) خامه. کلک. نی کلک. چیزی ساختگی که شاعری ساختگی در بیتی ساختگی گفته است و بس. شاعرساختگی. || هر چیز باریک و دراز.'
    status, d = me.post({'lang': 'fa', 'key': 'dehkhoda', 'capture': capture([block('900002', body)])})
    look.eq(status, 200)
    x = dictdoor.entry('fa', d['ids'][0], 'en')
    look.eq([(s['definition'], s['citations']) for s in x['senses']], [('خامه. کلک. نی کلک.', 'چیزی ساختگی که شاعری ساختگی در بیتی ساختگی گفته است و بس. شاعرساختگی'), ('هر چیز باریک و دراز', '')])
    look.eq([(s['key'], bool(s.get('cite'))) for s in x['sentences']], [('s1', False), ('s1.c', True), ('s2', False)])
    look.eq([s['key'] for s in dictdoor._work(x, 'fa', 'en')], ['s1', 's2'])
    look.eq([s['key'] for s in dictdoor._work(x, 'fa', 'en', cites=True)], ['s1', 's1.c', 's2'])
    look.eq([s['key'] for s in dictdoor._work(x, 'fa', 'en', keys=['s1.c'])], ['s1.c'])
    look.said(t, "a senses opening run first its citations on request")


@test("dictionary: captured: the opening run is cut only before a citation")
def _(t):
    me = Capture(t)
    look = Look()
    rule = onlinedict.row('fa', 'dehkhoda')['senses_open']
    cut = onlinedict.opening_run
    t.eq(cut('الف. ب پ. ت ث ج.', rule), ('الف. ب پ. ت ث ج.', ''), 'no citation: whole')
    t.eq(cut('یک دو سه چهار پنج. الف. ' + 'واژه ' * 9 + 'تمام.', rule)[1], '', 'no run: whole')
    look.eq(cut('الف. ب. ' + 'واژه ' * 9 + 'تمام.', rule), ('الف. ب.', 'واژه ' * 9 + 'تمام.'))
    look.eq(cut('الف. ب.', None), ('الف. ب.', ''))
    import json
    with open(os.path.join(os.path.dirname(HERE), 'lib', 'onlinedicts.json'), encoding='utf-8') as f:
        rows = json.load(f)['dicts']
    for r in rows:
        look.eq(bool(r.get('senses_open')), r['key'] == 'dehkhoda')
    look.said(t, "the opening run is cut only before a citation")


@test("dictionary: captured: homographs and other dictionaries")
def _(t):
    me = Capture(t)
    look = Look()
    c = capture([block('1', 'معنی یکم ساختگی.'), block('2', 'معنی دوم ساختگی.'), block('3', 'از فرهنگی دیگر.', dictionary='فرهنگ ساختگی دیگر')], summary={'shown': 3, 'total': 7})
    d = onlinedict.captured('fa', 'dehkhoda', c)
    look.eq([(e['homograph'], e['senses'][0]['definition']) for e in d['entries']], [('1', 'معنی یکم ساختگی'), ('2', 'معنی دوم ساختگی')])
    t.eq(d['others'], 1, "another dictionary's block was read as Dehkhoda's")
    look.eq(d['more'], 4)
    two = dictdoor.entry('fa', onlinedict.entry_id('fa', 'dehkhoda', WORD, None, 1))
    t.eq([s['definition'] for s in two['senses']], ['معنی دوم ساختگی'], 'two entries merged')
    look.said(t, "homographs and other dictionaries")


@test("dictionary: captured: no entry is said and kept a day")
def _(t):
    me = Capture(t)
    look = Look()
    d = onlinedict.captured('fa', 'dehkhoda', capture(state='absent'))
    look.eq(d['state'], 'absent')
    look.has('has no entry for', d['said'])
    look.eq(onlinedict.kept('fa', 'dehkhoda', WORD)['state'], 'absent')
    look.said(t, "no entry is said and kept a day")


@test("dictionary: captured: what fails a check is unreadable and nothing is kept")
def _(t):
    me = Capture(t)
    look = Look()
    bad = {'another site': capture(ONE['content']['blocks'], url='https://example.org/en/dictionary/' + urllib.parse.quote(WORD)), "another word's page": capture(ONE['content']['blocks'], url=URL.rsplit('/', 1)[0] + '/' + urllib.parse.quote('قلم')), 'a query on it': capture(ONE['content']['blocks'], url=URL + '?x=1'), 'another source': dict(ONE, source='tdk'), 'a state not known': dict(ONE, state='maybe'), 'absent with content': dict(ONE, state='absent'), 'markup in a field': capture([dict(block('1', 'x'), body=['not', 'a string'])]), 'too many blocks': capture([block(str(i), 'معنی.') for i in range(101)]), 'too big': capture([block('1', 'ا' * 200001)]), 'no blocks': capture([]), 'not an object': 'a string'}
    for why, c in bad.items():
        d = onlinedict.captured('fa', 'dehkhoda', c)
        look.eq(d['state'], 'unreadable')
        look.eq(onlinedict.kept('fa', 'dehkhoda', WORD), None)
    status, d = me.post({'lang': 'fa', 'key': 'tdk', 'capture': ONE})
    t.ok(d['state'] not in ('entry', 'absent'), 'a capture taken for a row that is asked by the server')
    look.said(t, "what fails a check is unreadable and nothing is kept")


@test("dictionary: captured: a capture shortened by the capturer says so")
def _(t):
    me = Capture(t)
    look = Look()
    c = capture([block('1', 'معنی یکم ساختگی.'), block('2', 'معنی دوم ساختگی.')])
    c['truncated'] = {'kept': 2, 'of': 9}
    d = onlinedict.captured('fa', 'dehkhoda', c)
    look.eq(d['state'], 'entry')
    look.eq(d['truncated'], {'kept': 2, 'of': 9})
    look.eq(onlinedict.kept('fa', 'dehkhoda', WORD)['truncated'], {'kept': 2, 'of': 9})
    for bad in ({'kept': 3, 'of': 9}, {'kept': 2, 'of': 2}, {'kept': '2', 'of': 9}, [2, 9]):
        c['truncated'] = bad
        look.eq(onlinedict.captured('fa', 'dehkhoda', c)['state'], 'unreadable')
    look.said(t, "a capture shortened by the capturer says so")


@test("dictionary: captured: unreadable from the capturer is said and nothing kept")
def _(t):
    me = Capture(t)
    look = Look()
    d = onlinedict.captured('fa', 'dehkhoda', {'state': 'unreadable', 'source': 'dehkhoda', 'word': WORD, 'url': URL, 'content': None})
    look.eq(d['state'], 'unreadable')
    look.has('too long', d['said'])
    look.eq(onlinedict.kept('fa', 'dehkhoda', WORD), None)
    look.said(t, "unreadable from the capturer is said and nothing kept")


@test("dictionary: captured: switched off nothing is kept")
def _(t):
    me = Capture(t)
    look = Look()
    onlinedict.set_switch(False)
    d = onlinedict.captured('fa', 'dehkhoda', ONE)
    look.eq(d['state'], 'off')
    look.eq(onlinedict.kept('fa', 'dehkhoda', WORD), None)
    look.said(t, "switched off nothing is kept")


@test("dictionary: captured: the door lists the row with the extension offer")
def _(t):
    me = Capture(t)
    look = Look()
    h = Handler({})
    h.path = '/dictionary/api/online?lang=fa&q=' + urllib.parse.quote(WORD)
    dictdoor._api(h, 'GET', 'online', lambda: set())
    status, d = h.out
    t.eq([(r['key'], r['kind'], r.get('page')) for r in d['rows']], [('dehkhoda', 'capture', 'https://dehkhoda.ut.ac.ir/en/dictionary/{word}')], "the page needs the word's address to open it")
    look.has('link_xpi', d)
    look.eq(me.asked, [])
    look.said(t, "the door lists the row with the extension offer")
