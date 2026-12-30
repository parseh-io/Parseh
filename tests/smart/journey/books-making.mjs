// SPDX-License-Identifier: GPL-3.0-or-later
/* A BOOK MADE BY AN AGENT, WITH THE PROGRAMS THEMSELVES: the agent's steps as programs of their own, the PDF of the chapters so far by
   build.sh and LaTeX, then Finish with the check and the whole build.  Pages and functions have these programs stood in for. */
import { journey } from '../journey.mjs';
import { until } from '../../lib/check.mjs';

const BOOK = '/books/english/the-clock', MODEL = 'tests/fixtures/books/english/mini-en', TEX = {ms: 240000, every: 200};      // LaTeX, at whatever speed this computer has
journey('a book made by an agent, to its PDF', {install: {harness: 'tests/making_agent.py', build: ['scratch', '{tree}'], args: ['serve', '{tree}', '{port}'], ready: '/__activity'}}, async t => {
  const agent = async (...args) => { const o = await new Deno.Command(Deno.env.get('PARSEH_PYTHON'), {args: ['tests/making_agent.py', ...args], stdout: 'piped', stderr: 'piped'}).output();
    if (o.code) throw Error(new TextDecoder().decode(o.stderr)); return new TextDecoder().decode(o.stdout).trim(); };
  const tree = t.srv.tree, dir = tree + BOOK, state = () => t.get(BOOK + '/__making');
  await agent('original', MODEL, tree + '/the-clock.txt');
  const facts = encodeURIComponent(JSON.stringify({lang: 'en', gloss: 'en', title: 'The Clock', title_latin: 'The Clock', more_coming: false}));
  const r = await fetch(`${t.base}/books/__make?name=the-clock.txt&book=${facts}`, {method: 'POST', headers: {'Content-Type': 'application/octet-stream', Origin: t.base}, body: await Deno.readFile(tree + '/the-clock.txt')});
  t.eq((await r.json()).ok, true, 'the folder is made');
  for (let k = 0; k < 3; k++) await agent('step', dir, MODEL);
  await t.post(BOOK + '/reader/__build', {what: 'draft'});
  await until(async () => (await state()).build.state !== 'running', 'the PDF of the first chapter', TEX);
  let now = await state();
  t.eq([now.build.state, now.draft.pdf], ['done', 'frankdraft.pdf'], 'the PDF of the chapters so far is made beside the book', now.build);
  const pdf = async name => { const a = await fetch(t.base + BOOK + '/' + name); return [a.headers.get('content-type'), new TextDecoder().decode((await a.arrayBuffer()).slice(0, 5))]; };
  t.eq(await pdf('frankdraft.pdf'), ['application/pdf', '%PDF-'], 'and can be opened');
  t.eq([...Deno.readDirSync(dir)].map(f => f.name).includes('main.pdf'), false, 'the book’s own PDF is not made by it');
  await agent('step', dir, MODEL);
  await agent('step', dir, MODEL);
  await t.post(BOOK + '/__making/finish', {});
  await until(async () => { now = await state(); return !now.making || now.finish.state === 'failed'; }, 'the making over', TEX);
  t.eq([now.making, now.state], [false, 'finished'], 'every paragraph is its source and the whole book is built: the making is over');
  t.eq(await pdf('main.pdf'), ['application/pdf', '%PDF-'], 'its PDF is there');
  t.eq(await agent('step', dir, MODEL), 'finished: the person ended the making; nothing more to do', 'and the agent stops');
  // build.sh keeps what it has built: a recording that comes back to a book whose text is the same must be in its reader
  const html = async () => { await t.post(BOOK + '/reader/__build', {what: 'html'}); await until(async () => (await t.get(BOOK + '/reader/__build/status')).state !== 'running', 'the reader', TEX); return Deno.readTextFile(dir + '/reader/index.html'); };
  const facts2 = JSON.parse(await Deno.readTextFile(dir + '/book.json'));
  await Deno.writeTextFile(dir + '/book.json', JSON.stringify({...facts2, audio: 'audio/voice.mp3'}));
  t.has(await html(), '"audio": false', 'a book whose recording is not there has a reader without it');
  await Deno.mkdir(dir + '/audio');
  await Deno.writeFile(dir + '/audio/voice.mp3', new TextEncoder().encode('ID3'));
  t.has(await html(), '"audio": true', 'the recording back, the reader has it');
});
