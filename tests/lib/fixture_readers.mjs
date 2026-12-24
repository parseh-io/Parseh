// SPDX-License-Identifier: GPL-3.0-or-later
// THE FIXTURE BOOKS' READERS, BUILT IN A TEMPORARY TREE (a0.8.7 tests rework): a suite that builds a reader with
// lib/tex2html.py --book tests/fixtures/books/<folder>/<slug> writes <book>/reader/ into the tracked fixture folder
// of the checkout it runs from.  buildReaders copies each book (without a reader it may have) to
// <tmp>/books/<folder>/<slug>, builds it there, and writes the reader's relative climb to the checkout (lib/, the
// fonts, the hub) as "/", the way the hub serves it (tests/mobile_harness.py built_reader does the same); `local`
// turns a URL path the page asks for into the file to answer with: the copy for /tests/fixtures/books/..., the
// checkout for everything else.
export async function buildReaders(python, root, books, prefix = 'parseh-readers-') {
  const tmp = await Deno.realPath(await Deno.makeTempDir({prefix}));
  const o = await new Deno.Command(python, {args: ['-c', String.raw`
import os, shutil, subprocess, sys
root, tmp = sys.argv[1], sys.argv[2]
for pair in sys.argv[3:]:
    folder, slug = pair.split('/')
    book = os.path.join(tmp, 'books', folder, slug)
    shutil.copytree(os.path.join(root, 'tests', 'fixtures', 'books', folder, slug), book,
                    ignore=shutil.ignore_patterns('reader'))
    r = subprocess.run([sys.executable, 'lib/tex2html.py', '--book', book], cwd=root, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stderr or r.stdout)
    out = os.path.join(book, 'reader')
    climb = os.path.relpath(root, out).replace(os.sep, '/') + '/'
    for n in os.listdir(out):
        if n.endswith('.html'):
            p = os.path.join(out, n)
            t = open(p, encoding='utf-8').read()
            open(p, 'w', encoding='utf-8').write(t.replace(climb, '/'))
`, root, tmp, ...books.map(([folder, slug]) => `${folder}/${slug}`)], cwd: root, stdout: 'piped', stderr: 'piped'}).output();
  if (!o.success) throw Error(new TextDecoder().decode(o.stderr) || new TextDecoder().decode(o.stdout));
  const PREFIX = '/tests/fixtures/books/';
  return {
    tmp,
    local: pathname => pathname.startsWith(PREFIX) ? `${tmp}/books/${pathname.slice(PREFIX.length)}` : root + pathname,
    remove: () => Deno.remove(tmp, {recursive: true}).catch(() => {}),
  };
}
