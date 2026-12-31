// SPDX-License-Identifier: GPL-3.0-or-later
/* THE STAGE'S OWN TESTS (stage.mjs, scene.py).  `reddens`: the checks that must be red in a test, which are then green. */
import { page, filesOf, ROOT } from '../stage.mjs';

const at = more => ({scene: 'tools', form: 'phone', open: true, ...more});
const put = (t, html, css = '') => t.see(([h, c]) => { document.body.innerHTML = `<style>${c}</style>` + h; }, [html, css]);

page('stage: the page\'s clock stands, and the server\'s with it', at(), async t => {
  await t.see(() => { window.said = []; const now = Date.now(); for (const s of [3, 1, 2]) setTimeout(() => said.push([s, Math.round((Date.now() - now) / 1000)]), s * 1000); });
  t.eq(await t.see(() => said), [], 'nothing falls due by itself');
  await t.move(2000);
  t.eq(await t.see(() => said), [[1, 1], [2, 2]], 'moved, what fell due ran in its order, each at its hour');
  await t.move(1000);
  const page = await t.see(() => Math.round(Date.now() / 1000)), server = await t.later('what time it is');
  t.near(server, page, 1, 'the server\'s clock stands where the page\'s stands');
  t.ok(server > t.notes.hour, 'and has moved with it', [t.notes.hour, server]);
});
page('stage: an answer comes before a later hour', at(), async t => {
  // what the page does with an answer is due 80 ms after it: moved by 100, it is always done, however slowly it was answered
  await t.see(() => { window.said = []; fetch('/__drafts/tools').then(() => setTimeout(() => said.push('after the answer'), 80)); setTimeout(() => said.push('at 90'), 90); });
  await t.move(100);
  t.eq(await t.see(() => said), ['after the answer', 'at 90'], 'the answer was there before the clock went on');
});
page('stage: settled is when nothing goes on', at(), async t => {
  await put(t, '<div id="a" class="bar"></div>');
  await t.see(() => { let n = 0; const go = () => { document.querySelector('#a').textContent += 'x'; if (++n < 5) setTimeout(go, 250); }; setTimeout(go, 250); });
  await t.settle();
  t.eq(await t.text('#a'), 'xxxxx', 'a chain of timers has run to its end');
  await put(t, '<div id="b" class="bar">b</div>', '#b{transition:transform 4s} #b.on{transform:translateX(90px)}');
  const from = (await t.box('#b')).left;
  await t.see(() => document.querySelector('#b').classList.add('on'));
  await t.settle();
  t.near((await t.box('#b')).left - from, 90, 0.5, 'a movement drawn over seconds is at its end');
});
page('stage: a script or a sheet the page asks for later is waited for', at(), async t => {
  // (each way a page has of putting one in; one that is put in as text never runs, and nothing is waited for)
  const got = [];
  for (const way of ['head.appendChild(e)', 'body.append("x", e)', 'body.firstChild.before(e)', 'body.insertBefore(Object.assign(document.createDocumentFragment(), {}).appendChild(e).parentNode, null)', 'body.replaceChildren(), document.body.append(e)']) {
    await put(t, '<i>x</i>');
    await t.see(way => { window.said = []; for (const [k, v] of [['script', {src: '/lib/devkit.js?' + Math.random()}], ['link', {rel: 'stylesheet', href: '/lib/langs.css?' + Math.random()}]]) { const e = Object.assign(document.createElement(k), v, {onload: () => said.push(k), onerror: () => said.push(k)}); (0, eval)('e => { document.' + way + '; }')(e); } }, way);
    await t.settle();
    got.push(await t.see(() => said.sort().join()));
  }
  t.eq(got, Array(5).fill('link,script'), 'both are there when the page is said to stand still');
  await t.see(() => { document.body.innerHTML = '<script src="/lib/devkit.js"></' + 'script>'; const l = Object.assign(document.createElement('link'), {rel: 'stylesheet', href: '/lib/langs.css?gone'}); document.head.append(l); l.remove(); });
  await t.settle();
  t.eq(await t.count('body script'), 1, 'and what never comes is not waited for');
});
page('stage: a script the browser says late that it is asked for is waited for', at(), async t => {
  // the browser's word for it, and the question itself, are held until the stage has looked at the page four times and found nothing asked
  const ctx = t.page.context(), says = ctx.emit, look = t.page.evaluate, held = [];
  let looks = 0;
  ctx.emit = (e, r, ...more) => /^request/.test(String(e)) && /late=/.test(r.url()) && looks < 4 ? (held.push(() => says.call(ctx, e, r, ...more)), true) : says.call(ctx, e, r, ...more);
  await ctx.route(/late=/, route => looks < 4 ? void held.push(() => route.fallback()) : route.fallback());
  t.page.evaluate = (...a) => { if (++looks === 4) for (const go of held.splice(0)) go(); return look.apply(t.page, a); };
  for (const [k, v] of [['script', {src: '/lib/devkit.js?late=1'}], ['link', {rel: 'stylesheet', href: '/lib/langs.css?late=2'}]]) {
    looks = -1;                                                // (this look is the test's own)
    await t.see(([k, v]) => { window.said = null; const e = Object.assign(document.createElement(k), v, {onload: () => { said = 'there'; }}); setTimeout(() => { said = said || 'the hour came first'; }, 100); document.head.append(e); }, [k, v]);
    await t.move(200);
    t.eq(await look.call(t.page, () => said), 'there', `the ${k} is there before the page's clock goes on`);
  }
});
page('stage: the hour of another place', at({zone: 'Europe/Rome'}), async t => {
  t.eq(await t.see(() => [new Date(2026, 6, 1).getTimezoneOffset(), new Date(2026, 0, 1).getTimezoneOffset()]), [-120, -60], 'its summer and its winter');
});
page('stage: a page that never stands still is said', at({reddens: ['the test ran to its end']}), async t => {
  await put(t, '<div id="a"></div>');
  await t.see(() => setInterval(() => { document.querySelector('#a').textContent += 'x'; }, 100));
  await t.settle();
});
page('stage: a glide arrives', at(), async t => {
  await put(t, '<div style="height:4000px"></div><div id="z">z</div>');
  const y = async go => { await t.see(go); await t.settle(); return t.see(() => Math.round(scrollY)); };
  t.eq(await y(() => window.scrollTo({top: 500, behavior: 'smooth'})), 500, 'scrollTo');
  t.eq(await y(() => window.scrollBy({top: 200, behavior: 'smooth'})), 700, 'scrollBy');
  t.eq(await y(() => window.scrollBy(0, 100)), 800, 'scrollBy, by its two numbers');
  await t.see(() => document.querySelector('#z').scrollIntoView({behavior: 'smooth', block: 'end'}));
  await t.settle();
  t.ok((await t.box('#z')).bottom <= t.size.h + 1, 'scrollIntoView');
});
page('stage: a finger presses what a finger could', at(), async t => {
  await put(t, '<button id="a">a</button><button id="b" disabled>b</button><p style="height:3000px"></p><button id="c">c</button><button id="d" style="position:fixed;right:0;bottom:0">d</button><div id="over" style="position:fixed;right:0;bottom:0;width:99px;height:99px"></div>');
  await t.see(() => { window.said = []; document.querySelectorAll('button').forEach(b => b.addEventListener('click', () => said.push(b.id))); });
  await t.press('#a'); await t.press('#c');
  t.eq(await t.see(() => said), ['a', 'c'], 'pressed, brought into view first');
  const no = async sel => { try { await t.press(sel); return ''; } catch (e) { return e.message; } };
  t.has(await no('#b'), 'is greyed', 'a greyed button is not');
  t.has(await no('#d'), 'is covered by DIV#over', 'nor one with something over it, and what it is is said');
  t.has(await no('#nothing'), 'nothing on the page is #nothing', 'nor one that is not there');
  t.eq(await t.see(() => said.length), 2, 'and none of them was');
});
for (const [form, zoom] of [['phone', '110'], ['tablet-sideways', '200'], ['desk', '150'], ['desk', '80']]) page(`stage: on a page Parseh draws at ${zoom} %, the finger is where it aims, ${form}`, at({form, storage: {parseh_zoom: zoom}}), async t => {
  await t.page.addScriptTag({url: '/lib/pagezoom.js'}); await t.settle();                 // (the kit's own page has no zoom)
  // small controls far from the page's corner, with others all about: beside its aim, a press is on another one or on none
  await t.see(() => { for (const e of document.body.children) e.style.display = 'none'; document.body.insertAdjacentHTML('beforeend', '<style>#all{position:absolute;left:0;top:0;width:300px;height:360px} #all button{position:absolute;width:20px;height:20px;padding:0;border:0} #far{margin-left:200px}</style><div id="all"></div><p style="height:3000px"></p><button id="far">far</button>'); });
  await t.see(() => { window.said = []; for (let i = 0; i < 180; i++) { const b = document.createElement('button'); b.id = 'b' + i; b.style.cssText = `left:${i % 12 * 25}px;top:${Math.floor(i / 12) * 24}px`; document.querySelector('#all').append(b); }
    for (const what of ['click', 'touchstart', 'mousemove']) document.addEventListener(what, e => said.push(what + ' ' + (e.target.id || e.target.tagName)), true); });
  t.eq(await t.see(() => ParsehZoom.applied()), +zoom, 'the page is drawn at that size');
  const did = async what => { await t.see(() => { said = []; }); await what(); return t.see(() => said); }, last = async what => (await did(what)).pop();
  t.eq([await last(() => t.press('#b0')), await last(() => t.press('#b179')), await last(() => t.press('#far'))], ['click b0', 'click b179', 'click far'], 'a press, near the corner, away from it, and after the page was scrolled to it');
  if (t.size.mouse) t.eq(await last(() => t.over('#b179')), 'mousemove b179', 'the pointer put over one');
  else t.eq((await did(() => t.hold('#b179')))[0], 'touchstart b179', 'a finger held on one');
});
page('stage: an answer held, and one lost', at(), async t => {
  const ask = () => t.see(() => { window.said = 'asked'; fetch('/__drafts/tools', {method: 'PUT', headers: {'Content-Type': 'application/json'}, body: '{"value": 1}'}).then(r => { said = r.status; }, () => { said = 'lost'; }); });
  const h = t.holdAnswer(/PUT \/__drafts/);
  await ask(); await t.move(5000);
  t.eq(await t.see(() => said), 'asked', 'five seconds later the page still waits');
  await h.go();
  t.eq(await t.see(() => said), 200, 'let go, it is answered');
  t.eq(t.wrote(/drafts/).map(a => [a.method, a.body]), [['PUT', {value: 1}]], 'and what the page asked is there to be read');
  t.holdAnswer(/PUT \/__drafts/, {lose: 'before'});
  await ask(); await t.settle();
  t.eq(await t.see(() => said), 'lost', 'a connection lost is lost for the page');
});
page('stage: a page that throws', at({reddens: ['the page threw and logged no error']}), async t => {
  await t.see(() => setTimeout(() => { throw Error('on purpose'); }, 10));
  await t.settle();
});
page('stage: a page that asks another computer', at({reddens: ['the page asked no other computer']}), async t => {
  await t.see(() => fetch('https://example.org/').catch(() => {}));
  await t.settle();
});
page('stage: a scene that cannot be set', {scene: 'tools/cannot be set', reddens: ['the scene was set']}, async t => { t.ok(false, 'the test is not begun'); });
for (const [scene, app, n] of [['tools', 'android', 1], ['tools/computer', null, 1], ['tools', 'android', 2], ['tools/computer', null, 2]])   // twice each, side by side with the others
  page(`stage: the app's pages and a computer's in one browser, ${scene}, ${n}`, {scene, form: app ? 'phone' : 'desk', open: true}, async t => {
    t.eq(await t.attr('html', 'data-app'), app, `${scene}: what one page is given is not another's`);
  });
page('stage: reloaded, what the page keeps is kept', at({storage: {mine: 'before'}}), async t => {
  t.eq(await t.see(() => localStorage.getItem('mine')), 'before', 'what the test put there before the page');
  await t.see(() => localStorage.setItem('mine', 'after'));
  await t.reload();
  t.eq(await t.see(() => localStorage.getItem('mine')), 'after', 'and what the page made of it');
});
for (const form of ['phone', 'desk'])
  page(`stage: a page too wide is seen to be, ${form}`, at({form}), async t => {
    await put(t, '<p>narrow</p>');
    t.ok(await t.sideways() <= 0, form + ': nothing sideways', await t.sideways());
    await put(t, `<div style="width:${t.size.w + 40}px;height:9px"></div>`);
    t.ok(await t.sideways() >= 32, form + ': forty pixels too many are seen, though a phone draws the page smaller', await t.sideways());
  });

/* ---------------- sound and film in the page's time (playing.mjs) */
// (over the page and not in its place: the page's own script goes on, and looks for what is its own)
const over = t => t.see(() => { window.over = h => { const was = document.querySelector('#over'); if (was) was.remove(); document.body.insertAdjacentHTML('beforeend', `<div id="over" style="position:fixed;inset:0;z-index:99999;background:#fff"><style>#go{display:block;width:120px;height:60px}</style>${h}</div>`); }; });
const wav = (t, secs, more = '') => over(t).then(() => t.see(([secs, more]) => {
  const n = 8000 * secs, b = new DataView(new ArrayBuffer(44 + n)), s = (at, w) => [...w].forEach((c, i) => b.setUint8(at + i, c.charCodeAt(0)));
  s(0, 'RIFF'); b.setUint32(4, 36 + n, true); s(8, 'WAVEfmt '); b.setUint32(16, 16, true); b.setUint16(20, 1, true); b.setUint16(22, 1, true); b.setUint32(24, 8000, true); b.setUint32(28, 8000, true); b.setUint16(32, 1, true); b.setUint16(34, 8, true);
  s(36, 'data'); b.setUint32(40, n, true); for (let i = 0; i < n; i++) b.setUint8(44 + i, 128);
  over(`<button id="go">go</button><audio id="a" ${more}></audio>`);
  const a = document.querySelector('#a');
  window.said = [];
  for (const w of ['play', 'playing', 'pause', 'ended', 'seeking', 'seeked', 'timeupdate', 'waiting']) a.addEventListener(w, () => said.push(w));
  document.querySelector('#go').onclick = () => a.play().then(() => said.push('it plays'), e => said.push(e.name));
  a.src = URL.createObjectURL(new Blob([b.buffer], {type: 'audio/wav'}));
}, [secs, more])).then(() => t.settle());
const said = (t, all) => t.see(all => { const x = said.filter(w => all || w !== 'timeupdate'); said.length = 0; return x; }, all);
page('player: what plays, plays in the page\'s time', at(), async t => {
  await wav(t, 4);
  t.eq((await t.player()).length, 4, 'how long it is is read from the file');
  await t.press('#go');
  t.eq(await said(t), ['play', 'playing', 'it plays'], 'pressed: play, then playing, then the page is told');
  t.eq((await t.player()).at, 0.3, 'a press gives it 300 ms, and it waits there');
  await t.settle();
  t.eq((await t.player()).at, 0.6, 'and another settling 300 more: it is not played away');
  await t.move(1000);
  t.eq(await t.player(), {at: 1.6, paused: false, ended: false, rate: 1, length: 4}, 'moved by a second, it is a second further');
  t.eq(await said(t, true), Array(5).fill('timeupdate'), 'timeupdate comes four times a second');
  await t.move(5000);
  t.eq(await t.player(), {at: 4, paused: true, ended: true, rate: 1, length: 4}, 'at its end it stands');
  t.eq((await said(t)), ['pause', 'ended'], 'and says so: pause, ended');
  await t.press('#go');
  t.eq((await t.player()).at, 0.3, 'played again, it begins at its start');
  t.eq((await t.heard()).map(x => [x[1], x[2]]), [[0, 4], [0, 0.3]], 'what was heard is written down');
});
page('player: paused, moved, faster, over and over', at(), async t => {
  await wav(t, 4);
  await t.press('#go');
  await t.see(() => { document.querySelector('#a').currentTime = 2; });
  await t.move(500);
  t.eq((await t.player()).at, 2.5, 'moved while it plays, it plays on from there');
  t.eq((await said(t)).slice(3), ['seeking', 'seeked'], 'seeking, then seeked');
  await t.see(() => { document.querySelector('#a').playbackRate = 2; });
  await t.move(500);
  t.eq((await t.player()).at, 3.5, 'at twice the speed, half a second is a second of it');
  await t.see(() => document.querySelector('#a').pause());
  await t.move(3000);
  t.eq([(await t.player()).at, (await said(t))], [3.5, ['pause']], 'paused, it stands');
  t.eq((await t.heard()).map(x => [x[1], x[2]]), [[0, 0.3], [2, 3.5]], 'heard: each stretch apart');
  await t.see(() => { const a = document.querySelector('#a'); a.loop = true; a.playbackRate = 1; });
  await t.press('#go');
  await t.move(1000);
  t.near((await t.player()).at, 0.8, 0.001, 'over and over: past its end it is at its start again');
  t.lacks((await said(t)).join(' '), 'ended', 'and it never says that it ended');
});
page('player: a page that stops it at a second', at(), async t => {
  await wav(t, 4);
  await t.see(() => { const a = document.querySelector('#a'); a.addEventListener('play', () => { const look = setInterval(() => { if (a.currentTime >= 1.5) { a.pause(); clearInterval(look); } }, 40); }); });
  await t.press('#go');
  await t.move(3000);
  t.near((await t.heard())[0][2], 1.5, 0.04, 'it stopped within one look of the page\'s, on any computer');
});
page('player: what the browser refuses', at({refusals: [/no\/such/], expect: [/no\/such/]}), async t => {
  await wav(t, 4);
  await t.see(() => document.querySelector('#a').play().catch(e => said.push(e.name)));
  t.eq(await said(t), ['NotAllowedError'], 'no sound before the person has touched the page');
  await t.see(() => { const a = document.querySelector('#a'); a.muted = true; return a.play().then(() => said.push('muted')); });
  t.eq((await said(t)).pop(), 'muted', 'muted, it may');
  await t.see(() => { const a = document.querySelector('#a'); a.pause(); a.muted = false; });
  await t.press('#go');
  await said(t);
  await t.see(() => { const a = document.querySelector('#a'); a.src = '/no/such/sound.mp3'; });
  await t.settle();
  t.eq([(await t.player()).paused, (await t.player()).at], [true, 0], 'another file: it stands at its start');
  await t.press('#go');
  t.eq(await said(t), ['NotSupportedError'], 'a file that is not there does not play, and the page is told');
});
page('player: a touch is known to the next page, and nothing of it is in a page', at(), async t => {
  await wav(t, 4);
  await t.press('#go');
  const kept = () => t.see(() => [Object.keys(sessionStorage).filter(k => /touch/.test(k)), Object.keys(localStorage).filter(k => /touch/.test(k)), window.name, document.cookie.includes('touch')]);
  t.eq(await kept(), [[], [], '', false], 'the page finds no trace of it');
  await t.open('/m/__kit/?again');
  await wav(t, 4);
  await t.see(() => document.querySelector('#a').play().then(() => said.push('plays'), e => said.push(e.name)));
  t.eq([(await said(t)).pop(), await kept()], ['plays', [[], [], '', false]], 'the next page of the tab may play, and finds none either');
});
page('player: asked to play before it is read', at(), async t => {
  await wav(t, 4);
  await t.see(() => { const a = document.querySelector('#a'), go = document.querySelector('#go').onclick; document.querySelector('#go').onclick = () => { a.src = a.src; go(); }; });
  await t.press('#go');
  t.eq(await said(t), ['play', 'waiting', 'playing', 'it plays'], 'it waits, is read, and plays');
  t.eq((await t.heard()).length, 1, 'once');
  await wav(t, 4, 'autoplay');
  t.ok((await t.player()).at > 0, 'autoplay: it plays by itself');
});

/* ---------------- YouTube's player (youtube.mjs) */
const film = t => over(t).then(() => t.see(() => {
  over('<button id="go">go</button><div id="yt"></div>');
  window.said = [];
  window.onYouTubeIframeAPIReady = () => { const w = n => e => said.push(e.data === null ? n : [n, e.data]); window.pl = new YT.Player('yt', {videoId: 'aaaaaaaaaaa', events: {onReady: w('ready'), onStateChange: w('state'), onError: w('error'), onPlaybackRateChange: w('rate')}}); };
  document.querySelector('#go').onclick = () => pl.playVideo();
  const s = document.createElement('script'); s.src = 'https://www.youtube.com/iframe_api'; s.onerror = () => said.push('not reached'); document.body.appendChild(s);
})).then(() => t.settle());
const told = t => t.see(() => said.splice(0));
page('YouTube: played, jumped, paused, ended', at({youtube: {aaaaaaaaaaa: {length: 10}}}), async t => {
  await film(t);
  t.eq(await told(t), ['ready'], 'it says when it is ready, and plays nothing by itself');
  t.eq(await t.tube.state(), {at: 0, state: 5, rate: 1, muted: false, id: 'aaaaaaaaaaa'}, 'the video is there, not begun');
  await t.press('#go');
  t.eq(await told(t), [['state', 3], ['state', 1]], 'played: it buffers, then it plays');
  await t.move(1000);
  t.near((await t.tube.state()).at, 1.27, 0.001, 'in the page\'s time, from when the command has reached it');
  t.eq(await t.see(() => { pl.seekTo(5, true); return pl.getCurrentTime() < 2; }), true, 'told to jump, it answers with the old place until the command lands');
  await t.move(30);
  t.eq((await t.tube.state()).at, 5, 'and then it is there');
  await t.see(() => pl.pauseVideo());
  await t.move(1000);
  t.eq([(await t.tube.state()).state, (await t.tube.state()).at], [2, 5.03], 'paused, it stands');
  t.eq(await t.tube.calls(), [['playVideo'], ['seekTo', 5, true], ['pauseVideo']], 'what the page told it is written down');
  await told(t);
  await t.tube.person('play');
  await t.see(() => pl.setPlaybackRate(2));
  await t.move(5000);
  t.eq(await told(t), [['state', 1], ['rate', 2], ['state', 0]], 'a person plays it at its own controls; faster; and it ends');
  t.eq((await t.heard()).map(x => x[0]), ['aaaaaaaaaaa', 'aaaaaaaaaaa', 'aaaaaaaaaaa'], 'what was heard of it is written down');
});
page('YouTube: a refusal, and a script that does not come', at({youtube: {aaaaaaaaaaa: {error: 150}}}), async t => {
  await film(t);
  await t.press('#go');
  t.eq(await told(t), ['ready', ['error', 150]], 'a video that may not be shown says its number and does not play');
});
page('YouTube: not reached', at({youtube: {script: 'away'}}), async t => { await film(t); t.eq(await told(t), ['not reached'], 'the page is told'); });
page('YouTube: late', at({youtube: {script: 'waits'}}), async t => {
  await film(t);
  t.eq([await told(t), await t.tube.state() ?? null], [[], null], 'its script has not come');
  await t.tube.arrives();
  t.eq(await told(t), ['ready'], 'and now it has');
});
page('YouTube: asked by a page that did not say so', at({reddens: ['the page asked no other computer']}), async t => { await film(t); });

/* ---------------- two pages of one browser */
page('two tabs: one storage, one channel, one clock', at(), async t => {
  const b = await t.second('/m/__kit/');
  for (const x of [t, b]) await x.see(() => { window.said = []; addEventListener('storage', e => said.push(e.key + '=' + e.newValue)); window.ch = new BroadcastChannel('tools'); ch.onmessage = e => said.push(e.data); });
  await t.see(() => { localStorage.setItem('tools', '1'); ch.postMessage('from the first'); });
  await t.settle();
  t.eq([await t.see(() => said), (await b.see(() => said)).sort()], [[], ['from the first', 'tools=1']], 'what one keeps and says comes to the other, and not to itself');
  await b.see(() => setTimeout(() => said.push('b, a second later'), 1000));
  await t.move(1000);
  t.eq((await b.see(() => said)).at(-1), 'b, a second later', 'moved in one, the hour is the same in both');
  await over(t);
  await t.see(() => over('<a id="n" href="/m/__kit/?new" target="_blank" style="display:block;width:200px;height:60px">new</a>'));
  await t.press('#n');
  const c = await t.opened();
  t.has(await c.see(() => location.href), '/m/__kit/?new', 'a tab the page opened is there to be used');
  await c.close();
  t.eq(await t.see(() => location.search), '', 'and closed, the first is where it was');
});
page('two tabs: what the second one throws is said', at({reddens: ['the page threw and logged no error']}), async t => {
  const b = await t.second('/m/__kit/');
  await b.see(() => setTimeout(() => { throw Error('of the second'); }, 10));
  await b.settle();
});

/* ---------------- chance */
const three = t => t.see(() => [Math.random(), Math.random(), Math.random()]);
page('chance: given by the test', at({chance: [0.1, 0.9]}), async t => {
  t.eq(await three(t), [0.1, 0.9, 0.1], 'a list, one after another and over again');
  await t.chance(0.5);
  t.eq(await three(t), [0.5, 0.5, 0.5], 'and changed in the open page');
});
page('chance: the same at every run where the test says nothing', at(), async t => {
  await t.chance(null);
  const a = await three(t);
  await t.chance(null);
  t.eq(await three(t), a, 'begun again, the same numbers');
  t.ok(new Set(a).size === 3 && a.every(x => x >= 0 && x < 1), 'which differ from each other', a);
});

/* ---------------- which files an address is made of (faults and coverage go by it) */
page('an address answers with the files the stage says', at(), async t => {
  // (its beginning and its end: Parseh writes a word or two into some as it gives them)
  for (const u of ['/studio/static/app.css', '/studio/static/app.js', '/lib/devkit.css', '/youtube/lib/player.js']) {
    const got = await t.see(u => fetch(u).then(r => r.text()), u), files = filesOf(u).map(f => Deno.readTextFileSync(ROOT + '/' + f));
    t.eq([files.every(f => got.includes(f.slice(0, 300)) && got.includes(f.slice(-300))), Math.abs(files.join('').length - got.length) < 300], [true, true], u);
  }
});

/* ---------------- what a page gives to take away (taking.mjs) */
const giver = t => over(t).then(() => t.see(() => over('<button id="go">go</button><textarea id="w">some words</textarea>'))).then(() => t.settle());
const does = (t, fn) => t.see(f => { window.said = []; document.querySelector('#go').onclick = () => Promise.resolve((0, eval)('(' + f + ')')()).then(x => said.push(x === undefined ? 'done' : x), e => said.push(e.name)); }, String(fn));
page('copied: by every way a page has', at(), async t => {
  await giver(t);
  await does(t, () => navigator.clipboard.writeText('one'));
  await t.press('#go');
  t.eq([await t.copied(), await t.see(() => said)], ['one', ['done']], 'the clipboard given words');
  await does(t, () => { document.querySelector('#w').select(); return document.execCommand('copy'); });
  await t.press('#go');
  t.eq([await t.copied(), await t.see(() => said)], ['some words', [true]], 'the older way');
  await t.see(() => { const w = document.querySelector('#w'); w.focus(); w.setSelectionRange(0, 4); });
  await t.key('Control+c');
  t.eq(await t.copied(), 'some', 'the keys');
  await t.clipboard('from elsewhere');
  await does(t, () => navigator.clipboard.readText());
  await t.press('#go');
  t.eq(await t.see(() => said), ['from elsewhere'], 'and read, what another program left there');
  await does(t, () => new Promise(go => setTimeout(go, 6000)).then(() => navigator.clipboard.writeText('late')));
  await t.press('#go');
  await t.move(6000);
  t.eq([await t.see(() => said), await t.copied()], [['NotAllowedError'], 'from elsewhere'], 'copied six seconds after the press: refused, as Firefox and Safari do');
});
page('copied: a browser that refuses, and one that has the older way only', {...at(), clipboard: 'refused'}, async t => {
  await giver(t);
  await does(t, () => navigator.clipboard.writeText('one').catch(() => { document.querySelector('#w').select(); return document.execCommand('copy'); }));
  await t.press('#go');
  t.eq([await t.see(() => said), await t.copied()], [[false], null], 'nothing is copied, and the page is told');
});
page('copied: no clipboard but the older one', {...at(), clipboard: 'plain'}, async t => {
  await giver(t);
  await does(t, () => { document.querySelector('#w').select(); return [typeof navigator.clipboard, document.execCommand('copy')]; });
  await t.press('#go');
  t.eq([await t.see(() => said), await t.copied()], [[['undefined', true]], 'some words'], 'the older way works');
});
page('pasted: words, and a file', at(), async t => {
  await giver(t);
  await t.see(() => { const w = document.querySelector('#w'); w.value = ''; w.focus(); w.addEventListener('paste', e => { window.got = [...e.clipboardData.files].map(f => [f.name, f.type, f.size]); if (got.length) e.preventDefault(); }); });
  await t.paste('سلام');
  t.eq(await t.see(() => document.querySelector('#w').value), 'سلام', 'the words are where the focus is');
  await t.paste({name: 'a.png', type: 'image/png', data: 'AAEC'});
  t.eq(await t.see(() => got), [['a.png', 'image/png', 3]], 'a file is offered to the page');
});
page('a file handed over: made by the page, or an address of Parseh', at({scene: 'tools/computer'}), async t => {
  await giver(t);
  await does(t, () => { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob(['two\n'], {type: 'text/plain'})); a.download = 'è.txt'; a.click(); URL.revokeObjectURL(a.href); });
  await t.press('#go');
  t.eq((await t.gave()).map(f => [f.name, f.type, f.text]), [['è.txt', 'text/plain', 'two\n']], 'its name, its type, its words');
  await t.see(() => over('<a id="go" download="look.css" href="/lib/parseh.css">x</a>'));
  await t.press('#go');
  const f = (await t.gave())[1];
  t.eq([f.name, f.status, f.text.length > 1000], ['look.css', 200, true], 'and one the server has');
});
page('shared: taken by the other program', {...at(), share: 'taken'}, async t => {
  await giver(t);
  await does(t, () => navigator.share({text: 'hello', files: [new File(['x'], 'a.md', {type: 'text/plain'})]}));
  await t.press('#go');
  t.eq([await t.see(() => said), await t.shared()], [['done'], [{text: 'hello', files: [{name: 'a.md', type: 'text/plain', text: 'x'}]}]], 'with its words and its file');
});
page('shared: the person thought better of it', {...at(), share: 'cancelled'}, async t => {
  await giver(t);
  await does(t, () => navigator.share({text: 'hello'}));
  await t.press('#go');
  t.eq(await t.see(() => said), ['AbortError'], 'the page is told');
});
page('a frame that lets nobody write innerHTML (YouTube\'s) has the clock too', at(), async t => {
  await t.see(() => new Promise(done => {
    window.ticked = 0;
    const f = document.createElement('iframe');                 // (the inner one has the outer's rule from its first moment)
    f.srcdoc = '<meta http-equiv="Content-Security-Policy" content="require-trusted-types-for \'script\'">' +
      '<iframe srcdoc="<script>setTimeout(() => { top.ticked++; }, 1000)</' + 'script>"></iframe>';
    f.onload = done; document.body.appendChild(f);
  }));
  t.eq(await t.see(() => window.ticked), 0, 'its second has not come');
  await t.move(1000);
  t.eq(await t.see(() => window.ticked), 1, 'and comes with the page\'s');
});
page('a page opened as a page is judged as one by the app, and one in a frame is not', at(), async t => {
  await t.open('/youtube/');
  t.eq(await t.see(() => location.pathname), '/m/videos/', 'opened in the app, the page of a browser is the app\'s own');
  t.eq(await t.see(() => new Promise(done => { const f = document.createElement('iframe'); f.src = '/youtube/'; f.onload = () => done(f.contentWindow.location.pathname); document.body.appendChild(f); })),
    '/youtube/', 'in a frame it is the page\'s own business');
});
page('a question that waits for news is kept open, asked as a POST too: the Devices page', at({scene: 'tools/paired', form: 'desk'}), async t => {
  const news = () => t.asked.filter(a => a.path === '/settings/api/devices/state' && a.body && a.body.progress).map(a => !!a.body.after);
  t.eq(news(), [false, true], 'asked what is so, and then what changes');
  await t.move(5000);
  t.eq(news(), [false, true], 'and while nothing does, not again');
});

page('a tap after a finger dragged something is a click', at({form: 'phone-sideways'}), async t => {
  await t.page.evaluate(() => { document.body.insertAdjacentHTML('beforeend', '<div id="grip" style="position:fixed;z-index:99;left:0;top:0;width:100%;height:100%;touch-action:none"></div><button id="after" style="position:fixed;z-index:100;right:4px;top:4px;width:60px;height:60px">after</button>'); window.clicks = 0; after.onclick = () => window.clicks++; });
  const say = (type, x) => t.cdp.send('Input.dispatchTouchEvent', {type, touchPoints: x === undefined ? [] : [{x, y: 100}]});
  await say('touchStart', 20); for (let x = 60; x <= 340; x += 40) await say('touchMove', x); await say('touchEnd');
  await t.move(300);
  await t.press('#after', {scroll: false});
  t.eq(await t.page.evaluate(() => window.clicks), 1, 'the button heard it: no fling was left to take it');
});

page('a step not waited for ends before the page is closed', at(), async t => {
  const hold = t.holdAnswer(/GET .*never-asked/);
  hold.go(); t.move(2000);
  t.ok(true, 'the test says no more, and its steps are still going');
});

page('a step not waited for that fails is a red of its own test', {...at(), reddens: ['every step of the test came to its end']}, async t => {
  t.press('#there-is-no-such-thing');
  t.ok(true, 'the test says no more');
});

page('a question that asks another computer is answered, also when that one says nothing', at({scene: 'tools/app/paired'}), async t => {
  const ask = async () => { await t.page.evaluate(() => { window.said = null; fetch('/words/api/reach?code=it&gloss=en').then(r => r.json()).then(j => { window.said = j.partners.map(p => p.answers); }); }); await t.settle(); return t.page.evaluate(() => window.said); };
  t.eq(await ask(), [true], 'it is there');
  await t.later('gone');
  t.eq(await ask(), [false], 'it is switched off');
  await t.later('silent');
  t.eq(await ask(), [false], 'it says nothing: what waited for it has its hour, and is no question for news');
  await t.later('back');
  t.eq(await ask(), [true], 'and there again');
});
page('stage: a page still on its way to a file when its test ends is closed all the same', at(), async t => {
  await t.see(() => { const a = document.body.appendChild(document.createElement('a')); a.href = URL.createObjectURL(new Blob(['<p>a file'.repeat(4e5)], {type: 'text/html'})); setTimeout(() => a.click(), 0); });
  t.ok(true, 'the test has said all it had to, and the page goes elsewhere');
});
