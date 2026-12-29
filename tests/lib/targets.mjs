// SPDX-License-Identifier: GPL-3.0-or-later
/* A FINGER'S TARGETS (docs/app-ui.md: one size, 48 px, in the app and in a phone's layout), measured one way for every
   suite: two suites held a button of 44 px to "44 or more" and were green on it (a0.8.7).

     small(page, root, {skip}) -> ["What the other lookup finds 195x44", …]: every control drawn inside `root` (a
     selector; all that match) that is under 48 px, wide or high.  A control smaller than it looks to a finger (a link
     whose ::after is larger) is touched: 23 px above, under and beside its middle must still be it.  `skip`: a selector
     of what is not a target of its own. */
export const TARGET = 48;
export const small = (page, root, {skip = ''} = {}) => page.evaluate(async ([root, skip, T]) => {
  const out = [];
  for (const r of document.querySelectorAll(root)) for (const e of r.querySelectorAll('button, a[href], select, input, textarea, summary, [role=button]')) {
    if (!e.getClientRects().length || getComputedStyle(e).visibility === 'hidden' || (skip && e.matches(skip))) continue;
    const box = /^(checkbox|radio)$/.test(e.type) ? e.closest('label') || e : e;
    const b = box.getBoundingClientRect();
    if (b.width >= T - .5 && b.height >= T - .5) continue;
    box.scrollIntoView({block: 'center'});
    await new Promise(f => requestAnimationFrame(f));
    const c = box.getBoundingClientRect(), x = c.x + c.width / 2, y = c.y + c.height / 2, half = T / 2 - 1;
    const on = (px, py) => { const t = document.elementFromPoint(px, py); return !!t && (box === t || box.contains(t)); };
    const wide = c.width >= T - .5 || (on(x - half, y) && on(x + half, y)), high = c.height >= T - .5 || (on(x, y - half) && on(x, y + half));
    if (wide && high) continue;
    out.push(((e.textContent || e.getAttribute('aria-label') || e.id || e.className || e.tagName) + '').trim().replace(/\s+/g, ' ').slice(0, 40) + ` ${Math.round(c.width)}x${Math.round(c.height)}`);
  }
  return out;
}, [root, skip, TARGET]);
