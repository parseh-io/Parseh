// SPDX-License-Identifier: GPL-3.0-or-later
// review lane F1: the after shots, one device for all of them (copied from the review's tools; not part of Parseh)
const T = '/run/media/bruno/Data/allCoding/HelperSoftware/Parseh/.claude/worktrees/a071-ux/.claude/a071-build/ux-review/tools/common.mjs';
const { device, settle, measure, shot, tap, tapText, sleep } = await import(T);
const only = (Deno.env.get('F1_ONLY') || '').split(',').filter(Boolean);
const forms = (Deno.env.get('F1_FORMS') || 'phone,tablet-sideways').split(',');
const dev = await device('phone');
const say = async (p, what) => { const m = await measure(p); console.log(what, JSON.stringify({small: m.small, noname: m.noname, sideways: m.sideways})); };
async function hold(p, sel) {
  const l = p.locator(sel).filter({visible: true}).first(); await l.scrollIntoViewIfNeeded(); const b = await l.boundingBox();
  const cdp = await p.context().newCDPSession(p); const pt = [{x: b.x + b.width / 2, y: b.y + Math.min(30, b.height / 2)}];
  await cdp.send('Input.dispatchTouchEvent', {type: 'touchStart', touchPoints: pt}); await sleep(900);
  await cdp.send('Input.dispatchTouchEvent', {type: 'touchEnd', touchPoints: []}); await cdp.detach(); await sleep(700);
}
const ev = (p, f) => p.evaluate(f).then(v => console.log('  ', JSON.stringify(v).slice(0, 900)), e => console.log('  EVAL FAILED', e.message.split('\n')[0]));
const bar = p => ev(p, () => { const b = [...document.querySelectorAll('.dk-actionbar')].find(x => !x.hidden); if (!b) return 'no bar';
  return {kids: [...b.children].filter(c => !c.hidden).map(c => c.textContent + (c.disabled ? '(off)' : '') + (c.classList.contains('dk-primary') ? '(filled)' : '')),
          h: Math.round(b.getBoundingClientRect().height), fits: b.scrollWidth <= b.clientWidth + 1,
          fab: [...document.querySelectorAll('.app-add-fab')].filter(e => e.getBoundingClientRect().height && getComputedStyle(e).display !== 'none').length}; });
const want = k => !only.length || only.includes(k);
try {
  for (const form of forms) {
    const p = await dev.newPage(form);
    const go = async u => { await p.goto(dev.base + u); await settle(p, 1500); };
    const D = '/exercises/deck/english/everyday-english/';
    if (want('A2')) for (const t of ['dark', 'sepia', 'light']) {
      await go(D); await p.evaluate(t => localStorage.setItem('parseh_theme', t), t); await go(D);
      await ev(p, () => { const r = document.querySelector('.ad-row'); return [document.body.dataset.theme, getComputedStyle(r).backgroundColor,
        getComputedStyle(r.querySelector('.ad-exc')).color, getComputedStyle(r.querySelector('.ad-meta')).color]; });
      if (t === 'dark') await shot(p, `A2--${form}`);
    }
    if (want('A3')) { await go('/exercises/'); await ev(p, () => [...document.querySelectorAll('.dk-study')].map(e => e.innerText.replace(/\s+/g, ' ')));
      await shot(p, `A3--${form}`); await go(D + 'study'); await ev(p, () => document.querySelector('#study-counts')?.innerText); await shot(p, `A3-study--${form}`); }
    if (want('A4')) { await go(D); await tap(p, '#ad-select'); await bar(p); await shot(p, `A4--${form}`);
      await tap(p, '#ad-rows > li:nth-child(2)'); await bar(p); await shot(p, `A4-one--${form}`); }
    if (want('A5')) { await go(D);
      await p.evaluate(() => { window.__e = []; addEventListener('error', e => __e.push(e.message + ' ' + ((e.error && e.error.stack) || '').slice(0, 700))); addEventListener('unhandledrejection', e => __e.push('rej ' + ((e.reason && e.reason.stack) || e.reason))); });
      await tap(p, '#ad-add').catch(e => console.log('TAP FAILED', e.message));
      await sleep(1500); await ev(p, () => [!!document.querySelector('.exa-pickersheet'), window.__e]); await p.waitForSelector('.exa-pickersheet.dk-in .exa-group', {timeout: 10000}).catch(() => {}); await sleep(600); await ev(p, () => [...document.querySelectorAll('.exa-group')][0].innerText.replace(/\s+/g, ' ')); await shot(p, `A5--${form}`); }
    if (want('C5')) { await go('/m/books/'); await shot(p, `C5-card--${form}`); await tap(p, '.m-book[data-unbuilt]'); await sleep(1500);
      await ev(p, () => document.querySelector('.app-unbuilt-sheet.dk-in')?.innerText); await shot(p, `C5--${form}`);
      if (await p.$('#app-build')) { await tap(p, '#app-build'); await sleep(1200); await ev(p, () => document.querySelector('.dk-send-sheet.dk-in')?.innerText); await shot(p, `C5-send--${form}`); } }
    if (want('D1')) {
      await go('/m/books/'); await hold(p, '.m-book[data-ah-del]'); await bar(p); await shot(p, `D1--${form}`);
      await go('/m/videos/'); await hold(p, '.m-book[data-ah-del]'); await bar(p); await shot(p, `D1-videos--${form}`);
      await go('/studio/'); await sleep(800); await hold(p, '#cards [data-ah-del]'); await bar(p); await shot(p, `D1-studio--${form}`);
      await go('/exercises/'); await sleep(800); await hold(p, '#deck-cards [data-ah-del]'); await bar(p); await shot(p, `D1-decks--${form}`);
    }
    if (want('D2')) { await go('/m/videos/'); await ev(p, () => document.querySelector('.m-shelf').innerText.replace(/\n+/g, ' | ')); await shot(p, `D2--${form}`); await say(p, 'D2'); }
    if (want('I')) {
      await go('/m/videos/'); const ch = await p.evaluate(() => document.querySelector('.m-chead a')?.getAttribute('href'));
      await go(ch); await ev(p, () => { const a = document.querySelector('.m-tagline a'); return a && [getComputedStyle(a).color, a.getBoundingClientRect().height]; });
      await hold(p, '.m-book[data-ah-del]'); await bar(p); await shot(p, `I-channel--${form}`);
      await go('/'); await ev(p, () => document.querySelector('.m-door[href="/studio/"] .m-dwhat')?.textContent); await shot(p, `I-hub--${form}`);
    }
    if (p.errors && p.errors.length) console.log('ERRORS', p.errors);
    await p.close();
  }
} finally { await dev.close(); }
