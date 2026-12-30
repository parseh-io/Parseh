// SPDX-License-Identifier: GPL-3.0-or-later
// THE RESULT PAGE'S CARDS (the owner, 2026-12-26: "the whole dict is only showing the entry itself ... it should have
// also shown upon request the translation and glossing of the entry"), driven in a browser on the fixtures
// (tests/dictdoor_harness.py fixture --bilingual), computer and phone width:
//   - every entry on the result page (own dictionaries, the bilingual section) carries Translate and Gloss with
//     Parseh, and "All N senses" where it has more than the one it shows
//   - with nothing on this computer to translate the pair, the button stays and says why, with the way to
//     Settings -> Reading help
//   - one store: a translation kept from the entry's page shows on the card, and one kept from the card shows on
//     the entry's page
//   - EACH TEXT IN ITS OWN LANGUAGE (the coordinator's reader, 12-26): on the bilingual شدن (English definitions, a
//     Persian example) a stub translator records what the page sends -- a reader of English: the Persian example
//     alone, from Persian; a reader of Italian: the same, and the English definitions never (the owner, 12-30); the
//     definition's words lead to the English search
//   - ONLY THE LANGUAGE LOOKED UP (the owner, 2026-12-30): a reader of Italian is offered nothing on English definitions, on
//     the card or the page; what was kept of them before is still shown
//   - THE REVIEW BY AN AI ASSISTANT at the door (a second server, casa's gloss seeded with one doubtful chunk,
//     DD_SEED_REVIEW): Have an AI assistant review the glosses… on the entry's page, the folder prepared, a canned answers.jsonl taken
//     in, the change shown on the page, and taken back
//   - THE WRITTEN DATABASE (the owner, 12-26: "additional dictionary entries"; a Persian file of two rows,
//     DD_WRITTEN): its section after the bilingual one under "Written entries (AI model)" with its credit whole, its
//     entry a link to its own page, explained in English, its example's translation said as a person's; Italian
//     (no file) shows nothing of it
//   - THE TIME BEFORE A PRESS: a pair never timed here says so and asks (Start / Not now)
//   deno run --allow-all tests/dictdoor_cards.mjs        (CHROME_BIN, PARSEH_PYTHON)
import { chromium } from 'npm:playwright-core@1.52.0';
import { check as soft, helper, onPage as whenPage, sleep, still, done } from './lib/check.mjs';
import { startServer } from './lib/server.mjs';

const ROOT = await Deno.realPath(new URL('..', import.meta.url));
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const TMP = await Deno.makeTempDir({prefix: 'ddc-'});
// a soft check, as the suite's own was (its name first): a failure is said with what was seen and the suite goes on
const checked = (name, ok, detail) => soft(ok, name, ok || !detail ? undefined : detail);
await helper('the fixture dictionaries (tests/dictdoor_harness.py fixture --bilingual)', PY,
             ['tests/dictdoor_harness.py', 'fixture', TMP + '/dicts', '--bilingual'], {cwd: ROOT});
// two servers through the one launcher, each over its own tree and the fixture's dictionaries
const spawn = (tree, env) => startServer({harness: 'tests/dictdoor_harness.py', args: ['serve', TMP + '/' + tree, '{port}', TMP + '/dicts'],
  ready: '/dictionary/', stdout: 'null', env: Object.assign({DD_STAND_IN: 'none', PARSEH_NO_BROWSER: '1'}, env || {})});
const server = await spawn('tree', {DD_WRITTEN: '1'});
const server2 = await spawn('tree2', {DD_SEED_REVIEW: '1'});
const base = server.base, base2 = server2.base;
// THE PAGE AT REST: its entries and its words drawn and standing still (what the old 800 ms after the first section
// waited for: a section fills after its own answer)
const atRest = (p, what) => still(() => p.evaluate(() => [document.querySelectorAll('[data-dd-dict] li, ol.dd-senses li').length,
                                                         document.body.innerText.length]), what, {quiet: 500, ms: 20000});
const api = async (what, q) => (await fetch(`${base}/dictionary/api/${what}?` + new URLSearchParams(q))).json();
const post = async (what, body) => (await fetch(`${base}/dictionary/api/${what}`, {method: 'POST',
  headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)})).json();
const b = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true});
const errs = [], off = [];
try {
  for (const [form, vp] of [['computer', {width: 1280, height: 900}], ['phone width', {width: 390, height: 844}]]) {
    const ctx = await b.newContext({viewport: vp});
    await ctx.route(u => !/^(127\.0\.0\.1|localhost)$/.test(new URL(u).hostname), r => { off.push(r.request().url()); r.abort(); });
    const p = await ctx.newPage(); p.on('pageerror', e => errs.push(e.message));
    const ready = async () => { await p.locator('[data-dd-dict], .dd-why').first().waitFor({timeout: 60000}); await atRest(p, `${form}: the result page at rest`); };

    await p.goto(`${base}/dictionary/it/?q=casa`); await ready();
    // the result's entries (a card drawn with what was kept holds its sense's own list: not an entry)
    const cards = await p.locator('[data-dd-dict] li').evaluateAll(ls => ls.filter(l => !l.closest('ol.dd-senses')).map(l => ({
      src: l.closest('[data-dd-dict]').getAttribute('data-dd-dict'),
      tr: !!l.querySelector('[data-dd-card-act="translate"], [data-dd-translate]'),
      gl: !!l.querySelector('[data-dd-card-act="gloss"], [data-dd-gloss]'),
      all: (l.querySelector('[data-dd-all]') || {}).textContent || ''})));
    checked(`${form}: every entry with something to do on the result page carries Translate and Gloss with Parseh`,
      cards.length >= 2 && cards.filter(c => c.src !== 'it.bilingual').every(c => c.tr && c.gl) &&
      cards.some(c => c.src === 'it.bilingual'), JSON.stringify(cards));
    checked(`${form}: a card with more senses than it shows says so ("All 2 senses")`,
      cards.some(c => c.src === 'it.bilingual' && c.all === 'All 2 senses'), JSON.stringify(cards));

    // nothing to translate it on this computer: the button stays and says why (the own dictionary's card: the
    // bilingual one is translated below, through the store)
    const bi = p.locator('[data-dd-dict="it.wiktionary"] li').first();
    await bi.locator('[data-dd-card-act="translate"], [data-dd-translate]').first().click();
    // the answer, not "Looking for a translator…" before it (a race seen under load, 12-26)
    // (a timeout here is the check's red: the check below says what the card said)
    const noWhy = await bi.locator('[data-dd-said]').filter({hasText: /No translator/}).waitFor({timeout: 30000}).then(() => '', e => String(e.message).split('\n')[0]);
    const why = await bi.locator('[data-dd-said]').innerText().catch(() => '') || noWhy;
    checked(`${form}: with no translator here the card says why and the way to Reading help; its buttons stay`,
      /No translator/.test(why) && /Reading help/.test(why) && await bi.locator('[data-dd-translate]').count() === 1 &&
      await bi.locator('[data-dd-gloss]').count() === 1, why);

    // the bilingual card: its senses are English, the reader's language -- nothing to do: the note alone, no button
    // (the coordinator, 12-26, shot w4: a control with nothing to do is not offered)
    const bil = p.locator('[data-dd-dict="it.bilingual"] li').first();
    const bilSaid = await bil.locator('[data-dd-said]').first().innerText().catch(() => '');
    const bilBtns = await bil.locator('[data-dd-card-act], [data-dd-translate], [data-dd-gloss]').count();
    checked(`${form}: English senses for a reader of English: nothing to do, said so, and no button offered`,
      /Written in English, the language you read/.test(bilSaid) && bilBtns === 0, JSON.stringify([bilSaid, bilBtns]));

    // one store: kept from the entry's page (here through its own route), shown on the card; and the reverse
    const id = (await api('search', {lang: 'it', q: 'casa'})).groups.find(g => g.source === 'it.wiktionary').entries[0].id;
    const e = await api('entry', {lang: 'it', id, to: 'en'});
    const first = e.sentences.find(s => s.key === 's' + e.senses[0].n);
    await post('keep', {lang: 'it', id, to: 'en', kind: 'translation', items: [{hash: first.hash, text: 'KEPT ON THE ENTRY PAGE ' + form, by: {name: 'a test'}}]});
    await p.goto(`${base}/dictionary/it/?q=casa`); await ready();
    const onCard = await p.locator('[data-dd-dict="it.wiktionary"] li').first().locator('[data-dd-mt]').first().innerText().catch(() => '');
    checked(`${form}: a translation kept for the entry shows on its result card`, onCard.includes('KEPT ON THE ENTRY PAGE ' + form), onCard);
    await p.locator('[data-dd-dict="it.wiktionary"] li a.dd-head').first().click();
    await p.locator('ol.dd-senses').waitFor({timeout: 30000});
    const onPage = await p.locator('[data-dd-mt]').first().innerText().catch(() => '');
    checked(`${form}: and the entry's page shows the same translation`, onPage.includes('KEPT ON THE ENTRY PAGE ' + form), onPage);
    const width = await p.evaluate(() => [document.documentElement.scrollWidth, innerWidth]);
    checked(`${form}: nothing wider than the page`, width[0] <= width[1], JSON.stringify(width));
    // the written database
    await p.goto(`${base}/dictionary/fa/?q=${encodeURIComponent('دست')}`); await ready();
    const secs = await p.locator('[data-dd-dict]').evaluateAll(ds => ds.map(d => d.getAttribute('data-dd-dict')));
    checked(`${form}: written: its section after the bilingual one`, secs.includes('fa.written-en') &&
      secs.indexOf('fa.bilingual') < secs.indexOf('fa.written-en'), JSON.stringify(secs));
    const wsec = p.locator('[data-dd-dict="fa.written-en"]');
    const wtext = await wsec.innerText().catch(() => '');
    checked(`${form}: written: named, and its credit whole`, /Written entries \(AI model\)/.test(await p.content()) &&
      /AI model \(Claude Sonnet\)/.test(wtext) && /Not a published dictionary/.test(wtext), wtext.slice(0, 400));
    const whref = await wsec.locator('a.dd-head').first().getAttribute('href').catch(() => '');
    checked(`${form}: written: its entry links to its own page`, /\/dictionary\/fa\/e\/fa\.written(-en)?(%3A|:)\d+/.test(whref || ''), whref);
    if (whref) {
      await p.goto(base + whref); await p.locator('ol.dd-senses').waitFor({timeout: 60000}); await atRest(p, `${form}: the written entry's page at rest`);
      const def = p.locator('ol.dd-senses .dd-def').first();
      checked(`${form}: written: its page, explained in English`, (await def.getAttribute('lang')) === 'en' &&
        /hand/.test(await def.innerText()), await def.evaluate(d => d.outerHTML.slice(0, 200)));
      const by = await p.locator('.dd-ex .dd-by').first().innerText().catch(() => '');
      checked(`${form}: written: its example's translation is a person's`, by === '(a person’s translation, CoVoST 2)', by);
      checked(`${form}: written: Translate and Gloss on its page`, await p.locator('[data-dd-translate]').count() > 0 &&
        await p.locator('[data-dd-gloss]').count() > 0);
    }
    // THE TIME SAID BEFORE A PRESS (the coordinator, 12-26): this computer never timed the pair, so the entry page
    // says so and asks; Not now leaves everything as it was
    const cid = (await api('search', {lang: 'it', q: 'casa'})).groups.find(g => g.source === 'it.wiktionary').entries[0].id;
    await p.goto(`${base}/dictionary/it/e/${encodeURIComponent(cid)}`); await p.locator('ol.dd-senses').waitFor({timeout: 60000});
    await p.locator('[data-dd-gloss]').click();
    // (a timeout here is the check's red: the check below says what the page said)
    const noAsk = await p.locator('[data-dd-gloss-start]').waitFor({timeout: 30000}).then(() => '', e => String(e.message).split('\n')[0]);
    const ask = await p.locator('[data-dd-said]').innerText().catch(() => '') || noAsk;
    checked(`${form}: a press not timed yet says so before it starts, with Start and Not now`,
      /has not timed glossing Italian into English on this computer yet/.test(ask) &&
      await p.locator('[data-dd-gloss-start]').count() === 1 && await p.locator('[data-dd-gloss-not]').count() === 1, ask);
    await p.locator('[data-dd-gloss-not]').click().catch(() => {});
    checked(`${form}: Not now: nothing started, the button back`, !(await p.locator('[data-dd-gloss]').isDisabled()) &&
      (await p.locator('[data-dd-said]').innerText()).trim() === '');
    await p.goto(`${base}/dictionary/it/?q=casa`); await ready();
    checked(`${form}: written: a language with no file shows nothing of it`,
      await p.locator('[data-dd-dict$=".written"]').count() === 0 && !/Written entries/.test(await p.content()));
    await ctx.close();
  }
  for (const to of ['en', 'it']) {
    const ctx = await b.newContext({viewport: {width: 1280, height: 900}});
    await ctx.route(u => !/^(127\.0\.0\.1|localhost)$/.test(new URL(u).hostname), r => { off.push(r.request().url()); r.abort(); });
    // the stub translator: what it is asked to translate, from which language
    await ctx.route(/\/lib\/mt\.js$/, r => r.fulfill({contentType: 'application/javascript', body:
      'window.__asked = []; window.ParsehMT = {has: function () { return Promise.resolve({id: "stub"}); },' +
      ' reading: function (f, t, xs) { window.__asked.push([f, t, xs]); return Promise.resolve({text: xs.map(function (x) { return "T:" + x; }), by: {name: "stub"}}); }};'}));
    await ctx.addInitScript(t => localStorage.setItem('parseh_dict_to_fa', t), to);
    const p = await ctx.newPage(); p.on('pageerror', e => errs.push(e.message));
    const g = (await (await fetch(`${base}/dictionary/api/search?lang=fa&q=${encodeURIComponent('شدن')}`)).json()).groups.find(x => x.source === 'fa.bilingual');
    await p.goto(`${base}/dictionary/fa/e/${encodeURIComponent(g.entries[0].id)}`);
    await p.locator('ol.dd-senses').waitFor({timeout: 60000});
    const link = await p.locator('.dd-def .dd-w', {hasText: 'become'}).first().getAttribute('data-l');
    checked(`a reader of ${to}: the English definition's words lead to the English search`, link === 'en', String(link));
    await p.locator('[data-dd-translate]').click();
    // (each timeout here is the check's red: the check below says what was asked)
    const one = await whenPage(p, () => (window.__asked || []).length >= 1, null, `a reader of ${to}: the translator asked`, {ms: 30000})
      .then(() => '', e => e.message);
    // the answer drawn (the stub's "T:"), then a second press where the button still takes one: nothing is left for it
    const two = await whenPage(p, () => /T:/.test(document.body.innerText), null, `a reader of ${to}: the first answer drawn`, {ms: 30000})
      .then(() => '', e => e.message);
    if (await p.locator('[data-dd-translate]').isEnabled()) await p.locator('[data-dd-translate]').click();
    await sleep(1500);  // the thing held: one press asks once, and nothing is left -- no second ask in the 1.5 s after the first
    const asked = await p.evaluate(() => window.__asked || []);
    const want = [['fa', to, ['خسته شدم.']]];
    checked(`a reader of ${to}: only the text written in the word's language is translated, from it`,
      JSON.stringify(asked) === JSON.stringify(want), [JSON.stringify(asked), one, two].filter(Boolean).join('; '));
    if (to === 'en') {
      const said = await p.locator('[data-dd-said]').innerText();
      checked('a reader of en: the English definitions are not offered for translation', !/T:to become/.test(await p.locator('ol.dd-senses').innerText()), said);
    }
    await ctx.close();
  }
  {
    // ONLY WHAT IS WRITTEN IN THE LANGUAGE LOOKED UP (the owner, 2026-12-30), for a reader of a third one: شدن has English
    // definitions and a Persian example, ساختن English alone.  On the second server: the first one's store has the example translated already
    const ctx = await b.newContext({viewport: {width: 1280, height: 900}});
    await ctx.route(u => !/^(127\.0\.0\.1|localhost)$/.test(new URL(u).hostname), r => { off.push(r.request().url()); r.abort(); });
    await ctx.route(/\/lib\/mt\.js$/, r => r.fulfill({contentType: 'application/javascript', body:
      'window.__asked = []; window.ParsehMT = {has: function () { return Promise.resolve({id: "stub"}); },' +
      ' reading: function (f, t, xs) { window.__asked.push([f, t, xs]); return Promise.resolve({text: xs.map(function (x) { return "T:" + x; }), by: {name: "stub"}}); }};'}));
    await ctx.addInitScript(() => localStorage.setItem('parseh_dict_to_fa', 'it'));
    const p = await ctx.newPage(); p.on('pageerror', e => errs.push(e.message));
    const api2 = async (what, q) => (await fetch(`${base2}/dictionary/api/${what}?` + new URLSearchParams(q))).json();
    const idOf = async q => (await api2('search', {lang: 'fa', q})).groups.find(g => g.source === 'fa.bilingual').entries[0].id;
    const both = await idOf('شدن'), english = await idOf('ساختن');
    const NOTE = 'Written in English: Translate and Gloss with Parseh are for what is written in Persian.';
    const buttons = l => l.locator('[data-dd-card-act], [data-dd-translate], [data-dd-gloss], [data-pc]').count();
    const page = async id => { await p.goto(`${base2}/dictionary/fa/e/${encodeURIComponent(id)}`); await p.locator('ol.dd-senses').waitFor({timeout: 60000}); };
    const cardOf = async q => { await p.goto(`${base2}/dictionary/fa/?q=${encodeURIComponent(q)}`); await p.locator('[data-dd-dict="fa.bilingual"] [data-dd-card]').first().waitFor({timeout: 60000});
                                await atRest(p, 'the result page at rest'); return p.locator('[data-dd-dict="fa.bilingual"] li').first(); };
    const saidOn = l => l.locator('[data-dd-said]').first().innerText().catch(() => '');
    // English alone: a note and no button, on the card and on the page
    let c = await cardOf('ساختن');
    checked('another language: a card with English alone has the note and no button', await saidOn(c) === NOTE && await buttons(c) === 0, JSON.stringify([await saidOn(c), await buttons(c)]));
    await page(english);
    checked('another language: an entry with English alone has the note and no button', await saidOn(p) === NOTE && await buttons(p) === 0, JSON.stringify([await saidOn(p), await buttons(p)]));
    // both kinds: the Persian example is counted, timed and translated, the English never
    await page(both);
    const n = await saidOn(p), est = await api2('gloss-estimate', {lang: 'fa', id: both, to: 'it'});
    checked('another language: one passage is counted, and one sentence timed for the gloss', n === '1 passage' && est.sentences === 1 && est.left === 0, JSON.stringify([n, est]));
    c = await cardOf('شدن');
    await c.locator('[data-dd-card-act="translate"]').click();
    const drawn = await whenPage(p, () => /T:/.test(document.body.innerText), null, 'the translation drawn', {ms: 30000}).then(() => '', e => e.message);
    const asked = JSON.stringify(await p.evaluate(() => window.__asked));
    checked('another language: the card asks for the Persian example alone, and is then done', asked === JSON.stringify([['fa', 'it', ['خسته شدم.']]]) &&
      (await c.locator('[data-dd-translate]').innerText()) === 'Translated', [asked, drawn].join(' '));
    // what an older Parseh kept of the English is still shown, with nothing offered on it
    const e = await api2('entry', {lang: 'fa', id: both, to: 'it'}), en = e.sentences.find(s => s.key === 's0');
    await fetch(`${base2}/dictionary/api/keep`, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({lang: 'fa', id: both, to: 'it', kind: 'translation', items: [{hash: en.hash, text: 'KEPT FROM BEFORE', by: {name: 'a test'}}]})});
    await p.route('**/dictionary/api/entry?*', async r => { const x = await (await r.fetch()).json();
      x.kept.gloss[en.hash] = {chunks: [{fa: 'to become', en: 'GLOSSED BEFORE'}], alone: true, better: ['the translator']}; return r.fulfill({json: x}); });
    await page(both);
    const all = await p.locator('ol.dd-senses').innerText();
    checked('another language: a translation and a gloss kept from before are shown, and no "Gloss again" with them', all.includes('KEPT FROM BEFORE') && all.includes('GLOSSED BEFORE') &&
      await p.locator('[data-dd-again-gloss], [data-dd-pair-needs]').count() === 0, all);
    await ctx.close();
  }
  {
    // THE REVIEW: the entry's page, the dialog, the folder, a canned answer, taken in and taken back
    const ctx = await b.newContext({viewport: {width: 1280, height: 900}});
    await ctx.route(u => !/^(127\.0\.0\.1|localhost)$/.test(new URL(u).hostname), r => { off.push(r.request().url()); r.abort(); });
    const p = await ctx.newPage(); p.on('pageerror', e => errs.push(e.message));
    const g = (await (await fetch(`${base2}/dictionary/api/search?lang=it&q=casa`)).json()).groups.find(x => x.source === 'it.wiktionary');
    await p.goto(`${base2}/dictionary/it/e/${encodeURIComponent(g.entries[0].id)}`);
    await p.locator('ol.dd-senses').waitFor({timeout: 60000});
    const marked = await p.locator('.dd-doubt').evaluateAll(l => l.map(e => e.querySelector('.dd-fa').textContent + ' | ' + e.title));
    checked('unsure: marked by the reader\'s decision, with its reason, and not a chunk that only has a record',
      marked.length === 1 && /^destinato ad abitazione\. \| .*name none of its words/.test(marked[0]), JSON.stringify(marked));
    // a gloss that ends offers the review at once: the page kept the answer from before the gloss till a reload
    await p.route('**/dictionary/api/entry?*', async r => { const x = await (await r.fetch()).json(); x.review = {chunks: 0}; x.kept.gloss = {}; return r.fulfill({json: x}); });
    await p.route('**/dictionary/api/gloss', r => r.fulfill({json: {ok: true, task: 'ended'}}));
    await p.reload(); await p.locator('ol.dd-senses').waitFor();
    // (a0.8.8: the button stands on every gloss, so what is measured is the entry without its gloss)
    const before = await p.locator('[data-dd-review]').count();
    await p.locator('[data-dd-gloss],[data-dd-again-gloss]').first().click();
    if (await p.locator('[data-dd-gloss-start]').waitFor({timeout: 3000}).then(() => true, () => false)) await p.locator('[data-dd-gloss-start]').click();
    checked('review: offered as soon as a gloss ends, without a reload',
      before === 0 && await p.locator('[data-dd-review]').waitFor({timeout: 10000}).then(() => true, () => false), 'before: ' + before);
    await p.unroute('**/dictionary/api/entry?*'); await p.unroute('**/dictionary/api/gloss');
    await p.reload(); await p.locator('ol.dd-senses').waitFor();
    const rb = p.locator('[data-dd-review]');
    checked('review: the entry\'s page offers "Have an AI assistant review the glosses…" once it is glossed',
      await rb.count() === 1 && (await rb.innerText()).trim() === 'Have an AI assistant review the glosses…', String(await rb.count()));
    if (await rb.count()) {
      const drawn = await p.locator('.dd-doubt').count();
      const dc = p.locator('.dd-doubt').first(), say = p.locator('.dd-doubt-say');
      await dc.click();
      const told = await say.count() ? await say.innerText() : '';
      await dc.press('Enter');
      checked('a chunk Parseh was not sure of says why on a press, and puts it away on the next',
        /not sure of this one: .*name none of its words\.$/.test(told) && await say.count() === 0, JSON.stringify(told));
      await rb.click();
      await p.getByRole('button', {name: 'Prepare the folder'}).waitFor();
      const says = (await p.locator('.pr-box').innerText()).replace(/\s+/g, ' ');
      checked('review: the dialog counts what the page marks, and says what each level would send',
        drawn === 1 && /unsure of 1 of the 4 glosses here: the ones marked\./.test(says) && /Only what Parseh doubted.*1 passage, about.*Also what looks odd.*Everything.*4 passages/.test(says), drawn + ' marked: ' + says.slice(0, 420));
      await p.setViewportSize({width: 390, height: 844});
      const ys = await p.evaluate(() => ['pr-kshare', 'pr-kcount'].map(id => { const c = e => { const r = e.getBoundingClientRect(); return r.top + r.height / 2; };
        return Math.round(Math.abs(c(document.getElementById(id)) - c(document.querySelector(`label[for=${id}]`)))); }));
      checked('review: at 390 px each choice\'s button stands on its own words\' line', Math.max(...ys) < 12, 'px apart: ' + ys);
      await p.setViewportSize({width: 1280, height: 900});
      await p.getByRole('button', {name: 'Prepare the folder'}).click();
      const path = (await p.locator('.pr-path').first().innerText({timeout: 30000})).trim();
      const line = JSON.parse((await Deno.readTextFile(path + '/chunks.jsonl')).split('\n')[0]);
      checked('review: the folder holds the doubtful passage and Parseh launches nothing',
        line.fa === 'destinato ad abitazione.' && (await Deno.stat(path + '/skill/SKILL.md')).isFile, JSON.stringify(line));
      await Deno.writeTextFile(path + '/answers.jsonl', JSON.stringify({id: line.id, fa: line.fa, en: 'meant to be lived in', class: 'free'}) + '\n');
      await p.getByRole('button', {name: 'Take the answers in'}).click();
      const st = await p.locator('.pr-said').filter({hasText: 'Taken in'}).first().innerText({timeout: 30000}).catch(() => '');
      checked('review: the canned answer is taken in (1 changed)', /1 changed/.test(st), st);
      await p.getByRole('button', {name: 'Close'}).click();
      // the old 1.5 s: the entry fetched again on Close and drawn with the reviewed gloss (a timeout is the check's red)
      const unreviewed = await whenPage(p, () => ((document.querySelector('ol.dd-senses') || {}).innerText || '').includes('meant to be lived in'), null,
                                        'review: the entry drawn again after Close', {ms: 15000}).then(() => '', e => e.message);
      const gl = await p.locator('ol.dd-senses').innerText();
      checked('review: the entry\'s page shows the reviewed gloss', gl.includes('meant to be lived in'), [gl.slice(0, 300), unreviewed].filter(Boolean).join('; '));
      await p.locator('[data-dd-review]').click().catch(() => {});
      const back = p.getByRole('button', {name: 'Take back'});
      // (each timeout here is the check's red: the check below says what the entry shows)
      const noBack = await back.first().waitFor({timeout: 30000}).then(() => '', e => String(e.message).split('\n')[0]);
      // the old 800 ms: the server's answer to Take back (lib/glossreview.js asks 'back', then draws its list again)
      const answered = p.waitForResponse(r => /\/dictionary\/api\/review\/back/.test(r.url()), {timeout: 30000}).then(() => '', e => String(e.message).split('\n')[0]);
      await back.first().click().catch(() => {});
      const unanswered = noBack || await answered;
      await p.getByRole('button', {name: 'Close'}).click().catch(() => {});
      // the old 1.5 s: the entry fetched again on Close and drawn as it was
      const undrawn = await whenPage(p, () => { const t = (document.querySelector('ol.dd-senses') || {}).innerText || '';
                                                return t.includes('for a dwelling') && !t.includes('meant to be lived in'); }, null,
                                     'review: the entry drawn again after the take-back', {ms: 15000}).then(() => '', e => e.message);
      const gl2 = await p.locator('ol.dd-senses').innerText();
      checked('review: a change is taken back, the gloss as it was', gl2.includes('for a dwelling') && !gl2.includes('meant to be lived in'),
            [gl2.slice(0, 300), unanswered, undrawn].filter(Boolean).join('; '));
    }
    await ctx.close();
  }
  checked('no page error', errs.length === 0, JSON.stringify(errs));
  checked('no request off the computer', off.length === 0, JSON.stringify(off));
} finally {
  await b.close();
  for (const sv of [server, server2]) await sv.stop();
  await Deno.remove(TMP, {recursive: true});
}
done();
