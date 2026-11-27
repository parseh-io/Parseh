// SPDX-License-Identifier: GPL-3.0-or-later
// UX review helpers (a0.7.1 ux review). Not part of Parseh.
export const WT = Deno.env.get('PARSEH_WT') || '/run/media/bruno/Data/allCoding/HelperSoftware/Parseh/.claude/worktrees/a071-ux';
const L = await import(WT + '/tests/applaunch.mjs');
export const { startDevice, FORMS, PY, settle } = L;
export const RUN = Deno.env.get('PARSEH_UX_RUN') || (Deno.env.get('HOME') + '/.cache/parseh-tests-tmp/a071-ux/run');
export const SHOTS = Deno.env.get('PARSEH_UX_SHOTS') || '/run/media/bruno/Data/allCoding/HelperSoftware/Parseh/.claude/a071-build/ux-review';
export const sleep = ms => new Promise(r => setTimeout(r, ms));
const dec = new TextDecoder();
export function sh(cmd) {
  const o = new Deno.Command('bash', {args: ['-c', cmd]}).outputSync();
  if (!o.success) throw Error(cmd + ': ' + dec.decode(o.stderr));
  return dec.decode(o.stdout);
}
export function pyRun(code, ...args) {
  const o = new Deno.Command(PY, {args: ['-c', code, ...args]}).outputSync();
  if (!o.success) throw Error('python: ' + dec.decode(o.stderr));
  return dec.decode(o.stdout);
}
export async function device(form = 'phone', {repair = true} = {}) {
  const dev = await startDevice({form, tree: 'seeded', partner: true, limits: true, headless: true, run: RUN, keep: true,
                            log: l => console.log('  · ' + l.slice(0, 200))});
  // the partner's port is new on each start: paired again so its address is right
  if (repair) { const r = await dev.pair(); const n = (await dev.devicePost('/settings/api/devices/state')).body.partners.length; console.log('  · re-paired', r.status, 'partners', n); }
  return dev;
}
// a tap by touch at the centre of the first visible match
export async function tap(p, sel, {scroll = true} = {}) {
  const l = p.locator(sel).filter({visible: true}).first();
  await l.waitFor({state: 'visible', timeout: 10000});
  if (scroll) await l.evaluate(e => e.scrollIntoView({block: 'center'}));
  await sleep(200);
  const b = await l.boundingBox();
  await p.touchscreen.tap(b.x + b.width / 2, b.y + b.height / 2);
  await sleep(600);
}
export async function tapText(p, text, scope = 'body') {
  const id = await p.evaluate(([t, sc]) => {
    const els = [...document.querySelectorAll(sc + ' button, ' + sc + ' a, ' + sc + ' [role=button], ' + sc + ' summary, ' + sc + ' label')]
      .filter(e => e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden');
    const e = els.find(x => x.textContent.trim().startsWith(t)) || els.find(x => x.textContent.includes(t)) ||
              els.find(x => (x.getAttribute('aria-label') || '').includes(t));
    if (!e) return null; e.id = e.id || 'ux-' + Math.random().toString(36).slice(2); return e.id;
  }, [text, scope]);
  if (!id) throw Error('nothing says “' + text + '”');
  await tap(p, '#' + CSS_escape(id));
}
const CSS_escape = s => s.replace(/([^a-zA-Z0-9_-])/g, '\\$1');
// a quick measure of the screen: what is small, sideways scroll, first-screen controls with no name
export async function measure(p) {
  return await p.evaluate(() => {
    const vis = e => { const b = e.getBoundingClientRect(), cs = getComputedStyle(e);
      return b.width > 0 && b.height > 0 && cs.visibility !== 'hidden' && b.bottom > 0 && b.top < innerHeight && b.right > 0 && b.left < innerWidth; };
    const ctl = [...document.querySelectorAll('a[href], button, input, select, textarea, [role=button], summary')].filter(vis);
    const small = ctl.filter(e => { const b = e.getBoundingClientRect(); const inText = e.tagName === 'A' && e.closest('p, li, dd');
      return !inText && (b.width < 47.5 || b.height < 47.5); })
      .map(e => (e.id ? '#' + e.id : e.tagName.toLowerCase() + '.' + String(e.className).split(' ')[0]) + ' “' + (e.textContent || e.getAttribute('aria-label') || '').trim().slice(0, 24) + '” ' +
        Math.round(e.getBoundingClientRect().width) + 'x' + Math.round(e.getBoundingClientRect().height));
    const noname = ctl.filter(e => !(e.textContent.trim() || e.getAttribute('aria-label') || e.getAttribute('title') || e.labels?.length || e.placeholder))
      .map(e => e.outerHTML.slice(0, 80));
    return {url: location.pathname + location.search, title: document.title, form: document.documentElement.dataset.form,
            app: document.documentElement.dataset.app, theme: document.documentElement.dataset.theme || '',
            sideways: document.documentElement.scrollWidth > innerWidth + 1, small, noname,
            h1: (document.querySelector('h1, .m-title, header .title')?.textContent || '').trim().slice(0, 60),
            pageH: document.documentElement.scrollHeight};
  });
}
export async function shot(p, name, {full = false} = {}) {
  const f = `${SHOTS}/${name}.png`;
  await p.screenshot({path: f, fullPage: full});
  return f;
}
// a large phone (Pixel 8 Pro / iPhone Pro Max class), for the review only
FORMS['large-phone'] = Object.assign({}, FORMS.phone, {w: 430, h: 932, dsf: 3, label: 'large phone, upright'});
