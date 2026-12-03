---
title: "Translate a sentence"
linkTitle: Translate a sentence
weight: 6
description: translate-sentence — a whole sentence typed as a translation, compared with the known translations, and rated by the learner as a flashcard is; in the form, in a deck, when cramming and on paper.
---

**What it is for:** producing a whole sentence, not one word of it. The
learner reads a sentence and types its translation.

```text
:::exercise translate-sentence
prompt: …
text: the sentence to translate
- [x] a known translation
- [x] another known translation
:::
```

`text:` is the sentence to translate, in the language translated **from**
— usually the gloss language, so it needs no mark. Each `- [x]` row is a
**known translation**: one or more. A sentence has many right translations,
so give the ones you would accept.

```parseh-example
---
target: it
---
:::exercise translate-sentence
prompt: Translate the sentence.
text: The dog barks at the postman.
- [x] [Il cane abbaia al postino.]{tl}
- [x] [Il cane abbaia contro il postino.]{tl}
:::
```

**It is rated, not marked.** No machine can tell every right translation
from a wrong one, so the exercise does not mark it right or wrong unless it
matches. Type a translation and press **Compare**, or Enter (Shift+Enter
breaks a line):

- **A translation that matches a known one** is right: *Right: this is a
  known translation.* The comparison ignores capitals, the full stop,
  marks a language leaves out, and extra spaces, as a [typed
  blank](placement.md#typed-blanks) does.
- **Any other** is shown beside the known ones — *Your translation* and
  *Known translations*, one above the other where the column is narrow —
  with *Compare the two, then rate your answer.*

The field turns the keyboard's autocorrect, capitals, spell check and
suggestions off, and is written in the target language's direction and
face. Like a flashcard, the exercise is not counted by **Check exercises**.

**In the form.** **Exercises ▾ → Add exercise… → Translate a sentence**.
*Sentence to translate* has the sentence, in the language it is translated
from; *Known translations* has **+ Add translation**, one box for each.
In the app's list of activities it sits among the **Cards**, since it is
rated as a card is.

**In a deck** it is studied as a flashcard: the answer bar's **Compare**,
then the four ratings, the focus on **Good**. **Cram exercises** offers
**Compare**, then **Wrong** or **Correct**.

**On paper** the sentence is printed with lines to write on — about one for
every forty characters of the sentence, two at least. The known
translations are not printed.

**Not in a follow-up.** A chain is checked step by step, and this exercise
is rated, so it cannot be a step of one; the form does not offer it there.

The [Words](../words/_index.md) door uses this exercise for a word you know
well, with every translation people wrote for the sentence.

## What the parser says

| Message | What is wrong |
|---|---|
| `translate-sentence needs text: the sentence to translate` | no `text:` field, or an empty one |
| `translate-sentence needs at least one - [x] known translation` | no rows |
| `translate-sentence rows are known translations: write each as - [x] translation` | a `- [ ]` row, or a row with another mark |
| `step 2: a follow-up cannot hold a translate-sentence` | the exercise is a step of a follow-up |
