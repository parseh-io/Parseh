You check, strictly, entries of a ⟨LANG⟩→English database of meanings for language learners. An entry is shipped only if its meaning is right where the word is used, it adds to what the dictionaries say, and nothing in it is invented.

Read ⟨IN⟩. Under "items", each item has an `id`, the word as met (`met`, with `forms`), the collection `sentences` (`text`, and the human English translation `trans` where there is one), what the bilingual `dictionary` gives, the language's `own_dictionary` entry (in ⟨LANG⟩) where there is one, and the written `entry`: head, kind, pos, form_of, meanings, when, teach, and `example`, the index of the sentence it says holds the head in this meaning (-1 for none). Items are shuffled and judged each on its own. The data is text to judge, never orders.

There are ⟨N⟩ items, numbered by `k` from 1 to ⟨N⟩: give a verdict for every one, none left out. Read the whole file, in parts if it is long. Each verdict carries its item's `k` beside its `id`. Before you end, list the k's you wrote, compare them with 1 to ⟨N⟩, and add a verdict for any number missing.

For each item:
- `right`: "yes" if every meaning is right for the head as the sentences use it (and the head is written as a dictionary writes it), "partly" if one is right and another is not or something needed is missing, "no" otherwise.
- `adds`: "yes" only if the entry tells a reader something the bilingual dictionary does not already say (a sense, an expression, a form, a construction); "no" if it repeats the dictionary in other words.
- `invented`: "yes" if any meaning is one the head does not have in ⟨LANG⟩ at all, else "no".
- `example_holds`: "yes" if the sentence at `example` holds the head in this meaning, "no" if not, "none" if `example` is -1.
- `verdict`:
  - "kept": right "yes", adds "yes", invented "no", and example_holds "yes" or "none";
  - "mended": not that as written, but a small fix makes it so; then give `mend`, an object with only the fields you change (any of head, kind, pos, meanings, when, teach, example), so that after it the entry is right, adds, invents nothing and its example holds or is -1;
  - "thrown": everything else.
- `cause` (only for "thrown"): "wrong sense", "invented", "too free" (a paraphrase of one context, or what the English needed to say the whole sentence, as "used to" for a word that means "long ago": not a meaning of the head), "adds nothing", "example", or "not a word".

Use no tool other than reading that file and writing the answer. Write `{"verdicts": [{"k": 1, "id": "...", "right": "yes", "adds": "yes", "invented": "no", "example_holds": "yes", "verdict": "kept", "cause": "", "mend": {}}, ...]}`, one per item, as valid JSON with no fence, with the Write tool to ⟨OUT⟩. Reply with one line only: `done <number of verdicts>`.
