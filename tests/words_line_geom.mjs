// SPDX-License-Identifier: GPL-3.0-or-later
// THE LINE'S CONTROLS, MEASURED (a0.8.5, the seven points, point 3): what tests/words_translit_page.mjs and
// tests/app_words_line.mjs ask of a card's head where the transliteration line is drawn.  The owner's screenshot (the
// app on a phone, a "Choose the meaning" card): Hide transliterations lay over the card's label, cut, and over the top
// of Written | Spoken, the two of two heights, two types, two widths, not aligned.
//
// lineControls(page, root) -> {ok, why: [...], said} for the card under `root` (a CSS selector):
//   - the label (.ex-kicker) whole: nothing drawn over it, its text not cut (scrollWidth <= clientWidth);
//   - Hide transliterations and Written | Spoken in ONE group (.wd-line-ctl), inside the card;
//   - every button of the group one height, one font (family, size, weight), none over another, 6 px apart at least;
//   - the buttons of one row share their middle; where the group wraps, its rows end at one edge;
//   - the group does not reach outside the head into what is under it (the line, the sentence).
export async function lineControls(page, root = '#study-stage') {
  return await page.evaluate(root => {
    const why = [];
    const box = e => e.getBoundingClientRect();
    const meet = (a, b) => a.left < b.right - 0.5 && b.left < a.right - 0.5 && a.top < b.bottom - 0.5 && b.top < a.bottom - 0.5;
    const ex = document.querySelector(root + ' .exercise');
    if (!ex) return {ok: false, why: ['no card'], said: {}};
    const head = ex.querySelector('.ex-head');
    const kick = head && head.querySelector('.ex-kicker');
    const group = head && head.querySelector('.wd-line-ctl');
    const hide = ex.querySelector('.ex-translit-switch');
    if (!kick) why.push('no label');
    // a card with a transliteration has Hide transliterations; one whose line is a reading (Japanese kana) has none,
    // and its group holds Written | Spoken alone
    if (!hide && ex.querySelector('.ex-card-transliteration')) why.push('no Hide transliterations');
    if (!group) why.push('no group of the line\'s controls');
    if (hide && group && !group.contains(hide)) why.push('Hide transliterations is not in the group');
    const sw = ex.querySelector('.wd-sound-switch');
    if (sw && group && !group.contains(sw)) why.push('Written | Spoken is not in the group');
    const shown = e => e && e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden';
    const buttons = [hide, ...(sw && shown(sw) ? sw.querySelectorAll('button') : [])].filter(shown);
    const said = {buttons: buttons.map(b => { const r = box(b), s = getComputedStyle(b);
      return {t: b.textContent.trim(), x: Math.round(r.left), y: Math.round(r.top), w: Math.round(r.width), h: Math.round(r.height),
              font: s.fontFamily.split(',')[0] + ' ' + s.fontSize + ' ' + s.fontWeight}; })};
    if (kick) {
      const k = box(kick);
      said.label = {t: kick.textContent.trim(), x: Math.round(k.left), y: Math.round(k.top), w: Math.round(k.width), h: Math.round(k.height)};
      if (kick.scrollWidth > kick.clientWidth + 1) why.push(`the label is cut (${kick.scrollWidth} > ${kick.clientWidth})`);
      const c = box(ex);
      if (k.left < c.left - 0.5 || k.right > c.right + 0.5) why.push('the label runs out of the card');
      for (const b of buttons) if (meet(k, box(b))) why.push(`«${b.textContent.trim()}» lies over the label`);
      // nothing else drawn over its middle
      const t = document.elementFromPoint(k.left + Math.min(k.width / 2, 20), k.top + k.height / 2);
      if (t && t !== kick && !kick.contains(t)) why.push('something is drawn over the label: ' + (t.className || t.tagName));
    }
    const c = box(ex);
    for (const b of buttons) {
      const r = box(b);
      if (r.left < c.left - 0.5 || r.right > c.right + 0.5) why.push(`«${b.textContent.trim()}» runs out of the card`);
    }
    if (buttons.length > 1) {
      const hs = new Set(said.buttons.map(b => b.h)), fs = new Set(said.buttons.map(b => b.font));
      if (Math.max(...hs) - Math.min(...hs) > 1) why.push('two heights: ' + [...hs].join(', '));
      if (fs.size > 1) why.push('two types: ' + [...fs].join(' | '));
      // Hide and the switch: apart, not over each other; one row's middles at one height, wrapped rows at one edge
      // (a card with no Hide -- Japanese's reading -- has the switch's two buttons alone: nothing to set apart)
      if (hide && sw) {
      const hb = box(hide), sb = box(sw);
      if (meet(hb, sb)) why.push('Hide transliterations lies over Written | Spoken');
      const sameRow = Math.abs((hb.top + hb.bottom) / 2 - (sb.top + sb.bottom) / 2) <= 1;
      const apart = sameRow ? Math.max(sb.left - hb.right, hb.left - sb.right) : Math.max(sb.top - hb.bottom, hb.top - sb.bottom);
      said.apart = Math.round(apart);
      said.rows = sameRow ? 1 : 2;
      if (apart < 6) why.push(`the two only ${Math.round(apart)} px apart`);
      if (!sameRow && Math.abs(hb.right - sb.right) > 1 && Math.abs(hb.left - sb.left) > 1) why.push('wrapped, the two rows end at no common edge');
      }
    }
    // the head's controls stay in the head: nothing reaches down over the line or the sentence under it
    if (head) {
      const h = box(head);
      for (const b of buttons) { const r = box(b); if (r.bottom > h.bottom + 0.5 || r.top < h.top - 0.5) why.push(`«${b.textContent.trim()}» reaches out of the head`); }
    }
    return {ok: !why.length, why, said};
  }, root);
}
