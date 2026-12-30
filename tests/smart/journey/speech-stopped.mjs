// SPDX-License-Identifier: GPL-3.0-or-later
/* THE TRANSCRIPTION'S WORKER WHEN ITS SERVER ENDS: a second program outliving the first is seen only with both of them real.  The worker is
   lib/sttworker.py, over the stand-in faster-whisper of tests/fixtures/stt_runtime (tests/stt_fakes.py). */
import { journey } from '../journey.mjs';

const program = `
import os, runpy, sys
root, work = os.getcwd(), os.environ["PARSEH_TEST_TREE"]
sys.path[:0] = [os.path.join(root, d) for d in ("lib", "youtube/lib", "tests", "tests/lib")]
os.makedirs(os.path.join(work, "videos"), exist_ok=True)
import stt_fakes
stt_fakes.configure(os.path.join(work, "fake"), fake={"load_delay": 0.2, "delay": 1.0, "segments": [[i, i + 1, " w%d" % i] for i in range(20)]})
stt_fakes.write_wav(os.path.join(work, "film.mp4"), 20)
import lookup, network, offline, prefs, ytpages
sys.modules["getstt"] = stt_fakes.make(os.path.join(work, "fake"))
ytpages.VIDEOS, lookup.DICT_DIR = os.path.join(work, "videos"), os.path.join(work, "no-dictionary")
prefs.STORE, network.STORE = (os.path.join(work, "config", f) for f in ("prefs.json", "network.json"))
offline.DIGESTS, offline.WHERES = (os.path.join(work, "config", f) for f in ("digests.json", "wheres.json"))
sys.argv = ["serve.py", "--http", "--local", sys.argv[1]]
runpy.run_path("serve.py", run_name="__main__")
`;
const alive = async pid => { try { return (await Deno.readTextFile(`/proc/${pid}/stat`)).split(')').pop().trim()[0] !== 'Z'; } catch (_) { return false; } };
const files = d => { try { return [...Deno.readDirSync(d)].map(f => f.name); } catch (_) { return []; } };
for (const [how, signal] of [['stopped', 'SIGTERM'], ['killed outright', 'SIGKILL']])
  journey(`speech: the server is ${how} while a film is transcribed`, {install: {program, args: ['{port}'], ready: '/'}}, async t => {
    const {tree} = t.srv, built = async () => { try { return JSON.parse((await Deno.readTextFile(tree + '/fake/fake.log')).split('\n').find(l => /"construct"/.test(l))).pid; } catch (_) { return 0; } };
    const {job} = await t.post('/youtube/api/transcribe/start', {source: 'film', path: tree + '/film.mp4', lang: 'fa', model: 'large-v3-turbo', processing: 'cpu'});
    await t.until('the worker with its model', built);
    const pid = await built(), tmp = tree + '/fake/stt/tmp';
    await t.until('the film listened to', async () => /loading|transcribing/.test((await t.post('/youtube/api/transcribe/status', {job})).state));
    t.eq([await alive(pid), files(tmp).length > 0], [true, true], 'a second program is at work, with its files');
    t.srv.proc.kill(signal);
    await t.srv.proc.status;
    await t.until('the worker gone with it', async () => !await alive(pid));
    if (signal === 'SIGTERM') t.eq(files(tmp), [], 'and nothing of the recording is left');
  });
