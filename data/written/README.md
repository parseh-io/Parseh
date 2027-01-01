# Written entries

`<code>-<gloss>.written.tsv` (today `<code>-en`: Arabic, Persian, Hindi, Japanese, Turkish, Chinese): for each language, meanings in the gloss language that a model wrote, and a second model
checked, for words and phrases whose meaning in real sentences the dictionaries on the computer do not
give. Parseh shows them as a source of their own, *Written entries (AI model)*, credited as an AI model's
and never as a dictionary's (`source.json`, `lib/writtensource.py`): in the Dictionary door, the readers'
dictionary panel and Vocabulary list, and in the Words door for words and expressions its dictionary does not
have (its meanings for words the dictionary has are built and off). Its glossing reads them only while
`written.WRITTEN_ENTRIES` (`lib/written.py`) is on, and it is off. How they were made, where they are shown, and
how one language is enlarged: `docs/written-database.md` in the repository.

Columns: head · kind · parts · pos · form_of · meanings · when · own_sense · proof · tag · teach ·
example · rank · batch. `rank` is the head's place in the count it was drawn from; `batch` is its band.

## Licence

The entries are Parseh's own work and are under **two licences, whichever suits you**: GPL-3.0-or-later, as the rest of
Parseh, and [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) (the owner, 2027-01-01), so that they can go
into a ready-made practice pack beside Wiktionary's. Whoever passes them on says that an AI model wrote them. The
sentences the entries quote are not Parseh's: each is under its collection's own licence, below.

## What they were written from

The sentences shown to the writers, and counted to choose the heads, are pairs of human translations
from these collections. Each entry's `example` quotes one of them whole, with its id
(`<collection>:<table>:<row>`), under that collection's licence.

| collection | licence | languages |
|---|---|---|
| CoVoST 2 (Common Voice translations) | CC0 | Persian, Arabic, Catalan |
| Mizan | CC BY 4.0 | Persian |
| Tatoeba (tatoeba.org) | CC BY 2.0 FR | all |
| Global Voices | CC BY 3.0 | all but Arabic |
| African Storybook | CC BY 3.0 | all |
| StoryWeaver | CC BY 4.0 | Hindi |

The dictionaries the writers were shown are those Parseh fetches in Settings: Wiktionary through
kaikki.org (CC BY-SA 4.0), and for Turkish also KeNet. An entry was kept only where the checker
found that it adds a meaning those dictionaries lack.

Credit: sentences from Tatoeba (tatoeba.org), Mizan, Global Voices, African Storybook, StoryWeaver and
CoVoST 2, under the licences above.
