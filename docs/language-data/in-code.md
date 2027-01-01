# Language data still in the code

Not everything a language needs is in a file yet. Some small tables stand in the Python modules that use them: the
auxiliaries of French and Spanish, which languages put the verb last, the word for *or* in each gloss language. They are data
too, and a new language may need its row in some of them.

The table below is made by a program that reads the code: every table or list at the top level of a module that is keyed by
language, with the languages it names. Use it as a checklist when you add a language or look for why one is worse than
another. **A dot is not always a gap.** Many tables name only the languages that need something, and one that is not named
gets the general rule. Read the comment above the table in its module before adding to it.

Three things it does not show: a condition on one language written inside a function (`code == "fa"`), a table that is not at
the top level of its module, and what is in JavaScript.

## Where to look first for a new language

A language can be read, cut and looked up without any of these. They matter where Parseh writes the gloss itself, and in the
Words door:

- **As the text's language**: `lib/glossforms.py` (which languages compose a verb's English form, with their auxiliaries, negation and
  reflexives), `lib/glossphrase.py`, `lib/glossunits.py` (`RECIPES`: how a unit of several words is found), `lib/glossspan.py`
  (`NEG_WORDS`), `lib/glossorder.py` (what comes before and after the verb), `lib/tableheads.py`.
- **As the language a learner reads in**: `lib/glossline.py`, `lib/glossendings.py` (`NAMES`; a file is enough: [names of grammar](names.md)),
  and `lib/glossing.py`, whose tables of small words are written for English and Italian only.
- **In the Words door**: `lib/wordgen.py` (the keyboard, the spellings taken as right, the accents), `lib/wordpack.py` (articles, elision).
- **What is fetched**: `lib/getdict.py`, `lib/getfreq.py`, `lib/getnllb.py` and the pins, which have [a page](pins.md).

## Moving one into a file

A table becomes a file alone when three things are done: it moves under a key of the kind it belongs to (the glossing's into
[grammar tables](gloss.md) or [closed classes](forms.md)), the module reads it by the language's code and answers "nothing" where it is
absent, and the glossing's own tests give the same output before and after. That was not done in a0.8.7, because it would
have changed the engine on the eve of a release.

## The tables

<!-- languages:begin -->
185 tables in 44 modules.

| module | table | fa | ar | it | ja | fr | de | tr | en | hi | es | zh | ca |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `lib/alignerpins.py` | `_PRE` | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● |
| `lib/alignerpins.py` | `_ROWS` | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● |
| `lib/analysispins.py` | `UDPIPE_MODELS` | ● | ● | ● | · | ● | ● | ● | ● | ● | ● | · | ● |
| `lib/corpus.py` | `CUT_RULES_FOR` | · | · | · | ● | · | · | · | · | · | · | ● | · |
| `lib/decomposition.py` | `PREFERRED` | · | · | · | ● | · | · | · | · | · | · | ● | · |
| `lib/dictdoor.py` | `NEEDS_ANALYZER` | · | ● | · | · | · | · | · | · | · | · | · | · |
| `lib/getdict.py` | `DICT_RULES_FOR` | ● | · | · | ● | · | · | · | · | · | · | ● | · |
| `lib/getdict.py` | `MEASURED` | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● |
| `lib/getdict.py` | `_SCRIPT` | ● | ● | · | ● | · | · | · | · | ● | · | ● | · |
| `lib/getfreq.py` | `FILES` | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● |
| `lib/getfreq.py` | `CUT_APART` | · | · | · | ● | · | · | · | · | · | · | · | · |
| `lib/getmt.py` | `_SERVICE` | · | · | · | · | · | · | · | · | · | · | ● | · |
| `lib/getnllb.py` | `FLORES` | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● |
| `lib/glossagree.py` | `NEAR` | · | · | ● | · | · | · | · | ● | · | · | · | · |
| `lib/glossagree.py` | `LIGHT` | · | · | ● | · | · | · | · | ● | · | · | · | · |
| `lib/glossback.py` | `BACKWARDS` | ● | · | · | · | · | · | ● | · | · | ● | · | · |
| `lib/glossdefine.py` | `_UNSPACED` | · | · | · | ● | · | · | · | · | · | · | ● | · |
| `lib/glossdefine.py` | `_ARTICLE` | · | · | ● | · | ● | ● | · | ● | · | ● | · | ● |
| `lib/glossdefine.py` | `_SENTENCE` | · | · | · | · | · | · | · | ● | · | · | · | · |
| `lib/glossdefine.py` | `_GENERAL` | · | · | · | · | · | · | · | ● | · | · | · | · |
| `lib/glossendings.py` | `NAMES` | · | · | ● | · | · | · | · | ● | · | · | · | · |
| `lib/glossforms.py` | `BUILT` | ● | · | ● | · | ● | ● | ● | · | · | ● | · | ● |
| `lib/glossforms.py` | `INVARIANT` | · | · | · | · | · | · | · | · | · | · | ● | · |
| `lib/glossforms.py` | `EXPERIENCER_VERBS` | · | · | ● | · | ● | ● | · | · | · | ● | · | ● |
| `lib/glossforms.py` | `MODAL_PERFECT` | ● | · | ● | · | ● | ● | ● | · | · | ● | · | · |
| `lib/glossforms.py` | `_AUX` | · | · | ● | · | ● | ● | · | · | · | ● | · | ● |
| `lib/glossforms.py` | `_CAN` | · | · | ● | · | ● | ● | · | · | · | ● | · | ● |
| `lib/glossforms.py` | `_MUST` | · | · | ● | · | ● | ● | · | · | · | ● | · | ● |
| `lib/glossforms.py` | `_NEG` | · | · | ● | · | ● | ● | · | · | · | ● | · | ● |
| `lib/glossforms.py` | `_T` | · | · | ● | · | ● | ● | · | · | · | ● | · | ● |
| `lib/glossforms.py` | `_REFL` | · | · | ● | · | ● | · | · | · | · | ● | · | ● |
| `lib/glossforms.py` | `_JOIN` | · | · | ● | · | ● | ● | · | · | · | ● | · | ● |
| `lib/glossforms.py` | `_ASPECT_BLIND` | · | · | ● | · | ● | · | · | · | · | ● | · | ● |
| `lib/glossforms.py` | `_PROVERB` | · | · | · | · | ● | ● | · | · | · | ● | · | ● |
| `lib/glossforms.py` | `_YET` | · | · | · | · | ● | ● | · | · | · | ● | · | ● |
| `lib/glossforms.py` | `_LIGHT` | ● | · | · | · | ● | ● | ● | · | · | ● | · | ● |
| `lib/glossforms.py` | `_ART` | · | · | ● | · | ● | ● | · | · | · | ● | · | ● |
| `lib/glossforms.py` | `_CONTRACTED` | · | · | ● | · | ● | ● | · | · | · | ● | · | ● |
| `lib/glossforms.py` | `_POSS_ART` | · | · | ● | · | ● | ● | · | · | · | ● | · | ● |
| `lib/glossforms.py` | `_TRANSL_PREPS` | · | · | ● | · | ● | ● | · | · | · | ● | · | ● |
| `lib/glossforms.py` | `NOUN_TAKE` | ● | ● | ● | ● | ● | ● | ● | · | ● | ● | · | ● |
| `lib/glossforms.py` | `TAKE_ALWAYS` | · | ● | · | ● | · | · | · | · | ● | · | ● | · |
| `lib/glossforms.py` | `_PREP_OF` | · | · | ● | · | ● | ● | · | · | · | ● | · | ● |
| `lib/glossforms.py` | `_INDEF` | · | · | ● | · | ● | ● | · | · | · | ● | · | ● |
| `lib/glossforms.py` | `_ADJ_AGREE` | · | ● | ● | · | ● | ● | · | · | ● | ● | · | ● |
| `lib/glossforms.py` | `CASE_SAYS` | · | ● | · | ● | · | · | ● | · | ● | · | · | · |
| `lib/glossforms.py` | `_OBJECT_MARKER` | ● | · | · | · | · | · | · | · | · | · | · | · |
| `lib/glossforms.py` | `_ELIDED_FULL` | · | · | ● | · | ● | · | · | · | · | · | · | ● |
| `lib/glossforms.py` | `INFINITIVE` | ● | · | · | · | · | · | ● | · | · | · | · | · |
| `lib/glossforms.py` | `_EXIST` | ● | · | · | · | ● | ● | ● | · | · | ● | · | ● |
| `lib/glossforms.py` | `_EXIST_PAST` | · | · | ● | · | ● | · | · | · | · | ● | · | ● |
| `lib/glossforms.py` | `_EXIST_DEFAULT_PAST` | · | · | ● | · | ● | · | · | · | · | ● | · | ● |
| `lib/glossforms.py` | `APPLY` | ● | · | · | · | ● | ● | ● | · | · | ● | · | · |
| `lib/glossing.py` | `MARKERS` | ● | · | ● | · | · | · | ● | · | · | · | · | · |
| `lib/glossing.py` | `STOP` | · | · | ● | · | · | · | · | ● | · | · | · | · |
| `lib/glossing.py` | `VERB_LEADS` | · | · | ● | · | · | · | · | ● | · | · | · | · |
| `lib/glossing.py` | `LEADS` | · | · | ● | · | · | · | · | ● | · | · | · | · |
| `lib/glossing.py` | `LIVING_FORMS` | ● | · | · | · | · | · | · | · | · | · | · | · |
| `lib/glossing.py` | `SMOOTH_BY_SOURCE` | ● | · | · | · | · | · | · | · | · | · | · | · |
| `lib/glossing.py` | `CARRY_KEYS` | · | · | · | · | · | · | · | ● | · | · | · | · |
| `lib/glossing.py` | `GRAMMAR_CARRY` | · | · | · | · | · | · | · | ● | · | · | · | · |
| `lib/glossing.py` | `SMALL_WORDS` | · | · | ● | · | · | · | · | ● | · | · | · | · |
| `lib/glossing.py` | `SUB_WORDS` | · | · | ● | · | · | · | · | ● | · | · | · | · |
| `lib/glossing.py` | `POSSESSIVE_FORM` | · | · | · | · | · | · | · | ● | · | · | · | · |
| `lib/glossing.py` | `PARTICLES` | · | · | · | · | · | · | · | ● | · | · | · | · |
| `lib/glossing.py` | `PREPOSITIONS` | · | · | · | · | · | · | · | ● | · | · | · | · |
| `lib/glossing.py` | `OBJECT_FORM` | · | · | · | · | · | · | · | ● | · | · | · | · |
| `lib/glossing.py` | `REFLEXIVE` | · | · | · | · | · | · | · | ● | · | · | · | · |
| `lib/glossing.py` | `REFLEXIVE_LEMMA` | ● | · | · | · | · | · | · | · | · | · | · | · |
| `lib/glossing.py` | `GENITIVE_FIRST` | · | · | · | · | · | · | ● | · | · | · | · | · |
| `lib/glossing.py` | `DETERMINERS` | · | · | · | · | · | · | · | ● | · | · | · | · |
| `lib/glossing.py` | `ARTICLELESS` | ● | · | · | ● | · | · | ● | · | ● | · | ● | · |
| `lib/glossline.py` | `_SEP` | ● | ● | · | ● | · | · | · | · | ● | · | ● | · |
| `lib/glossline.py` | `_OR` | ● | ● | ● | · | ● | ● | ● | ● | ● | ● | · | ● |
| `lib/glossline.py` | `_OWN_NOT` | ● | ● | ● | ● | ● | ● | ● | · | ● | ● | ● | ● |
| `lib/glossline.py` | `_SYN_OF` | ● | ● | ● | · | ● | ● | ● | ● | · | ● | · | ● |
| `lib/glossmodel.py` | `UNSPACED` | · | · | · | ● | · | · | · | · | · | · | ● | · |
| `lib/glossmodel.py` | `DIVIDE_MEANINGS` | · | · | · | · | · | · | · | ● | · | · | · | · |
| `lib/glossmodelearn.py` | `STOP` | · | · | ● | · | · | · | · | ● | · | · | · | · |
| `lib/glossmodelwrite.py` | `LANGUAGE_NAMES` | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● |
| `lib/glossmodelwrite.py` | `SMALL` | ● | ● | ● | · | ● | ● | ● | ● | ● | ● | · | ● |
| `lib/glossmodelwrite.py` | `NO_SMOOTHING` | · | · | · | ● | · | · | · | · | · | · | ● | · |
| `lib/glossmodelwrite.py` | `WRITE_LETTERS` | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● |
| `lib/glossmodelwrite.py` | `WRITE_INNER` | ● | · | · | · | · | · | · | · | · | · | · | · |
| `lib/glossmodelwrite.py` | `WRITE_FAITHFUL` | · | · | · | · | · | · | · | ● | · | · | · | · |
| `lib/glossmodelwrite.py` | `WRITE_EXAMPLE` | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● |
| `lib/glossmodelwrite.py` | `WRITE_EXAMPLE_FAITHFUL` | · | · | · | · | · | · | · | ● | · | · | · | · |
| `lib/glossmodelwrite.py` | `_IT_NAMES` | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● |
| `lib/glossmodelwrite.py` | `DIVIDE_EXAMPLE` | · | · | ● | · | · | · | · | ● | · | · | · | · |
| `lib/glossorder.py` | `BEFORE_VERB` | · | · | ● | · | · | · | · | ● | · | · | · | · |
| `lib/glossorder.py` | `REWORD` | · | · | · | · | · | · | · | ● | · | · | · | · |
| `lib/glossorder.py` | `CASE_AFTER` | · | · | · | ● | · | · | ● | · | ● | · | · | · |
| `lib/glossorder.py` | `CLITIC_FIRST` | · | · | ● | · | ● | · | · | · | · | ● | · | ● |
| `lib/glossorder.py` | `GEN_FIRST` | · | · | · | ● | · | · | ● | · | ● | · | · | · |
| `lib/glossorder.py` | `NEG_BEFORE_VERB` | · | · | · | · | · | · | · | · | ● | · | · | · |
| `lib/glossorder.py` | `PARTICIPLE_FIRST` | · | · | · | ● | · | · | ● | · | ● | · | · | · |
| `lib/glossorder.py` | `VERB_LAST` | · | · | · | · | · | ● | · | · | · | · | · | · |
| `lib/glossorder.py` | `POSTPOSITION_UNREAD` | · | · | · | ● | · | · | · | · | · | · | · | · |
| `lib/glossorder.py` | `GLOSS_VERB_FINAL` | ● | · | · | ● | · | · | ● | · | ● | · | · | · |
| `lib/glossorder.py` | `GLOSS_EZAFE_LANGS` | ● | · | · | · | · | · | · | · | · | · | · | · |
| `lib/glossown.py` | `AGREE_COVER` | · | · | · | · | · | · | · | ● | · | · | · | · |
| `lib/glossown.py` | `OWN_TEXT_CODES` | · | · | · | · | · | · | · | ● | · | · | · | · |
| `lib/glossphrase.py` | `AUX` | ● | · | ● | · | · | · | ● | · | ● | · | · | · |
| `lib/glossphrase.py` | `COPULA` | ● | · | ● | · | · | · | ● | · | ● | · | · | · |
| `lib/glossphrase.py` | `HAVE` | · | · | ● | · | · | · | · | · | · | · | · | · |
| `lib/glossphrase.py` | `MODALS` | ● | · | ● | · | · | · | ● | · | · | · | · | · |
| `lib/glossphrase.py` | `AUX_FORMS` | · | · | ● | · | · | · | · | · | · | · | · | · |
| `lib/glossphrase.py` | `PROGRESSIVE` | ● | · | · | · | · | · | · | · | · | · | · | · |
| `lib/glossphrase.py` | `PROGRESSIVE_AFTER` | · | · | · | · | · | · | · | · | ● | · | · | · |
| `lib/glossphrase.py` | `NEG_BEFORE` | · | · | ● | · | ● | · | · | · | · | ● | · | ● |
| `lib/glossphrase.py` | `NEG_AFTER` | · | · | · | · | ● | · | · | · | · | · | · | · |
| `lib/glossphrase.py` | `NEVER_AFTER` | · | · | ● | · | ● | · | · | · | · | ● | · | ● |
| `lib/glossphrase.py` | `GO_PAST` | · | · | · | · | · | · | · | · | · | · | · | ● |
| `lib/glossphrase.py` | `PERFECT_AUX` | · | · | · | · | ● | · | · | · | · | ● | · | ● |
| `lib/glossphrase.py` | `POSTPOSITIONAL` | · | · | · | · | · | · | · | · | ● | · | · | · |
| `lib/glossphrase.py` | `VERB_FINAL` | ● | · | · | ● | · | · | ● | · | ● | · | · | · |
| `lib/glossphrase.py` | `GRAMMAR` | ● | · | ● | · | ● | · | ● | · | ● | · | · | · |
| `lib/glossphrase.py` | `_ART_SAYS` | · | · | · | · | ● | ● | · | · | · | ● | · | ● |
| `lib/glossphrase.py` | `_FEMININE_END` | · | · | · | · | ● | ● | · | · | · | · | · | · |
| `lib/glossphrase.py` | `_DETS` | · | ● | · | · | ● | · | · | · | · | ● | · | ● |
| `lib/glossphrase.py` | `_CONJ` | · | · | · | · | ● | ● | · | · | · | ● | · | ● |
| `lib/glossphrase.py` | `_THERE` | ● | ● | · | ● | · | · | ● | · | ● | · | ● | · |
| `lib/glossphrase.py` | `_REFLEX` | ● | ● | · | ● | ● | ● | ● | · | ● | ● | ● | ● |
| `lib/glossphrase.py` | `_DET_GLOSSES` | · | ● | · | · | ● | ● | · | · | · | ● | · | ● |
| `lib/glossphrase.py` | `SUBJECTS` | · | · | ● | · | · | · | · | · | · | · | · | · |
| `lib/glossphrase.py` | `NOT` | · | · | ● | · | · | · | · | · | · | · | · | · |
| `lib/glosssound.py` | `_IPA` | ● | ● | · | · | · | · | · | · | · | · | · | · |
| `lib/glosssound.py` | `_DIACRITISER_CODES` | · | ● | · | · | · | · | · | · | · | · | · | · |
| `lib/glossspan.py` | `_SMALL_PREP` | · | · | ● | · | · | · | · | ● | · | · | · | · |
| `lib/glossspan.py` | `NEG_WORDS` | ● | ● | ● | · | ● | ● | ● | ● | ● | ● | · | ● |
| `lib/glossspan.py` | `NEG_IN_VERB` | ● | · | · | ● | · | · | ● | · | ● | · | · | · |
| `lib/glossspan.py` | `VERB_PIECES` | · | · | ● | · | · | ● | · | ● | · | · | · | · |
| `lib/glossspan.py` | `LEAD_CONJ` | · | · | ● | · | ● | ● | ● | ● | · | ● | · | · |
| `lib/glossspan.py` | `JUDGE_PARTICLES` | · | · | · | · | · | · | · | ● | · | · | · | · |
| `lib/glossspan.py` | `JUDGE_PRONOUN` | · | · | · | · | · | · | · | ● | · | · | · | · |
| `lib/glossspan.py` | `JUDGE_AGREE` | · | · | · | · | · | · | · | ● | · | · | · | · |
| `lib/glossspan.py` | `JUDGE_AUX` | · | · | · | · | · | · | · | ● | · | · | · | · |
| `lib/glossspan.py` | `JUDGE_ARTICLES` | · | · | · | · | · | · | · | ● | · | · | · | · |
| `lib/glossspan.py` | `JUDGE_SUBJECTS` | · | · | · | · | · | · | · | ● | · | · | · | · |
| `lib/glossspan.py` | `KEEP` | · | · | ● | · | · | · | · | ● | · | · | · | · |
| `lib/glossunits.py` | `RECIPES` | ● | ● | ● | · | ● | ● | ● | ● | ● | ● | · | ● |
| `lib/glossunits.py` | `BOOK_NAME_SIGNS` | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● |
| `lib/glossunits.py` | `CLAUSE_OPENERS` | ● | ● | ● | · | ● | ● | ● | ● | ● | ● | ● | ● |
| `lib/glossuses.py` | `LIGHT` | ● | ● | · | ● | ● | ● | ● | · | ● | ● | ● | ● |
| `lib/langfeatures.py` | `_FROZEN_JS` | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | · |
| `lib/lookupunits.py` | `LEMMA_FIRST` | ● | · | · | · | ● | · | · | ● | ● | ● | ● | ● |
| `lib/lookupunits.py` | `SURFACE` | ● | · | · | · | · | · | · | · | · | · | · | · |
| `lib/outside/commonvoice.py` | `FILES` | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● |
| `lib/outside/covost.py` | `LANGS` | ● | ● | · | · | · | · | · | · | · | · | · | ● |
| `lib/outside/globalvoices.py` | `OPUS_CODE` | · | · | · | ● | · | · | · | · | · | · | ● | · |
| `lib/outside/mizan.py` | `MEMBERS` | ● | · | · | · | · | · | · | ● | · | · | · | · |
| `lib/outside/storyweaver.py` | `LANGS` | · | · | · | · | · | · | · | · | ● | · | · | · |
| `lib/owndict.py` | `_BILINGUAL_OWN` | · | · | · | · | · | · | · | ● | · | · | · | · |
| `lib/owndict.py` | `_KAIKKI_READING` | · | · | · | ● | · | · | · | · | · | · | ● | · |
| `lib/owndict.py` | `_KAIKKI_ENTRY_FORMS` | · | · | · | ● | · | · | · | · | · | · | · | · |
| `lib/owndict.py` | `_SYN_OF` | · | · | · | · | · | · | ● | · | · | · | · | · |
| `lib/owndict.py` | `_FORM_GLOSS` | · | · | ● | · | · | · | · | · | · | · | · | · |
| `lib/owndict.py` | `_LIGHT` | · | · | · | · | · | · | ● | · | · | · | · | · |
| `lib/scriptguess.py` | `_ONLY` | ● | ● | · | · | · | · | · | · | · | · | · | · |
| `lib/scriptguess.py` | `_WORDS` | · | · | ● | · | ● | ● | ● | ● | · | ● | · | ● |
| `lib/segmenter.py` | `BACKENDS` | · | · | · | ● | · | · | · | · | · | · | ● | · |
| `lib/segmenter.py` | `MODELS` | · | · | · | · | · | · | · | · | · | · | ● | · |
| `lib/tableheads.py` | `READ` | ● | ● | · | · | ● | · | ● | · | ● | · | · | ● |
| `lib/tableheads.py` | `SKIP_FIRST` | ● | ● | ● | · | ● | ● | ● | · | ● | ● | · | ● |
| `lib/texts.py` | `_LATIN_WORDS` | · | · | ● | · | ● | ● | ● | ● | · | ● | · | ● |
| `lib/texts.py` | `_LATIN_LETTERS` | · | · | ● | · | ● | ● | ● | · | · | ● | · | ● |
| `lib/translit.py` | `RESPELL` | · | · | · | · | ● | · | · | · | · | · | · | · |
| `lib/wavealign_lab.py` | `_LATIN_EXTRA` | · | · | ● | · | ● | ● | ● | · | · | ● | · | · |
| `lib/wavealign_lab.py` | `_SEC_PER_UNIT` | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | · |
| `lib/wavealign_lab.py` | `_PUNCT` | ● | ● | · | ● | · | · | · | · | ● | · | ● | · |
| `lib/wavealign_lab.py` | `_SPACELESS` | · | · | · | ● | · | · | · | · | · | · | ● | · |
| `lib/wordgen.py` | `KEYBOARD` | ● | ● | · | · | ● | ● | · | · | · | · | · | · |
| `lib/wordgen.py` | `SPELLING` | ● | ● | · | · | · | · | ● | · | ● | · | · | · |
| `lib/wordgen.py` | `ACCENTED` | · | · | ● | · | ● | ● | ● | ● | · | ● | · | ● |
| `lib/wordgen.py` | `CAPITAL_NOUNS` | · | · | · | · | · | ● | · | · | · | · | · | · |
| `lib/wordnames.py` | `LETTERS` | ● | ● | · | · | · | · | · | · | · | · | · | · |
| `lib/wordnames.py` | `CLASS` | ● | ● | · | · | · | · | · | · | · | · | · | · |
| `lib/wordnames.py` | `_LATIN_P` | ● | ● | · | · | · | · | · | · | · | · | · | · |
| `lib/wordnames.py` | `VOWELS` | ● | ● | · | · | · | · | · | · | · | · | · | · |
| `lib/wordpack.py` | `_PICT_ARTICLES` | · | · | ● | · | ● | ● | · | ● | · | ● | · | ● |
| `lib/wordpack.py` | `_ELIDING` | · | · | ● | · | ● | · | · | · | · | · | · | ● |
| `lib/wordpack.py` | `_ARTICLED` | · | · | ● | · | ● | ● | · | · | · | ● | · | ● |
| `lib/wordpack.py` | `_CHARACTER_WORDS` | · | · | · | · | · | · | · | · | · | · | ● | · |
| `lib/wordpack.py` | `_GLUE` | ● | · | ● | ● | · | ● | · | ● | · | · | · | · |
| `lib/wordsound.py` | `BY_ORDER` | · | ● | · | · | · | · | · | · | · | · | · | · |
<!-- languages:end -->
