// SPDX-License-Identifier: GPL-3.0-or-later
/* FIREFOX BEHIND A JOURNEY (a0.8.8): the computer's own Firefox, headless, on a profile of the test's that is gone after it, driven by
   geckodriver (tests/lib/firefox_webdriver.mjs says where the two are looked for).  Internal: under tests/.  Playwright drives
   only a Firefox it brought itself, and none is brought here; so this is the small part of a page a journey uses, no more.
   What the page asks and what it throws come over the session's own socket (WebDriver BiDi): "at rest" means here
   what it means in the other engine. */
import { launch } from '../lib/firefox_webdriver.mjs';

export async function firefox({base, size, cookies, ends, open, note}) {
  const ff = await launch({bidi: true}), waiting = new Set(), threw = [];
  ends.push(() => ff.quit());
  const ws = new WebSocket(ff.bidi);
  await new Promise((go, no) => { ws.onopen = go; ws.onerror = () => no(Error('Firefox: no socket for its events')); });
  ends.push(() => ws.close());
  const said = new Map(); let n = 0;
  const ask = (method, params) => new Promise((go, no) => { said.set(++n, [go, no]); ws.send(JSON.stringify({id: n, method, params})); });
  const name = r => r.method + ' ' + r.url.replace(/^https?:\/\/[^/]+/, '');
  ws.onmessage = e => {
    const m = JSON.parse(e.data), p = m.params;
    if (m.id) { const [go, no] = said.get(m.id); said.delete(m.id); if (m.type === 'error') no(Error(m.message)); else go(m.result); return; }
    if (m.method === 'network.beforeRequestSent') { if (!/[?&]after=/.test(p.request.url)) waiting.add(p.request.request); note('asked     ' + name(p.request)); }
    if (m.method === 'network.responseCompleted' || m.method === 'network.fetchError') { waiting.delete(p.request.request); note((/Error/.test(m.method) ? 'failed    ' : 'answered  ') + name(p.request)); }
    if (m.method === 'log.entryAdded' && p.level === 'error') { if (p.type === 'javascript') for (const f of threw) f(Error(p.text)); note('console   ' + p.text.slice(0, 300)); }
  };
  await ask('session.subscribe', {events: ['network.beforeRequestSent', 'network.responseCompleted', 'network.fetchError', 'log.entryAdded']});
  await ff.call('POST', '/window/rect', {width: size.w, height: size.h});
  await ff.go(base + '/__ready');                              // a cookie is given to an address that is open
  for (const [name, value] of Object.entries(cookies)) await ff.call('POST', '/cookie', {cookie: {name, value, path: '/'}});
  const page = {
    ff, url: () => ff.call('GET', '/url'),
    on: (what, fn) => { if (what === 'pageerror') threw.push(fn); },
    setDefaultTimeout() { /* geckodriver's own */ },
    goto: url => ff.go(url),
    click: sel => ff.click(sel), tap: sel => ff.click(sel),
    fill: async (sel, words) => { const e = await ff.find(sel); await ff.call('POST', `/element/${e}/clear`, {}); await ff.call('POST', `/element/${e}/value`, {text: words}); },
    async evaluate(fn, arg) {
      const r = await ff.jsAsync(`const done = arguments[arguments.length - 1], arg = arguments[0]; (async () => (${fn})(arg))().then(v => done({v}), e => done({e: String(e && e.stack || e)}));`, arg === undefined ? null : arg);
      if (r.e) throw Error(r.e);
      return r.v === null ? undefined : r.v;
    },
  };
  open.set(page, waiting);
  return page;
}
