---
title: Glossing a stretch with Parseh itself
linkTitle: Glossing with Parseh itself
weight: 12
description: Parseh writes the glosses itself, on this computer — what it uses at each level installed, how long a stretch will take, the job and its Stop, Go on and re-gloss, and what it writes.
---

Beside the LLM there is a second way to have a stretch glossed: **Parseh
itself**, on this computer, with no chatbot and nothing sent anywhere. It
reads each sentence with what is installed for the language — the
dictionaries, the word analyzer, sentences people translated, a translator,
the models — chooses a meaning for each word and unit *in that sentence*,
and writes the chunk's fields as an LLM's answer would: the transliteration,
the vocabulary line and the meaning.

**What it writes is a first draft**, made from dictionaries and rules. It is
less good than a good LLM's glosses. It is at its best for a first reading of
a text nobody has glossed yet, and as a start for correcting by hand. Every chunk it writes can be corrected in
its own sheet afterwards ([Writing a chunk](doc:Writing a chunk)).

## What it uses

It works with whatever is installed for the language, and each thing added
lets it do more. Each one is a download of its own in Settings, and none is
needed but a dictionary:

- **The dictionaries.** The bilingual dictionary and the language's own
  dictionary (its words explained in its own language) give the meanings,
  the idioms, the compound verbs and the set phrases they list, and the
  grammar words. With nothing else, a word with one meaning, an idiom the
  dictionaries list or a compound verb is already right; a word of several
  meanings gets the commonest one. [Reading help](../lookup-and-languages/reading-help.md),
  [The dictionary in the language's own words](../lookup-and-languages/dictionaries.md#the-dictionary-in-the-languages-own-words).
- **The word analyzer.** It says what each word is in its sentence — its
  lemma, its endings, a verb split in two — so the endings are named and a
  unit is checked against the sentence. [Linguistic analysis](../lookup-and-languages/linguistic-analysis.md).
- **Sentences people translated** (a corpus, or a Words practice pack).
  They show which meaning people chose beside which words, and which
  meaning is the commonest. [Translated sentences](../lookup-and-languages/translated-sentences.md).
- **Two translators.** They read the whole sentence, and each chunk's
  meaning is its part of what they read, checked against the dictionaries.
  This is what makes the largest difference. For most pairs Parseh asks for
  two, **quickmt and NLLB-200**: not one or the other, but both, each checking
  the other. One alone already does most of it.
  [The translators](../lookup-and-languages/reading-help.md#the-translators).
- **A sentence model.** It weighs a sentence against each meaning's
  definition and examples, and finds which word of the translation answers
  which. [Models](../lookup-and-languages/models.md).
- **A writing model**, small, medium or large. It breaks a tie between two
  meanings, or makes a phrase read naturally, but only the jobs it has shown,
  on this computer, that it does well for the language. [Models](../lookup-and-languages/models.md).

In some languages Parseh brings meanings of its own for words the dictionaries
explain badly: the [written entries](../lookup-and-languages/written-entries.md#glosses).
Nothing has to be installed for them.

A word the bilingual dictionary lacks is often explained in the language's own
dictionary. Parseh translates that explanation and takes the word's meaning
from it, and it finds by it which words of the translation are that word's.

**What the translation of the sentence settles.** With a translator installed, Parseh also uses what it says to choose:

- **Between two words written alike.** Persian *بکشید* is "pull" or "kill": the one the translation says is taken.
- **Between a name and a word.** *تام* is "complete" in the dictionary, and "Tom" where the translation has Tom.
- **Between an expression and its words.** A translator may say *گرگ و میش*, "twilight", word for word: "the wolf and the sheep". Parseh does not take such a line.

Where the sources agree it takes that meaning; where only one speaks, the
meaning is still written and the vocabulary line is left empty. A meaning
nothing chose is never invented: where a meaning is put together word by word and
nothing explains one of them, its place is shown as **[…]**. The sheet says, for the book's language,
what this computer has, and links to the Settings pages that hold the rest.

## The sheet

**gloss a stretch**, in the reader's header (or **gloss around here…** in a
chunk's sheet), opens the sheet; its first row, **who glosses**, chooses
**an LLM** or **Parseh itself**, and the choice is kept. The stretch is
picked as for an LLM ([Picking the stretch](glossing-with-an-llm.md#picking-the-stretch)),
and the two checkboxes mean the same
([The two checkboxes](glossing-with-an-llm.md#the-two-checkboxes)): with
neither ticked it fills only the chunks nobody has glossed.

In the app the sheet is **Gloss a stretch** in the ⚙'s first theme, beside
**Names**, where a paired computer can gloss the language: its button is
**gloss on** the computer you chose, and the same stretch sent twice is one job.

![The sheet gloss a stretch on Parseh itself: a stretch of 16 subparagraphs picked, re-gloss ticked, the sentence that says what Parseh has for Persian → English with links to Reading help, Linguistic analysis and Models, and the estimate “About a minute for 16 sentences on this computer”](shots/glossing-parseh-sheet.png)

**How long, before it starts.** Once a stretch is picked, the sheet says
about how long it will take on this computer with what is installed —
*About 3 minutes for 42 sentences on this computer, with what is installed*.
It finds out by glossing the stretch's first sentences and writing nothing,
so the first time it takes a few seconds (*Timing the first sentences on
this computer…*), and the next stretch is said at once, from how the last
one went. A writing model makes it much slower; the time is this computer's
own, never a fixed figure. Where everything in the stretch is glossed
already, it says that nothing needs glossing, and **gloss with Parseh**
waits until you tick **re-gloss** or pick another stretch.

## The job

**gloss with Parseh** starts it. It runs as a job on the computer: you can
close the sheet, read on, or close the page, and it goes on — the header's
**gloss a stretch** shows how far it is. The sheet's line says it in
sentences, with the time left from its own pace:

![The sheet's last row during the job: gloss with Parseh greyed, stop, a bar, and “Glossing — 4 of 16 sentences · about a minute left”](shots/glossing-parseh-progress.png)

- **Stop.** It stops after the sentence it is on; what it has written stays.
- **Go on.** It takes up the stretch where it stopped. A job cut short
  because Parseh stopped — the computer turned off, say — goes on by itself
  when Parseh starts again.
- **close the job.** It puts the finished or stopped job away; what it wrote
  stays in the book.

![A stopped job: go on and close the job beside gloss with Parseh, and “Stopped after 6 of 16 sentences”](shots/glossing-parseh-stopped.png)

**Whole sentences, by the same rules as an LLM's answer.** It writes a
sentence whole or not at all, each chunk as it is cut now (it neither cuts
nor joins). A chunk somebody glossed is kept unless you tick **re-gloss**; a
sentence with a chunk it could not finish is held back whole and listed,
never written with a chunk left out.

**A re-gloss asks first.** With **re-gloss what is already glossed** ticked,
it glosses the whole stretch first and writes nothing; then it says how many
glosses it would replace, and **Replace N glosses** writes them; **keep
the old glosses** throws the new ones away. Stopped before that, nothing
has been replaced.

**What it writes looks like any other gloss.** It is in the same fields. The
book keeps, out of sight, which way and which level wrote each chapter. The one
difference is a dotted line, where Parseh was not sure.

## The dotted line: Parseh was not sure {#not-sure}

A meaning with **dots under it** is one that Parseh wrote and was not sure of.
Point at it, or tap it, to read why: *Parseh was not sure of this gloss: the
translations do not say it.* The same line stands in a video, in a
[text](../texts/_index.md) and in the [Dictionary
door](../lookup-and-languages/dictionary-door.md).

- **It goes when the gloss is looked at.** Correct the chunk yourself, or have an assistant review it, and the line is gone.
- **No line does not mean sure.** It only means that Parseh noticed nothing. Without a translator it notices very little.
- **It is not the line of Review later.** That one is yours, and stands under the text; this one stands under the meaning.

## A review by an AI assistant

Where Parseh glossed a book itself, an assistant of yours can read its glosses.
In **gloss a stretch**, **Have an AI assistant review the glosses…** asks how much
it reads (only what Parseh doubted, also what looks odd, or everything), prepares
a folder for an assistant that works in a folder (Claude Code, Cowork or another),
and takes its answers back in,
each checked first ([A review of Parseh's glosses](../studio/skills.md#a-review-of-parsehs-glosses)).
Picked from a stretch, the review is of that stretch alone, so only what you
are reading costs tokens; **the whole book** is the other choice.

For most pairs Parseh notes a doubt only where a translator reads the whole
sentence, and more of them where two do and differ. A book glossed with each meaning taken from the dictionaries alone
has nothing noted: the review says so, and links to **Settings → Reading
help**, which says what the pair is missing. Four pairs were measured no
better that way (Catalan to English; English to Japanese, Chinese and
Italian): there Parseh notes what it can tell without a second translator,
such as a gloss made without the translation's words for it. Either way a
gloss without a mark is not one Parseh is sure of.

The assistant works in a folder on a computer. In the app on another device,
**Prepare the review on …** has a computer you have paired make that folder.
The dialog then shows where the folder is and the request to send to the
assistant. When the assistant has answered, **Take the answers in on …** brings
the corrected glosses back to your device. The computer must accept jobs from
paired devices: see [Jobs](../getting-started/several-computers.md#jobs).

## The names of a book

A name is glossed as a name, never as an ordinary word: سارا is Sara, not
a word looked up in the dictionary. **Parseh keeps its own list of the
names it meets** while glossing a book, and glosses each of them the same
way across the whole book, on every computer and device that has it.

**names** in the reader's header, or **Names** in the ⚙'s first theme on a
phone and in the app, opens that list. Each name is shown as the text
writes it, with how a gloss shows it and where it was first met: the link
goes to that passage in the reader.

- **Add a name.** Type it as the text writes it, and how a gloss should show it, or leave that empty for its own sound. Do it before glossing, so the book is glossed with it from the start, or after.
- **Correct how it is shown.** Changes the spelling a gloss uses for that name.
- **Not a name.** The word is glossed as an ordinary word from the next glossing on, and Parseh does not put it back on the list. It stays under **Taken off**, with **Put it back as a name**.

**A change never rewrites a gloss already made.** The page says how many
glossed passages hold the word and offers **Gloss those passages again**:
it says how long that takes first, glosses those passages alone, and asks
before it replaces anything (**Replace N glosses**), as a re-gloss does. It
runs on this computer: only a whole stretch can be sent to a paired one.

**On another device** the list is changed the same way, and the change
reaches your other installs by sync with the book. A device glosses nothing
itself: to gloss those passages again there, open the book and send them to
a computer from **gloss a stretch**. If the list was changed on two devices
while they could not reach each other, the newer change wins for the whole
book; the other device keeps its own version for a day, under **Settings →
Devices → Settled by sync**, where it can be put back.

## Which computer does it

Where a paired computer accepts jobs, **Where Parseh glosses** lists it beside
this one, each with the parts it has for the language and how long it takes
there, where that was measured. The button says where it will run: **gloss on
this computer**, or **gloss on Desk**. So does the line while it works, and the
sheet says afterwards which computer glossed the book
([Where it runs](../getting-started/several-computers.md#where-it-runs)).

## When a book is added

On **Add a book**, after the text, **Make it, and have Parseh gloss it**
makes the draft and starts Parseh on its chapter at once; the reader opens
on its progress ([Adding a book](adding.md)). **Make it, and pick a part for
Parseh** makes the same draft with nothing glossed and opens the reader on
**gloss a stretch**, on Parseh's way, where you pick the chapters or
paragraphs you want; nothing starts before you do. A book made with nothing
glossed can always have a part glossed later the same way. With **send heavy
jobs to paired computers** on in **Settings → Devices**, you choose under
**Where Parseh glosses** which computer does it, and the first button names
it: **Make it, and gloss it on Desk**. The glosses come back by sync. A video has the
same choices when it is added ([Glossing captions with Parseh itself](../videos/glossing-with-parseh.md)).

## In the app

Parseh itself runs on a computer, never in the app. Where a computer you have
paired accepts jobs and can gloss the language, the app sends it the work: a
stretch from the sheet (**gloss on** the computer you chose), or all or part of a book or
a video as you add it. What the computer wrote arrives on the device by sync,
like every gloss. Both the device and the computer need this version.

## What Parseh chose, while you read

The same choice is shown where you look a word up, before anything is
written: the reader's dictionary cloud, the chunk sheet's sources column
and the Vocabulary list say **what Parseh chose in this sentence** — the
unit (a compound verb whole, even across two chunks), the meaning with its
endings named, what chose it, the language's own definition and the other
meanings — with the vocabulary line ready to take
([Reading unglossed chunks](unglossed.md#what-parseh-chose-in-this-sentence)).
