// SPDX-License-Identifier: GPL-3.0-or-later
/* A DECK'S RECORDINGS, HEARD WHILE IT IS STUDIED: which one plays by itself, for how long, and what stops it.  A page test
   cannot see it: there the page's hours are the test's, and a recording takes real ones.  What the form writes and the
   deck keeps: page/exercises-recordings.mjs. */
import { Buffer } from 'node:buffer';
import { journey } from '../journey.mjs';

const HERE = {install: {harness: 'tests/decks_harness.py', args: ['parseh'], ready: 'READY'}};
/* a tone of so many seconds, as a WAV */
function tone(seconds, hz) {
  const n = seconds * 8000, b = Buffer.alloc(44 + n);
  b.write('RIFF', 0); b.writeUInt32LE(36 + n, 4); b.write('WAVEfmt ', 8); b.writeUInt32LE(16, 16); b.writeUInt16LE(1, 20); b.writeUInt16LE(1, 22); b.writeUInt32LE(8000, 24); b.writeUInt32LE(8000, 28); b.writeUInt16LE(1, 32); b.writeUInt16LE(8, 34); b.write('data', 36); b.writeUInt32LE(n, 40);
  for (let i = 0; i < n; i++) b[44 + i] = 128 + Math.round(90 * Math.sin(2 * Math.PI * hz * i / 8000));
  return b;
}
const jolly = (front, back) => [':::exercise flashcard', 'card-type: jolly', 'front-primary: |', ...front.map(l => '  ' + l), 'back-primary: |', ...back.map(l => '  ' + l), ':::'].join('\n');
/* a deck with these recordings and cards, studied as a person opens it: by a press, which lets the page make a sound */
async function studied(t, name, recordings, cards) {
  const deck = (await t.post('/exercises/api/decks', {name, lang: 'fa'})).deck.path, p = t.page;
  await p.addInitScript(() => {
    window.__heard = [];
    const name = e => (e.target.closest('.ex-zoom-overlay') ? 'enlarged ' : '') + (e.target.currentSrc || e.target.src || '').replace(/^.*\/audio\//, '').replace(/\.wav.*$/, '');
    for (const k of ['play', 'pause', 'seeked']) document.addEventListener(k, e => window.__heard.push([name(e), k, e.target.currentTime]), true);
    document.addEventListener('timeupdate', e => { if (!e.target.paused) window.__heard.push([name(e), 'at', e.target.currentTime]); }, true);
  });
  await p.goto(`${t.base}/exercises/deck/${deck}/`);
  for (const [file, data] of Object.entries(recordings)) await p.evaluate(async ([u, d]) => { const r = await fetch(u, {method: 'POST', headers: {'Content-Type': 'audio/wav'}, body: Uint8Array.from(atob(d), c => c.charCodeAt(0))}); if (!r.ok) throw Error(await r.text()); },
    [`/exercises/api/decks/${deck}/audio?name=${file}.wav`, data.toString('base64')]);
  for (const markdown of cards) await t.post(`/exercises/api/decks/${deck}/items`, {markdown});
  await p.reload();
  await p.click('#btn-study');
  await p.waitForSelector('#study-stage .ex-flashcard');
  return deck;
}
const say = (p, where, file) => `${where} audio[src*="/audio/${file}.wav"]`;
const FRONT = '#study-stage .ex-card-front', BACK = '#study-stage .ex-card-back', OVER = '.ex-zoom-overlay .ex-card-back';
const media = (p, sel) => p.evaluate(s => { const a = document.querySelector(s); return a && {time: a.currentTime, paused: a.paused, duration: a.duration, ready: a.readyState}; }, sel);
const sounds = (t, what, sel) => t.until(what, async () => { const m = await media(t.page, sel); return m && !m.paused && m.time > 0.05; });
const heard = p => p.evaluate(() => window.__heard);
const played = async p => (await heard(p)).filter(h => h[1] === 'play').map(h => h[0]);
const looks = p => p.evaluate(() => { const c = document.querySelector('#study-stage .ex-flashcard'), on = s => document.querySelector(s).getClientRects().length > 0; return [c.classList.contains('flipped') ? 'turned' : 'not turned', on('#btn-show') ? 'Show answer' : '', on('#rating-bar') ? 'ratings' : ''].filter(Boolean).join(', '); });
const FACE = 'not turned, Show answer', TURNED = 'turned, ratings';
/* a player's own ▶, where the browser draws it */
const pressPlay = async (p, sel) => { const b = await p.locator(sel).boundingBox(); await p.mouse.click(b.x + Math.min(24, b.height / 2 + 6), b.y + b.height / 2); return b; };

journey('a card\'s recordings, heard', HERE, async t => {
  const p = t.page, deck = await studied(t, 'Recordings', {salam: tone(4, 440), hello: tone(8, 330), goodbye: tone(3, 550)}, [
    ':::exercise flashcard\ncard-type: vocab\ntarget: [سلام]{tl}\nmeaning: hello\nfront-audio: audio/salam.wav\nback-audio: audio/hello.wav\n:::',
    jolly(['[خداحافظ]{tl}', '![](audio/goodbye.wav)'], ['goodbye'])]);
  const front = say(p, FRONT, 'salam'), back = say(p, BACK, 'hello'), player = say(p, FRONT, 'goodbye');
  await sounds(t, 'the front heard', front);
  t.eq([await played(p), await looks(p)], [['salam'], FACE], 'a card shown plays its front recording by itself, once, and is not turned by it');
  await p.click(FRONT + ' .ex-card-play');
  await t.until('the front stopped', async () => (await media(p, front)).paused);
  t.eq(await looks(p), FACE, '🔊 stops it, and does not turn the card');
  await p.click(FRONT + ' .ex-card-play');
  await sounds(t, 'the front heard again', front);
  t.eq(await looks(p), FACE, '🔊 plays it again, and does not turn the card');
  await p.locator(FRONT + ' .ex-card-field').first().click();
  await sounds(t, 'the back heard', back);
  t.eq([await looks(p), (await media(p, front)).paused], [TURNED, true], 'a click on the card turns it: the back plays, and the front has stopped');
  // rated: it stops at once, before the answer is saved
  let go;
  const gate = new Promise(r => { go = r; }), review = u => u.pathname.endsWith('/review');
  await p.route(review, async r => { await gate; await r.continue(); });
  await p.keyboard.press('3');
  await t.until('the back stopped', async () => (await media(p, back)).paused);
  const at = (await heard(p)).filter(h => h[0] === 'hello' && h[1] === 'pause').map(h => h[2]);
  t.ok(at.length === 1 && at[0] < 6, 'rated, the recording stops where it was, while the answer is still on its way', at);
  go();
  await p.unroute(review);
  // a jolly card: a player among its lines
  await sounds(t, 'the jolly card heard', player);
  t.eq([(await played(p)).filter(n => n === 'goodbye').length, await looks(p)], [1, FACE], 'a jolly card plays its recording by itself, once');
  await p.evaluate(s => { const a = document.querySelector(s); a.pause(); a.currentTime = 0; }, player);
  const box = await pressPlay(p, player);
  await sounds(t, 'the player pressed', player);
  await p.mouse.click(box.x + box.width * 0.55, box.y + box.height / 2);
  t.eq([box.width > 100, await looks(p)], [true, FACE], 'its player is pressed, and wound on, without turning the card');
  await p.locator('#study-stage .ex-flashcard').focus();
  await p.keyboard.press('Enter');
  await t.until('the player stopped', async () => (await media(p, player)).paused);
  t.eq(await looks(p), TURNED, 'Enter turns the card, and the player stops');
  await p.keyboard.press('4');
  // the first card again
  await sounds(t, 'the front heard, the card back', front);
  await p.click('#btn-show');
  await sounds(t, 'the back heard, the answer shown', back);
  await p.keyboard.press('4');
  await p.waitForSelector('#study-done:not([hidden])');
  t.eq((await played(p)).filter(n => n !== 'goodbye'), ['salam', 'salam', 'hello', 'salam', 'hello'], 'each played when it was meant to, and at no other time');
  // enlarged: the card in the window is the one heard
  await t.post(`/exercises/api/decks/${deck}/items`, {markdown: ':::exercise flashcard\ncard-type: vocab\ntarget: [درود]{tl}\nmeaning: greetings\nfront-audio: audio/salam.wav\nback-audio: audio/hello.wav\n:::'});
  await p.goto(`${t.base}/exercises/deck/${deck}/`);
  await p.click('#btn-study');
  await sounds(t, 'the new card heard', front);
  await p.click('#study-stage .ex-card-zoom');
  await t.until('the card underneath silent', async () => (await media(p, front)).paused);
  await p.locator('.ex-zoom-overlay .ex-card-front .ex-card-field').first().click();
  await sounds(t, 'the enlarged card heard', say(p, OVER, 'hello'));
  t.eq([await p.evaluate(() => [...document.querySelectorAll('#study-stage audio')].every(a => a.paused)), (await played(p)).filter(n => n === 'hello'), await p.locator(OVER + ' .ex-card-play').evaluate(b => b.classList.contains('playing'))], [true, [], true], 'enlarged and turned there, the enlarged card plays its back, and the one underneath nothing');
  await p.click(OVER + ' .ex-card-play');
  await t.until('nothing playing', () => p.evaluate(() => [...document.querySelectorAll('audio')].every(a => a.paused)));
  await p.keyboard.press('Escape');
  await t.until('the window closed', async () => await p.locator('.ex-zoom-overlay').count() === 0);
  t.eq(await looks(p), TURNED, 'its 🔊 stops it; closed, the card is turned, as it was in the window');
});

journey('a jolly card\'s recordings, heard', HERE, async t => {
  const p = t.page;
  await studied(t, 'Jolly recordings', {slowly: tone(4, 440), again: tone(3, 550), hello: tone(8, 330)}, [jolly(['[سلام]{tl}', '![](audio/slowly.wav){start=1 end=2.5}', '![](audio/again.wav)'], ['hello', '![](audio/hello.wav)'])]);
  const slow = say(p, FRONT, 'slowly'), again = say(p, FRONT, 'again'), hello = say(p, BACK, 'hello');
  const still = async sel => { const m = await media(p, sel); return m.paused && m.time === 0; };
  /* the clip: played since `from`, from its start, and stopped by itself at its end */
  const clip = async (from, what) => {
    await t.until(what, async () => { const m = await media(p, slow); return m.paused && m.time > 1.5 && (await heard(p)).slice(from).some(h => h[0] === 'slowly' && h[1] === 'play'); });
    const times = (await heard(p)).slice(from).filter(h => h[0] === 'slowly' && h[1] === 'at').map(h => h[2]), end = (await media(p, slow)).time;
    t.ok(end >= 2.3 && end <= 2.7 && times.length && Math.min(...times) >= 0.95 && Math.max(...times) <= 2.7, what + ', from its start to its end and no further', {end, from: Math.min(...times), to: Math.max(...times)});
  };
  await clip(0, 'the first recording plays by itself');
  t.eq([await played(p), await still(again), await still(hello), await looks(p)], [['slowly'], true, true, FACE], 'only that one, once');
  const from = (await heard(p)).length;
  await pressPlay(p, slow);
  await clip(from, 'its ▶ plays it again');
  t.eq([await played(p), await looks(p)], [['slowly', 'slowly'], FACE], 'and does not turn the card');
  await p.click('#study-stage .ex-card-zoom');
  await p.locator('.ex-zoom-overlay .ex-card-front .ex-card-field').first().click({position: {x: 4, y: 4}});
  await sounds(t, 'the enlarged card heard', say(p, OVER, 'hello'));
  t.eq([await still(hello), await still(again), (await played(p)).slice(2)], [true, true, ['enlarged hello']], 'turned in the window, the enlarged card plays its back, and the one underneath nothing');
  await p.keyboard.press('Escape');
  await t.until('the window closed', async () => await p.locator('.ex-zoom-overlay').count() === 0);
  t.eq(await looks(p), TURNED, 'closed, the card is turned');
  const back = (await heard(p)).length;
  await p.keyboard.press('1');
  await t.until('the card back', async () => (await looks(p)).startsWith('not turned'));
  await clip(back, 'the card back again, its first recording plays by itself');
  t.eq([(await played(p)).slice(3), await still(again), await still(hello)], [['slowly'], true, true], 'and only that');
  await p.click('#btn-show');
  await sounds(t, 'its back heard', hello);
  t.eq([(await played(p)).slice(3), (await media(p, slow)).paused, await still(again)], [['slowly', 'hello'], true, true], 'Show answer plays the back, and nothing else');
  await p.keyboard.press('4');
  await p.waitForSelector('#study-done:not([hidden])');
  t.ok((await heard(p)).some(h => h[0] === 'hello' && h[1] === 'pause'), 'rated, it stops');
});

journey('a recording cut past its end, and a card enlarged while its answer is saved', HERE, async t => {
  const p = t.page;
  await studied(t, 'Edges', {one: tone(4, 440), two: tone(3, 550), late: tone(4, 440), book: tone(8, 330)}, [jolly(['[سلام]{tl}', '![](audio/one.wav)'], ['hello', '![](audio/two.wav)']), jolly(['[کتاب]{tl}', '![](audio/late.wav){start=10}'], ['book', '![](audio/book.wav)'])]);
  const late = say(p, FRONT, 'late');
  await sounds(t, 'the first card heard', say(p, FRONT, 'one'));
  await p.click('#btn-show');
  await sounds(t, 'its back heard', say(p, BACK, 'two'));
  let go, came;
  const gate = new Promise(r => { go = r; }), reached = new Promise(r => { came = r; }), review = u => u.pathname.endsWith('/review');
  await p.route(review, async r => { came(); await gate; await r.continue(); });
  await p.keyboard.press('3');
  await reached;
  await p.click('#study-stage .ex-card-zoom');
  await p.waitForSelector('.ex-zoom-overlay .ex-flashcard');
  const mark = (await heard(p)).length;
  go();
  await t.until('the second card drawn', () => p.locator(late).count());
  await t.until('the window of the first closed', async () => await p.locator('.ex-zoom-overlay').count() === 0);
  await t.until('the length of its recording known', async () => (await media(p, late)).ready >= 1);
  // a second of the page's own: in it the recording must stay silent, not sought back again and again
  await p.evaluate(() => new Promise(done => { const t0 = document.timeline.currentTime; (function on() { if (document.timeline.currentTime - t0 > 1000) done(); else requestAnimationFrame(on); })(); }));
  const m = await media(p, late), since = (await heard(p)).slice(mark);
  t.ok(m.paused && m.duration < 10 && since.filter(h => h[0] === 'late' && h[1] === 'seeked').length <= 2, 'a clip that begins past the end of its recording is left silent', {m, since});
  t.eq(since.filter(h => h[1] === 'play'), [], 'and nothing else plays: not the first card, whose window was over it');
  await p.keyboard.press('Enter');
  await sounds(t, 'the second card\'s back heard', say(p, BACK, 'book'));
  t.eq(await looks(p), TURNED, 'the keys are the page\'s again: Enter shows the answer');
  await p.keyboard.press('4');
  await t.until('the second card rated', async () => await p.locator(late).count() === 0);
  t.eq((await played(p)).filter(n => n.startsWith('enlarged')), [], 'and no enlarged card has played');
});
