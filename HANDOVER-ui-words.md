# ui-words: the last fixes of 27 December (2.1, 2.5)

Branch `claude/a087-ui-words-last` on 152c85ec. The night's note is on `claude/a087-ui-words-d63f3c`.

## 2.1 Both lookups in Words
Every tap that shows a lookup has "What the other lookup finds" (or both answers under "both"), before the answer as
after it, for a word the deck has too (`wordspage.look_both`, `words.js bothInto`). The asked word stays closed in both
lookups. An underlined help word (a hard word's own line) shows no lookup, so it has no such button.

## 2.5 The compound and "What Parseh chose" in the app
The gate was there because a device has no analyzer and no models to read a sentence with. Now `glosspage.ask` asks a
paired computer that accepts jobs (quick job `choose`, `syncjobs.ask_now`, 30 s at most) and the record keeps neither
the sentence nor the answer. One seam for the reader, the player, Vocabulary and Words.

## Chosen without asking
- The Vocabulary list offers its button on a device only where a paired computer can answer (the recorded rule: a device
  never offers what it cannot get done). A cloud, which asks by itself, stays as it was where none can.
- The tap waits for nothing: the block comes in when the computer answers.

## Not driven
- The app's reader and player CLOUDS with a paired computer (their Vocabulary lists were, by the same door).
- The real chooser over the pairing: the computer's was a stand-in.
- `tests/app_vocab_door.mjs` is red at 152c85ec's gear: "Names" is now the first row, the suite wants "Vocabulary". Not
  this lane's: left.
