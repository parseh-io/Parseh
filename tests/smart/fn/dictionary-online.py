# SPDX-License-Identifier: GPL-3.0-or-later
"""Online dictionaries in the Dictionary door (a0.8.7, lib/onlinedict.py, docs/dictionary.md "Online dictionaries"):
one reader per kind of answer, each site's particulars as data, on INVENTED fixtures in each site's structure (the
live sites are never asked here).  Nothing is asked before a press; an answer is kept on the install and shown from
there; a word the site lacks is said and remembered a day; what cannot be read fails closed with the link; offline
is said at once; the switch off sends nothing; a fetched entry has its own Translate and Gloss."""
from unittest import mock
import json
import os
import time
import urllib.error
import urllib.parse

import dictdoor
import dictdoor_harness
from fn import test
import glossing
import lookup
import onlinedict
import scene
import texts

back, Look = scene.LOADED["dictionary-fn"].back, scene.LOADED["dictionary-fn"].Look


TDK = json.dumps([{"madde": "kalem", "anlamlarListe": [
    {"anlam": "Yazı yazmaya yarayan uzun araç.", "ozelliklerTek": [{"tam_adi": "isim"}],
     "orneklerListe": [{"ornek": "Kalemini masada unuttu.", "yazar": [{"tam_adi": "Uydurma Yazar"}]},
                       {"ornek": "Kalem kırıldı.", "yazar": [{"tam_adi": ""}]}, {"ornek": "Bir kalem aldı."}]},
    {"anlam": "Bir işin bölümü.", "orneklerListe": []}]}], ensure_ascii=False)


TDK_NONE = json.dumps({"error": "Sonuç bulunamadı"}, ensure_ascii=False)


TLFI_ENTRY = ("<div id='TLFI_1'><div class='s-header'><h2 class='s-entry'>PLUME</h2><span class='s-pos'>substantif "
              "féminin</span></div><div role='list' class='s-root-structure'><div role='listitem' class='s-structure-item'>"
              "<span class='s-structure-num'>A. —</span> <span class='s-definition'>Instrument inventé pour écrire.</span> "
              "<span class='s-inline-example'><span class='t-i'>Il prit sa plume et écrivit.</span></span>"
              "<div role='list' class='s-structure'><div role='listitem' class='s-structure-item'><span class='s-structure-num'>1."
              "</span> <span class='s-definition'>Sens second inventé.</span></div></div></div></div></div>")


TLFI = ("<!doctype html><html><head><title>Définition de PLUME</title><script>window.__PINIA__=" +
        json.dumps({"payload": {"responses": {"entry:plume::": {"header": {}, "content": [
            {"id": "tlfi", "content": [TLFI_ENTRY]}, {"id": "wiktionnaire", "content": ["<div>autre</div>"]}]}}}}) +
        "</script></head><body></body></html>")


TLFI_NONE = ("<html><head><script>window.__PINIA__=" + json.dumps({"payload": {"responses": {"entry:zzz::": {
    "content": [{"id": "wiktionnaire", "content": ["<div>autre</div>"]}]}}}}) + "</script></head></html>")


DCVB = ('<html><body><p class="body"><span class="title">PLOMA </span><I>f.: </I>cast. <I>pluma.</I><br />I. || <B>1. '
        '</B>Instrument inventat per escriure. <span class="estreta">Prengué la ploma i escriví, </span>Autor Inventat 12. '
        '<span class="bolditalic">Ploma de gall: </span>expressió inventada. <br />|| <B>2. </B>Segon sentit inventat.'
        '</p></body></html>').encode("iso-8859-1")


DCVB_NONE = "<html><body><p>No s'ha trobat cap entrada que coincideixi amb aquesta paraula</p></body></html>".encode("iso-8859-1")


DOHA_LIST = ('<html dir="rtl"><body><div class="dictionary_container"><section class="dictionary_seo-entry ssr-seo-entry">'
             '<h1 class="dictionary_seo-entry__headword">يوجد أكثر من مدخل مطابق: قلم</h1><ul>'
             '<li><a href="/dictionary/%D9%82%D9%8E%D9%84%D9%8E%D9%85">قَلَم</a></li>'
             '<li><a href="/dictionary/%D9%82%D9%8E%D9%84%D9%91%D9%8E%D9%85">قَلَّم</a></li></ul></section></div></body></html>')


DOHA_ENTRY = ('<html dir="rtl"><body><article class="dictionary_seo-entry ssr-seo-entry"><h1 class="dictionary_seo-entry__headword">'
              'قَلَم</h1><p class="dictionary_seo-entry__root"><strong>الجذر:</strong> قلم</p><section class="dictionary_seo-entry__senses">'
              '<ul><li><strong>قبل 100هـ: </strong> القَلَمُ : أَدَاةٌ مُخْتَرَعَةٌ لِلكِتَابَةِ.</li></ul></section>'
              '<section class="dictionary_seo-entry__shawahid"><ul><li> شَاهِدٌ مُخْتَرَعٌ<span> — قَائِلٌ</span></li></ul></section>'
              '</article></body></html>')


class Online:

    def __init__(self, t):
        back(dictdoor, dictdoor_harness, glossing, lookup, onlinedict, texts)
        t.door()
        self.tmp = str(t.tmp)
        self.dicts = os.path.join(self.tmp, 'dict')
        dictdoor_harness.fixture(self.dicts)
        self.was = (lookup.DICT_DIR, dictdoor.STORE, onlinedict.STORE, onlinedict.SWITCH, onlinedict.FETCH, texts.STORE)
        texts.STORE = os.path.join(self.tmp, 'texts')
        lookup.DICT_DIR = self.dicts
        dictdoor.STORE = os.path.join(self.tmp, 'kept')
        onlinedict.STORE = os.path.join(self.tmp, 'online')
        onlinedict.SWITCH = os.path.join(self.tmp, 'config', 'online-dictionaries.json')
        self.asked = []
        self.pages = {}
        onlinedict.FETCH = self.fetch

    def fetch(self, url):
        self.asked.append(url)
        got = self.pages.get(urllib.parse.unquote(url, encoding='iso-8859-1' if 'dcvb' in url else 'utf-8'))
        if isinstance(got, Exception):
            raise got
        if got is None:
            return (404, b'', None)
        return (200, got if isinstance(got, bytes) else got.encode('utf-8'), 'utf-8')


@test("dictionary: online: the chosen four and dehkhoda and no other")
def _(t):
    me = Online(t)
    look = Look()
    look.eq({(r['lang'], r['key']) for r in onlinedict._rows()}, {('tr', 'tdk'), ('fr', 'tlfi'), ('ca', 'dcvb'), ('ar', 'doha'), ('fa', 'dehkhoda')})
    t.eq([r['kind'] for r in onlinedict.rows('fa')], ['capture'], 'Dehkhoda is read in your browser')
    look.eq(onlinedict.rows('it'), [])
    look.said(t, "the chosen four and dehkhoda and no other")


@test("dictionary: online: nothing is asked before a press")
def _(t):
    me = Online(t)
    look = Look()
    dictdoor.search('it', 'casa')
    dictdoor.search('fa', 'دست')
    dictdoor.entry('it', dictdoor.search('it', 'casa')['entries'][0]['id'])
    look.eq(me.asked, [])
    look.said(t, "nothing is asked before a press")


@test("dictionary: online: json kind")
def _(t):
    me = Online(t)
    look = Look()
    me.pages['https://sozluk.gov.tr/gts?ara=kalem'] = TDK
    d = onlinedict.ask('tr', 'tdk', 'kalem')
    look.eq(d['state'], 'entry')
    e = d['entries'][0]
    look.eq(e['headword'], 'kalem')
    look.eq([s['definition'] for s in e['senses']], ['Yazı yazmaya yarayan uzun araç.', 'Bir işin bölümü.'])
    look.eq([(c['text'], c['ref']) for c in onlinedict.as_entry('tr', 'tdk', d)['senses'][0]['cited']],
            [('Kalemini masada unuttu.', 'Uydurma Yazar'), ('Kalem kırıldı.', ''), ('Bir kalem aldı.', '')])      # who wrote it, where the site says
    look.eq(e['senses'][0]['labels'], ['isim'])
    look.eq(d['source']['name'], 'Güncel Türkçe Sözlük')
    look.ok(d['day'] and d['link'])
    look.said(t, "json kind")


@test("dictionary: online: page kind with the entry in a json state")
def _(t):
    me = Online(t)
    look = Look()
    me.pages['https://www.cnrtl.fr/definition/plume'] = TLFI
    d = onlinedict.ask('fr', 'tlfi', 'plume')
    e = d['entries'][0]
    look.eq((e['headword'], e['pos']), ('PLUME', 'substantif féminin'))
    look.eq([s['definition'] for s in e['senses']], ['Instrument inventé pour écrire.', 'Sens second inventé.'])
    look.eq(e['senses'][0]['examples'], ['Il prit sa plume et écrivit.'])
    look.said(t, "page kind with the entry in a json state")


@test("dictionary: online: page kind cut at its sense marker")
def _(t):
    me = Online(t)
    look = Look()
    me.pages['https://dcvb.iec.cat/results.asp?word=ploma'] = DCVB
    e = onlinedict.ask('ca', 'dcvb', 'ploma')['entries'][0]
    look.eq(e['headword'], 'PLOMA')
    look.eq(e['pos'], 'f.: cast. pluma')
    look.eq([(s['labels'], s['definition']) for s in e['senses']], [([], 'Instrument inventat per escriure'), (['Ploma de gall'], 'expressió inventada'), ([], 'Segon sentit inventat')])
    look.eq(e['senses'][0]['examples'], ['Prengué la ploma i escriví (Autor Inventat 12)'])
    look.said(t, "page kind cut at its sense marker")


@test("dictionary: online: homographs are entries of their own the spelling asked first")
def _(t):
    me = Online(t)
    look = Look()
    page = '<html><body><p class="body"><span class="title">1. </span><span class="title">MA </span><I>adj. </I>Primer sentit inventat.<span class="versaleta"> Etim.: </span>nota inventada.</p><p class="body"><span class="title">MÀ </span><I>f.: </I>cast. <I>mano.</I><br />I. || <B>1. </B>Part inventada del cos.</p></body></html>'.encode('iso-8859-1')
    me.pages['https://dcvb.iec.cat/results.asp?word=mà'] = page
    d = onlinedict.ask('ca', 'dcvb', 'mà')
    look.eq([(e['headword'], e.get('homograph')) for e in d['entries']], [('MÀ', ''), ('MA', '1')])
    t.eq([s_['definition'] for s_ in d['entries'][1]['senses']], ['adj. Primer sentit inventat'], 'an etymology note read as a sense')
    one = dictdoor.entry('ca', onlinedict.entry_id('ca', 'dcvb', 'mà', None, 1))
    look.eq(one['headword'], 'MA')
    t.eq([s_['definition'] for s_ in one['senses']], ['adj. Primer sentit inventat'], 'two entries merged')
    look.said(t, "homographs are entries of their own the spelling asked first")


@test("dictionary: online: the word is asked in the sites own encoding")
def _(t):
    me = Online(t)
    look = Look()
    onlinedict.ask('ca', 'dcvb', 'mà')
    look.eq(me.asked, ['https://dcvb.iec.cat/results.asp?word=m%E0'])
    look.ok(onlinedict.ask('ca', 'dcvb', 'mà')['link'].endswith('word=m%E0'))
    onlinedict.ask('tr', 'tdk', 'göz')
    look.eq(me.asked[-1], 'https://sozluk.gov.tr/gts?ara=g%C3%B6z')
    look.said(t, "the word is asked in the sites own encoding")


@test("dictionary: online: list kind one press one match")
def _(t):
    me = Online(t)
    look = Look()
    me.pages['https://www.dohadictionary.org/dictionary/قلم'] = DOHA_LIST
    d = onlinedict.ask('ar', 'doha', 'قلم')
    look.eq(d['state'], 'list')
    look.eq([x['headword'] for x in d['list']], ['قَلَم', 'قَلَّم'])
    t.eq(len(me.asked), 1, "a list's matches are never fetched by themselves")
    path = d['list'][0]['path']
    me.pages['https://www.dohadictionary.org' + urllib.parse.unquote(path)] = DOHA_ENTRY
    e = onlinedict.ask('ar', 'doha', 'قلم', path=path)
    look.eq(len(me.asked), 2)
    look.eq(e['entries'][0]['headword'], 'قَلَم')
    look.eq(e['entries'][0]['senses'][0]['labels'], ['قبل 100هـ'])
    look.has('أَدَاةٌ', e['entries'][0]['senses'][0]['definition'])
    look.eq(onlinedict.ask('ar', 'doha', 'قلم', path='https://elsewhere.example/x')['state'], 'unknown')
    t.eq(len(me.asked), 2, "an address that is not the site's own was asked")
    look.said(t, "list kind one press one match")


@test("dictionary: online: kept then fetch again")
def _(t):
    me = Online(t)
    look = Look()
    me.pages['https://sozluk.gov.tr/gts?ara=kalem'] = TDK
    onlinedict.ask('tr', 'tdk', 'kalem')
    again = onlinedict.ask('tr', 'tdk', 'kalem')
    look.ok(again.get('kept'))
    look.eq(len(me.asked), 1)
    onlinedict.ask('tr', 'tdk', 'kalem', again=True)
    look.eq(len(me.asked), 2)
    look.said(t, "kept then fetch again")


@test("dictionary: online: a word it lacks is said and remembered a day")
def _(t):
    me = Online(t)
    look = Look()
    me.pages['https://sozluk.gov.tr/gts?ara=zzz'] = TDK_NONE
    me.pages['https://www.cnrtl.fr/definition/zzz'] = TLFI_NONE
    me.pages['https://dcvb.iec.cat/results.asp?word=zzz'] = DCVB_NONE
    for code, key in (('tr', 'tdk'), ('fr', 'tlfi'), ('ca', 'dcvb')):
        d = onlinedict.ask(code, key, 'zzz')
        look.eq(d['state'], 'absent')
        look.has('no entry for zzz', d['said'])
    n = len(me.asked)
    look.eq(onlinedict.ask('tr', 'tdk', 'zzz')['state'], 'absent')
    t.eq(len(me.asked), n, 'asked again within the day')
    with mock.patch.object(time, 'time', lambda: time.monotonic() + 10 ** 10):
        look.eq(onlinedict.kept('tr', 'tdk', 'zzz'), None)
    look.said(t, "a word it lacks is said and remembered a day")


@test("dictionary: online: what cannot be read fails closed")
def _(t):
    me = Online(t)
    look = Look()
    me.pages['https://sozluk.gov.tr/gts?ara=kalem'] = '<html>a changed site</html>'
    me.pages['https://www.dohadictionary.org/dictionary/قلم'] = '<html><body>a changed site</body></html>'
    me.pages['https://dcvb.iec.cat/results.asp?word=kalem'] = b'<html><body><p>a changed site</p></body></html>'
    for code, key in (('tr', 'tdk'), ('ar', 'doha'), ('ca', 'dcvb')):
        d = onlinedict.ask(code, key, 'قلم' if code == 'ar' else 'kalem')
        look.eq(d['state'], 'unreadable')
        look.ok(d['link'].startswith('https://'))
        t.eq(onlinedict.kept(code, key, 'قلم' if code == 'ar' else 'kalem'), None, 'a failure was kept')
    look.said(t, "what cannot be read fails closed")


@test("dictionary: online: offline is said at once")
def _(t):
    me = Online(t)
    look = Look()
    me.pages['https://sozluk.gov.tr/gts?ara=kalem'] = urllib.error.URLError('no network')
    it = time.monotonic()
    d = onlinedict.ask('tr', 'tdk', 'kalem')
    look.ok(time.monotonic() - it < 1)
    look.eq(d['state'], 'offline')
    look.has('online dictionary, and it cannot be reached now', d['said'])
    look.said(t, "offline is said at once")


@test("dictionary: online: switched off nothing leaves")
def _(t):
    me = Online(t)
    look = Look()
    t.ok(onlinedict.switched_on(), 'on by default')
    onlinedict.set_switch(False)
    me.pages['https://sozluk.gov.tr/gts?ara=kalem'] = TDK
    look.eq(onlinedict.ask('tr', 'tdk', 'kalem')['state'], 'off')
    look.eq(me.asked, [])
    onlinedict.set_switch(True)
    look.eq(onlinedict.ask('tr', 'tdk', 'kalem')['state'], 'entry')
    look.said(t, "switched off nothing leaves")


@test("dictionary: online: a fetched entry has its page translate and gloss")
def _(t):
    me = Online(t)
    look = Look()
    me.pages['https://sozluk.gov.tr/gts?ara=kalem'] = TDK
    onlinedict.ask('tr', 'tdk', 'kalem')
    eid = onlinedict.entry_id('tr', 'tdk', 'kalem')
    e = dictdoor.entry('tr', eid)
    look.eq(e['headword'], 'kalem')
    look.ok(e['source']['online'])
    look.has('Türk Dil Kurumu', e['source']['credit'])
    hs = [s['hash'] for s in e['sentences']]
    look.eq(len(hs), 5)
    look.eq(dictdoor.keep('tr', eid, 'en', 'translation', {hs[0]: {'text': 'A long tool for writing.'}}), 1)
    def store(code, gloss, sentences, source, variety=None, again=False):
        for x in sentences:
            texts.keep_sentence(texts.code_of(code), gloss, x, {'chunks': [{'fa': x, 'en': 'x'}], 'by': 'parseh', 'made': {'levels': ['dictionary']}}, source)
        return 't'
    with mock.patch.object(texts, 'gloss_sentences', store):
        got = dictdoor.gloss('tr', eid, 'en')
    look.eq(set(got['gloss']), set(hs))
    t.eq(len(me.asked), 1, 'the entry page, Translate or Gloss asked the site')
    look.said(t, "a fetched entry has its page translate and gloss")
