// SPDX-License-Identifier: GPL-3.0-or-later
/* A NEW COMPUTER (a0.8.11, lib/wholebackup.py, lib/otherstores.py): the backup of everything of a computer where somebody has
   studied, kept a translation in the dictionary, had a text reviewed, left a transcript to be reviewed and was typing, loaded on
   a device that has none of it, by its own Settings; and the device's own backup, loaded on the computer that has lost them. */
import { ROOT, PY } from '../../lib/applaunch.mjs';
import { startServer } from '../../lib/server.mjs';
import { journey } from '../journey.mjs';

const TOKEN = 'WaitingReview001', NAME = 'Holiday in Rome.mp4', PENDING = '/root/youtube/videos/.pending-transcriptions/';
const ALL = ['/root/dictionary/it/aa.json', '/review/text-story-2aa45b/state.json', '/review/text-story-2aa45b/folder/REVIEW.md', PENDING + TOKEN + '.json'];
const there = p => { try { return Deno.statSync(p).isFile; } catch (_) { return false; } };

/* What a person leaves in the smaller stores, written as Parseh writes it. */
async function lived(tree, mine) {
  const r = await new Deno.Command(PY, {cwd: ROOT, stderr: 'piped', args: ['-c', `
import hashlib, json, os, sys, time
sys.path[:0] = ["lib", "youtube/lib"]
import drafts, glossreview
tree, film, token = sys.argv[1:]
def put(p, doc):
    os.makedirs(os.path.dirname(tree + p), exist_ok=True)
    open(tree + p, "w", encoding="utf-8").write(doc if isinstance(doc, str) else json.dumps(doc))
put("/root/dictionary/it/aa.json", {"id": "kaikki:7", "headword": "cane", "lang": "it", "translation": {"en": {"h": {"text": "a dog", "at": 1}}}})
put("/root/dictionary/online/it.json", {"cane": "of an online dictionary"})
home = "/review/" + "text-story-2aa45b"
put(home + "/state.json", {"v": glossreview.STATE_V, "surface": "text", "where": "animals/story", "code": "it", "gloss": "en", "asked": {"1": {"at": 1}}, "applied": [], "taken": []})
put(home + "/folder/REVIEW.md", "Parseh request")
os.makedirs(os.path.dirname(film), exist_ok=True)
open(film, "wb").write(b"a film " * 300000)
st, text = os.stat(film), "0:00\\nCiao a tutti.\\n"
put("${PENDING}" + token + ".json", {"format_version": 1, "timings": None, "wave": None, "job": {"id": token, "kind": "film", "lang": "it", "model": "turbo", "mode": "cpu",
    "source": {"kind": "film", "path": film}, "film": [st.st_size, st.st_mtime_ns, st.st_ino], "text": text, "total": 3, "done": 3, "state": "done", "created": time.time(), "finished": time.time(),
    "review_evidence": {"source_sha256": hashlib.sha256(text.encode()).hexdigest(), "segments": []}, "review_draft": {"manual_edits": {"s0w1": "ciao"}}}})
drafts.STORE = tree + "/config/drafts.json"
drafts.put("markdown:one", {"text": "being typed"})
`, tree, mine + '/' + NAME, TOKEN]}).output();
  if (!r.success) throw Error(new TextDecoder().decode(r.stderr));
}

journey('everything: from a computer to a new device, and back to a computer that lost it', {install: 'app', form: 'phone', device: () => ({tree: 'empty', limits: true})}, async t => {
  const {dev} = t, srv = await startServer({harness: 'tests/words_list_harness.py', build: ['build', '{tree}'], args: ['serve', '{tree}', '{port}'], ready: '/words/', ms: 90000});
  try {
    const KEY = {Cookie: 'parseh_app_key=' + dev.key}, desk = await (await dev.browser.newContext({viewport: {width: 1280, height: 800}, acceptDownloads: true})).newPage();
    const ask = async (base, path, body, head = {}) => (await fetch(base + path, {method: 'POST', headers: {...head, 'Content-Type': 'application/json'}, body: JSON.stringify(body)})).json();
    const words = async (base, head) => { const d = await (await fetch(base + '/words/api/state?code=it&gloss=en', {headers: head || {}})).json(); return d.counts || d; };
    const draft = async (base, head) => (((await (await fetch(base + '/__drafts/' + encodeURIComponent('markdown:one'), {headers: head || {}})).json()).draft || {}).value || {}).text;
    await lived(srv.tree, srv.tree + '/mine');
    const had = await words(srv.base);

    // the computer's browser downloads it from Settings, and the device takes it in from its own
    await desk.goto(srv.base + '/settings/backups/');
    const coming = desk.waitForEvent('download'); await desk.click('[data-get="everything"]');
    const d = await coming, file = dev.run + '/' + d.suggestedFilename();
    await d.saveAs(file);
    t.ok(/^parseh-everything-.*\.zip$/.test(d.suggestedFilename()), 'the computer: one file is downloaded', d.suggestedFilename());
    await Deno.remove(srv.tree + '/mine', {recursive: true});
    await t.open('/m/settings/backups/');
    dev.queueFiles([file]);
    await t.press('[data-load="everything"]');
    await t.page.waitForSelector('.dk-sheet [data-holds]');
    const holds = await t.page.textContent('.dk-sheet [data-holds]');
    t.ok(['your Words', 'dictionary entries', 'reviews', 'transcripts', 'drafts'].every(x => holds.includes(x)), 'the device says all that it holds', holds);
    await t.press('.dk-sheet button:has-text("Load ·")');
    await t.until('it is loaded', async () => /The backup is loaded/.test(await t.page.textContent('#as-backups .as-said')));
    t.eq(ALL.filter(p => !there(dev.tree + p)), [], 'each of the smaller stores is there');
    t.eq(there(dev.tree + '/root/dictionary/online/it.json'), false, 'but the online dictionary’s');
    t.eq([await draft(dev.base, KEY), await words(dev.base, KEY)].map(x => JSON.stringify(x)), ['being typed', had].map(x => JSON.stringify(x)), 'so are what was being typed, and the Words');

    // the review of the transcript goes on there, over the film
    const list = (await ask(dev.base, '/youtube/api/transcribe/pending', {}, KEY)).pending || [];
    t.eq(list.map(x => x.job), [TOKEN], 'the device lists the transcript that waits', JSON.stringify(list));
    const on = await ask(dev.base, '/youtube/api/transcribe/resume', {job: TOKEN}, KEY);
    t.eq([on.draft, on.error], [{manual_edits: {s0w1: 'ciao'}}, undefined], 'and its review goes on with what was corrected', JSON.stringify(on).slice(0, 300));
    t.ok(on.source && on.source.path.startsWith(dev.tree) && there(on.source.path), 'over the film the backup brought', JSON.stringify(on.source));

    // the device saves its own; the computer has lost everything of these, and gets it from that
    for (const p of ALL) await Deno.remove(srv.tree + p);
    await t.open('/m/settings/backups/'); await t.press('[data-save="everything"]');
    await t.until('the app has the file', async () => dev.notices.some(n => n.title === 'Saved' && /parseh-everything/.test(n.text)));
    const saved = [...Deno.readDirSync(dev.downloads)].map(e => e.name).find(n => /^parseh-everything/.test(n));
    await desk.goto(srv.base + '/settings/backups/');
    const c = desk.waitForEvent('filechooser'); await desk.click('[data-load="everything"]'); await (await c).setFiles(dev.downloads + '/' + saved);
    await desk.waitForSelector('[data-said="everything"] ul');
    const said = await desk.textContent('[data-said="everything"]');
    t.ok(['what you kept of dictionary entries: 1 put back', 'reviews by an AI assistant: 1 put back', 'transcripts waiting for a review: 1 put back'].every(x => said.includes(x)) && !/not loaded/.test(said), 'the computer says what became of each', said);
    t.eq(ALL.filter(p => !there(srv.tree + p)), [], 'and has them again');
    t.eq(JSON.stringify(await words(srv.base)), JSON.stringify(had), 'its Words are as they were');
  } finally { await srv.stop(); }
});
