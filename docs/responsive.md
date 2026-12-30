# How quickly Parseh answers while it works (a0.7.5)

A device's server answers every page from one Python process. Two things slowed it on Android (the Android
session's release check on a0.7.4): **work in that process** — a 300-chapter book being added, its reader built —
held the pages for seconds, and **the start** imported the whole of Parseh before it could answer
`/__ready`. This page has the measurements, and what a0.7.5 changed.

The **device numbers** come from the Android session (Parseh-android, its own `docs/responsive.md`): an API 36
emulator, plain and held to two CPUs ("slowed"). The **computer numbers** are this repository's emulation of a
slow device, below.

## What changed in a0.7.5

- **A tool runs in a process of its own** (`lib/inproc.py`, `way()`). In the app mode, a reader's build,
  the library page and the other Python tools run in the first of three ways that is there: the Android shell's
  `:build` process (`io.parseh.app.BuildProcess`, through Chaquopy, build 4 of the shell), a second Python (the
  app mode emulated on a computer), or this process (an older shell). `PARSEH_TOOLS=java|process|here` names
  one for a test. A call to the shell that raises, and a second Python the system refuses, fall back to this
  process. A run the `:build` process stops (its timeout: -9) or loses (-1) is an ordinary failed run.
- **Long work gives way to the pages** (`lib/background.py`). Every long worker thread — adding on the device
  (`lib/appadd.py`), a book's build (`lib/bookbuild.py`), a sync (`lib/syncexchange.py`), the analyzers' fetch,
  the start's tidying — drops to the lowest priority in the app mode (on the computer a build, and every process
  it starts, keeps its normal priority), and unpacking and checking a book give the interpreter's
  lock away between two files and two chapters. This alone does not make pure Python cheaper: the `:build`
  process is what keeps a build off the pages.
- **The start answers first** (`serve.py`). The studio — its renderer, decks, exports, LaTeX — and about sixty
  other modules are loaded the first time something uses them (`lib/lazymod.py`); `import serve` runs 153
  modules instead of 320. The studio's own start-up (fonts, library migration, files left open), the sweep of
  `.tmp/` and of an earlier transcription run **after the bind**, on a lowered thread that begins once the first
  request is answered (or after a second), each step a record of work in `/__work` while it runs
  (`serve.START_AFTER_BIND`, the `start-steps` entry of `AFTER_BIND`); the studio's start-up waits for the first page, and a studio or decks
  page asked sooner runs it first. Before the bind, sync is told the library's and the exercises' folders
  without loading the studio's store or the decks. Sync's recovery and schedulers stay where they were (lane P1 moves them).

## The computer's emulation

`tests/responsive_bench.py` copies the checkout's files into a temporary install (its own `config/`; Python's
`.pyc` written by a first start, as an app ships them) and starts its server in the app mode, **pinned to one
processor** (`taskset -c 0`) and **slowed to 1/N of it** (SIGSTOP/SIGCONT, 20 ms in every 20·N ms, the tool's
second process included). At 1/10, `import serve` of a0.7.4 takes 1.21 s, where the slowed emulator measured
1.1–1.5 s: **1/10 stands in for the slowed emulator**, 1/1 for a fast device.

- `cold`: process start → `import serve` → the bind → first answered `/__ready` → first page (`/`); medians.
- `add`: a book of 300 chapters (the English fixture's chapter, its paragraphs ten times over: 12,000
  subparagraphs, 39,000 chunks, a 57 MB reader) added through the real doors (`/__add/file`, `look`,
  `install`, `task`), while `/` and `/m/books/` are asked for in turn every 200 ms.

`BENCH_REF=<commit>` measures that commit (before: `d411776`, a0.7.4 as released); `BENCH_TOOLS=here` forces
today's in-process build.

### Cold start, computer emulation (medians, seconds)

| Speed | | `import serve` | bound | `/__ready` answered | first page |
|---|---|---:|---:|---:|---:|
| 1/1 | before (a0.7.4) | 0.125 | 0.129 | 0.143 | 0.144 |
| 1/1 | after | 0.044 | 0.049 | 0.062 | 0.065 |
| 1/3 | before | 0.367 | 0.371 | 0.424 | 0.425 |
| 1/3 | after | 0.125 | 0.129 | 0.182 | 0.188 |
| 1/10 | before | 1.21 | 1.39 | 1.41 | 1.41 |
| 1/10 | after | 0.406 | 0.409 | 0.603 | 0.608 |

Between the bind and the first answered `/__ready` the slowed server is, as often as not, in one of its stopped
spells (up to 180 ms at 1/10): that gap belongs to the emulation, before and after alike. Before, "bound" at 1/10
also holds 0.18 s that the bench's own timing set-up took. Modules run by `import serve`: 320 before, 153 after (`tests/smart/journey/app-start.mjs` holds it under 175). The
studio, loaded later on a lowered thread or by its first page, takes 0.045 s at 1/1.

### A 300-chapter book added, computer emulation (a page every 200 ms)

| Speed | | import | page median | page p90 | page worst | first byte worst |
|---|---|---:|---:|---:|---:|---:|
| 1/1 | before (built in the server) | 3.5 s | 3 ms | 6 ms | 21 ms | 21 ms |
| 1/1 | after (built in a second process) | 3.5 s | 1 ms | 2 ms | 2 ms | 2 ms |
| 1/3 | before | 10.5 s | 22 ms | 45 ms | 235 ms | 235 ms |
| 1/3 | after | 10.9 s | 10 ms | 36 ms | 43 ms | 43 ms |
| 1/10 | before | 36.4 s | 24 ms | 41 ms | 1,207 ms | 1,207 ms |
| 1/10 | after, built here (`BENCH_TOOLS=here`) | 36.5 s | 29 ms | 44 ms | 1,208 ms | 1,208 ms |
| 1/10 | after (built in a second process) | 37.0 s | 25 ms | 38 ms | 44 ms | 44 ms |

At 1/N the server is stopped for (N−1)·20 ms at a time, so every page there waits up to that long whatever it
does: the medians at 1/3 and 1/10 are that wait. What the second process removes is the **worst** wait — at
1/10 the slowest page went from 1.2 s to 44 ms; with the build still in the server (`here`) it stayed at 1.2 s,
so lowering and giving way alone do not do it.

### The device (Android session, slowed emulator)

| | Build in the engine (a0.7.4) | Build in `:build` |
|---|---|---|
| Tap, back or home during the 300-chapter import | median 1.39 s, worst 3.0 s | median 0.61–0.75 s, worst 1.5–1.6 s |
| Engine memory | 150 MiB → 1,056 MiB during the build | 150–197 MiB |
| Cold start, first page drawn | 5.05–5.53 s | (to be measured on build 4 with a0.7.5) |

The bars (taps median ≤ 150 ms and worst ≤ 500 ms during the import, cold start ≤ 4.0 s, `import serve`
≤ 0.4 s, on the slowed emulator) are the Android session's to measure on the integrated branch. On the
computer's emulation at 1/10, `import serve` comes to 0.41 s (1.21 s before) and the first page to 0.61 s
(1.41 s before); the page's worst wait during the import to 44 ms (1.2 s before).
