// SPDX-License-Identifier: GPL-3.0-or-later
// A video of YouTube's in a page test: YouTube's own player is not asked for, a stand-in that is ready and still is in its place.
export const NO_WAVE = /\/waveform\.json$/;                    // a video nobody has listened to yet has no waveform
export const youtube = (t, long = 600) => t.page.addInitScript(long => {
  let at = 0, state = 5;
  window.YT = {PlayerState: {UNSTARTED: -1, ENDED: 0, PLAYING: 1, PAUSED: 2, BUFFERING: 3, CUED: 5}, Player: function (el, o) {
    const e = typeof el === 'string' ? document.getElementById(el) : el, f = document.createElement('iframe'), says = s => { state = s; o.events && o.events.onStateChange && o.events.onStateChange({data: s, target: this}); };
    f.id = e.id; e.replaceWith(f);
    Object.assign(this, {getCurrentTime: () => at, getDuration: () => long, getPlayerState: () => state, getIframe: () => f, getVideoData: () => ({title: 'A video', author: 'A channel'}), getPlaybackRate: () => 1,
      setPlaybackRate() {}, setVolume() {}, getVolume: () => 100, mute() {}, unMute() {}, isMuted: () => false, destroy() { f.remove(); }, setSize() {}, addEventListener() {},
      seekTo: s => { at = s; }, playVideo: () => says(1), pauseVideo: () => says(2), cueVideoById() {}, loadVideoById() {}, stopVideo: () => says(5)});
    Promise.resolve().then(() => o.events && o.events.onReady && o.events.onReady({target: this}));
  }};
}, long);
/* a caption brought to where nothing stays over it: under the video, which keeps its place above */
export const below = (t, sel) => t.see(s => { document.querySelector(s).scrollIntoView({block: 'end'}); scrollBy(0, 60); }, sel);
export const hover = async (t, sel) => { await below(t, sel); const {x, y} = await t.at(sel); await t.page.mouse.move(x, y); await t.settle(); };
