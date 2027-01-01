// SPDX-License-Identifier: GPL-3.0-or-later
/* THE WORDS DOOR'S PAGES (lib/wordspage.py, lib/words.js; docs/words.md): the hub's door, a pair, + Add a word, a word's
   page.  Studying: page/words-study.mjs.  What the door draws, writes and counts: fn/words.py.  Scenes: scenes/words.py. */
import { page } from '../stage.mjs';

const at = (scene, form = 'desk') => ({scene: 'words/' + scene, form, open: true});
const IT = '/words/api/state?code=it&gloss=en';
const doors = t => t.see(() => [...document.querySelectorAll('.hub-browser .doors > a.door')].map(d => [d.getAttribute('href'), Math.round(d.getBoundingClientRect().top)]));
const perRow = ds => Object.values(ds.reduce((m, [, top]) => { m[top] = (m[top] || 0) + 1; return m; }, {}));
/* the gaps between a language's two names, and its "N due" from them, that are under 4 px */
const touching = t => t.see(() => [...document.querySelectorAll('.wd-langs a.wd-lang')].flatMap(a => {
  const out = [], n = a.querySelector('.wd-native'), e = a.querySelector('.wd-name'), d = a.querySelector('.tag'), left = x => x.getBoundingClientRect().left, right = x => x.getBoundingClientRect().right;
  if (e) out.push([a.textContent.trim(), left(e) - right(n)]);
  if (d) out.push([a.textContent.trim() + ' (due)', left(d) - right(e || n)]);
  return out;
}).filter(([, gap]) => gap < 4));
/* the two ticks of "Settings of this pair" */
const ticks = t => t.see(() => [...document.querySelectorAll('.wd-settings .wd-check')].map(l => {
  const b = l.querySelector('input').getBoundingClientRect(), s = l.querySelector('span').getBoundingClientRect();
  return {row: l.getAttribute('data-setting'), oneLine: b.top < s.bottom && s.top < b.bottom && s.left > b.right, height: Math.round(l.getBoundingClientRect().height), box: Math.round(b.width)};
}));
const opened = (t, sel) => t.see(s => document.querySelector(s).open, sel);

/* ---------------- the hub */
page('words: the hub on a computer', at('hub'), async t => {
  const ds = await doors(t), n = ds.length, by = k => Array.from({length: Math.ceil(n / k)}, (_, i) => Math.min(k, n - i * k));
  t.eq(ds.map(d => d[0]), ['/books/', '/youtube/', '/texts/', '/words/', '/dictionary/', '/studio/', '/exercises/', '/later/'], 'the main doors in serve.py HUB_ORDER');
  t.eq(perRow(ds), by(4), '1280px: four to a row');
  await t.resize(800, 900);
  t.eq(perRow(await doors(t)), by(2), '800px: two to a row');
  await t.resize(500, 900);
  t.eq(perRow(await doors(t)), by(2), '500px: two to a row still');
  const w = '.hub-browser a.door[href="/words/"] ';
  t.eq([await t.text(w + '.dname'), await t.text(w + '.dfa')], ['Words', 'واژه‌ها'], 'the door reads واژه‌ها / Words');
  t.eq([await t.attr(w + '.tag', 'data-count-kind'), await t.text(w + '.tag')], ['due', '0 due'], 'its count is a tag of kind "due", 0 before anything is studied');
});
page('words: the hub counts what is due', at('hub, a review due'), async t => {
  const due = (await t.get(IT)).counts.due;
  t.ok(due >= 1, 'and something is due: the words studied are learning', due);
  t.eq(await t.text('.hub-browser a.door[href="/words/"] .tag'), `${due} due`, 'the Words door says what the pair says is due');
});
for (const width of [390, 700])
  page(`words: the hub on a phone, ${width}px`, at('hub', 'mobile'), async t => {
    await t.resize(width, 844);
    const lefts = await t.see(() => [...document.querySelectorAll('.hub-mobile .m-doors > a.m-door')].map(d => Math.round(d.getBoundingClientRect().left)));
    t.eq([lefts.length, new Set(lefts).size], [8, 2], `the mobile hub at ${width}px: 8 doors in 2 columns`);
    t.ok(await t.shown('.hub-mobile a.m-door[href="/words/"] .tag'), `${width}px: the Words door has its count`);
  });

/* ---------------- the door and a pair */
page('words: the door sends to the pair', {...at('door'), storage: {parseh_lang: 'it'}}, async t => {
  t.eq(await t.see(() => location.pathname), '/words/it-en/', 'the door sends the hub\'s chosen language (Italian) to its pair, glossed in English');
  // up from a pair: the list, not /words/, which would send straight back
  await t.press('h1 a.wd-up');
  t.eq(await t.see(() => location.pathname + location.search), '/words/?all', 'up from a pair: every language');
  t.eq(await t.count('.wd-langs a.wd-lang[href="/words/it-en/"]'), 1, 'up from a pair: Italian among them');
});
page('words: every language', at('every language'), async t => {
  t.ok(await t.count('.wd-langs a.wd-lang') >= 11, 'the eleven languages are there', await t.count('.wd-langs a.wd-lang'));
  t.eq(await touching(t), [], 'each language\'s own name and its English one apart, on the computer');
  t.eq(await t.see(() => [...document.querySelectorAll('.wd-langs a.wd-lang')].filter(a => a.querySelector('.wd-name') && a.querySelector('.wd-name').textContent === a.querySelector('.wd-native').textContent).map(a => a.textContent.trim())),
    [], 'no language named twice ("English English")');
});
page('words: every language, on a phone', at('every language', 'mobile'), async t => {
  t.eq(await touching(t), [], 'on a phone too, each language\'s own name and its English one apart (Persian, Japanese, Hindi…)');
  t.all(await t.see(() => [...document.querySelectorAll('.wd-also')].map(a => Math.round(a.getBoundingClientRect().height))), h => h >= 44, 'on a phone, each "glossed in …" link a finger\'s height');
  t.eq(await t.small(), [], 'the home at 390px: every control 48 px tall');
});
page('words: a pair with its pack', at('it-en'), async t => {
  t.eq(await t.texts('[data-levels] li .wd-rname'), ['Level 1', 'Level 2'], 'one row per band: level 1 and level 2');
  t.has(await t.text('[data-levels] li[data-level="1"] .wd-rcount'), /^10 words · 10 new · 0 learning · 0 known$/, 'a band says its words, new, learning and known');
  t.has(await t.text('[data-hidden]'), '3 smaller topics not shown', 'topics too small to offer are counted, not shown');
  const said = await t.text('[data-status] p');
  t.has(said, /^Ready/, 'the pack is ready');
  for (const [name, x] of [['the senses', /senses split by translation with the dictionary.s help/], ['the topics', 'topics from WordNet'], ['the third language', 'sentences through a third language'], ['your chunks', 'your own glossed chunks']])
    t.has(said, x, `and says which sources and helps its words have: ${name}`);
  t.lacks(said, 'Wiktionary', 'and says which sources and helps its words have: none it did not use');
});
page('words: getting the sentences', at('de-en'), async t => {
  t.ok(await t.shown('[data-pack-state="missing"]'), 'German has no pack');
  t.eq(await t.count('[data-wd-ask], [data-wd-refetch], [data-wd-get]'), 0, 'no "Build it on another computer", no fetch from one');
  t.eq(await t.count('[data-get-corpus]'), 1, 'Get the sentences here… is what it offers');
  await t.press('[data-get-corpus]');
  t.eq(await t.text('.wd-sheet [data-dl]'), '13 MB', 'Get them: the size is said before anything starts (12 MiB, said in MB as Settings says it)');
  t.has(await t.text('.wd-sheet [data-room]'), /This computer has .* free\./, 'and the room there is');
  t.eq(t.wrote(/getcorpus/).length, 0, 'and nothing has started');
});
page('words: building a pack', at('ja-en'), async t => {
  await t.press('[data-wd-build]', {settle: false});
  await t.move(1500);
  t.has(await t.text('[data-wd-build-line] span'), 'Reading the sentences', 'Build the practice pack: the task\'s line is drawn ("Reading the sentences …")');
  const act = JSON.stringify(await t.get('/__activity'));
  t.has(act, 'practice pack', 'and it is on the activity list, as every long work is');
  await t.move(8000);
  t.ok(await t.count('[data-levels] li') > 0, 'and when it is done the pair has its levels');
});
page('words: a pack behind, its sentences not here', at('fa-en'), async t => {
  t.eq(await t.count('[data-wd-refetch], [data-wd-ask], [data-wd-get]'), 0, 'a pack built here, no partner: nothing to fetch from another computer');
  const behind = await t.text('[data-pack-state="behind"]');
  t.has(behind, 'Building it again needs the sentences, which are not on this computer: the button below gets them, and the pack is built again from them.', 'the Persian card says building needs the sentences first');
  t.lacks(behind, 'build it again to bring it up to date', 'and does not say to build what cannot be built');
  t.has(await t.text('[data-get-corpus][data-and-build]'), /^Get the sentences and build · \d+ MB…$/, 'and its one button says so, with the size');
  t.eq(await t.count('[data-get-corpus]'), 1, 'the one button');
  t.eq(await t.count('[data-wd-build]'), 0, 'no Build button that could not build');
});
page('words: the sentences fetched again', at('it-en'), async t => {
  await t.post('/lookup/api/getcorpus', {code: 'it', gloss: 'en'});
  await t.move(2000);
  t.eq((await t.get('/words/api/build?code=it&gloss=en')).build.state, 'running', 'once the corpus is fetched, the pack\'s build follows as a task');
  await t.page.reload({waitUntil: 'commit'});
  await t.move(1000);
  t.has(await t.text('[data-wd-build-line] span'), 'Reading the sentences', 'the pair\'s page draws its progress');
  await t.move(8000);
  const ready = await t.text('[data-pack-state="current"]');
  t.has(ready, /^Ready, built (\d{1,2} [A-Z][a-z]{2} \d{4}|on this computer)\./, 'ready, built (a day, or here)');
  t.lacks(ready.split('.')[0], 'made', 'ready, built, not "made"');
  t.all(await t.see(() => [...document.querySelectorAll('[data-pack-state="current"] [data-day]')].map(e => [e.textContent, getComputedStyle(e).whiteSpace])),
    ([d, w]) => /^\d{1,2} [A-Z][a-z]{2} \d{4}$/.test(d) && w === 'nowrap', 'its day readable, on one line');
  t.ok(await t.count('[data-levels] li') > 0, 'the page draws the pack current again, nothing pressed, its levels there');
  // the basic-concept check: a builder's, so inside "Where the levels come from", closed, in plain words
  t.eq(await t.count('[data-status] [data-core]'), 0, 'the pack\'s card says nothing of the basic-concept check');
  t.eq(await t.count('[data-wd-sources] [data-core]'), 1, 'it is in "Where the levels come from"');
  t.eq(await opened(t, '[data-core]'), false, 'closed at first');
  await t.press('details[data-wd-sources] > summary');
  await t.press('[data-core] summary');
  const core = (await t.text('[data-core]')).replace(/\s+/g, ' ');
  for (const x of ['151 of the 207 everyday meanings of a basic list', 'have a word in levels 1 to 2.', 'Swadesh', '40 words were moved up to level 2 from deeper levels', '1 more is taught as a word card'])
    t.has(core, x, `in plain words, which everyday meanings levels 1-2 have no word for: ${x}`);
  t.lacks(core, /Basic concepts|1 more are/, 'in plain words: no "Basic concepts", no "1 more are"');
  t.eq(await t.count('[data-core] li'), 2, 'each meaning without a word is listed');
});
page('words: a pack behind its shelf', at('it-en, shelf moved'), async t => {
  t.eq(await t.text('[data-pack-state="behind"]'), 'The pack is behind: your books and videos changed after the pack was built (\u2068Un video\u2069). It still works; build it again to bring it up to date.',
    'a pack whose shelf moved is behind and names the video');
  t.ok(await t.shown('[data-wd-build]'), 'Build it again is offered');
  t.has(await t.text('[data-wd-build]'), /^Build it again/, 'and says so');
});

/* ---------------- the dictionary, fetched again, fetched first, refused */
page('words: the dictionary fetched again', at('it-en'), async t => {
  t.has(await t.text('details[data-wd-needs] > summary'), /^What this deck needs · .*\d to get again$/, 'the card\'s heading says that something can be got again');
  if (!await opened(t, 'details[data-wd-needs]')) await t.press('details[data-wd-needs] > summary');
  const label = await t.text('[data-wd-dict-get]');
  t.has(label, /^Fetch the dictionary again · \d[\d.]* (MB|GB)…$/, 'the card offers it with its size first');
  t.has(await t.text('[data-wd-dict]'), 'fetched before Parseh kept Wiktionary’s examples', 'and says why');
  await t.press('[data-wd-dict-get]');
  t.has(label, await t.text('.wd-sheet [data-dl]'), 'the sheet says the same size before anything is fetched');
  t.has(await t.text('.wd-sheet [data-room]'), /This computer has .* free\./, 'and the room left');
  await t.press('.wd-sheet [data-wd-dict-go]', {settle: false});
  await t.move(100);
  t.ok((await t.text('[data-wd-dict-line]')).trim().length, 'pressed: the job\'s line is drawn while it runs');
  // one of the page's questions how far it is gets no answer: asked again, never the end of the watch
  const dicts = () => t.asked.filter(a => /\/lookup\/api\/dicts/.test(a.path)).length;
  const lost = t.holdAnswer(/POST \/lookup\/api\/dicts/, {lose: 'before'});
  for (let k = 0; k < 8 && !lost.seen; k++) await t.move(500);
  await lost.go();
  const n = dicts();
  await t.move(8000);
  t.ok(lost.seen > 0 && dicts() > n, 'with one question how far it is lost on the way: asked again');
  t.eq(await t.count('[data-wd-dict-get]'), 0, 'the card changed by itself: no offer');
  t.has(await t.text('[data-status]'), 'dictionary was fetched again', 'the card changed by itself: the pack is behind the new dictionary');
});
page('words: a thin pair gets its dictionary first', at('ca-en'), async t => {
  t.has(await t.text('[data-wd-build-dict]'), /no dictionary for Catalan .* so the build first gets the dictionary \(about \d+ MB to download/, 'Catalan: the card says the build gets the dictionary first, and its size');
  t.has(await t.text('[data-wd-build]'), /^Build the practice pack · \d+ MB$/, 'the button carries the size');
  await t.press('[data-wd-build]', {settle: false});
  await t.move(500);
  t.has(await t.text('[data-wd-build-line] span'), 'Getting the dictionary for Catalan', 'pressed: the build\'s line says it is getting the dictionary first');
  await t.move(12000);
  t.ok(await t.count('[data-levels] li') > 0, 'the pack is built after it');
  t.has(await t.text('[data-wd-build-note]'), 'The dictionary for Catalan came with it', 'and the page says it came with the pack');
  t.eq(await t.count('[data-wd-build-dict]'), 0, 'nothing more to get: the offer is gone');
});
page('words: a thin pair without a network', at('tr-en'), async t => {
  await t.press('[data-wd-build]', {settle: false});
  await t.move(120000);
  t.ok(await t.count('[data-levels] li') > 0, 'Turkish without a network: the pack is built');
  t.has(await t.text('[data-wd-build-dict][data-wd-missed]'), /^The last build could not get the dictionary for Turkish \(no network answered\), so its words are not grouped and glossed by it\. The next build tries again/,
    'Turkish without a network: the dictionary\'s line says why it has none');
  const card = (await t.text('[data-status]') + await t.text('[data-wd-needs]')).replace(/\s+/g, ' ');
  t.eq([(card.match(/could not get the dictionary/g) || []).length, (card.match(/could not be fetched|Build it again once online/g) || []).length], [1, 0], 'and says it once: no second line of the same reason on the card');
  t.eq((card.match(/could not get the frequency list/g) || []).length, await t.count('[data-wd-build-freq]'), 'the frequency list\'s reason, once too');
  t.eq(await t.count('[data-wd-build-dict]'), 1, 'the offer stays for the next build');
});

/* ---------------- settings and + Add a word */
page('words: the settings of a pair', at('it-en'), async t => {
  t.eq(await opened(t, 'details[data-wd-sources]'), false, 'on a computer too "Where the levels come from" is folded');
  await t.press('.wd-settings summary');
  const tk = await ticks(t);
  t.eq(tk.length, 2, 'two ticks');
  t.all(tk, x => x.oneLine && x.height >= 44, 'each tick beside its words, the row 44 px');
  t.eq([await t.text('[data-wd-placement] h2'), await t.text('[data-place]')], ['The placement test', 'Take the placement test'], 'the card and its button call it the placement test');
  await t.press('[data-place]');
  t.ok(await t.count('.wd-sheet [data-qq]'), 'the test opens');
  t.eq(await t.text('.wd-sheet-head h2'), 'The placement test', 'and so does its sheet');
  await t.press('.wd-sheet .wd-x');
  await t.choose('[data-setting="cards"] select', 'flip');
  t.eq((await t.get(IT)).settings.cards, 'flip', 'a setting changed on the page is the store\'s (cards: flip)');
  t.eq(await t.see(() => [...document.querySelectorAll('[data-setting="lowest_source"] option')].map(o => o.value)), ['1', '2', '4', '5', '6'], '"The sentences the door may use" offers no 3: it allows what 2 allows');
  t.eq(await t.text('[data-setting-hint="lowest_source"]'), 'Your own books and videos are used at every setting: this limits the other sources. Sentences from your own books and videos come first; the others follow, each a little less often.',
    'and says so under the choice');
  t.eq(await t.attr('[data-setting="lowest_source"] select', 'aria-describedby'), 'wd-set-hint-lowest_source', 'tied to the choice for a screen reader');
  const how = 'New words come at random, the commoner ones more often; reviews come in a random order.';
  t.eq(await t.text('[data-setting-hint="new_per_day"]'), how, 'New words a day says how they come');
  t.eq(await t.text('[data-wd-order-new]'), how, 'so do the levels');
  t.eq(await t.text('[data-wd-shelf] [data-wd-order-sent], [data-wd-order-sent]'), 'Sentences from your own books and videos come first; the others follow, each a little less often.', 'Your books and videos says how sentences come');
});
page('words: a stored 3', at('it-en, chosen 3'), async t => {
  t.eq(await t.see(() => document.querySelector('[data-setting="lowest_source"] select').value), '2', 'a stored 3 shows as 2');
  t.eq((await t.get(IT)).settings.lowest_source, 3, 'a 3 is still kept');
});
const look = async (t, word) => { await t.fill('[data-add-q]', word); await t.press('[data-add-look]'); };
page('words: + Add a word', at('it-en'), async t => {
  await t.press('[data-wd-add-here]');
  t.eq(await t.see(() => ['autocorrect', 'autocapitalize', 'autocomplete', 'spellcheck'].map(a => document.querySelector('[data-add-q]').getAttribute(a))), ['off', 'off', 'off', 'false'],
    'the typed field turns autocorrect, capitals, suggestions and spelling off');
  await look(t, 'mela');
  t.eq(await t.texts('.wd-cand .wd-chip'), ['apple'], 'its translations as chips');
  await t.press('.wd-cand .wd-chip');
  await t.press('[data-add-go]');
  t.eq(await t.see(() => document.querySelector('[data-add-q]').value), '', 'added, and the field is empty for the next one');
  await look(t, 'mela');
  t.has(await t.text('.wd-cand [data-already]'), 'comes first in the next session', 'typed again: "you added this word already", first in the next session');
  t.eq(await t.count('[data-bring]'), 0, 'not yet shown, it has no review to bring forward');
  // a word the door does not know, with the meaning typed; and added again
  await look(t, 'zzqparola');
  await t.fill('.wd-cand [data-own]', 'a made-up word');
  await t.press('.wd-cand [data-add-go]');
  t.has(await t.text('.wd-toast'), 'Added: zzqparola — it comes first in the next session.', 'added: "it comes first in the next session"');
  await look(t, 'zzqparola');
  await t.fill('.wd-cand [data-own]', 'a made-up word');
  await t.press('.wd-cand [data-add-go]');
  t.has(await t.text('.wd-cand [data-already]'), 'You added this word already: it comes first in the next session.', 'a word added and not yet shown: it comes first already, with no review to bring forward');
  await t.press('.wd-sheet-acts button');
  t.has(await t.text('[data-topics] li[data-topic="added"] .wd-rcount'), /^2 words/, '"Added by me" is a topic of its own');
});
page('words: a word studied, added again', at('it-en, one met'), async t => {
  await t.press('[data-wd-add-here]');
  await look(t, 'zzqparola');
  await t.fill('.wd-cand [data-own]', 'a made-up word');
  await t.press('.wd-cand [data-add-go]');
  t.ok(await t.count('.wd-cand [data-already] [data-bring]'), 'studied now: "already" again, with its review to bring forward');
  await t.press('.wd-cand [data-already] [data-bring]');
  t.has(await t.text('.wd-toast'), /^Its next review is now\.$/, '"Bring its next review forward", offered after a plain Add: said');
  const r = await t.post('/words/api/next', {code: 'it', gloss: 'en', filter: {}});
  t.eq([r.unit, r.kind], ['zzqparola', 'review'], '"Bring its next review forward", offered after a plain Add, brings it forward');
});

/* ---------------- a pair and a word on a phone */
page('words: a pair on a phone', at('it-en', 'mobile'), async t => {
  t.eq(await t.sideways(), 0, 'the pair\'s page at 390px: nothing sideways');
  t.eq(await t.small(), [], 'the pair\'s page at 390px: every control 48 px tall');
  t.eq(await opened(t, 'details[data-wd-sources]'), false, 'a phone: "Where the levels come from" folded');
  if (await t.count('details[data-wd-machine-card]')) t.eq(await opened(t, 'details[data-wd-machine-card]'), false, 'and "A machine\'s reading"');
  await t.press('details[data-wd-sources] > summary');
  t.eq(await opened(t, 'details[data-wd-sources]'), true, 'a tap opens it');
  await t.press('.wd-settings > summary');
  t.all(await ticks(t), x => x.oneLine && x.height >= 44 && x.box >= 18, 'every tick beside its words on one row, the row at least 44 px');
  t.eq(await t.small(), [], 'the pair\'s page at 390px, its folds open: every control 48 px tall');
  await t.press('[data-wd-add-here]');
  const sh = await t.box('.wd-sheet');
  t.near(sh.bottom, sh.H, 2, 'the sheet comes up from the foot of the screen');
});
page('words: a pair in the app', at('app/it-en', 'phone'), async t => {
  t.has(await t.text('[data-pack-state="current"]'), 'topics from WordNet', 'in the app: the pack\'s card names where its topics come from');
  t.eq(await t.sideways(), 0, 'the pair\'s page in the app: nothing sideways');
});
page('words: a word\'s page', at('word cane'), async t => {
  t.eq(await t.text('.wd-list li b'), 'dog', 'its senses: dog');
  t.eq(await t.count('.wd-sent'), 4, 'its four sentences');
  const piv = await t.see(() => [...document.querySelectorAll('.wd-sent')].find(s => s.textContent.includes('Mio fratello')).querySelector('.wd-origin').textContent);
  t.has(piv, 'through French: “Mon frère a un petit chien.”', 'a pivoted one says the language it went through, by name, and the middle sentence');
  t.has(piv, '#2 by carla (French)', 'and the middle sentence\'s number and author');
  const accent = await t.see(() => { const p = document.createElement('span'); p.style.color = 'var(--accent)'; document.querySelector('.wd-main').appendChild(p); const c = getComputedStyle(p).color; p.remove(); return c; });
  t.all(await t.see(() => [...document.querySelectorAll('.wd-origin a[href*="tatoeba.org"]')].map(a => getComputedStyle(a).color)), c => c === accent, 'Tatoeba\'s links are the page\'s accent');
  await t.press('[data-keep-ref]');
  await t.press('.wd-sheet [data-keep-go]');
  t.has(await t.text('.wd-toast'), /^Copied into Words · Italian\.$/, 'Copy into a deck… from the word\'s page goes into the same deck');
  // choose this word, not type it
  t.eq(await t.text('[data-wd-form1]'), 'Let me choose this word, not type it', 'the word\'s page offers to choose the word, not type it');
  t.eq(await t.text('[data-wd-form1-say]'), 'You type this word once you know it a little.', 'and says what is on now');
  await t.press('[data-wd-form1]');
  t.eq(await t.text('[data-wd-form1]'), 'Ask me to type this word again', 'the button turned');
  t.eq(await t.text('[data-wd-form1-say]'), 'You choose this word from four, and never type it.', 'the line says what is on now');
  t.all((await t.get('/words/api/word?code=it&gloss=en&key=cane')).units, u => u.form1, 'kept in the word\'s schedule file');
});
for (const [scene, form] of [['word topo', 'desk'], ['app/word topo', 'phone']])
  page(`words: a word with a chunk of the learner's, ${form}`, at(scene, form), async t => {
    t.eq(await t.see(() => [...document.querySelectorAll('.wd-sent')].map(x => x.getAttribute('data-ref'))), ['chunk:abc123:1.0', 'tatoeba:1006-5006'], 'a word\'s page lists its sentences in the list\'s order: the video\'s chunk first');
    const own = await t.see(() => [...document.querySelectorAll('.wd-sent')].find(s => s.textContent.includes('molto piccolo')).querySelector('.wd-origin').textContent);
    t.has(own, 'your own video', 'a chunk of the learner\'s says it came from a video');
    t.has(own, 'from the video Un video, line 2, chunk 1', 'a chunk of the learner\'s says which video, and where');
    t.eq(await t.sideways(), 0, 'the word\'s page: nothing sideways');
  });
