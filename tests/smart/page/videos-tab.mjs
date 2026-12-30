// SPDX-License-Identifier: GPL-3.0-or-later
/* A YOUTUBE VIDEO'S SOUND ON A CARD: the tab is recorded while the stretch plays, and the clip is cut out of the recording (lib/cardkit.js, source kind "tab"; the card
   sheet of youtube/lib/player.js).  The share is tests/smart/tabsound.mjs's, in the page's time, over tones that say which second of the video is heard: every clip is
   measured.  That Chrome's own recorder does so: journey/videos-tab.mjs.  Scene: scenes/videos-tab.py. */
import { page } from '../stage.mjs';
import { below, NO_WAVE } from '../scenes/books-hands.mjs';
import { amiss, tabsound, tones, wavOf } from '../tabsound.mjs';

const YT = 'kL9mN1oP3qR', ZERO = 'zR0aB1cD2eF', CUT = '.pc-cut ';
const ONLY = 'only Chrome and Edge, on a computer, can record the sound of a tab', HTTPS = 'recording this tab needs the page opened at this computer’s address, or at the https address from another device, in Chrome or Edge', WHY = 'a YouTube video’s sound is cut from a recording of this tab, and ';
const cut = (name, conf, fn, o = {}) => page('the sound of a YouTube video: ' + name, {scene: 'videos-tab', refusals: [NO_WAVE], youtube: {[YT]: {length: 42}, [ZERO]: {length: 42}}, ...o}, async t => {
  await t.page.addInitScript(tabsound, conf);
  if (o.before) await t.page.addInitScript(o.before);
  await t.open(`/youtube/v/${o.id || YT}/`);
  await fn(t);
});
const stat = t => t.text('.pc-stat'), value = (t, e) => t.see(s => document.querySelector(s).value, CUT + 'input.' + e), player = t => t.see(() => { const v = __yt.players[0]._; return {at: Math.round(v.track.at * 100) / 100, on: v.track.on, muted: v.muted, volume: v.volume, rate: v.rate}; });
/* a word of a caption pressed with Alt: the card's sheet */
const sheet = async (t, i, j, k) => { await t.see(([i, j, k]) => { document.querySelectorAll(`.seg[data-i="${i}"] .w[data-j="${j}"] .wd`)[k].setAttribute('data-it', ''); }, [i, j, k]); await below(t, '[data-it]'); await t.page.keyboard.down('Alt'); await t.press('[data-it]', {scroll: false}); await t.page.keyboard.up('Alt'); await t.see(() => document.querySelector('[data-it]').removeAttribute('data-it')); };
const drawn = t => t.see(() => ['.pc-take', '.pc-strip', '.pc-rows', '.pc-again', '.pc-save', '.pc-use'].map(s => document.querySelector('.pc-cut ' + s).getClientRects().length > 0));
/* a second at a time while it records: the lines it said on the way */
const recorded = async t => { const lines = []; for (let k = 0; k < 60; k++) { const s = await stat(t); if (lines.at(-1) !== s) lines.push(s); if (!await t.see(() => document.querySelector('.pc-cut').classList.contains('pc-busy'))) return lines; await t.move(1000); } throw Error('it recorded for a minute: ' + lines.at(-1)); };
const record = async t => { await t.press(CUT + '.pc-record', {settle: false}); await t.move(50); const l = await recorded(t); t.has(l.at(-1), /^recorded /, 'the stretch is recorded'); return l; };
const edge = async (t, e, v) => { await t.fill(CUT + 'input.' + e, v); await t.page.focus(CUT + 'input.' + e); await t.key('Enter'); };
const tray = async t => Object.keys(await t.later('the tray'));
const clip = async (t, name) => tones(wavOf((await t.fetched('/clips/media/' + name)).body));
/* saved and used: the one new file of the tray, measured against its edges */
const used = async (t, what, id = YT) => {
  const s = +await value(t, 'e0'), e = +await value(t, 'e1'), was = await tray(t);
  await t.press(CUT + '.pc-save');
  t.has(await stat(t), 'saved to the clip tray', what + ': the clip is saved');
  const all = await t.later('the tray'), [name, ...more] = Object.keys(all).filter(n => !was.includes(n));
  t.eq([more.length, all[name] && all[name].kind, all[name] && all[name].video, all[name] && Math.abs(all[name].start - s) < .001], [0, 'youtube', id, true], what + ': one file, which says where it was cut');
  t.eq(amiss(await clip(t, name), s, e), '', what + ': it holds the tones its edges say, each within 25 ms of its place');
  await t.press(CUT + '.pc-use');
  t.eq([await t.count('.pc-root'), await t.shown('#asndprev'), (await t.text('#asndname')).split(' · ')[0]], [0, true, name], what + ': and it is the card\'s');
  return name;
};
/* how much of the strip is drawn on at the middle of each of these */
const inked = (t, spans) => t.see(spans => { const c = document.querySelector('.pc-wave'), at = c.parentNode.nextElementSibling.children, v0 = parseFloat(at[0].textContent), v1 = parseFloat(at[2].textContent), k = c.width / c.parentNode.clientWidth;
  return spans.map(([a, b]) => { const d = c.getContext('2d').getImageData(Math.max(0, Math.round(((a + b) / 2 - v0) / (v1 - v0) * c.width) - 2 * k), 0, Math.max(1, 4 * k), c.height).data; let on = 0; for (let i = 3; i < d.length; i += 4) if (d[i]) on++; return on / (d.length / 4); }); }, spans);

cut('recorded, cut by ear, in a deck', {}, async t => {
  t.eq(await t.see(() => [!!document.querySelector('#film'), document.querySelector('#yt').tagName, ParsehCards.canCaptureTab(), ParsehCards.tabProblem()]), [false, 'IFRAME', true, ''], 'no film of its own, a frame of YouTube\'s, and this browser can record the tab');
  await t.see(() => { const p = __yt.players[0]; p.seekTo(16.2, true); }); await t.move(100);
  await t.see(() => { const p = __yt.players[0]; p.pauseVideo(); p.setVolume(40); p.setPlaybackRate(1.25); }); await t.move(100);
  const was = await player(t);
  await sheet(t, 3, 1, 1);
  t.eq(await t.see(() => { const b = document.querySelector('#asnd'); return [document.querySelector('#afa').value, b.disabled, b.title, document.querySelector('#asndwhy').getClientRects().length]; }),
       ['chilo', false, 'record this tab while the video plays the stretch this card is about, cut the clip out of it by ear, and put it on the card', 0], 'on the card «cut the audio…» is live, and says what it does');
  await t.press('#atdeck');
  await t.fill('#adecknew', 'Dal video');
  await t.press('#asnd');
  t.eq(await drawn(t), [true, false, false, false, false, false], 'before a recording there is the one step: no strip, nothing to save');
  t.eq(await t.see(() => { const c = s => getComputedStyle(document.querySelector('.pc-cut ' + s)).backgroundColor; return c('.pc-record') === c('.pc-use'); }), true, '«record» has the colour of the step\'s one action');
  const says = await t.text('.pc-take-text');
  t.all([/sound is cut from a recording of this tab/, /14\.00–21\.00 s plays once, sound on/, /press “Allow”, and leave “Also allow tab audio” turned on/], r => r.test(says), 'it says what will be played, and what Chrome will ask');
  t.eq(await t.see(() => __tab.asked), [], 'and has not asked');
  await record(t);
  t.eq(await t.see(() => __tab.asked), [{audio: true, preferCurrentTab: true, video: true}], 'Chrome was asked once, for this tab with its sound');
  await t.move(100);
  t.eq(await player(t), was, 'the player is put back as it was: its place, its volume, its speed');
  t.eq(await t.see(() => __tab.speakers), 0, 'nothing of the recording goes to the speakers');
  t.eq([await value(t, 'e0'), await value(t, 'e1')], ['17.62', '18.83'], 'the edges begin at the word\'s share of the caption');
  t.eq(await drawn(t), [false, true, true, true, true, true], 'the strip, its rows and «record again» are in the step\'s place');
  const ink = await inked(t, [[16, 16.5], [16.5, 17], [19, 19.5], [19.5, 20]]);
  t.eq(ink.map(x => x > .25 ? 'tall' : x < .05 ? 'flat' : x), ['tall', 'flat', 'tall', 'flat'], 'the strip is tall at the tones and empty in the silences');
  await t.press(CUT + '[data-e="s-5"]', {settle: false}); await t.move(300);
  const plays = await t.see(() => { const p = document.querySelector('.pc-play'); return [p.src.slice(0, 5), p.paused, p.currentTime > .1]; });
  t.eq(plays, ['blob:', false, true], 'a nudge of the start is heard, off the recording itself');
  await t.move(3000);
  await t.press(CUT + '[data-e="e+"]'); await t.move(3000);
  t.eq([await value(t, 'e0'), await value(t, 'e1')], ['17.12', '18.93'], 'half a second earlier, a tenth later');
  const name = await used(t, '«chilo»');
  if (await t.shown('#adirfwd')) await t.press('#adirfwd');
  await t.press('#asave');
  t.eq(await t.text('#astat'), 'added ✓ — a vocabulary card for “chilo”, with its recording, to “Dal video” — open the deck', 'the card is in the deck, with its recording');
  const deck = await t.later('the deck');
  t.eq([deck.length, deck[0][1].includes('front-audio: audio/' + name), deck[1] && deck[1][0]], [2, true, name], 'whose exercise names the clip on its front, and has the file');
});
cut('a muted player, on a card for Anki', {}, async t => {
  await sheet(t, 3, 1, 1);
  await t.press('#atdeck'); await t.fill('#adecknew', 'Dal video');
  await t.press('#asnd'); await record(t);
  const heard = '/clips/media/' + await used(t, '«chilo»');
  await t.press('#asave');
  await t.key('Escape');
  await t.see(() => { const p = __yt.players[0]; p.setVolume(40); p.setPlaybackRate(1.25); p.mute(); }); await t.move(100);
  await sheet(t, 2, 1, 1);
  await t.press('#atanki');
  await t.fill('#adecknew', 'Italiano::YouTube');
  await t.see(src => { const a = Object.assign(document.createElement('audio'), {id: 'pagesound', loop: true, src}); document.body.append(a); return a.play().catch(() => {}); }, heard);
  await t.move(300);
  t.eq((await t.player('#pagesound')).paused, false, 'a sound of the page\'s own plays');
  await t.press('#asnd', {settle: false}); await t.move(1500);
  t.eq([/^recording .*: \d/.test(await stat(t)), await t.shown(CUT + '.pc-take'), await t.see(() => { const a = document.querySelector('#pagesound'); return [a.muted, a.paused]; })], [true, true, [true, true]], 'the tab is shared already: it records at once, and the page\'s own sound is stopped meanwhile');
  const {muted, volume, rate} = await player(t);
  t.eq([muted, volume, rate], [false, 100, 1], 'the player plays aloud, at full volume and at the video\'s own speed');
  t.has((await recorded(t)).at(-1), /^recorded /, 'the stretch is recorded');
  await t.move(100);
  const p = await player(t);
  t.eq([p.muted, p.volume, p.rate, p.on, await t.see(() => document.querySelector('#pagesound').muted), await t.see(() => __tab.asked.length)], [true, 40, 1.25, false, false, 1], 'after it the player is muted again, at its volume and speed, the page may sound, and Chrome was not asked again');
  await used(t, '«mele»');
  await t.press('#asave'); await t.move(3000);
  t.eq(await t.shown('#anki'), false, 'the card is kept, and its sheet closes');
  const [[word, front, back, same]] = await t.later('the notes for Anki');
  t.eq([word, /-front-audio\.wav$/.test(front), back, same], ['mele', true, null, [true]], 'the note has the recording on its front: the tray\'s clip, byte for byte');
});
cut('a browser with no track processor', {processor: false}, async t => {
  await sheet(t, 5, 1, 0);
  await t.press('#asnd'); await record(t);
  t.eq(await t.see(() => [typeof MediaStreamTrackProcessor, __tab.contexts.map(c => c.state), __tab.speakers]), ['undefined', ['closed'], 0], 'the kit\'s own worklet reads the sound, is let go after, and nothing goes to the speakers');
  await t.press(CUT + '[data-e="s-5"]'); await t.move(3000);
  await used(t, 'through the worklet');
});
cut('a player that stops to load, in a narrow window', {stall: true}, async t => {
  await t.resize(400, 820);
  await sheet(t, 3, 1, 1);
  await t.press('#asnd');
  const inside = sel => t.see(l => l.filter(s => { const e = document.querySelector('.pc-cut ' + s), r = e.getBoundingClientRect(), h = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2); return !(r.width && r.left >= 0 && r.top >= 0 && r.right <= innerWidth + 1 && r.bottom <= innerHeight + 1 && h && e.contains(h)); }), sel);
  const wide = () => t.see(() => { const c = document.querySelector('.pc-cut'); return [document.documentElement.scrollWidth <= innerWidth, c.scrollWidth <= c.clientWidth]; });
  t.eq([await inside(['.pc-take', '.pc-record']), await wide()], [[], [true, true]], 'the first step is on the screen, and nothing is wider than it');
  await t.press(CUT + '.pc-record', {settle: false}); await t.move(50);
  const lines = await recorded(t);
  t.eq([lines.some(l => /once more/.test(l)), /^recorded /.test(lines.at(-1))], [true, true], 'the stretch is played once more, which it says, and recorded');
  t.eq([await inside(['.pc-strip', '[data-e="s-1"]', '[data-e="e+1"]', '[data-e="rv"]', 'input.pc-r0', 'input.pc-r1', '.pc-again', '.pc-save', '.pc-use']), await wide()], [[], [true, true]], 'everything of the recorded editor is on the screen too');
  const fit = () => t.see(() => [...document.querySelectorAll('.pc-cut .edit input')].map(i => [i.value, i.scrollWidth <= i.clientWidth]));
  t.eq(await fit(), [['17.62', true], ['18.83', true], ['0', true], ['0', true]], 'each box shows its whole number');
  await t.see(() => { document.querySelector('.pc-cut input.e0').value = '1234.56'; });
  t.eq((await fit())[0], ['1234.56', true], 'that of an hour-long video too');
  await t.see(() => { document.querySelector('.pc-cut input.e0').value = '17.62'; });
  await used(t, 'after the stop');
});
for (const [name, before, why] of [['neither Chrome nor Edge', () => { Object.defineProperty(Navigator.prototype, 'userAgentData', {get: () => undefined}); }, ONLY], ['a page that is not https', () => { Object.defineProperty(window, 'isSecureContext', {get: () => false}); }, HTTPS]])
  cut(name, {}, async t => {
    await sheet(t, 3, 1, 1);
    t.eq(await t.see(() => { const b = document.querySelector('#asnd'), h = document.querySelector('#asndwhy'); return [b.disabled, b.title, h.getClientRects().length > 0 && h.textContent]; }), [true, WHY + why, WHY + why], '«cut the audio…» is grey, and why is under it');
  }, {before});
for (const [name, conf, says] of [
  ['Chrome told no', {answer: 'refused'}, 'the tab was not shared, so nothing was recorded: press “record” and, when Chrome asks, press “Allow”'],
  ['a share without its sound', {answer: 'silent'}, 'the tab was shared without its sound: press “record” and, when Chrome asks, leave “Also allow tab audio” turned on'],
  ['a video whose sound is off', {deaf: true}, 'no sound was captured — is the video muted? Turn its sound on and record again']])
  cut(name, conf, async t => {
    await sheet(t, 2, 1, 1);
    await t.press('#asnd'); await t.press(CUT + '.pc-record', {settle: false}); await t.move(50); await recorded(t);
    t.eq([await stat(t), await t.see(() => document.querySelector('.pc-stat').classList.contains('pc-bad'))], [says, true], 'said, with what to do');
    t.eq([(await drawn(t)).slice(0, 3), await t.attr(CUT + '.pc-record', 'aria-disabled')], [[true, false, false], 'false'], '«record» can be pressed again, and there is nothing to cut');
    t.eq(await tray(t), [], 'nothing is in the tray');
    if (conf.answer !== 'silent') return;
    await t.see(() => { __tab.answer = ''; });
    await t.press(CUT + '.pc-record', {settle: false}); await t.move(50); await recorded(t);
    t.eq([await t.see(() => __tab.streams.map(s => s.getTracks().map(t => t.kind + ' ' + t.readyState))), /^recorded /.test(await stat(t))], [[['video ended'], ['video live', 'audio live']], true], 'pressed again Chrome is asked again, the share without a sound is let go, and it records');
    await used(t, 'after the second question');
  });
cut('recorded again after a clip was saved', {}, async t => {
  await sheet(t, 3, 1, 1);
  await t.press('#asnd'); await record(t);
  const [quiet] = await inked(t, [[16.5, 17]]);
  await t.press(CUT + '.pc-save');
  const [first] = await tray(t);
  await t.see(() => { __tab.sound = 'steady'; });
  await t.press(CUT + '.pc-again', {settle: false}); await t.move(100);
  t.has(await stat(t), /^recording /, 'it records again');
  await recorded(t);
  t.eq([quiet < .05, (await inked(t, [[16.5, 17]]))[0] > .25], [true, true], 'the strip is the new recording\'s: loud where the first was silent');
  t.eq([await stat(t), await t.see(() => { const e = document.querySelector('.pc-saved'); return [e.classList.contains('pc-stale'), getComputedStyle(e).opacity]; })], ['the clip saved is of the recording before this one: “use this clip” cuts it again, from this one', [true, '0.55']], 'the clip saved is dimmed, and said to be the old one\'s');
  await t.press(CUT + '.pc-use');
  const now = await tray(t), m = await clip(t, now[0]);
  t.eq([now.length, now[0] !== first, (await t.text('#asndname')).split(' · ')[0] === now[0]], [1, true, true], 'used, it is cut again, and the old one leaves the tray');
  t.eq([m.tones.length, m.tones[0][0] < .025, m.seconds - m.tones[0][1] < .025, Math.abs(m.tones[0][2] - 1000) < 25], [1, true, true, true], 'it is the new sound from end to end');
});
cut('from the very start, of a player that says late that it plays', {late: true}, async t => {
  await sheet(t, 0, 0, 0);
  await t.press('#asnd');
  t.has(await t.text('.pc-take-text'), /the stretch 0\.00–/, 'the stretch begins with the video');
  t.has((await record(t)).at(-1), /^recorded 0\.00–/, 'and so does its recording');
  await edge(t, 'e0', '0'); await edge(t, 'e1', '1.3'); await t.move(3000);
  t.eq([await value(t, 'e0'), await value(t, 'e1')], ['0.00', '1.30'], 'its edges at 0 and at 1.3 s');
  await used(t, 'from 0 s', ZERO);
}, {id: ZERO});
cut('recorded again, further back', {}, async t => {
  await sheet(t, 3, 1, 1);
  await t.press('#asnd'); await record(t);
  const view = () => t.see(() => { const c = document.querySelector('.pc-strip').nextElementSibling.children; return [parseFloat(c[0].textContent), parseFloat(c[2].textContent)]; }), was = await view();
  t.eq(await t.see(() => { const r = document.querySelector('.pc-cut .pc-row-r'); return [r.getClientRects().length > 0, [...r.querySelectorAll('input.pc-r')].map(i => i.value), [...r.childNodes].map(n => n.textContent).join('|')]; }), [true, ['0', '0'], 'reach|start||s|end||s'], 'with a recording comes the row «reach», both ends at 0 s');
  await t.fill(CUT + 'input.pc-r0', '-2'); await t.page.focus(CUT + 'input.pc-r0'); await t.key('Enter', {settle: false}); await t.move(100);
  t.has(await stat(t), /^recording /, 'Enter in it records again');
  await recorded(t);
  const is = await view(), s = Math.ceil(is[0] + .01);
  t.eq([Math.abs(is[0] - was[0] + 2) < .1, Math.abs(is[1] - was[1]) < .1, s < was[0]], [true, true, true], 'two seconds further back, and no further on');
  await edge(t, 'e0', String(s)); await edge(t, 'e1', String(s + .5)); await t.move(3000);
  t.eq([await value(t, 'e0'), await value(t, 'e1')], [s.toFixed(2), (s + .5).toFixed(2)], 'the edges go where only the reach put sound');
  await used(t, 'a second out of reach before');
});
