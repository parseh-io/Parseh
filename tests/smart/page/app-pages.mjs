// SPDX-License-Identifier: GPL-3.0-or-later
/* EVERY PAGE OF THE APP MODE, WALKED (docs/app-ui.md part one; docs/app.md, docs/mobile.md "In the app mode").  Each page
   is opened once upright on a phone and once, with letters twice as large and Parseh's zoom at 200 %, on a tablet held
   sideways; the device is then turned through its seven forms under it, as a hand turns it.  A check is a rule, over the
   pages of its group and the forms: a red names the page and the form.  The looks: app-looks.mjs. */
import { page, APP_FORMS } from '../stage.mjs';
import { faint, look, nameless, insets, notch, letters, kitNames, namespace, controls, OPENED, GROUPS, ABSENT, book, goTo } from './app-looks.mjs';

const KIT = kitNames();
// what is asked for and may not be there: the timings of a book with no sound, the draft of no book yet
const REFUSED = [/\/timings\.json$/, /__add\/book\?book=$/, ABSENT];
const TITLES = {'the words': 'Words', 'the words, every language': 'Words', 'a pair of words': 'Words · Italian', 'a word': 'cane', 'studying words': 'Study', 'Your words': 'Your words', 'the dictionary': 'Dictionary'};
// the pages one step from the hub: their ← goes to it, and a ⌂ beside it would say the same twice
const HOME = ['the hub', 'the books', 'the videos', 'the decks', 'the documents', 'Settings', 'Review later', 'the words', 'the words, every language', 'the licences', 'the dictionary', 'the texts', 'Not on this device'];
/* a pointer over a word of a document opens its cloud, and a finger's tap opens the same one: a + that this walk's pointer finds is held to its
   size below ("the cloud over a word") */
const REPORTED = [['a Persian document', /^button\.tr-add «\+»/], ['the Persian editor', /^button\.tr-add «\+»/]];
const known = name => x => !REPORTED.some(([n, re]) => n === name && re.test(x));

/* the app's answer to an address that is another device's (lib/appframe.py absent_page): said, and the way home taken; its looks are walked
   with the rest, below */
for (const [form, path] of [['phone', t => t.notes.at['Not on this device']], ['tablet', () => '/settings/devices/']]) page('Not on this device: ' + form, {scene: 'app', form, open: true, refusals: [ABSENT, /\/settings\/devices\/$/]}, async t => {
  const to = path(t);
  await t.open(to);
  t.eq([await t.text('h1'), await t.text('main code'), await t.see(() => document.title), await t.see(() => location.pathname)], ['Not on this device', to, 'Not on this device', to], 'it says so, names the address, and stays at it');
  await t.press('main .m-btn'); await t.settle();
  t.eq([await t.see(() => location.pathname), await t.count('[data-app-absent]')], ['/', 0], '«To the start» opens the hub');
});

/* words a page of the app never says: there is no mouse, and the far end has a name.  The Licences page says once, of the
   optional sentence model, that it is fetched on a computer (the owner, 2026-12-24) */
const BAD = /\b(the computer|on a computer(?! of yours)|needs the computer|browser interface|click(?:ed|ing|s)?|hover(?:ing|s)?|mouse|press [A-Z]|anki|\.?apkg)\b/i;
// («a computer of yours» is Parseh's own word where the person picks which one a moment later: the glosses, the counts, the Texts)
// (and a Words pack is made on a computer: with none paired there is no name to say)
const KEPT = /^In sentmodel\/models\/, when you ask for it under Sentence model, in Settings, on a computer: /;


/* a sheet of Words is there only once it is asked for: its links and its words, in the three themes */
for (const [where, more] of [['the app', {scene: 'words/app/study', form: 'phone', open: true}], ['a computer', {scene: 'words/typed blank, another waiting', form: 'desk', open: true}]]) page('the ⓘ of a word being studied can be read: ' + where, more, async t => {
  await t.press('#btn-origin');
  for (const theme of ['light', 'dark', 'sepia']) { const links = await faint(t, theme, '.wd-sheet a[href]'), all = await faint(t, theme, '.wd-sheet'); t.eq([links.of > 0, links.out, all.out], [true, [], []], `${theme}: its links, and every word of it`); }
});

for (const form of ['phone', 'phone-sideways', 'tablet']) page('the cloud over a word, by a tap: ' + form, {scene: 'app', form, open: true, refusals: REFUSED}, async t => {
  await t.open(t.notes.at['a Persian document']);
  const tap = async () => { await t.see(() => { const e = document.querySelector('.sheet .fa[data-fa]'); e.scrollIntoView({block: 'center'}); e.setAttribute('data-here', ''); }); await t.settle(); await t.press('[data-here]'); };
  const finger = sel => t.see(s => { const r = document.querySelector(s).getBoundingClientRect(), c = document.querySelector('.fapal').getBoundingClientRect(); return [r.width >= 48, r.height >= 48, c.left >= 0 && c.right <= innerWidth && c.top >= 0 && c.bottom <= innerHeight]; }, sel);
  await tap();
  t.eq(await finger('.fapal .tr-add'), [true, true, true], `${form}: its + is a finger's, the cloud in the window`);
  await t.press('.fapal .tr-add', {scroll: false});
  t.eq(await finger('.fapal .tr-in'), [true, true, true], `${form}: so is the field it opens`);
  await t.fill('.fapal .tr-in', 'salām'); await t.key('Enter'); await t.settle(); await tap();
  t.eq([await t.text('.fapal .tr-val'), await finger('.fapal .tr-val')], ['salām', [true, true, true]], `${form}: and what was written, tapped to change it`);
});

for (const [group, names] of Object.entries(GROUPS)) {
  page(`every page: ${group}`, {scene: 'app', form: 'phone', dark: true, cookies: {parseh_mode: 'browser'}, refusals: REFUSED, storage: {parseh_mode: 'browser'}}, async t => {
    const b = book(), links = new Map();
    let pinned = 0;                                             // what of a bar was looked at (a page may have no pinned one)
    // what <html> says when <body> is first there
    await t.page.addInitScript(() => { new MutationObserver((_, o) => { if (!document.body) return; const h = document.documentElement; window.__first = [h.dataset.app, h.dataset.mode, h.dataset.form, !!window.Devkit, h.dataset.theme]; o.disconnect(); }).observe(document, {childList: true, subtree: true}); });
    for (const name of names) {
      await t.turn('phone');
      await notch(t);
      const prefs = t.holdAnswer(/GET \/__prefs/);
      await t.open(t.notes.at[(OPENED[name] || [name])[0]]);
      b.is('the app, the phone\'s form, the kit and the sepia paper are there before the page is drawn', name, JSON.stringify(await t.see(() => window.__first)) === '["android","mobile","narrow",true,"sepia"]', await t.see(() => window.__first));
      const paper = await t.see(() => getComputedStyle(document.body).backgroundColor);
      b.is('the first paint is sepia on a phone set dark, with the server still silent', name, ['rgb(236, 229, 212)', 'rgb(248, 243, 230)', 'rgb(248, 242, 226)'].includes(paper), paper);
      await prefs.go();
      if (OPENED[name]) await OPENED[name][1](t);
      const sheet = await t.count('.exa-sheet.dk-in,.dk-sheet.dk-in') > 0 || name === 'the reader, its contents', band = await t.count('.am-band') > 0;
      /* what no form changes */
      const said = s => { b.is('it is the app\'s mobile page, though the browser\'s was chosen', name, JSON.stringify(s.marks) === '["android","mobile",true]', s.marks);
        b.add('no Browser | Mobile switch, no install door, no keep layer', name, s.web);
        b.add('no word of a mouse, of a computer without its name, or of Anki', name, s.words.filter(x => BAD.test(x) && !(name === 'the licences' && KEPT.test(x)) && !/^A practice pack is made on a computer, /.test(x)).map(x => x.slice(0, 140)), s.words.length);
        for (const l of s.links) if (!links.has(l)) links.set(l, name); };
      said(await look(t, 'shows'));
      if (name === 'the licences') b.is('the one line that says "on a computer" is said once', name, (await look(t, 'shows')).words.filter(x => KEPT.test(x)).length === 1, 'not once');
      const ns = await t.see(namespace, KIT);
      b.add('nothing of the studio\'s is styled by the kit, nor of the kit\'s by the studio', name, ns.out.filter(known(name)), ns.of);
      for (const form of APP_FORMS) {
        const at = `${form}, ${name}`;
        await t.turn(form);
        await notch(t);
        await t.settle();
        const m = await look(t, 'bar'), W = t.size.w;
        b.is('one app bar, in one row, nothing off its edge', at, m.n === 1 && m.rows === 1 && m.over === 0, m);
        if (m.n) {
          b.is('the bar begins with ← to the parent, named; with the brand on the hub', at, name === 'the hub' ? m.brand && m.back === null : /^Back to \S/.test(m.back || ''), m);
          b.add('the bar\'s title is not said again by a heading beside it', at, m.twice);
          b.add('no other bar, no theme button and no second way back beside the app\'s bar', at, [...m.own, ...m.backs]);
          b.is('the player\'s ⛶ is in the bar\'s row, not in a strip under it', at, !m.strip, m);
          b.is(TITLES[name] ? `the bar says the page's title, "${TITLES[name]}"` : 'the bar\'s ⚙ is there where the page has settings', at, TITLES[name] ? m.title === TITLES[name] && m.titleShown && m.gear : m.gear || !/^(the (hub|books|videos|decks|documents|licences|texts|names of a (book|video))|a text|a channel|Review later)$/.test(name) || name === 'the hub', m);
          const toHub = name === 'the hub' || m.back === 'Back to the hub';
          if (HOME.includes(name)) b.is('← goes to the hub', at, toHub, m);
          b.is(toHub ? 'no ⌂ where ← is the way home' : '⌂ in the bar: 48 px, its name, nothing over it, to the hub', at,
            toHub ? m.home === null : m.home && (sheet || !m.home.small && (band || !m.home.under)) && /home/i.test(m.home.label) && /hub/i.test(m.home.title) && m.home.href === '/', m);
        }
        b.is('the page is as wide as the device, and no heading is cut', at, m.iw === W && m.sw <= W + 1 && !m.h1.length, m);
        const small = await look(t, 'small'), edges = await look(t, 'edges', insets(t));
        b.add('every tap area is 48 px', at, small.out.filter(known(name)), small.of);
        b.add('what a bar has to tap is clear of the notch and of the gesture bar', at, edges.out);
        pinned += edges.of;
        if (sheet) { const d = await look(t, 'dialog'); b.is('the open sheet is a named dialog with the focus in it', at, d && d.name && d.focusIn, d); }
        if (form !== 'phone' && form !== 'tablet-sideways') continue;
        const ax = await nameless(t);
        b.add('a screen reader is given a name for every control', at, ax.out, ax.of);
      }
      for (const theme of ['light', 'dark', 'sepia']) { const f = await faint(t, theme, 'main a[href]');       // (and the words that stand in it)
        b.add('every link, and every button that is one, can be read (4.5 : 1) in the three themes', `${name}, ${theme}`, f.out, /^(the (words|dictionary|licences|books)|a pair|Settings)/.test(name) ? f.of : 1); }
      /* a pointer over everything (a tablet's mouse): nothing comes that a finger would not see */
      await t.page.mouse.move(1, t.size.h - 1);
      const was = new Set([...await look(t, 'seen'), ...await look(t, 'seen')]);
      await look(t, 'hover', true);
      await t.settle();
      const now = new Set(await look(t, 'seen'));
      const spots = await t.see(c => [...document.querySelectorAll(c)].filter(e => __eyes.vis(e) && __eyes.on(e.getBoundingClientRect())).slice(0, 80).map(e => { const r = e.getBoundingClientRect(); return [Math.min(innerWidth - 1, r.left + r.width / 2), Math.min(innerHeight - 1, r.top + r.height / 2)]; }), controls);
      for (const [x, y] of spots) { await t.page.mouse.move(Math.max(0, x), Math.max(0, y)); for (const n of await look(t, 'seen')) now.add(n); }
      b.add('a hover shows no control a finger would not see', name, (await t.see(ids => ids.map(n => __eyes.say(__eyes.byId.get(n))), [...now].filter(n => !was.has(n)))).filter(known(name)), spots.length);
      await look(t, 'hover', false);
      await t.settle();
    }
    /* THE LINKS drawn on them: each is a page of the app's, the guide, or a file */
    await t.open('/');
    const lost = await t.see(async links => { const out = [], mine = Parseh.mode.pages.filter(p => typeof p.to === 'string' && !/^\/m\/kept/.test(p.to)).map(p => p.match);
      for (const [l, from] of links) { const r = await fetch(l), type = r.headers.get('content-type') || '', path = new URL(r.url).pathname;
        if (!r.ok) out.push(`${l} -> ${r.status} (from ${from})`);
        else if (/text\/html/.test(type) && !/^\/guide(\/|$)|^\/m\/(books|videos)\//.test(path) && !mine.some(m => m.test(path))) out.push(`${l} -> ${path}, a browser's page (from ${from})`); }
      return out; }, [...links]);
    b.add('every link leads to a page of the app, the guide or a file', group, lost, links.size);
    t.ok(pinned > names.length, 'the bars were looked at', pinned);
    b.say(t);
  });

  page(`every page, large: ${group}`, {scene: 'app', form: 'tablet-sideways', refusals: REFUSED, storage: {parseh_zoom: '200', parseh_theme: 'light'}}, async t => {
    const b = book();
    await letters(t, 2);
    for (const name of names) {
      await t.turn('tablet-sideways');
      await notch(t);
      await goTo(t, name);
      for (const form of [...APP_FORMS].reverse()) {
        const at = `${form}, ${name}`;
        await t.turn(form);
        await notch(t);
        await t.settle();
        const past = await t.sideways();
        b.add('no sideways scroll', at, past > 1 ? [`${past} px: ${await look(t, 'past')}`].filter(known(name)) : []);
        const cut = await look(t, 'cut'), small = await look(t, 'small');
        b.add('no text is cut', at, cut.out);
        b.add('every tap area is still 48 px', at, small.out.filter(known(name)), small.of);
      }
      const places = [];
      for (const theme of ['light', 'dark', 'sepia']) { await t.see(x => { document.documentElement.setAttribute('data-theme', x); }, theme); await t.settle(); places.push(await look(t, 'places')); }
      for (const [i, theme] of [[1, 'dark'], [2, 'sepia']]) b.add('everything stands where it stood in light, in dark and in sepia', `${theme}, ${name}`, places[i].filter((x, k) => x !== places[0][k]).slice(0, 5), places[0].length);
    }
    b.say(t);
  });
}
