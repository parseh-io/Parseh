// SPDX-License-Identifier: GPL-3.0-or-later
/* "IT'S WORKING" (lib/activity.js): the pill in the corner of every page and the hub's panel, from the press that starts long work
   to its end.  Which work is on the list, and in whose words: fn/core-activity.py.  Scenes: scenes/core.py. */
import { Buffer } from 'node:buffer';
import { page } from '../stage.mjs';

const PILL = '#parseh-activity .pa-pill', PANEL = '#parseh-working';
/* as it is drawn: inside the window, not hidden, nothing over its middle (the pill that says "Done" lets a finger through) */
const drawn = (t, sel) => t.see(sel => {
  const e = document.querySelector(sel); if (!e) return {why: 'no ' + sel};
  const r = e.getBoundingClientRect(), own = e.style.pointerEvents; e.style.pointerEvents = 'auto';
  const h = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); e.style.pointerEvents = own;
  const why = !(r.width > 20 && r.height > 10) ? 'no size' : r.left < 0 || r.top < 0 || r.right > innerWidth || r.bottom > innerHeight ? 'outside the window' : !h || !(h === e || e.contains(h)) ? 'under ' + (h && h.tagName + '.' + h.className) : '';
  return {why, text: e.textContent.replace(/\s+/g, ' ').trim(), box: [r.left, r.top, r.right, r.bottom], colour: getComputedStyle(e).backgroundColor};
}, sel);
const box = async (t, sel) => { const b = await t.box(sel); return b && [b.left, b.top, b.right, b.bottom]; };
const apart = (a, b) => a && b && (a[2] <= b[0] || b[2] <= a[0] || a[3] <= b[1] || b[3] <= a[1]);
/* a recording of silence, `n` bytes of it */
const wav = n => { const b = Buffer.alloc(44 + n); b.write('RIFF', 0); b.writeUInt32LE(36 + n, 4); b.write('WAVEfmt ', 8); b.writeUInt32LE(16, 16); b.writeUInt16LE(1, 20); b.writeUInt16LE(1, 22);
  b.writeUInt32LE(16000, 24); b.writeUInt32LE(32000, 28); b.writeUInt16LE(2, 32); b.writeUInt16LE(16, 34); b.write('data', 36); b.writeUInt32LE(n, 40); return b; };
const at = (name, form = 'desk', more = {}) => ({scene: 'core/working, ' + name, form, open: true, ...more});
const begins = t => t.later('a backup begins elsewhere'), ends = t => t.later('it ends');
const gone = async (t, sel) => !await t.shown(sel);

page('activity: a book brought back', at('shelf', 'desk', {refusals: [/__upload/]}), async t => {
  const up = t.holdAnswer(/POST .*__upload/);
  await t.page.setInputFiles('#takefile', {name: 'mini-en-book.zip', mimeType: 'application/zip', buffer: Buffer.alloc(3000)});
  await t.drawn();
  let p = await drawn(t, PILL);
  t.eq([p.why, p.text], ['', 'Working: Uploading mini-en-book.zip'], 'the page says so at once, before it has asked anything');
  await up.go();
  await t.move(1000);
  p = await drawn(t, PILL);
  t.ok(p.why || !/Working/.test(p.text), 'answered, it no longer works', p);
  await t.move(5000);
  t.ok(await gone(t, PILL), 'and then the pill is gone');
});

for (const form of ['desk', 'mobile'])
  page(`activity: the hub while a backup is packed, ${form}`, at('hub', form), async t => {
    await begins(t);
    await t.move(5000);
    const p = await drawn(t, PANEL);
    t.eq(p.why, '', `${form}: the hub has its panel, under the brand`);
    t.has(p.text, /Working… 1 task running.*Packing the backup of every book.*sending · 25% of 1 kB/, `${form}: with what is done, and how far`);
    t.eq(await t.attr(PANEL + ' a.pa-open', 'href'), '/books/', `${form}: and the way back to the page that began it`);
    t.ok(await t.see(() => document.getElementById('parseh-activity').classList.contains('pa-quiet')), `${form}: the pill steps aside while the panel is in sight`);
    t.eq(await t.see(s => document.querySelector(s).tabIndex, PILL), -1, `${form}: and is no stop on Tab meanwhile`);
    await t.see(() => { document.body.style.minHeight = '3000px'; scrollTo(0, 2500); });
    await t.settle();
    const q = await drawn(t, PILL);
    t.eq([q.why, /^Working: Packing the backup/.test(q.text)], ['', true], `${form}: scrolled away from it, the pill is back`);
    await t.see(() => scrollTo(0, 0));
    await ends(t);
    await t.move(2000);
    t.has(await t.text(PANEL + ' .pa-hubttl'), 'Done: Packing the backup of every book', `${form}: ended, it says "Done"`);
    await t.move(6000);
    t.ok(await gone(t, PANEL) && await gone(t, PILL), `${form}: and then nothing`);
  });

/* the other pages: none of them began it.  The studio's and the exercises' do not load parseh.js, and a reader is a page
   built once and kept on the disk */
const BAR = {studio: '.topbar', decks: '.topbar', reader: 'header', 'phone shelf': '.parseh-bar.m-bar'};
for (const [name, form] of [['studio', 'desk'], ['studio', 'mobile'], ['reader', 'desk'], ['reader', 'mobile'], ['decks', 'desk'], ['decks', 'mobile'], ['phone shelf', 'mobile']])
  page(`activity: another page meanwhile: ${name}, ${form}`, at(name, form), async t => {
    await begins(t);
    await t.move(5000);
    const p = await drawn(t, PILL), what = `${form}: ${name}`;
    t.eq([p.why, /^Working: Packing the backup of every book ?25%/.test(p.text)], ['', true], `${what} has the pill, nothing over it`);
    t.ok(apart(p.box, await box(t, BAR[name])), `${what}: clear of the page's bar`, [p.box, await box(t, BAR[name])]);
    if (name === 'studio' && form === 'desk') t.eq(p.colour, 'rgb(190, 52, 85)', 'in the accent of the page');
    await t.press(PILL);
    t.has((await drawn(t, '#parseh-activity-list')).text, /Working on 1 thing.*Packing the backup of every book.*open the page/, `${what}: pressed, it opens into the list`);
    await t.press(PILL);
    await ends(t);
    await t.move(8000);
    t.ok(await gone(t, PILL), `${what}: ended, it is gone`);
  });
page('activity: a phone scrolls, its bar goes and the pill stays', at('phone shelf', 'mobile'), async t => {
  await begins(t);
  await t.move(5000);
  await t.see(() => { document.body.style.minHeight = '3000px'; });
  await t.key('Shift');                                      // (a scroll the page makes itself, before a hand has touched it, moves no bar)
  for (let y = 200; y < 1000; y += 200) { await t.see(y => scrollTo(0, y), y); await t.settle(); }
  t.ok(await t.see(() => document.body.classList.contains('barhidden')), 'the bar has gone');
  t.eq((await drawn(t, PILL)).why, '', 'the pill is where it was');
});

page('activity: a download, followed by its link', at('reader'), async t => {
  const link = 'a.dlopt[href*="audio=text"], header a.dl';
  if (await t.count('header button.dl')) await t.press('header button.dl');
  const was = await t.attr(link, 'href');
  const now = await t.see(sel => { const a = document.querySelector(sel); a.click(); return a.getAttribute('href'); }, link);
  t.has(now, /[?&]job=[a-z0-9]{12}$/, 'the press puts a mark of this page\'s on the address');
  t.has((await drawn(t, PILL)).text, /^Working: Preparing the download/, 'and says so in that same moment');
  for (let k = 0; k < 10 && !/^Done/.test(await t.text(PILL)); k++) await t.move(500);
  t.eq(await t.attr(link, 'href'), was, 'the link is as it was, for the next press');
  t.has(t.asked.find(a => /__download/.test(a.path)).path, /job=/, 'the server is asked with the mark');
  t.has((await drawn(t, PILL)).text, /^Done: Packing “\u2068.*\u2069” to download/, 'made, it says "Done", in the server\'s words');
  await t.move(4000);
  t.ok(await gone(t, PILL), 'and then nothing');
});

page('activity: Stop, asked while something runs', at('hub'), async t => {
  await begins(t);
  await t.move(5000);
  let said = '';
  t.page.once('dialog', d => { said = d.message(); d.dismiss(); });
  await t.press('[data-parseh-stop]');
  t.has(said, /1 task is still running[^]*Packing the backup of every book/, 'the question names what runs');
  t.eq(t.wrote(/__shutdown/), [], 'and "no" stops nothing');
});
page('activity: Stop on the exercises, asked while something runs', at('decks'), async t => {
  await begins(t);
  await t.move(5000);
  await t.press('#btn-stop');
  t.has(await t.text('.dk-modal'), /1 task is still running[^]*Packing the backup of every book/, 'the studio\'s own question names it too');
  await t.press('.dk-modal [data-x="cancel"]');
  t.eq(t.wrote(/__shutdown/), [], 'and Cancel stops nothing');
});

page('activity: a recording sent from a note over the reader', at('reader'), async t => {
  const {meta} = await t.post('/books/english/mini-en/notes/api/docs', {markdown: '---\ntitle: On the clock\nlang: en\ntarget: en\n---\n\nThe clock.\n'});
  await t.see(id => ntShow(id, 'On the clock', 'edit'), meta.id);
  await t.settle();
  const up = t.holdAnswer(/POST .*audio/), note = await (await t.page.$('#ntframe')).contentFrame();
  await note.setInputFiles('#audio-upload', {name: 'big.wav', mimeType: 'audio/wav', buffer: wav(5e6)});
  for (let i = 0; i < 2000 && !up.seen; i++) await t.drawn();          // the browser reads 5 MB of a file in its own time, not the clock's
  t.ok(up.seen, 'the recording is on its way');
  await t.move(1000);
  const p = await drawn(t, PILL);
  t.has(p.text, 'Working: Uploading big.wav', 'the page under it says so');
  t.eq(p.why, '', 'over the dimmed page, not under it');
  await up.go();
  await t.move(8000);
  t.ok(await gone(t, PILL), 'and it is gone once the recording is in');
});

for (const [button, words] of [['#buildhtml', 'Rebuilding the reader'], ['#buildbook', 'Building the PDF']])
  page(`activity: ${button} in the reader`, {scene: 'core/a reader that is built', form: 'desk', open: true}, async t => {
    const title = await t.see(() => document.title), said = [];
    await t.see(sel => document.querySelector(sel).click(), button);
    for (let k = 0; k < 12; k++) { said.push((await t.text(PILL)).replace(/\s+/g, ' ').trim()); await t.move(250); }
    t.has(said[0], new RegExp(`^Working: ${words} of “\u2068.+\u2069”$`), `${words}: the book is named from the press on`);
    t.eq(new Set(said.filter(x => /^Working/.test(x))).size, 1, `${words}: and nothing else is said while it builds`);
    await t.move(2000);
    t.has(await t.text(PILL), `Done: ${words}`, `${words}: built, it says "Done"`);
    await t.move(5000);
    t.ok(await gone(t, PILL), `${words}: and then nothing`, title);
  });
