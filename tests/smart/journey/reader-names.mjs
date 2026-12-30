// SPDX-License-Identifier: GPL-3.0-or-later
/* THE LIST OF NAMES IN A TAB OF ITS OWN: which page a tab was opened from, and whether it may close itself, is the browser's to say. */
import { journey } from '../journey.mjs';

const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const build = async tree => {
  const o = await new Deno.Command(PY, {args: ['tests/glossjob_harness.py', 'build', tree, '--book', 'tests/fixtures/books/persian/names-fa', '--video', 'tests/fixtures/videos/persian/fA6bK2mQ8sT'], stdout: 'piped', stderr: 'piped'}).output();
  if (!o.success) throw Error(new TextDecoder().decode(o.stderr));
};
journey('names: Back from the tab it was opened in', {install: {harness: 'tests/glossjob_harness.py', build, args: ['serve', '{tree}', '{port}', '--fake=0'], ready: '/__version'}}, async t => {
  for (const [what, path] of [['book', '/books/persian/names-fa/reader/'], ['video', '/youtube/v/fA6bK2mQ8sT/']]) {
    await t.page.goto(t.base + path);                 // (not t.open: the book has no timings, and a refusal the page never reads keeps it from being at rest)
    await t.until('the door of the names', () => t.page.evaluate(() => !!document.querySelector('#nmdoor')?.getClientRects().length));
    await t.page.evaluate(() => { window.stillHere = true; });
    const tabs = () => t.page.context().pages(), before = tabs().length;
    await t.page.click('#nmdoor');
    await t.until('the list in a tab of its own', async () => tabs().length === before + 1 && await tabs()[before].evaluate(() => !!document.querySelector('.nm-backlink')).catch(() => false));
    await tabs()[before].click('.nm-backlink');
    await t.until('the tab closed', () => tabs().length === before);
    t.eq([await t.page.evaluate(() => window.stillHere === true), new URL(t.page.url()).pathname], [true, path], `the ${what} is open once, never loaded again`);
  }
});
