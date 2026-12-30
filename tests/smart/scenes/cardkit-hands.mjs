// SPDX-License-Identifier: GPL-3.0-or-later
/* What the page tests of the cards share: page/cardkit.mjs (the kit) and page/cards.mjs (the sheets that use it). */
/* Playing as a fact and not as a passing of time: __plays = [who, from where] */
export const quiet = t => t.see(() => {
  const P = HTMLMediaElement.prototype, on = new WeakSet();
  window.__plays = [];
  Object.defineProperty(P, 'paused', {configurable: true, get() { return !on.has(this); }});
  P.play = function () { __plays.push([this.id || this.className, +this.currentTime.toFixed(3)]); if (!on.has(this)) { on.add(this); this.dispatchEvent(new Event('play')); } return Promise.resolve(); };
  P.pause = function () { if (on.delete(this)) this.dispatchEvent(new Event('pause')); };
});
