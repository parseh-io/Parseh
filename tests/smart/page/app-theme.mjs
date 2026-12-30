// SPDX-License-Identifier: GPL-3.0-or-later
/* THE THEME OF THE FIRST PAINT.  The app is sepia until a person chooses (app-pages.mjs: every page of a new device); what was chosen is
   there before the page is drawn, in a WebView that has never seen this Parseh; and a computer's browser follows the system. */
import { page } from '../stage.mjs';
import { kitNames } from './app-looks.mjs';

const DARK = 'rgb(23, 18, 20)', paper = t => t.see(() => getComputedStyle(document.body).backgroundColor);
const early = async (t, path = '/') => { const h = t.holdAnswer(/GET \/__prefs/); await t.open(path); const got = [await paper(t), await t.see(() => localStorage.getItem('parseh_theme'))]; await h.go(); await t.settle(); return [...got, await paper(t)]; };

for (const [what, dark, want] of [['dark', false, DARK], ['auto', true, DARK], ['auto', false, 'rgb(243, 239, 241)']])
  page(`"${what}" chosen, a new WebView on a ${dark ? 'dark' : 'light'} phone`, {scene: `app/${what} chosen`, form: 'phone', dark}, async t => {
    t.eq(await early(t), [want, what, want], 'it is so from the first paint, with the server\'s preferences still to come, and after them');
  });

page('the guide of a new device', {scene: 'app', form: 'phone', dark: true}, async t => {
  t.eq((await early(t, '/guide/')).slice(1, 2), ['sepia'], 'the guide knows the sepia paper');
  t.eq(['rgb(236, 229, 212)', 'rgb(248, 243, 230)', 'rgb(248, 242, 226)'].includes(await paper(t)), true, 'and is drawn on it');
});

page('a theme chosen in Settings', {scene: 'app', form: 'phone'}, async t => {
  await t.open('/m/settings/languages/');
  for (const theme of ['dark', 'auto']) {
    await t.press(`[data-theme-set=${theme}]`);
    await t.move(3000);
    t.eq((await t.see(async () => (await (await fetch('/__prefs')).json()).settings.parseh_theme || {})).v, theme, `${theme}: kept by Parseh`);
  }
});

for (const [dark, want] of [[true, DARK], [false, 'rgb(243, 239, 241)']])
  page(`a computer's new browser, the system ${dark ? 'dark' : 'light'}`, {scene: 'app/a computer', form: 'desk', dark}, async t => { await t.open('/'); t.eq(await paper(t), want, 'follows the system'); });

page('the kit\'s style sheet', {scene: 'app', form: 'phone'}, async t => { t.eq(kitNames().unmarked, [], 'every rule that names a class of the studio\'s asks for the kit\'s mark'); });
