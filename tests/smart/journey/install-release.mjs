// SPDX-License-Identifier: GPL-3.0-or-later
/* A RELEASE BUILT FROM THIS VERY CHECKOUT: only git itself shows what .gitattributes leaves out and turns into Windows' lines, only a
   Python started bare shows that the tree says its own formats, and only bash runs the workflow's steps.  Nothing is written outside the
   journey's folder: the checkout is cloned there, as a Git for Windows would have it.  (Parseh itself is not started.) */
import { journey } from '../journey.mjs';

const ROOT = new URL('../../../', import.meta.url).pathname.replace(/\/$/, ''), read = p => Deno.readTextFile(p), exists = p => Deno.stat(p).then(() => true, () => false);
async function run(cwd, cmd, env = {}) {
  const r = await new Deno.Command(cmd[0], {args: cmd.slice(1), cwd, env: {GIT_CONFIG_GLOBAL: '/dev/null', GIT_CONFIG_NOSYSTEM: '1', GIT_AUTHOR_NAME: 'Test', GIT_AUTHOR_EMAIL: 'test@example.org', GIT_COMMITTER_NAME: 'Test', GIT_COMMITTER_EMAIL: 'test@example.org', ...env}}).output();
  const [out, err] = [r.stdout, r.stderr].map(b => new TextDecoder().decode(b));
  return {code: r.code, out, err, all: out + err};
}

journey('install: a release of this checkout', {install: {args: ['{port}'], ready: '/', program: "import http.server, sys\nhttp.server.HTTPServer(('127.0.0.1', int(sys.argv[1])), http.server.SimpleHTTPRequestHandler).serve_forever()\n"}}, async t => {
  const w = t.srv.tree + '/clone', py = Deno.env.get('PYTHON') || 'python3', release = (...a) => run(w, [py, 'lib/release.py', ...a]), git = (...a) => run(w, ['git', ...a]);
  t.eq((await run(t.srv.tree, ['git', '-c', 'advice.detachedHead=false', 'clone', '-q', '--shared', ROOT, w])).all, '', 'the checkout cloned');
  for (const kv of [['core.autocrlf', 'true'], ['core.eol', 'crlf'], ['tar.umask', '0077']]) await git('config', ...kv);
  await run(w, [py, 'html-guide/build.py', '-q']);
  await git('add', '-A', 'html-guide/site'); await git('commit', '-q', '--allow-empty', '-m', 'the guide compiled');
  t.eq((await release('guide', '--ref', 'HEAD')).code, 0, 'its guide is in step, asked of the commit');
  await Deno.writeTextFile(w + '/html-guide/markdown/showcase.md', '\nmore\n', {append: true});
  const late = await release('guide');
  t.eq([late.code, late.err.includes("is not what the working tree's sources compile to"), (await release('guide', '--ref', 'HEAD')).code], [1, true, 0], 'a page changed since is refused, and not in the commit');

  const V = (await read(w + '/VERSION')).trim(), out = t.srv.tree + '/out';
  const b = await release('build', '--out', out);
  t.eq([b.code, b.out.includes('NOT IN THIS BUILD'), b.out.includes('changed  html-guide/markdown/showcase.md')], [0, true, true], 'it is built, and says what was not committed: ' + b.err);
  const zip = `${out}/parseh-${V}.zip`, look = JSON.parse((await run(w, [py, '-c', `
import json, sys, zipfile
z = zipfile.ZipFile(sys.argv[1]); p = z.namelist()[0]
bats = {n[len(p):]: z.read(n) for n in z.namelist() if n.endswith(".bat")}
print(json.dumps({"names": [n[len(p):] for n in z.namelist()], "bats": {k: [v.count(b"\\r\\n"), v.count(b"\\n")] for k, v in bats.items()}, "guide": b"more" in z.read(p + "html-guide/markdown/showcase.md")[-8:],
  "run": sorted(i.filename[len(p):] for i in z.infolist() if not i.is_dir() and i.external_attr >> 16 & 0o111), "manifest": {k: v for k, v in json.loads(z.read(p + ".parseh-release.json")).items() if k != "files"}}))`, zip])).out);
  const names = new Set(look.names), ignored = (await read(w + '/.gitattributes')).split('\n').filter(l => l.startsWith('/') && l.includes('export-ignore')).map(l => l.split(/\s/)[0].slice(1));
  for (const p of ['tests', 'docs/*.gif', '.github', '.gitattributes', '.gitignore', '.nojekyll', 'index.html', 'lib/icons/make.mjs', 'youtube/docs/glossary-ci-stories.md', 'lib/wavealign_lab.py', 'youtube/.gitignore', 'youtube/serve.py', 'youtube/serve.sh', 'dist'])
    t.ok(ignored.includes(p) && !look.names.some(n => n === p || n.startsWith(p + '/') || (p.includes('*') && /^docs\/[^/]*\.gif$/.test(n))), 'left out: ' + p);
  t.eq(['serve.py', 'build.sh', 'Parseh.command', 'install.bat', 'lib/env.sh', 'clips/README.md', 'youtube/anki/README.md', 'books/persian/.gitkeep', 'config/.gitkeep', 'docs/lang/fa.md', 'youtube/lib/player.js', 'html-guide/site/images/flashcard.gif', 'lib/fonts/OFL.txt', 'lib/fonts/GUST-FONT-LICENSE.txt', 'lib/mathjax/tex-svg.js', 'LICENSE'].filter(p => !names.has(p)), [], 'and what stands beside it is there');
  t.eq([Object.keys(look.bats).length > 1, Object.entries(look.bats).filter(([, [a, z]]) => a !== z || !a)], [true, []], "Windows' files have Windows' lines");
  t.eq(['Parseh.command', 'build.sh', 'install.sh', 'serve.py', 'serve.sh'].filter(p => !look.run.includes(p)), [], 'what is started can be started');
  t.eq([look.guide, look.manifest.version, Object.keys(look.manifest.data_formats).length > 5, look.manifest.environment.conda.python], [false, V, true, 'python=3.12'], 'the commit is what is in it, its formats and what it needs said by itself');
  for (const kv of [['core.autocrlf', 'false'], ['core.eol', 'lf'], ['tar.umask', '0002']]) await git('config', ...kv);
  await release('build', '--out', out + '2');
  const same = await release('compare', zip, `${out}2/parseh-${V}.zip`);
  t.eq([same.code, same.out.includes('byte for byte the same')], [0, true], "another computer's git builds the same");
  await Deno.writeTextFile(w + '/VERSION', 'a9.9.9\n');
  const tag = await release('check', V + '-rc1', '--ref', 'HEAD');
  t.eq([tag.code, tag.out.includes(`${V}-rc1 rehearses ${V}`), (await release('check', V)).err.includes(`the tag is ${V}, but VERSION says a9.9.9`)], [0, true, true], 'the tag is held to the commit when asked: ' + tag.err);
  t.eq((await git('check-ignore', 'dist/x.zip', '.tmp/x.zip')).out.trim().split('\n'), ['dist/x.zip', '.tmp/x.zip'], 'a zip built here, or staged, is never committed');

  // the workflow's own steps, as its runner runs them, with a gh that writes down what it is asked
  const wf = await read(w + '/.github/workflows/release.yml'), step = said => {
    const s = wf.split(/^      - /m).slice(1).find(x => x.includes(said)), [, style, block] = s.match(/run: ?([|>-]*)\n([^]*)/), lines = block.split('\n').filter(l => l.startsWith(' '.repeat(10)) && l.trim()).map(l => l.trim());
    return lines.join(style === '|' ? '\n' : ' ');
  };
  for await (const f of Deno.readDir(w + '/.github/workflows')) t.eq((await read(`${w}/.github/workflows/${f.name}`)).includes('release.py links'), false, 'no workflow asks the internet by itself: ' + f.name);
  const bin = t.srv.tree + '/bin', said = bin + '/said', envf = bin + '/env';
  await Deno.mkdir(bin);
  await Deno.writeTextFile(bin + '/gh', '#!/bin/sh\nfor a in "$@"; do printf "%s\\n" "$a"; done > "$GH_SAID"\n', {mode: 0o755});
  const bash = (script, env) => run(w, ['bash', '--noprofile', '--norc', '-eo', 'pipefail', '-c', script], {GH_SAID: said, GITHUB_ENV: envf, PATH: bin + ':' + Deno.env.get('PATH'), ...env});
  for (const [tag, pre] of [['a0.3.2-rc1', 'true'], ['a0.3.2', 'false']]) {
    await Deno.writeTextFile(envf, '');
    await bash(step('release.py prerelease'), {TAG: tag});
    await bash(step('gh release create'), {TAG: tag, PRERELEASE: pre});
    const asked = (await read(said)).split('\n');
    t.eq([await read(envf), ['--prerelease=' + pre, '--draft', `dist/parseh-${tag}.zip`].filter(a => !asked.includes(a))], [`PRERELEASE=${pre}\n`, []], 'the draft is marked a rehearsal only for one: ' + tag);
  }
  await Deno.writeTextFile(envf, '');
  t.eq([(await bash(step('release.py prerelease'), {TAG: 'latest'})).code !== 0, await read(envf)], [true, ''], 'what is no version stops it');
  for (const [tag, marked, edits] of [['a0.3.2', 'true', true], ['a0.3.2', 'false', false], ['a0.3.2-rc1', 'true', false]]) {
    if (await exists(said)) await Deno.remove(said);
    await bash(step('gh release edit'), {TAG: tag, MARKED: marked});
    t.eq(await exists(said) ? (await read(said)).split('\n').slice(0, 5) : null, edits ? ['release', 'edit', tag, '--prerelease=false', '--latest'] : null, `the guard takes the mark off a version alone: ${tag}, ${marked}`);
  }
});
