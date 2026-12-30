// SPDX-License-Identifier: GPL-3.0-or-later
/* THE STAGE'S OWN TESTS (stage.mjs, scene.py).  `reddens`: the checks that must be red in a test, which are then green. */
import { page } from '../stage.mjs';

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
for (const [scene, app] of [['tools', 'android'], ['tools/computer', null], ['tools', 'android'], ['tools/computer', null]])   // twice each, side by side with the others
  page(`stage: the app's pages and a computer's in one browser, ${scene}, ${Math.max(0, app ? 1 : 2)}`, {scene, form: app ? 'phone' : 'desk', open: true}, async t => {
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
