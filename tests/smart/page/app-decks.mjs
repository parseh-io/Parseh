// SPDX-License-Identifier: GPL-3.0-or-later
/* The exercise decks at the largest letters and the largest size: nothing sticks out sideways, in the app and in the browser's page. */
import { page } from '../stage.mjs';
import { letters, look } from './app-looks.mjs';

const wide = async t => [await t.sideways(), await look(t, 'past')];
for (const form of ['phone', 'phone-sideways', 'split', 'tablet', 'tablet-sideways', 'tablet-768', 'tablet-1133']) for (const zoom of ['100', '200']) page(`the decks in the app: ${form}, ${zoom} %`, {scene: 'app', form, storage: {parseh_zoom: zoom}}, async t => {
  await letters(t, 2); await t.open('/exercises/'); await t.settle();
  t.eq(await wide(t), [0, ''], 'the largest letters: nothing sticks out');
});
for (const form of ['mobile', 'desk']) for (const zoom of ['100', '200']) page(`the decks in a browser: ${form}, ${zoom} %`, {scene: 'device/every door', form, storage: {parseh_zoom: zoom}}, async t => {
  if (form === 'desk') await t.resize(400, 800); if (zoom === '100') { await t.open('/exercises/'); await t.settle(); t.eq(await wide(t), [0, ''], 'ordinary letters'); } await letters(t, 2); await t.open('/exercises/'); await t.settle();
  t.eq(await wide(t), [0, ''], 'the largest letters: nothing sticks out');
});
