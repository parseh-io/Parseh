// SPDX-License-Identifier: GPL-3.0-or-later
/* WHAT A PAGE GIVES A PERSON TO TAKE AWAY (a0.8.8): the words it copies, the files it hands over.  Internal: under tests/.

   THE CLIPBOARD is the browser's own and not the computer's, so tests side by side do not read each other's.  It holds
   what was copied by any way a page has: navigator.clipboard, document.execCommand('copy'), the keys (Ctrl+C on what is
   selected).  Every browser but Chromium takes a page's words only soon after a touch of the person's, so here too: 5
   seconds of the page's time, else NotAllowedError (or `false` of execCommand).  What a page makes for longer than that before
   it copies is refused, as it is in Firefox and Safari.  clipboard:
       'refused'    no way of copying works            'plain'   no navigator.clipboard: a page over http from another device
   (allow: ['clipboard-read', 'clipboard-write']: a browser that was told once and for all, and wants no touch)

   A FILE HANDED OVER (a link with `download`, pressed or clicked by the page itself, a page's address that answers with an
   attachment) is not written to a disk: t.gave() has its name, its type and its bytes.

   SHARING: share: 'taken', 'cancelled' or 'refused' gives the page a navigator.share that ends so; t.shared() has what it was given. */
export function taking({clipboard, share, free}) {
  const S = window.__stage, TOUCH = 5000;
  let last = -Infinity;
  for (const w of ['pointerup', 'mousedown', 'touchend', 'keydown']) addEventListener(w, e => { if (e.isTrusted && e.key !== 'Escape') last = performance.now(); }, true);
  const near = () => free || performance.now() - last < TOUCH;
  S.clip = null; S.gave = []; S.shared = [];

  const no = () => Promise.reject(new DOMException('The request is not allowed by the user agent.', 'NotAllowedError'));
  const may = () => clipboard !== 'refused' && near();
  const api = {
    writeText: words => may() ? (S.clip = String(words), Promise.resolve()) : no(),
    readText: () => may() ? Promise.resolve(S.clip || '') : no(),
    write: items => may() ? S.kept((async () => { for (const i of items) if (i.types.includes('text/plain')) S.clip = await (await i.getType('text/plain')).text(); else S.clip = i.types.join(); })()) : no(),
    read: () => may() ? Promise.resolve(S.clip === null ? [] : [new ClipboardItem({'text/plain': new Blob([S.clip], {type: 'text/plain'})})]) : no(),
  };
  Object.defineProperty(navigator, 'clipboard', {configurable: true, value: clipboard === 'plain' ? undefined : api});
  // the browser's own copying says what it copies: what the page put in its place, else what is selected
  addEventListener('copy', e => {
    if (clipboard === 'refused') return;
    const a = document.activeElement, own = e.defaultPrevented && e.clipboardData.getData('text/plain');
    S.clip = own || (a && typeof a.selectionStart === 'number' && a.selectionEnd > a.selectionStart ? a.value.slice(a.selectionStart, a.selectionEnd) : String(getSelection())) || S.clip;
  });
  const run = document.execCommand;
  Document.prototype.execCommand = function (what) {
    if (!/^(copy|cut)$/i.test(what)) return run.apply(this, arguments);
    return may() ? run.apply(this, arguments) : false;
  };

  const take = a => {
    const url = a.href, said = a.getAttribute('download');
    S.kept(fetch(url).then(async r => {
      const cd = r.headers.get('content-disposition') || '', name = /filename\*=UTF-8''([^;]+)/i.exec(cd), plain = /filename="?([^";]+)/i.exec(cd);
      const b = new Uint8Array(await r.arrayBuffer());
      let s = ''; for (let i = 0; i < b.length; i += 32768) s += String.fromCharCode(...b.subarray(i, i + 32768));
      S.gave.push({name: name ? decodeURIComponent(name[1]) : plain ? plain[1] : said || decodeURIComponent(url.split(/[?#]/)[0].split('/').pop()), type: r.headers.get('content-type') || '', status: r.status, data: btoa(s)});
    }));
  };
  const ours = a => a && a.hasAttribute('download') && a.href && (/^(blob|data):/.test(a.href) || new URL(a.href).origin === location.origin);
  addEventListener('click', e => { const a = !e.defaultPrevented && e.target.closest && e.target.closest('a[download]'); if (ours(a)) { e.preventDefault(); take(a); } });
  const click = HTMLElement.prototype.click;
  HTMLAnchorElement.prototype.click = function () { if (!this.isConnected && ours(this)) take(this); else click.call(this); };   // no word of it reaches the window

  if (share) {
    Object.defineProperty(navigator, 'canShare', {configurable: true, value: () => true});
    Object.defineProperty(navigator, 'share', {configurable: true, value: async what => {
      if (share === 'refused' || !near()) throw new DOMException('Permission denied', 'NotAllowedError');
      const files = []; for (const f of what.files || []) files.push({name: f.name, type: f.type, text: await f.text()});
      S.shared.push({title: what.title, text: what.text, url: what.url, files});
      if (share === 'cancelled') throw new DOMException('Share canceled', 'AbortError');
    }});
  }
}

/* the test's side of it, for one page */
export const FILE = f => { const bytes = Uint8Array.from(atob(f.data), c => c.charCodeAt(0)); return {name: f.name, type: f.type, status: f.status, bytes, text: new TextDecoder().decode(bytes)}; };
export function takes(t, p) {
  t.copied = () => p.evaluate(() => __stage.clip);
  t.clipboard = words => p.evaluate(w => { __stage.clip = w; }, words);
  t.shared = () => p.evaluate(() => __stage.shared);
  t.gave = async () => [...await p.evaluate(() => __stage.gave), ...(t.attached || [])].map(FILE);
  /* pasted where the focus is: words, or a file ({name, type, data}, as t.picture() makes it) */
  t.paste = async what => {
    const taken = await p.evaluate(w => { const d = new DataTransfer(); if (typeof w === 'string') d.setData('text/plain', w); else d.items.add(new File([Uint8Array.from(atob(w.data), c => c.charCodeAt(0))], w.name, {type: w.type}));
      return !(document.activeElement || document.body).dispatchEvent(new ClipboardEvent('paste', {clipboardData: d, bubbles: true, cancelable: true})); }, what);
    if (!taken && typeof what === 'string') await p.keyboard.insertText(what);
    await t.settle();
  };
}
