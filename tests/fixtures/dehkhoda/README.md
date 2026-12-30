# Stand-in Dehkhoda pages

Pages WRITTEN for the tests of the Parseh link extension's dictionary reading (`tests/smart/fn/dictionary-sites.mjs`,
`tests/parseh_link_dict.mjs`). They copy the STRUCTURE of the dictionary's entry pages as the owner saved four of
them on 2026-12-25 (the containers and class names: `.words-container .list-view`, `.summary`, `.word-wrapper`
in an element with its own `data-key`
with `.glossary-text`, `.word`, `.pronunciation`, `.source`, `.grammatical-identity`, `.definitions .short-text`
and `.full-text`, the senses parted by a `||` span; `.list-view .empty` "No results found."). Every word of their
content is invented, and none of the site's own text, scripts or files is here.

`{{WORD}}` is replaced by the word asked when a suite serves a page.

| File | What it stands for |
|---|---|
| `entry.html` | one short entry: only a short text |
| `several.html` | three entries for one spelling, the second with a long text hidden behind "more" |
| `long.html` | one long entry: many senses, verses and sources, the short text cut with "..." |
| `none.html` | a word with no entry: "No results found." |
| `challenge.html` | a browser check that stands between the person and the page (a button the person presses) |
