// SPDX-License-Identifier: GPL-3.0-or-later
/* THE REAL TRANSLATOR, IN A REAL BROWSER: the engine is WebAssembly in a worker of the page, and only running it says that it runs.  Asked of the
   directions installed under the folder PARSEH_TEST_MT names (an mt/ of a Parseh, read through links); without one it is said, never red.  The
   panels it fills: page/core-sources.mjs; whose words are whose: fn/core-align.mjs. */
import { journey } from '../journey.mjs';

const MODELS = Deno.env.get('PARSEH_TEST_MT') || '';
/* One line a language: not a measure of quality.  An answer that is empty, or its own question, or still in the other script, is the engine broken. */
const SAMPLE = {fa: 'دوباره می‌سازمت، وطن', it: 'Mi manchi tanto.', de: 'Ich wohne seit drei Jahren in Hamburg.', ja: '昼ご飯はもう食べました。', ar: 'أين المحطة من فضلك؟',
  fr: "Je ne peux pas m'arrêter, je suis pressé.", en: 'I have lived here for three years.',
  tr: "Yarın Roma'ya gidiyorum.", hi: 'मुझे तुम्हारी याद आती है।', es: 'Te echo mucho de menos.', zh: '我昨天买了一本书。'};
const program = String.raw`
import os, sys
from pathlib import Path
sys.path[:0] = [os.path.abspath(x) for x in ('markdown/exlex', 'markdown/app', 'youtube/lib', 'lib', 'tests/lib', 'tests', '.')]
tmp, port, models = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
import cardkit_harness, serve, translators
(tmp / 'root').mkdir(exist_ok=True)
(tmp / 'root' / 'lib').symlink_to(os.path.abspath('lib'))
main, serve.main = serve.main, lambda: None
cardkit_harness.serve_it(tmp, port, False, 'tray')              # every store at the tree, as the page tests' door does it (door.py)
serve.main = main
mt = Path(translators.MT_DIR)
assert tmp in mt.parents, 'the models are looked for outside the test: %s' % mt
mt.mkdir(parents=True, exist_ok=True)
for f in (sorted(Path(models).iterdir()) if models else []):
    if not (mt / f.name).exists():
        (mt / f.name).symlink_to(f.resolve())
serve.main()
`;

journey('core: the translator that runs in the page', {install: {program, args: ['{tree}', '{port}', MODELS], ready: '/settings/api/ping', env: {PYTHONUNBUFFERED: '1'}}}, async t => {
  const errors = [];
  t.page.on('pageerror', e => errors.push(String(e)));
  await t.page.goto(`http://127.0.0.1:${t.srv.port}/settings/reading-help/`);
  if (!await t.page.evaluate(() => !!window.ParsehMT)) await t.page.addScriptTag({url: '/lib/mt.js'});
  const here = [];
  for (const from of Object.keys(SAMPLE)) for (const to of ['en', 'it']) {
    const d = from === to ? null : await t.page.evaluate(([a, b]) => ParsehMT.which(a, b), [from, to]);
    if (d && d.runs === 'page' && !d.needs) here.push([from, to]);
  }
  if (!here.length) { if (MODELS) t.ok(false, 'the translators named are found', MODELS); else t.notRun('no translator of the page is installed (PARSEH_TEST_MT)'); return; }
  t.eq(await t.page.evaluate(async () => (await fetch('/mt/engine/bergamot-translator-worker.wasm', {method: 'HEAD'})).headers.get('content-type')), 'application/wasm', 'the engine is served as what a browser starts it from');
  for (const [from, to] of here) {
    const said = await t.page.evaluate(async ([a, b, text]) => { try { return await ParsehMT.translate(a, b, text); } catch (e) { return 'ERROR: ' + (e && e.message); } }, [from, to, SAMPLE[from]]);
    t.ok(typeof said === 'string' && said.trim() && !said.startsWith('ERROR:') && said.trim() !== SAMPLE[from], `${from} to ${to} is translated: ${said}`, said);
    if (!/^[\x00-\u024f]*$/.test(SAMPLE[from])) t.ok(/[a-z]/i.test(said) && !/[\u0600-\u06ff\u0900-\u097f\u3040-\u30ff\u4e00-\u9fff]/.test(said), `and is in the script of ${to}`, said);
  }
  t.eq(errors, [], 'with no error in the page');
});
