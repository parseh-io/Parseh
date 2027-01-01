---
title: Written entries
weight: 2
description: The meanings an AI model wrote where the dictionaries have none — which languages have them, how the words were chosen and ranked, how far down each list they go, what they explain, and what going on would add.
---

A dictionary may have a word and still lack one of its meanings. For the
meanings you are likely to meet and not find, Parseh carries **written
entries**: short entries in English that an AI model wrote once, and that a
second AI model checked. They come with Parseh, and nothing is downloaded.

There are {{< written "entries" >}} of them, in {{< written "how-many" >}} languages.
For each language Parseh keeps a list of words, in order: **rank 1 is the word
whose meaning a reader misses most often**, rank 2 the next, and so on. The
model was asked about one word after another, from the top. The **rank
reached** is how far down it got.

{{< written-table "stand" >}}

- **The list is not every word of the language.** It holds only the words and expressions whose meaning is often missing: [how a word gets on it](#which-words).
- **Fewer entries than the rank.** The model was asked about every word down to that rank, in the list of the table. Where it had nothing to add, the checker threw its entry away, or the entry only repeated another of the same word, there is none.
- **Some words further down were asked about too.** Only a few, in the first trials of the method.
- **{{< written "again" >}} have two lists.** The table gives the **first**, the one their entries were written from. They were counted again since, with better rules{{< written "again-more" >}}. That made a **new list** for each, where some words near the top are still to be asked about. The figures of [What they explain](#explained) and of everything after it are the new list's, and so they differ from these.
- **Persian's rank was {{< written "fa" "rank-before" >}} before.** The level is the same. It was rank {{< written "fa" "rank-before" >}} in the list as it was counted before, and is rank {{< written "fa" "rank" >}} in the newest one, which is shorter.
- **Hindi has the shortest list.** It has few sentences to count: [why](#hindi).

## What they are, and whose work {#what-they-are}

The first model, Claude Sonnet, was shown a word, a few real sentences that use
it with their translations, and what the dictionaries already say. It wrote
the missing meaning, or said there was nothing to add. The second model, Claude
Opus, then judged each entry without being told who had written it. An entry
was kept only if all three were true:

1. it is right;
2. it adds a meaning the dictionaries lack;
3. it invents nothing.

Some entries were corrected by the checker and kept as corrected. No person has
checked them one by one. **They are not a published dictionary**, and Parseh
never shows one as if a dictionary had it.

## Where you see them {#where}

Everywhere, they stand apart under their own name, **Written entries (AI
model)**, or with the mark **AI**.

- **The Dictionary door.** A source of its own, after the dictionaries. [Its part of that page](dictionary-door.md#written-entries-ai-model) shows one.
- **The dictionary panel of a book or a video.** A block under the dictionary's. A compound verb or an expression is shown only when all its words are in the sentence.
- **The Vocabulary list.** A dimmed line marked **AI** under a word's meaning, with only what that line does not already say. It is never part of what you copy or send to a card.
- **The Words door.** Words and expressions the dictionary does not have at all get a place in a [practice pack](../words/practice-pack.md#written-entries), the set of words and sentences you practise a language with. The word's page says where they come from.
- **The glosses.** These are the meanings Parseh writes under each phrase of a text. See the next section.

With no dictionary installed, these languages still have the **dictionary**
switch, and its panel shows the written entries alone. A word with an ending
then finds nothing: it is the dictionary that leads from a form to its word.

## What they do for the glosses {#glosses}

When Parseh [glosses a text by itself](../books/glossing-with-parseh.md), it
takes each word's meaning from the dictionaries, and writes it under the
phrase you are reading: that is a **gloss**. In {{< written "in-use" >}}
it now reads the written entries as well{{< written "not-in-use-too" >}}, and they do two things:

- **They fill a hole.** A word no dictionary gives in English gets the entry's meaning.
- **They correct a wrong meaning.** If the dictionary's meaning does not fit the sentence and the entry's does, the entry's is put first. "Fits" is decided by a translation of that sentence, made by the translator on your computer: the meaning has to be in it.

If no translation agrees with the entry, the dictionary's meaning stays first
and the entry's comes after it. So without a translator installed the entries
correct nothing.

This was measured before it was turned on. The same sentences were glossed
without the entries and with them. Another AI model, which was not told which
was which, compared every phrase that had changed.

{{< written-table "use" >}}

- **Misleading notes.** The notes on a word that would have led you to a wrong meaning, counted before and after. "Worse" is milder: a phrase can be worse than it was and still not mislead.
- **What gets better.** Mostly the notes on single words. The line that gives the meaning of a whole phrase comes from the translation, and the entries seldom change it.
- **What the numbers do not say.** How often you will meet such a change. The samples are small. The Persian and Arabic sentences were drawn by chance; for the other languages only sentences with a word that has an entry were taken, because in the rest hardly anything changes.

## How the list is made {#list}

### The sentences {#sentences}

Parseh reads public collections of sentences that people translated into
English, and looks at every word of every pair.

{{< written-table "collections" >}}

Of the Catalan pairs, {{< written "ca" "pairs" >}} drawn by chance were read, and
not all. Arabic's {{< written "ar" "kept-out" >}} is not read: it is kept aside
to test Parseh with.

### Which words get on it {#which-words}

In each pair, a program works out which English word stands for which word of
the sentence. Then it asks the question a reader would ask: **does the dictionary
give this meaning?** If none of the word's meanings matches the English that
stands there, that is one **gap**.

A word gets on the list when:

- it has **at least {{< written "min-gaps" >}} gaps**; and
- at least **{{< written "min-share" >}} of every 100** of its uses are gaps.

So these are left out:

- **Words the dictionary explains.** Those with no gap at all, and those with fewer than {{< written "min-share" >}} gaps in 100 uses: there the dictionary is enough most of the time.
- **Words with one or two gaps.** So few may come from a free translation, or from a mistake of the program.
- **Names.** Those of people and places.
- **Grammar words.** "Of", "the", "not" and the like: Parseh explains them with its own tables.
- **Doubles.** A word written in two ways, such as a Chinese word in its two kinds of characters, is counted once.

**Expressions** are on the same list. "To be about to" is not the meaning of
any one of its words, so an expression that a dictionary names and does not
explain in English is counted like a word.

{{< details summary="How many words each rule left out, language by language" >}}
{{< written-table "left-out" >}}

These are the figures of the newest count of each language. The first column counts every word with at least one gap; the words without
any are not in this table. "Expressions and others added" are the expressions,
and a few words carried over from the first trials of the method.
{{< /details >}}

### What a rank is {#rank}

The list is ordered by the number of gaps: **rank 1 has the most**. It is not the
order of the commonest words. A very common word that the dictionary explains
well is not on the list at all. So a low rank means a word worth explaining
first.

### One word, from start to end {#example}

Catalan *ingrés* stands in {{< written-word "ca" "ingrés" "uses" >}} of the
sentences read. The dictionary says "entry" and "payment, wage".

> {{< written-word "ca" "ingrés" "example" >}}
> *{{< written-word "ca" "ingrés" "translation" >}}*

1. The English here is "revenue". The dictionary does not say it: one gap.
2. The same happens in {{< written-word "ca" "ingrés" "gaps" >}} of its {{< written-word "ca" "ingrés" "uses" >}} uses, which is {{< written-word "ca" "ingrés" "share" >}} in 100. Both rules are met, so it goes on the list.
3. Ordered by gaps, it comes at **rank {{< written-word "ca" "ingrés" "rank" >}}**.
4. The model wrote "{{< written-word "ca" "ingrés" "meanings" >}}", and the checker kept it.
5. Counted again with the entry, {{< written-word "ca" "ingrés" "explained" >}} of the {{< written-word "ca" "ingrés" "gaps" >}} gaps are explained.

Two more, to see the edges:

- ***llista*, "list".** It has {{< written-word "ca" "llista" "gaps" >}} gaps in {{< written-word "ca" "llista" "uses" >}} uses, {{< written-word "ca" "llista" "share" >}} in 100. It is only just on the list. The dictionary has "list", and not the list of best-selling records. Its entry says "{{< written-word "ca" "llista" "meanings" >}}".
- ***estar a punt*, an expression.** All of its {{< written-word "ca" "estar a punt" "uses" >}} uses are gaps, and it comes at rank {{< written-word "ca" "estar a punt" "rank" >}}. Its entry says "{{< written-word "ca" "estar a punt" "meanings" >}}".

### Why Hindi's list is short {#hindi}

Few Hindi sentences have a public translation: {{< written "hi" "pairs" >}}
pairs, against {{< written "fa" "pairs" >}} for Persian. A word has to be
missed {{< written "min-gaps" >}} times to be ranked, and in so few sentences
most words are not met {{< written "min-gaps" >}} times. So the list is
short: {{< written "hi" "first-listed" >}} words at the first count, and
{{< written "hi" "listed" >}} at the second, which no longer lists the words that
Parseh now finds in the dictionary. That does not mean Hindi has few words that need
explaining. A longer list needs more translated sentences.

## What they explain {#explained}

For this section and the next, **every language was counted again in the same
way**, on {{< written "ar" "counted" >}}, with better rules than some had at
first. So each has a **new list**, and the figures can be compared.

For {{< written "again" >}} the new list differs from the one they were written
from. Some of the words asked about are no longer on it, because Parseh now
finds their meaning in the dictionary: of the {{< written "ar" "entries" >}}
Arabic entries, {{< written "ar" "with-entry" >}} are for words still on the new
list. And it has some words, a few of them near the top, that the model has not
been asked about.

Two figures, which are not the same thing:

- **Covered.** The gaps of every word that has an entry. It is the most the entries *could* explain: a word may have an entry and still be used in another sense.
- **Explained.** The gaps where the English of that very sentence is one of the entry's meanings. This is the figure to go by.

{{< written-table "explain" >}}

All of it is about the words on the list. Persian, for example: in 1,000
sentences a reader meets {{< written "fa" "gaps" >}} gaps of such words, and the
entries explain {{< written "fa" "explained-per-1000" >}} of them, which is
{{< written "fa" "explained" >}}.

> **How far to trust "explained".** It only asks whether the English words
> match. It does not know whether the entry is right. It can **count a wrong
> entry** as explaining a sentence, when one of its words happens to stand
> there. It can also **miss a right one**: an entry that says "nevertheless"
> gets nothing for a sentence translated "even so". Whether the entries
> are right is not what it measures: that was the checker's work.

## What going on would add {#going-on}

Each word further down the list is missed less often than the one before, so
each new entry explains a little less. Parseh draws **the line** at a word
missed less than **once in {{< written "ruler-sentences" >}} sentences**. Above
it, a word is worth asking the model about. Below it, an entry costs the same
work and is seldom met: going on stops being worth it.

{{< written-table "again" >}}

The curves show the share of the gaps explained, as the model is asked about
more words of the new list, from the top. Where a curve climbs, asking is worth
it. Where it is flat, it is not. A dashed curve that jumps at its start shows
words near the top that are still to be asked about.

{{< written-chart >}}

### Still worth asking about {#above-the-line}

{{< written-table "above" >}}

Here new entries would do most. In the other languages no word above the line
is left.

### Below the line {#below-the-line}

{{< written-table "below" >}}

Compare the last columns of the two tables: each 100 words asked about here
would do much less than there. Where that number is smallest, there is least to
gain.

Persian shows it in practice, because it was taken far below its line by
choice. The {{< written "fa" "ruler-rank" >}} words above the line explain
{{< written "fa" "explained-to-ruler" >}} gaps in 1,000 sentences. Below it the model
was asked about {{< written "fa" "below-to-rank" >}} more, down to rank {{< written "fa" "rank" >}}, plus
{{< written "fa" "further" >}} words from further down. They are more than twice as many, and added
{{< written "fa" "explained-below-ruler" >}}. With the next {{< written "fa" "after" >}} you
would read about {{< written "fa" "after-every" >}} sentences before one of the new entries
helped you once.

These are forecasts. They suppose that the next words will go as the ones
before them did: the same part of the entries kept, and the same part of their
gaps explained.

## To make a list longer {#longer}

No button does it. The entries are written by an AI assistant that works on
Parseh's own files, for one language at a time, and they come to you with an
update of Parseh. The method, step by step, is in the repository:
`docs/written-database.md`.

After such an update the Dictionary door and the panels show the new entries
at once. A practice pack keeps what it was built with: on the page of the pair, in the
Words door, the pack's card offers **Rebuild**.

The licence of the entries, and the credit of each collection, are on
[Licences](../reference/licences.md).
