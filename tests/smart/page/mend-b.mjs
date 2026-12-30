// SPDX-License-Identifier: GPL-3.0-or-later
/* A press is never lost under a page that draws itself again, and "gloss with Parseh" says why it did not start. */
import { page } from '../stage.mjs';

/* the finger or the mouse goes down, the page's next look at the install comes in, and only then it goes up */
async function slowly(t, sel, ms) {
  await t.bring(sel);
  const {x, y} = await t.at(sel);
  if (t.size.mouse) { await t.page.mouse.move(x, y); await t.page.mouse.down(); await t.move(ms); await t.page.mouse.up(); }
  else {
    await t.cdp.send('Input.dispatchTouchEvent', {type: 'touchStart', touchPoints: [{x, y}]});
    await t.move(ms);
    await t.cdp.send('Input.dispatchTouchEvent', {type: 'touchEnd', touchPoints: []});
  }
}
const INSTALLS = [['the sentence model', 'mend-b/sentence model', '#sm-stop', '#sm', /sentence-model\/stop/, '#sm-get'],
                  ['the word analyzers', 'mend-b/analyzers', '#an-stop', '#an', /analysis\/stop/, null],
                  ['the pictograms', 'mend-b/pictograms', '[data-stop]', '#ar', /arasaac\/stop/, null],
                  ['speech to text', 'mend-b/speech', '[data-stop]', '#sp', /stopspeech/, null],
                  ['reading help', 'mend-b/reading help', '[data-stop]', '#rh', /lookup\/api\/stop/, null]];
for (const [name, scene, stop, box, asked, get] of INSTALLS) for (const form of ['desk', 'mobile'])
  page(`${name}, ${form}: Stop pressed across a redraw`, {scene, form, open: true}, async t => {
    if (get) await t.press(get, {settle: false});
    await t.move(2000);
    const says = () => t.see(b => (document.querySelector(b).textContent.match(/Fetching, second \d+/) || [''])[0], box);
    const was = await says();
    t.has(was, 'Fetching', `${form}: ${name}: the install runs, and the page says how far it is`);
    await slowly(t, stop, 3000);
    await t.move(3000);
    t.eq(t.wrote(asked).length, 1, `${form}: ${name}: Stop pressed while the page was drawing itself again is heard`);
    t.eq(await t.count(stop), 0, `${form}: ${name}: and the page goes on drawing: it says the install stopped`);
  });
for (const [name, scene, stop, box, , get] of INSTALLS)
  page(`${name}: a press that comes to nothing, and the keyboard`, {scene, open: true}, async t => {
    if (get) await t.press(get, {settle: false});
    await t.move(2000);
    const says = () => t.see(b => (document.querySelector(b).textContent.match(/Fetching, second \d+/) || [''])[0], box);
    await t.bring(stop);
    const {x, y} = await t.at(stop);
    await t.page.mouse.move(x, y); await t.page.mouse.down(); await t.page.mouse.move(5, 5); await t.page.mouse.up();
    const was = await says();
    await t.move(4000);
    t.ok(await says() !== was, `${name}: a press let go elsewhere stops nothing, and the page goes on saying how far it is`, [was, await says()]);
    await t.see(s => document.querySelector(s).focus(), stop);
    await t.move(4000);
    t.ok(await t.see(s => document.activeElement.matches(s), stop), `${name}: the keyboard stays on Stop while the page draws itself again`);
  });

/* ---------------- a stretch glossed by Parseh itself */
// refused, and meant: the book has no narration, the video no waveform and no ffmpeg to draw one, and what is asked while another tab glosses
const refusals = [/\/timings\.json$/, /\/waveform\.json$/, /film\/wave$/, /glossjob\/(start|estimate)$/];
const bookSheet = async (t, chapter) => {
  await t.press('#rgn');
  await t.press('#rgwayown');
  await t.see(n => { const ch = document.querySelectorAll('#rgbox .oltree > li.ol-ch')[n];
    for (let k = 0; k < 60; k++) { const shut = [ch, ...ch.querySelectorAll('li')].find(e => e.getAttribute('aria-expanded') === 'false'); if (!shut) break; shut.querySelector(':scope > .olr > .oltw').click(); }
    ch.querySelector('li.ol-s > .olr').click(); }, chapter);
};
const canGo = t => t.see(() => { const b = document.querySelector('#rgowngo'); return b.disabled ? b.title || 'greyed' : 'can be pressed'; });
page('gloss a stretch: refused in a book', {scene: 'mend-b/book', open: true, refusals}, async t => {
  await bookSheet(t, 0);
  await t.press('#rgregloss');                 // this chapter is glossed already: without it there is nothing to start
  await t.move(1500);                          // the stretch counted, before the other tab begins
  t.eq(await canGo(t), 'can be pressed', 'a book: a sentence picked, its glossing can be started');
  await t.later('another tab glosses the book');
  await t.press('#rgowngo', {settle: false});
  await t.move(5000);
  t.has(await t.text('#rgownline'), 'already glossing this book', 'a book: the page says why its own glossing did not start, and goes on saying it');
});
page('gloss a stretch: refused in a video', {scene: 'mend-b/video', open: true, refusals}, async t => {
  await t.press('#rgn');
  await t.press('#rgwayown');
  await t.press('#segs .seg[data-i="1"]');
  await t.press('#rgregloss');
  await t.move(1500);
  t.eq(await canGo(t), 'can be pressed', 'a video: a caption picked, its glossing can be started');
  await t.later('another tab glosses the video');
  await t.press('#rgowngo', {settle: false});
  await t.move(5000);
  t.has(await t.text('#rgownline'), 'already glossing this video', 'a video: the page says why its own glossing did not start, and goes on saying it');
});
page('gloss a stretch: its chapter still loading', {scene: 'mend-b/book', refusals}, async t => {
  const chapter = t.holdAnswer(/GET .*ch-1\.html/);
  await t.open('/books/persian/mini-fa/reader/');
  await bookSheet(t, 1);
  await t.press('#rgowngo', {settle: false});
  t.eq([await t.text('#rgownline'), await t.see(() => document.querySelector('#rgowngo').disabled)], ['Waiting for the chapter to load…', true],
    'pressed while the chapter loads: the page says that it waits, and the button is off');
  await t.move(3000);
  t.eq(t.wrote(/glossjob\/start/).length, 0, 'and nothing is sent yet');
  await chapter.go();
  t.eq(t.wrote(/glossjob\/start/).length, 1, 'the chapter in: the glossing starts by itself, once');
  t.has(await t.text('#rgownline'), /^(Glossing|Starting|Done) on /, 'and the page follows it');
});
page('gloss a stretch: its chapter cannot be loaded', {scene: 'mend-b/book', refusals}, async t => {
  const chapter = t.holdAnswer(/GET .*ch-1\.html/, {lose: 'before'});
  await t.open('/books/persian/mini-fa/reader/');
  await bookSheet(t, 1);
  await t.press('#rgowngo');
  t.eq([await t.text('#rgownline'), await t.see(() => document.querySelector('#rgowngo').disabled)], ['The chapter could not be loaded: press again.', false],
    'a chapter that does not come: said, and the button can be pressed again');
  await chapter.go();
  await t.press('#rgowngo');
  t.eq(t.wrote(/glossjob\/start/).length, 1, 'pressed again with the chapter there: the glossing starts');
});
