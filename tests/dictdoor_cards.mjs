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
//     alone, from Persian; a reader of Italian: the Persian first, then the English definitions from English; the
//     definition's words lead to the English search
//   - THE REVIEW BY AN AI ASSISTANT at the door (a second server, casa's gloss seeded with one doubtful chunk,
//     DD_SEED_REVIEW): Have an LLM review it on the entry's page, the folder prepared, a canned answers.jsonl taken
//     in, the change shown on the page, and taken back
//   - THE WRITTEN DATABASE (the owner, 12-26: "additional dictionary entries"; a Persian file of two rows,
//     DD_WRITTEN): its section after the bilingual one under "Written entries (AI model)" with its credit whole, its
//     entry a link to its own page, explained in English, its example's translation said as a person's; Italian
//     (no file) shows nothing of it
//   - THE TIME BEFORE A PRESS: a pair never timed here says so and asks (Start / Not now)
//   deno run --allow-all tests/dictdoor_cards.mjs        (CHROME_BIN, PARSEH_PYTHON)
import { chromium } from 'npm:playwright-core@1.52.0';

const ROOT = await Deno.realPath(new URL('..', import.meta.url));
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const TMP = await Deno.makeTempDir({prefix: 'ddc-'});
const PORT = 20000 + Math.floor(Math.random() * 20000);
let passed = 0, failed = 0;
function check(name, ok, detail) {
  if (ok) { passed++; console.log('ok   ' + name); } else { failed++; console.log('FAIL ' + name + (detail ? '  ' + detail : '')); }
}
const run = async args => {
  const r = await new Deno.Command(PY, {args, cwd: ROOT, stdout: 'piped', stderr: 'piped'}).output();
  if (!r.success) throw new Error(new TextDecoder().decode(r.stderr));
};
await run(['tests/dictdoor_harness.py', 'fixture', TMP + '/dicts', '--bilingual']);
const spawn = (tree, port, env) => new Deno.Command(PY, {args: ['tests/dictdoor_harness.py', 'serve', TMP + '/' + tree, String(port), TMP + '/dicts'],
  cwd: ROOT, env: Object.assign({DD_STAND_IN: 'none', PARSEH_NO_BROWSER: '1'}, env || {}), stdout: 'null', stderr: 'piped'}).spawn();
const up = async at => {
  for (let i = 0; i < 120; i++) {
    try { if ((await fetch(at + '/dictionary/')).ok) return; } catch (_e) { /* not yet */ }
    await new Promise(r => setTimeout(r, 500));
  }
};
const server = spawn('tree', PORT, {DD_WRITTEN: '1'});
const server2 = spawn('tree2', PORT + 1, {DD_SEED_REVIEW: '1'});
const base = `http://127.0.0.1:${PORT}`, base2 = `http://127.0.0.1:${PORT + 1}`;
await up(base); await up(base2);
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
    const ready = async () => { await p.locator('[data-dd-dict], .dd-why').first().waitFor({timeout: 60000}); await p.waitForTimeout(800); };

    await p.goto(`${base}/dictionary/it/?q=casa`); await ready();
    // the result's entries (a card drawn with what was kept holds its sense's own list: not an entry)
    const cards = await p.locator('[data-dd-dict] li').evaluateAll(ls => ls.filter(l => !l.closest('ol.dd-senses')).map(l => ({
      src: l.closest('[data-dd-dict]').getAttribute('data-dd-dict'),
      tr: !!l.querySelector('[data-dd-card-act="translate"], [data-dd-translate]'),
      gl: !!l.querySelector('[data-dd-card-act="gloss"], [data-dd-gloss]'),
      all: (l.querySelector('[data-dd-all]') || {}).textContent || ''})));
    check(`${form}: every entry with something to do on the result page carries Translate and Gloss with Parseh`,
      cards.length >= 2 && cards.filter(c => c.src !== 'it.bilingual').every(c => c.tr && c.gl) &&
      cards.some(c => c.src === 'it.bilingual'), JSON.stringify(cards));
    check(`${form}: a card with more senses than it shows says so ("All 2 senses")`,
      cards.some(c => c.src === 'it.bilingual' && c.all === 'All 2 senses'), JSON.stringify(cards));

    // nothing to translate it on this computer: the button stays and says why (the own dictionary's card: the
    // bilingual one is translated below, through the store)
    const bi = p.locator('[data-dd-dict="it.wiktionary"] li').first();
    await bi.locator('[data-dd-card-act="translate"], [data-dd-translate]').first().click();
    // the answer, not "Looking for a translator…" before it (a race seen under load, 12-26)
    await bi.locator('[data-dd-said]').filter({hasText: /No translator/}).waitFor({timeout: 30000}).catch(() => {});
    const why = await bi.locator('[data-dd-said]').innerText().catch(() => '');
    check(`${form}: with no translator here the card says why and the way to Reading help; its buttons stay`,
      /No translator/.test(why) && /Reading help/.test(why) && await bi.locator('[data-dd-translate]').count() === 1 &&
      await bi.locator('[data-dd-gloss]').count() === 1, why);

    // the bilingual card: its senses are English, the reader's language -- nothing to do: the note alone, no button
    // (the coordinator, 12-26, shot w4: a control with nothing to do is not offered)
    const bil = p.locator('[data-dd-dict="it.bilingual"] li').first();
    const bilSaid = await bil.locator('[data-dd-said]').first().innerText().catch(() => '');
    const bilBtns = await bil.locator('[data-dd-card-act], [data-dd-translate], [data-dd-gloss]').count();
    check(`${form}: English senses for a reader of English: nothing to do, said so, and no button offered`,
      /Written in English, the language you read/.test(bilSaid) && bilBtns === 0, JSON.stringify([bilSaid, bilBtns]));

    // one store: kept from the entry's page (here through its own route), shown on the card; and the reverse
    const id = (await api('search', {lang: 'it', q: 'casa'})).groups.find(g => g.source === 'it.wiktionary').entries[0].id;
    const e = await api('entry', {lang: 'it', id, to: 'en'});
    const first = e.sentences.find(s => s.key === 's' + e.senses[0].n);
    await post('keep', {lang: 'it', id, to: 'en', kind: 'translation', items: [{hash: first.hash, text: 'KEPT ON THE ENTRY PAGE ' + form, by: {name: 'a test'}}]});
    await p.goto(`${base}/dictionary/it/?q=casa`); await ready();
    const onCard = await p.locator('[data-dd-dict="it.wiktionary"] li').first().locator('[data-dd-mt]').first().innerText().catch(() => '');
    check(`${form}: a translation kept for the entry shows on its result card`, onCard.includes('KEPT ON THE ENTRY PAGE ' + form), onCard);
    await p.locator('[data-dd-dict="it.wiktionary"] li a.dd-head').first().click();
    await p.locator('ol.dd-senses').waitFor({timeout: 30000});
    const onPage = await p.locator('[data-dd-mt]').first().innerText().catch(() => '');
    check(`${form}: and the entry's page shows the same translation`, onPage.includes('KEPT ON THE ENTRY PAGE ' + form), onPage);
    const width = await p.evaluate(() => [document.documentElement.scrollWidth, innerWidth]);
    check(`${form}: nothing wider than the page`, width[0] <= width[1], JSON.stringify(width));
    // the written database
    await p.goto(`${base}/dictionary/fa/?q=${encodeURIComponent('دست')}`); await ready();
    const secs = await p.locator('[data-dd-dict]').evaluateAll(ds => ds.map(d => d.getAttribute('data-dd-dict')));
    check(`${form}: written: its section after the bilingual one`, secs.includes('fa.written-en') &&
      secs.indexOf('fa.bilingual') < secs.indexOf('fa.written-en'), JSON.stringify(secs));
    const wsec = p.locator('[data-dd-dict="fa.written-en"]');
    const wtext = await wsec.innerText().catch(() => '');
    check(`${form}: written: named, and its credit whole`, /Written entries \(AI model\)/.test(await p.content()) &&
      /AI model \(Claude Sonnet\)/.test(wtext) && /Not a published dictionary/.test(wtext), wtext.slice(0, 400));
    const whref = await wsec.locator('a.dd-head').first().getAttribute('href').catch(() => '');
    check(`${form}: written: its entry links to its own page`, /\/dictionary\/fa\/e\/fa\.written(-en)?(%3A|:)\d+/.test(whref || ''), whref);
    if (whref) {
      await p.goto(base + whref); await p.locator('ol.dd-senses').waitFor({timeout: 60000}); await p.waitForTimeout(800);
      const def = p.locator('ol.dd-senses .dd-def').first();
      check(`${form}: written: its page, explained in English`, (await def.getAttribute('lang')) === 'en' &&
        /hand/.test(await def.innerText()), await def.evaluate(d => d.outerHTML.slice(0, 200)));
      const by = await p.locator('.dd-ex .dd-by').first().innerText().catch(() => '');
      check(`${form}: written: its example's translation is a person's`, by === '(a person’s translation, CoVoST 2)', by);
      check(`${form}: written: Translate and Gloss on its page`, await p.locator('[data-dd-translate]').count() > 0 &&
        await p.locator('[data-dd-gloss]').count() > 0);
    }
    // THE TIME SAID BEFORE A PRESS (the coordinator, 12-26): this computer never timed the pair, so the entry page
    // says so and asks; Not now leaves everything as it was
    const cid = (await api('search', {lang: 'it', q: 'casa'})).groups.find(g => g.source === 'it.wiktionary').entries[0].id;
    await p.goto(`${base}/dictionary/it/e/${encodeURIComponent(cid)}`); await p.locator('ol.dd-senses').waitFor({timeout: 60000});
    await p.locator('[data-dd-gloss]').click();
    await p.locator('[data-dd-gloss-start]').waitFor({timeout: 30000}).catch(() => {});
    const ask = await p.locator('[data-dd-said]').innerText().catch(() => '');
    check(`${form}: a press not timed yet says so before it starts, with Start and Not now`,
      /has not timed glossing Italian into English on this computer yet/.test(ask) &&
      await p.locator('[data-dd-gloss-start]').count() === 1 && await p.locator('[data-dd-gloss-not]').count() === 1, ask);
    await p.locator('[data-dd-gloss-not]').click().catch(() => {});
    check(`${form}: Not now: nothing started, the button back`, !(await p.locator('[data-dd-gloss]').isDisabled()) &&
      (await p.locator('[data-dd-said]').innerText()).trim() === '');
    await p.goto(`${base}/dictionary/it/?q=casa`); await ready();
    check(`${form}: written: a language with no file shows nothing of it`,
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
    check(`a reader of ${to}: the English definition's words lead to the English search`, link === 'en', String(link));
    await p.locator('[data-dd-translate]').click();
    await p.waitForFunction(() => (window.__asked || []).length >= 1, null, {timeout: 30000}).catch(() => {});
    await p.waitForTimeout(1500);
    if (to === 'it') {
      await p.locator('[data-dd-translate]').click().catch(() => {});
      await p.waitForFunction(() => (window.__asked || []).length >= 2, null, {timeout: 30000}).catch(() => {});
    }
    const asked = await p.evaluate(() => window.__asked || []);
    const want = to === 'en' ? [['fa', 'en', ['خسته شدم.']]]
      : [['fa', 'it', ['خسته شدم.']], ['en', 'it', ['to become', 'to happen']]];
    check(`a reader of ${to}: each text is translated from the language it is written in`,
      JSON.stringify(asked) === JSON.stringify(want), JSON.stringify(asked));
    if (to === 'en') {
      const said = await p.locator('[data-dd-said]').innerText();
      check('a reader of en: the English definitions are not offered for translation', !/T:to become/.test(await p.locator('ol.dd-senses').innerText()), said);
    }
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
    check('unsure: marked by the reader\'s decision, with its reason, and not a chunk that only has a record',
      marked.length === 1 && /^destinato ad abitazione\. \| .*name none of its words/.test(marked[0]), JSON.stringify(marked));
    // a gloss that ends offers the review at once: the page kept the answer from before the gloss till a reload
    await p.route('**/dictionary/api/entry?*', async r => { const x = await (await r.fetch()).json(); x.review = {chunks: 0}; return r.fulfill({json: x}); });
    await p.route('**/dictionary/api/gloss', r => r.fulfill({json: {ok: true, task: 'ended'}}));
    await p.reload(); await p.locator('ol.dd-senses').waitFor();
    const before = await p.locator('[data-dd-review]').count();
    await p.locator('[data-dd-again-gloss]').first().click();
    if (await p.locator('[data-dd-gloss-start]').waitFor({timeout: 3000}).then(() => true, () => false)) await p.locator('[data-dd-gloss-start]').click();
    check('review: offered as soon as a gloss ends, without a reload',
      before === 0 && await p.locator('[data-dd-review]').waitFor({timeout: 10000}).then(() => true, () => false), 'before: ' + before);
    await p.unroute('**/dictionary/api/entry?*'); await p.unroute('**/dictionary/api/gloss');
    await p.reload(); await p.locator('ol.dd-senses').waitFor();
    const rb = p.locator('[data-dd-review]');
    check('review: the entry\'s page offers "Have an LLM review it" where Parseh was unsure of its gloss',
      await rb.count() === 1 && (await rb.innerText()).trim() === 'Have an LLM review it', String(await rb.count()));
    if (await rb.count()) {
      const drawn = await p.locator('.dd-doubt').count();
      const dc = p.locator('.dd-doubt').first(), say = p.locator('.dd-doubt-say');
      await dc.click();
      const told = await say.count() ? await say.innerText() : '';
      await dc.press('Enter');
      check('a chunk Parseh was not sure of says why on a press, and puts it away on the next',
        /not sure of this one: .*name none of its words\.$/.test(told) && await say.count() === 0, JSON.stringify(told));
      await rb.click();
      await p.getByRole('button', {name: 'Prepare the folder'}).waitFor();
      const says = (await p.locator('.pr-box').innerText()).replace(/\s+/g, ' ');
      check('review: the dialog counts what the page marks, and says apart what else it can read',
        drawn === 1 && /unsure of 1 of its 4 glosses here: the ones marked\./.test(says) && /can be given 1 more that is not marked/.test(says), drawn + ' marked: ' + says.slice(0, 420));
      await p.setViewportSize({width: 390, height: 844});
      const ys = await p.evaluate(() => ['pr-kshare', 'pr-kcount'].map(id => { const c = e => { const r = e.getBoundingClientRect(); return r.top + r.height / 2; };
        return Math.round(Math.abs(c(document.getElementById(id)) - c(document.querySelector(`label[for=${id}]`)))); }));
      check('review: at 390 px each choice\'s button stands on its own words\' line', Math.max(...ys) < 12, 'px apart: ' + ys);
      await p.setViewportSize({width: 1280, height: 900});
      await p.getByRole('button', {name: 'Prepare the folder'}).click();
      const path = (await p.locator('.pr-path').first().innerText({timeout: 30000})).trim();
      const line = JSON.parse((await Deno.readTextFile(path + '/chunks.jsonl')).split('\n')[0]);
      check('review: the folder holds the doubtful passage and Parseh launches nothing',
        line.fa === 'destinato ad abitazione.' && (await Deno.stat(path + '/skill/SKILL.md')).isFile, JSON.stringify(line));
      await Deno.writeTextFile(path + '/answers.jsonl', JSON.stringify({id: line.id, fa: line.fa, en: 'meant to be lived in', class: 'free'}) + '\n');
      await p.getByRole('button', {name: 'Take the answers in'}).click();
      const st = await p.locator('.pr-said').filter({hasText: 'Taken in'}).first().innerText({timeout: 30000}).catch(() => '');
      check('review: the canned answer is taken in (1 changed)', /1 changed/.test(st), st);
      await p.getByRole('button', {name: 'Close'}).click();
      await p.waitForTimeout(1500);
      const gl = await p.locator('ol.dd-senses').innerText();
      check('review: the entry\'s page shows the reviewed gloss', gl.includes('meant to be lived in'), gl.slice(0, 300));
      await p.locator('[data-dd-review]').click().catch(() => {});
      const back = p.getByRole('button', {name: 'Take back'});
      await back.first().waitFor({timeout: 30000}).catch(() => {});
      await back.first().click().catch(() => {});
      await p.waitForTimeout(800);
      await p.getByRole('button', {name: 'Close'}).click().catch(() => {});
      await p.waitForTimeout(1500);
      const gl2 = await p.locator('ol.dd-senses').innerText();
      check('review: a change is taken back, the gloss as it was', gl2.includes('for a dwelling') && !gl2.includes('meant to be lived in'), gl2.slice(0, 300));
    }
    await ctx.close();
  }
  check('no page error', errs.length === 0, JSON.stringify(errs));
  check('no request off the computer', off.length === 0, JSON.stringify(off));
} finally {
  await b.close();
  for (const sv of [server, server2]) { try { sv.kill('SIGTERM'); await sv.status; } catch (_e) { /* gone */ } }
  await Deno.remove(TMP, {recursive: true});
}
console.log(`${passed} checks passed, ${failed} failed`);
console.log('COUNTS ' + JSON.stringify({passed, failed, skipped: 0}));
Deno.exit(failed ? 1 : 0);
