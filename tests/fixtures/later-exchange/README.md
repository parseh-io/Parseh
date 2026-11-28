# Review later exchange files, for the tests

The format is `docs/later-exchange.md`. The senders are made up (`org.example.reader`, "Example Reader";
`org.example.notes`, "Example Notes").

| file | what it is |
|---|---|
| `sample.parseh-later.json` | valid: five entries, Persian and Italian, with and without keys, glosses and links (one a custom scheme, one `https:`, one `javascript:` that must never be drawn), unknown fields |
| `other-sender.parseh-later.json` | valid: a second sender sending the same words as the sample's first entry, which must stay a flag of its own |
| `refused-wrong-format.parseh-later.json` | `format` is not `parseh-later` |
| `refused-version-2.parseh-later.json` | made for a newer Parseh |
| `refused-bad-source-id.parseh-later.json` | `source.id` is not a reverse-DNS name |
| `refused-entry-3-no-text.parseh-later.json` | the third entry has no `text` |
| `refused-1001-entries.parseh-later.json` | one entry more than a file may hold |

The file of 2 MB and one byte is not kept here: `tests/test_later_receive.py` (`too_big()`) makes it when it is
needed.

`later_a070.py` is `lib/later.py` as a0.7.0 released it, unchanged: the older install that refuses the kind
`outside`, against which `tests/test_later_receive.py` checks that sync keeps such a flag and never fails.
