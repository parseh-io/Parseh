# HANDOVER · ui-read · books and videos (a0.8.7's UI/UX review, 2026-12-26)

Branch `claude/a087-ui-read-f7940f`, on the integration tip. The suite is `tests/read_ui_review.mjs`: every finding below that
says "fixed" has its check there unless it says otherwise. On the old tree (c89792a1) it fails, on this one it passes; the raw
lines are at the foot.

## What was reviewed, and in which forms

| | computer 1280 | computer 1000 | app 390 | app 844×390 | app 820 | app 1180×820 | a device's browser |
|---|---|---|---|---|---|---|---|
| reader: the gloss sheet | light, dark | light | dark | light | light | dark | 390 light |
| player: the gloss panel | light, dark | light | dark | light | light | dark | 390 light |
| the LLM review dialog | light | – | 390, player | – | – | – | 390, both |
| the names page | light | light | yes | yes | yes | yes | 390, and offline |
| the word panel, the phone's sheet, the written block | light, dark | – | yes | – | – | – | – |
| both lookups; the Vocabulary list with "AI" lines | light | – | 390 | – | – | – | – |

Languages: Persian (right to left, names), Hindi (written entries, "AI" lines), and Italian, German, French, Spanish, Turkish,
Arabic, Japanese and Chinese for the panel under "both". With no data at all: Italian (book) and Hindi (video).
States: empty, busy, stopped, waiting at "replace N glosses", done, failed (the server's answer was replaced by a made-up
one), sent to a computer, nothing installed, offline.

## Every finding and its fate

| # | finding | fate |
|---|---|---|
| 1 | the written entries were in the word panel alone, not in the app's "Look it up" nor in either chunk editor | fixed, 45de3514 |
| 2 | the names page: a change that could not be saved said nothing | fixed, 1c587d14 |
| 3 | the names door in the header was a bare link | fixed, 1c587d14 |
| 4 | the word panel over a page's first lines kept to a slit of 150 px with 600 free under it | fixed, 4caabac8 |
| 5 | "gloss with Parseh" could be pressed with nothing to gloss | fixed, cf93fde3 |
| 6 | at "replace N glosses" the other button said "close the job" and threw the new glosses away | fixed, cf93fde3 |
| 7 | the names page said "No glossed passage holds this word" of a question found again after a reload | fixed, 1c587d14 |
| 8 | the review dialog ignored the number typed | fixed, b90a20c2 |
| 9 | the sheet's help in a grey of 2.9:1 | fixed, cf93fde3 (no check of its own) |
| 10 | "Done — the last stretch" of a job on any stretch | fixed, cf93fde3 |
| 11 | the review dialog did not say that a part can be had | fixed, b90a20c2 |
| 12 | "unit's own entry" on the glossing page | left: it is the guide's own term |
| 13 | an "AI" line saying a meaning twice | fixed, 45de3514 (no check of its own) |
| 14 | the count of a running job, and «names», each sent the header to another row at 1280 | fixed, cf93fde3 and the commit after it |
| 15 | the player's estimate did not follow its two boxes | fixed, cf93fde3 |
| 16 | the app: "gloss a stretch" on a header line of its own, with Edit's pencil | fixed: a row of the ⚙'s first theme |
| 17 | the app: the same stretch sent again was another job, three presses three jobs | fixed: the job already sent is followed |
| 18 | the player's panel over every caption sideways, over right-to-left lines on an upright tablet; the last captions could not be brought clear of it | fixed |
| 19 | the caption picked cut to "c…" beside its time | fixed |
| 20 | the app's book sheet named a button it does not have | fixed |
| 21 | the app's floating ✎ lay on the panel's words | fixed (no check of its own) |

16 to 21 are one commit, "Gloss a stretch on a phone, a tablet and in the app".

## Chosen without asking

- In the app "Gloss a stretch" is a row of the ⚙, as Names is. A device's browser keeps the header's icon, which was
  measured and settled there on 2026-12-25.
- A second press for the same stretch, with the same boxes, answers the job already waiting. Another stretch is another job.
- Sideways the player's panel covers the video, not the captions: the stretch is picked on the captions.
- The word panel changes side only where neither side holds it whole and the other has more than twice the room.
- "completed 0 · replaced 0" is kept: it is how the LLM's report counts too.

## Looked like a fault, is a decision

- The phone's sheet may cover the word it explains, up to 86 % of the screen ("the entry comes first").
- Under "both", nothing is said where the two lookups agree.
- On a computer the dictionary panel opens only where no vocabulary line is written.
- On a device the review button opens a dialog that says to do it on the computer.
- A video's text is not edited after it is added; only a START moves.

## Seen, not fixed

- Grammar tags said twice in a lookup's line ("imperfect indicative …, imperfect, indicative"): the lookup's own text.
- The names page opens in a new tab on a computer and still says "← Back to the book".
- In the app, a tap on a chunk without a gloss, with the dictionary switched off, opens nothing.
- "The other lookup could not be asked" can stand twice in one panel.
- The "AI" mark says whose words they are in its title alone; on a phone that is behind "Explain the buttons".

## What was not driven

- A panel whose language really has the new lookup by default: no fixture has a word on which the two differ but Persian's.
- The send to a computer up to the glosses coming back: the paired computer was a stand-in, and no job was taken by one.
- A failed job was drawn from a made-up answer; none was made to fail.
- The real Android frame. The app mode was driven in Chromium alone; no Safari, no Firefox.
