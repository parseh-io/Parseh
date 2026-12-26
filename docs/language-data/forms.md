# Closed classes for composing English forms

When an English text is glossed for a learner whose language is, say, Persian, Parseh writes the gloss's verbs in their
right form. Most of that is rules. A few rules hold only for a short, closed list of words, and those lists are kept
here. For *I remember*, Persian does not say the verb in the first person: it says یادم می‌آید, "to my memory it comes".
The list in `fa.forms.json` says which Persian verbs behave so, and the learner reads یادم می‌آید and not یاد می‌آیم.

The title is a little narrow: two of the three files list words of the *learner's* language (Persian, German); one lists
English words, and helps to read the English text.

## 1. What it is, and who reads it

`lib/glossforms.py`, `_class`, opens `lib/lang/<code>.forms.json` and returns the members of one named class. It is called
three times, when the module is loaded, and the answers are kept in three constants:

| constant | file and class | used in | what it does |
|---|---|---|---|
| `FA_EXPERIENCER` | `fa.forms.json`, `experiencer_clitic` | `finite` | the person goes as a clitic on the first word, the verb stays in the third person singular |
| `EN_PAST_IS_BASE` | `en.forms.json`, `past_is_base` | `_en_verb_lemma` | *lay* with no object is read as the past of *lie* |
| `DE_BARE_INFINITIVE` | `de.forms.json`, `bare_infinitive` | `apply_forms` | no "zu" is written for English "to" after *wollen*, *lassen*, *sehen* |

Nothing else reads the files. All of it runs only when **English is the text** and the glosses are in another language.
`lib/glossing.py` calls `glossforms.apply` there, while its switch `FORMS_SEAM` is on (it is). `glossforms.APPLY` names the
learner's languages it changes: Turkish, Persian, Spanish, German and French.

**A language without the file, or without a class in it,** gets an empty class: the rule never fires, and the verb is
formed as any other. Nothing is said.

**Varieties** have no part in it: the three calls name `fa`, `en` and `de`, and no variety falls back on anything.

**When a change takes effect.** After a restart. No stamp covers the files. A gloss already written stays until it is asked
for again.

## 2. The form, field by field

The top level holds one key per class.

| key | file | members | what the code does with it |
|---|---|---|---|
| `experiencer_clitic` | `fa.forms.json` | a list of verbs in the infinitive, noun or adjective first (یاد آمدن) | a set; the verb's lemma must be written the same, vowel marks aside |
| `past_is_base` | `en.forms.json` | an object, `{word: the other verb}` | the word is taken as the other verb's past when it is written exactly so, is finite, is active and has no object |
| `bare_infinitive` | `de.forms.json` | a list of infinitives | a set; the "zu" goes when the infinitive hangs directly (`xcomp`) on one of these |

Inside a class only `members` is read. The keys that begin with an underscore are notes for people and are never read:
`_why`, and in a class `_pattern` (the rule in words), `_filled` or `_derived` (where the members come from). Write them
all the same: they are the only record beside this page.

The whole of the English class, but for its notes:

```json
{"past_is_base": {"members": {"bit": "bite", "drove": "drive", "fell": "fall", "felt": "feel", "lay": "lie",
  "lit": "light", "mislay": "mislie", "overbore": "overbear", "rose": "rise", "shore": "shear", "shot": "shoot",
  "spoke": "speak", "wound": "wind"}}}
```

## 3. How each file was made, and where it stopped

All three were made for a0.8.7 by an AI model working as the lane of the composed forms. None was read by a blind reader.

| file | members | when | source | evidence | stopped |
|---|---|---|---|---|---|
| `fa.forms.json` | 23 | 2026-12-24, c70eafb1 | the model's memory of the grammars (Lazard; Mahootian), not opened | weak, see below | the count on fresh sentences was put off and never made |
| `en.forms.json` | 13 | 2026-12-24, c70eafb1 | the English dictionary's table of forms and its sense tags | 44 of 44 uses right on three novels, by the maker's own look | the rule's own limit: only pairs an object decides |
| `de.forms.json` | 17 | 2026-12-25, 5db48ed0 | the model's memory of the grammars (Duden; Helbig and Buscha), not opened | none: a measure was begun and stopped | not recorded why |

**Persian.** On the second draw of 150 chunks the class fired once, on the sentence that had asked for it. That is no
proof. Seven of the 23 are not headwords of the Persian dictionary, so it seems they can hardly be chosen at all. One member is
a known risk: خوش آمدن is also "welcome".

**English.** The dictionary has 137 pairs where one verb's past is written like another verb. 14 were kept: those where
every current sense of the first verb needs an object and some current sense of the other does not. A dialect pair (*lay*
and *lig*) was then dropped, which leaves 13. The other 123 are out because an object does not decide them: *found* and
*find*, *saw* and *see*. On three English novels the words were met 472 times and the rule fired 44: *lay* 25, *fell* 6,
*felt*, *rose* and *bit* 4 each, *spoke* 1. It missed 10 of 54 it should have caught, through the parse. The script
that derived the class is not in the repository; the note in the file names it, but it is not there to run.

**German.** The modal verbs, *werden*, *lassen*, the verbs of perception, *gehen, kommen, fahren* and *bleiben*. *Helfen,
lehren, lernen* and *brauchen* were left out on purpose: they take the infinitive with or without "zu".

## 4. Making one for a new language

**You may well need none.** These files hold exceptions, found when a composed gloss was wrong. Do not write one to
have it. Three things must be true first: the language has rules in `lib/glossforms.py` (`BUILT`) and is in `APPLY`;
glossing English into it shows the same fault more than once; and the fault follows a closed list of words.

1. **Write the failing sentence as a test** in `tests/test_glossforms.py`.
2. **Write the file**, with one class: `_pattern` (the rule in one or two sentences, with examples), `_filled` (from what),
   and `members`. Fill it from a grammar or a dictionary, whole, not from the sentences that failed.
3. **Write the code** that asks for it: today a file alone does nothing (see "Not yet a file alone").
4. **Test.** `python3 -m unittest tests.test_glossforms`. The three classes are held by
   `test_remember_person_on_the_first_piece`, `test_lay_with_no_object_is_lie` and
   `test_no_zu_after_a_bare_infinitive_verb`.
5. **Look at it.** Restart Parseh, open an English book glossed in the language, gloss a chapter that holds such a verb,
   and read the meaning line.

*Another type of language.* For a language that **does not inflect** (Chinese) the first class means nothing, but one of
the third kind (a word English says and the language does not) may. For a language written **without spaces**, or **right
to left**, nothing in the file differs; the code that splits a form at a space, as Persian's does, would.

## 5. Enlarging one language's file

**What is missing** shows as a wrong form in the meaning line of an English book. First see whether the word belongs to the
class by its `_pattern`; if it does, add the class's other missing members too, from a grammar.

**What to measure.** Two things, on English text the class was not built on. How often it fires, and how often rightly:
every firing read. Then the lines that differ with the class as it was and as it is, given to two readers who do not
know which is which. Better must be at least twice worse, and wrong must not rise. `glossforms.STATS` counts the
firings of the English and the German class; Persian's are not counted apart.

**Tests:** `tests/test_glossforms.py`, then `tests/test_glossing.py`.

### What is left, language by language

- **Persian:** the count on fresh sentences. خوش آمدن as "welcome". The seven members with no headword. Beside the class: a
  verb after خواستن still comes as the infinitive (می‌خواهم دیدن), where the subjunctive is right.
- **German:** the class was never measured.
- **English:** the 123 pairs left out need another rule than the object. *'s* as "is" or "has" is not built.
- **Spanish, French, Turkish, Catalan, Italian:** no class was found to be needed, or none is recorded.

## Not yet a file alone

A new language's file is not read until code asks for it by name. In `lib/glossforms.py`:

- `FA_EXPERIENCER`, `EN_PAST_IS_BASE` and `DE_BARE_INFINITIVE`: each names its language. *Smallest change:* call
  `_class(code, "…")` where the rule runs, with the language in hand, and keep the answers in a dictionary.
- `finite`: the rule for the first class stands behind `if code == "fa"`, and writes the clitic with `_fa_clitic`. *Smallest
  change:* drop the test for the language; the clitic stays code, one function per language.
- `apply_forms`: the rule for the third class stands in a part for German alone and looks for the word "zu". *Smallest
  change:* let the class hold the marker beside its members.
- `BUILT` and `APPLY`: a language must be in both, and `BUILT` needs its rules of conjugation, which are code.
- `EXPERIENCER_VERBS`: the verbs of Italian, Spanish, Catalan, French and German whose English subject is the one who feels
  (*mi piace*, I like). It is the same kind of list as `experiencer_clitic`, and is still in code. *Smallest change:* move
  each language's list into its file, as a class of its own.

The English class needs nothing more: English is one language, and a new pair adds nothing to it.

## 6. Which languages have it

Three languages have a file: Persian and German as the learner's language, English as the text. The others have none
because no such class was called for; whether they need one was not looked into. A missing file is no fault by itself.

<!-- languages:begin -->
| language | key | has |
|---|---|---|
| Persian | `fa` | `lib/lang/fa.forms.json` |
| Arabic | `ar` | — |
| Italian | `it` | — |
| Japanese | `ja` | — |
| French | `fr` | — |
| German | `de` | `lib/lang/de.forms.json` |
| Turkish | `tr` | — |
| English | `en` | `lib/lang/en.forms.json` |
| Hindi | `hi` | — |
| Spanish | `es` | — |
| Chinese | `zh` | — |
| Catalan | `ca` | — |

Without one: `ar`, `it`, `ja`, `fr`, `tr`, `hi`, `es`, `zh`, `ca`.
<!-- languages:end -->
