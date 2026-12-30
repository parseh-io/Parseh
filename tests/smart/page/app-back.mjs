// SPDX-License-Identifier: GPL-3.0-or-later
/* BACK IS UP, HOME IS THERE, AND NEITHER WAITS (docs/app-ui.md "Back is up: the tree of parents").  The app's Back
   (ParsehPage.onBack, lib/appbridge.js) closes what is open, the last opened first, and then goes to the page's PARENT, never
   to the page before; on the hub alone it answers no, and the app goes to the background.  A page that waits for the server
   is left at once, and what was typed goes with it.  (← and ⌂ of every page: the tests/app_*.mjs suites.) */
import { page } from '../stage.mjs';

const path = t => t.see(() => location.pathname.replace(/index\.html$/, '') + location.search);
const back = t => t.see(() => ParsehPage.onBack());
/* one Back, the page settled after it -> what it answered and where it is now */
const goes = async t => { const said = await back(t); await t.settle(); return [said, await path(t)]; };

const DECK = 'a deck', DOC = 'a document';
const PARENTS = {
  'the hub': null, 'the books': '/', 'the videos': '/', 'the decks': '/', 'the documents': '/', 'Settings': '/', 'Review later': '/', 'the licences': '/',
  'the words, every language': '/', 'a pair of words': '/words/?all', 'studying words': '/words/it-en/', 'Your words': '/words/it-en/', 'a word': '/words/it-en/',
  'add a book': '/m/books/', 'add a video': '/m/videos/', 'add a document': '/studio/', 'add exercises': '/exercises/', 'a channel': '/m/videos/',
  [DECK]: '/exercises/', studying: DECK, [DOC]: '/studio/', 'the editor': DOC, 'the prompt page': '/studio/', 'a reader (en)': '/m/books/',
  'the player': '/m/videos/', 'Not on this device': '/',
};
const names = Object.keys(PARENTS), THIRD = Math.ceil(names.length / 3);
for (const k of [0, 1, 2]) {
  page(`Back goes to the page's parent, ${k + 1} of 3`, {scene: 'app', form: 'phone', refusals: [/\/books\//]}, async t => {
    for (const name of names.slice(k * THIRD, (k + 1) * THIRD)) {
      const up = PARENTS[name];
      await t.open(t.notes.at[name]);
      const from = await path(t);
      t.eq(await goes(t), up === null ? [false, from] : [true, t.notes.at[up] || up], up === null ? 'the hub: Back is the app\'s own, and the page stays' : `${name}: Back goes up`);
    }
  });
}

page('Back is not the browser\'s', {scene: 'app', form: 'phone'}, async t => {
  for (const [how, go] of [['Back', back], ['←', x => x.press('.af-back')]]) {
    await t.open('/');
    await t.open('/m/videos/add/');
    await t.open('/m/decks/add/');
    await go(t);
    await t.settle();
    t.eq(await path(t), '/exercises/', `${how} from the exercises' add, opened after the videos', goes to the exercises`);
  }
  await t.open(t.notes.at['Settings · reading']);
  t.eq([await goes(t), await t.shown('#as-panes [data-pane=a]')], [[true, '/m/settings/'], true], 'in a section of Settings the first Back closes the section');
  t.eq(await goes(t), [true, '/'], 'and the second goes to the hub');
});

/* a page whose every question to the server is held, a change of its draft not written: each way out leaves it at once */
const HELD = /\/__drafts\/|\/studio\/api\/docs|\/__add\/|\/exercises\/api\/decks/;
for (const [name, shelf, into] of [['add exercises', '/exercises/', '.af-way[data-v=doc]'], ['add a document', '/studio/', null], ['add a video', '/m/videos/', null]])
  page(`a page that waits is left at once: ${name}`, {scene: 'app', form: 'phone'}, async t => {
    for (const [way, to] of [['Back', shelf], ['⌂', '/'], ['⋯, Back to the shelf', shelf]]) {
      await t.open(t.notes.at[name]);
      if (into && await t.shown(into)) await t.press(into);          // (opened again, the draft has the way chosen)
      const held = t.holdAnswer(HELD);
      await t.see(() => { const i = document.querySelector('#flow input[type=text],#flow input[type=url],#flow textarea'); i.value += 'x'; i.dispatchEvent(new Event('input', {bubbles: true})); });
      if (way === 'Back') for (let k = 0; k < 2 && await path(t) !== to; k++) { await back(t); await t.drawn(); }        // (the flow's step first, then the page)
      else if (way === '⌂') await t.press('.dk-bar [data-dk-bar-item=home]', {settle: false});
      else {
        await t.press('.af-more');
        await t.page.locator('.dk-sheet.dk-in button', {hasText: 'Back to the shelf'}).first().tap();
      }
      await t.drawn();
      t.eq([await path(t), held.seen > 0], [to, true], `${way} leaves it while the server has not answered`);
      await held.go();
    }
  });

page('what was typed goes with the page', {scene: 'app', form: 'phone'}, async t => {
  await t.open('/m/videos/add/');
  if (await t.shown('.af-way[data-v=yt]')) await t.press('.af-way[data-v=yt]');
  await t.fill('#v-url', 'https://youtu.be/kEp7Ab3dE9f', {settle: false});                        // (the draft is written 600 ms after the last key)
  for (let k = 0; k < 2 && await path(t) !== '/m/videos/'; k++) { await back(t); await t.drawn(); }
  await t.settle();
  t.eq(await path(t), '/m/videos/', 'Back leaves the add with the last key just typed');
  await t.open('/m/videos/add/');
  t.eq(await t.see(() => document.querySelector('#v-url').value), 'https://youtu.be/kEp7Ab3dE9f', 'opened again, the add has what was typed');
});

page('a Back that fails is passed over', {scene: 'app', form: 'phone', expect: [/broken back|back handler threw/]}, async t => {
  await t.open('/m/books/');
  const r = await t.see(() => { window.good = 0; const was = ParsehPage.backs();
    ParsehPage.pushBack(() => { window.good++; return true; }); ParsehPage.pushBack(() => { throw Error('broken back'); });
    return {said: ParsehPage.onBack(), good: window.good, left: ParsehPage.backs() - was}; });
  await t.settle();
  t.eq([r, await path(t)], [{said: true, good: 1, left: 1}, '/m/books/'], 'the one under it is reached, in one step, and the page stays');
  await t.open('/m/books/add/');
  await t.see(() => ParsehPage.pushBack(() => { throw Error('broken back'); }));
  t.eq(await goes(t), [true, '/m/books/'], 'and where it was the only one the page goes up');
});

/* ---------------- what is open over a reader or a player closes first */
const WHERE = {book: 'a reader (en)', video: 'the player'};
const dict = t => t.see(() => { Parseh.dictSheet({box: document.createElement('div'), lang: {code: 'fa', dir: 'rtl'}, title: 'x'}); }).then(() => t.settle());
const gear = t => t.shown('.pg-panel'), sheets = t => t.count('.m-dback');
const stays = async (t, k, what) => t.eq(await path(t), t.notes.at[WHERE[k]].replace(/index\.html$/, ''), `${k}: ${what}`);

page('Back and the ⚙ sheet', {scene: 'app', form: 'phone'}, async t => {
  await t.open(t.notes.at[WHERE.book]);
  await t.press('.dk-bar-gear');
  await t.page.locator('.pg-panel').getByText(/^Looking a word up$/).filter({visible: true}).first().tap();
  await t.settle();
  t.eq(await t.see(() => { const a = [...document.querySelectorAll('.pg-panel a')].find(x => /Get a dictionary/.test(x.textContent)); return a && [a.getAttribute('href'), a.getClientRects().length > 0]; }),
    ['/m/settings/reading/', true], '"Get a dictionary for this language" leads to this device\'s own page');
  await t.back();
  t.eq([await gear(t), await t.shown('.pg-pane-index')], [true, true], 'from a theme Back shows the index');
  await t.back();
  t.eq(await gear(t), false, 'from the index it closes the sheet');
  await stays(t, 'book', 'on the page still');
  t.eq(await goes(t), [true, '/m/books/'], 'and with nothing open it goes to the shelf');
});

page('Back and a sheet over the page', {scene: 'app', form: 'phone'}, async t => {
  await t.open(t.notes.at[WHERE.book]);
  await dict(t);
  t.eq(await sheets(t), 1, 'the dictionary\'s sheet is open');
  await t.back();
  t.eq(await sheets(t), 0, 'Back closes it');
  await stays(t, 'book', 'and the page stays');
  await dict(t);
  await t.see(() => { ParsehPage.onBack(); ParsehPage.onBack(); });
  await t.settle();
  t.eq(await path(t), '/m/books/', 'pressed twice at once: the sheet, then the shelf');
  await t.open(t.notes.at[WHERE.book]);
  await dict(t);
  await t.key('Escape');
  t.eq([await sheets(t), await goes(t)], [0, [true, '/m/books/']], 'closed by its ✕, it costs no Back');
  await t.open(t.notes.at[WHERE.book]);
  await dict(t);
  await t.see(() => { document.dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape', bubbles: true, cancelable: true})); ParsehPage.onBack(); });
  await t.settle();
  t.eq(await path(t), '/m/books/', 'Back in the instant of the ✕ goes to the shelf, and no further');
  await t.open(t.notes.at[WHERE.book]);
  await dict(t);
  await t.reload();
  t.eq(await goes(t), [true, '/m/books/'], 'reloaded with a sheet open, one Back is the shelf');
});

for (const [k, box, word] of [['book', '#rgbox', '.p1 .w'], ['video', '#rgpanel', '#segs .w']])
  page(`Back and what is open over a ${k}`, {scene: 'app/a computer that glosses', form: 'phone', dark: k === 'video'}, async t => {
    await t.open(t.notes.at[WHERE[k]]);
    const stretch = () => t.see(() => document.getElementById('rgn').click()).then(() => t.settle()), cloud = () => t.shown('#cloud');
    // a book's tap opens a cloud in this mode; a video's opens it at once
    if (k === 'book') await t.see(() => { if (!document.body.classList.contains('hovermode')) document.getElementById('hovermode').click(); });
    await stretch();
    t.eq(await t.shown(box), true, `${k}: "Gloss a stretch" is offered where a computer can do it`);
    await dict(t);
    await t.back();
    t.eq([await sheets(t), await t.shown(box)], [0, true], `${k}: the sheet opened over it closes first`);
    await t.back();
    t.eq(await t.shown(box), false, `${k}: then "Gloss a stretch"`);
    await stays(t, k, 'and the page stays');
    await t.press(word);
    t.eq(await cloud(), true, `${k}: a phrase's cloud is open`);
    await dict(t);
    await t.back();
    t.eq([await sheets(t), await cloud()], [0, true], `${k}: a sheet over the cloud closes first`);
    await t.back();
    t.eq(await cloud(), false, `${k}: then the cloud`);
    await stays(t, k, 'on the page still');
    await stretch();
    await t.see(([k, s]) => { const w = document.querySelector(s); if (k === 'book') openCloud(w); else ParsehPlayer.gloss(+w.closest('.seg').dataset.i, 0, w); }, [k, word]);
    await t.settle();
    await t.back();
    t.eq([await cloud(), await t.shown(box)], [false, true], `${k}: a cloud over "Gloss a stretch" closes alone`);
    await t.press('#rgclose');
    await t.press(word);
    await t.see(() => { if (window.ParsehPlayer) ParsehPlayer.ungloss(); else closeCloud(); });
    await t.settle();
    t.eq(await goes(t), [true, k === 'book' ? '/m/books/' : '/m/videos/'], `${k}: closed another way, neither costs a Back`);
  });

/* ---------------- "Gloss a stretch", the pill and a job's panel on a phone: none over another */
for (const [k, box] of [['book', '#rgbox'], ['video', '#rgpanel']])
  page(`"Gloss a stretch" of a ${k}, and what is up with it`, {scene: 'app/a computer that glosses', form: 'phone', dark: k === 'book', refusals: [/glossjob\/start/]}, async t => {
    await t.open(t.notes.at[WHERE[k]]);
    await t.see(() => { ParsehPage.setInsets({top: 30, right: 0, bottom: 24, left: 0}); dispatchEvent(new Event('resize')); });
    await t.see(() => document.getElementById('rgn').click());
    await t.settle();
    const top = async () => Math.round((await t.box(box)).top), was = await top();
    await t.see(() => { window.act = Parseh.working('Glossing a stretch'); });
    await t.settle();
    if (k === 'video') t.eq(await top(), was, 'video: the pill come, the panel stays where it was, off the captions');
    const words = await t.see(s => document.querySelector(s).innerText, box);
    t.ok(/\btap\b/i.test(words) && !/click/i.test(words), `${k}: its words say tap, never click`, words.slice(0, 300));
    t.eq(await t.see(s => [...document.querySelectorAll(s + ' button')].filter(b => b.getClientRects().length && b.getBoundingClientRect().height < 44).map(b => b.id || b.textContent), box), [], `${k}: its every button takes a finger`);
    const over = () => t.see(s => { const at = q => { const e = document.querySelector(q); return e && e.getClientRects().length ? e.getBoundingClientRect() : null; };
      const pill = at('#parseh-activity .pa-pill'), job = at('.pj-panel'), bar = at('.dk-bar'), box = at(s), hit = (a, b) => !!a && !!b && a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;
      const seen = hit(pill, box) && !!(document.elementFromPoint((pill.left + pill.right) / 2, (pill.top + pill.bottom) / 2) || document.body).closest('#parseh-activity');
      return {pill: !!pill, job: !!job, over: [seen && 'the pill over the sheet', hit(pill, bar) && 'the pill over the bar', hit(pill, job) && 'the pill over the job', hit(job, box) && 'the job over the sheet'].filter(Boolean)}; }, box);
    t.eq(await over(), {pill: true, job: false, over: []}, `${k}: the Working pill is over neither the sheet nor the bar`);
    // the stretch is sent: the question of where it runs, then the job itself
    await t.see(k => { ParsehJobs.fetch(k === 'book' ? location.pathname.replace(/reader\/.*$/, '') + '__glossjob/start' : '/youtube/api/glossjob/start', {method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({video: k === 'video' ? location.pathname.split('/')[3] : undefined, first: 0, last: 3, fields: ['en'], what: 'fill'})}); }, k);
    await t.settle();
    t.eq(await over(), {pill: true, job: true, over: []}, `${k}: nor with the question of who does it up`);
    await t.see(() => document.querySelector('#rgclose').click());
    await t.settle();
    await t.page.getByRole('button', {name: 'Send to Study desk'}).tap();
    await t.settle();
    await t.later('the computer is at it');
    await t.move(5000);
    t.has(await t.text('.pj-panel .pj-say'), 'glossing chunks 0 to 14', `${k}: the job's panel says how far the computer is`);
    t.eq((await over()).over, [], `${k}: and the pill is clear of it`);
    const p = await t.see(() => { const r = document.querySelector('.pj-panel').getBoundingClientRect(); return {in: r.right <= innerWidth - 8 && r.top >= 0, low: Math.min(...[...document.querySelectorAll('.pj-panel button')].map(b => b.getBoundingClientRect().height))}; });
    t.ok(p.in && p.low >= 44, `${k}: it is on the screen, and its buttons take a finger`, p);
    for (const [how, width] of [['a narrow one', '148px'], ['one that grew', '330px']]) {
      await t.see(w => { const j = document.querySelector('.pj-panel'); j.style.width = w; j.style.left = '16px'; }, width);
      await t.settle();
      t.eq((await over()).over, [], `${k}: ${how} too`);
    }
  });

page('a reader\'s bar away, and what is over the page', {scene: 'app/a computer that glosses', form: 'phone', dark: true}, async t => {
  await t.open(t.notes.at[WHERE.book]);
  await t.see(() => { ParsehPage.setInsets({top: 30, right: 0, bottom: 0, left: 0}); dispatchEvent(new Event('resize')); document.getElementById('rgn').click(); });
  await t.settle();
  const dim = async away => { await t.see(a => { document.body.classList.toggle('barhidden', a); }, away); await t.settle(); return await t.see(() => {
    const b = document.querySelector('#rgback').getBoundingClientRect(), bar = document.querySelector('.dk-bar').getBoundingClientRect(); return {under: Math.round(b.top - bar.bottom), top: Math.round(b.top), over: document.elementFromPoint(innerWidth / 2, 5) === document.querySelector('#rgback')}; }); };
  const gone = await dim(true), there = await dim(false);
  t.eq([gone.top, gone.over, Math.abs(there.under) <= 1, there.over], [0, true, true, false], 'the shade behind a sheet reaches the top of the screen, and stops under a bar that is there');
  await t.see(() => { document.querySelector('#rgclose').click(); document.getElementById('am-edit-float').hidden = false; });
  await t.settle();
  t.eq(await t.shown('#am-edit-float'), true, 'the floating pencil is on the page');
  await dict(t);
  t.eq(await t.shown('#am-edit-float'), false, 'and not over a sheet');
  await t.back();
  const strip = () => t.see(() => { const c = getComputedStyle(document.documentElement, '::before'); return c.content === 'none' ? 'none' : [c.position, c.height, c.backgroundColor === getComputedStyle(document.body).backgroundColor]; });
  t.eq(await strip(), 'none', 'with the bar there, no strip of another colour over it');
  await t.see(() => document.body.classList.add('barhidden'));
  await t.settle();
  t.eq(await strip(), ['fixed', '30px', true], 'the bar gone, the clock stands on the page\'s own colour');
});

page('why a gloss is doubtful, by a tap', {scene: 'app/a computer that glosses', form: 'phone', dark: true}, async t => {
  await t.open(t.notes.at[WHERE.book]);
  const why = '.row[data-c="0"] .pz-doubtwhy';
  await t.bring(why);
  const r = await t.see(s => { const b = document.querySelector(s), c = b.getBoundingClientRect(), g = b.parentElement.getBoundingClientRect(), on = d => document.elementFromPoint(c.left + c.width / 2, c.top + c.height / 2 + d) === b; return {finger: on(-21) && on(21), gloss: [Math.round(g.left), Math.round(g.right)]}; }, why);
  t.eq(r.finger, true, 'the "why?" beside it takes a finger, 44 px high');
  await t.press(why);
  t.has(await t.text('.row[data-c="0"] .pz-doubtline'), 'two dictionaries disagree', 'and says the reason');
  t.eq(await t.see(s => { const g = document.querySelector(s).parentElement.getBoundingClientRect(); return [Math.round(g.left), Math.round(g.right)]; }, why), r.gloss, 'the gloss stays beside its chunk');
});

page('Back over a video, and what has a handler of its own', {scene: 'app', form: 'phone', dark: true}, async t => {
  await t.open(t.notes.at[WHERE.video]);
  await t.press('.dk-bar-gear');
  t.eq(await gear(t), true, 'the ⚙ sheet is open');
  await t.back();
  t.eq(await gear(t), false, 'Back closes it');
  await stays(t, 'video', 'and the video stays');
  await dict(t);
  await t.see(() => { window.over = 1; ParsehPage.pushBack(() => { window.over = 0; }); });
  await t.back();
  t.eq([await t.see(() => window.over), await sheets(t)], [0, 1], 'what was opened over a sheet closes first');
  await t.back();
  t.eq(await sheets(t), 0, 'then the sheet');
});

page('"Gloss a stretch" of a video on a tablet, and the pill', {scene: 'app/a computer that glosses', form: 'tablet'}, async t => {
  await t.open(t.notes.at[WHERE.video]);
  await t.see(() => document.getElementById('rgn').click());
  await t.settle();
  const top = async () => Math.round((await t.box('#rgpanel')).top), was = await top();
  await t.see(() => { window.act = Parseh.working('Glossing'); });
  await t.settle();
  t.eq([await t.shown('#parseh-activity .pa-pill'), await top()], [true, was], 'the pill come, the panel stays where it was, off the captions');
});

page('the video on the whole screen, held upright', {scene: 'app', form: 'phone'}, async t => {
  await t.open(t.notes.at[WHERE.video]);
  // the caption as lib/mobile.js writes it, over the film
  t.eq(await t.see(() => { const box = document.querySelector('#vid'), s = document.createElement('div'); s.className = 'm-subs'; s.innerHTML = '<div class="m-subline"><p class="fa">one two three four five six seven eight nine ten</p></div>';
    document.documentElement.classList.add('m-vfullon'); box.appendChild(s); const l = s.firstChild.getBoundingClientRect(), d = [...document.querySelectorAll('.nc-dock button')].filter(b => b.getClientRects().length).map(b => b.getBoundingClientRect());
    return [l.width > innerWidth * .7, d.length > 0, d.every(b => b.top >= l.bottom || b.left >= l.right || b.right <= l.left)]; }), [true, true, true], 'the caption takes the width, clear of the dock\'s buttons');
});
