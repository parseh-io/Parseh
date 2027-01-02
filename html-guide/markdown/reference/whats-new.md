---
title: What changed, version by version
linkTitle: What’s new
weight: 7
description: Every version of Parseh, newest first, and what each one brought — a line or two on each thing, and where it is explained in full.
---

Every version of Parseh, the newest first, with the day it was released —
the one still being made says *not yet released* — and under it what it
brought: a line or two on each thing, and a link to the page that explains
it in full. The version you are running is written at the foot of the
[hub](../getting-started/the-hub.md#the-foot). `CHANGELOG.md`, at the top
of Parseh's folder, lists the same versions in fewer words, change by
change. A new version comes in from **Settings → Updating Parseh**
([Updating Parseh](../getting-started/updating.md)), which compiles this
guide and rebuilds the readers by itself.

## a0.8.11 — not yet released

- **Written entries (AI model), for more words and two more languages.** For words the dictionaries lack, an AI model writes an entry and a second one checks it. Persian has 7,126 of them (2,574 before), Japanese 653 (355 before), and Chinese (729) and Catalan (1,042) have their first. They now also correct a wrong meaning of the dictionary in the glosses, in all seven languages that have them. A new page says how the words were ranked, how far down each language goes, how much that explains, and what going on would add: [Written entries](../lookup-and-languages/written-entries.md).
- **Words: a backup, and an export for other people.** The backup holds everything you did, how well you know each word included. The export holds what you choose to give away, your sentences, sets, added words and corrected meanings, and nothing of how you study. Both work between a computer and another device. [Backing up and exporting your Words](../words/backup-and-export.md). The backup of everything now has Words, Texts and the rest in it too: [Backups at a glance](../getting-started/backups.md#everything-for-a-new-computer).
- **Words: your books and videos join a deck by themselves.** A deck is now a practice pack with your books and videos beside it, one part for each. Gloss a book, change a meaning, add or remove a title, and the deck follows by itself: the pack is not built again. This also works in the app, and with a pack that another computer built. A deck you already have changes over by itself. The card shows the words of each title that the deck does not have, and each can be added with a button. [Your books and videos in the deck](../words/practice-pack.md#choosing-your-books-and-videos).
- **Words: what a deck needs, on one card.** Every part that is missing has its button, and **Get everything and build** gets them all and builds; the word analyzer and the sentence model stay a choice of yours. Once a pack was built on a computer, the card says how long the next build takes there. [What this deck needs](../words/practice-pack.md#what-this-deck-needs).
- **Words: the doubtful meanings reviewed.** The meanings a deck is least sure of can go to an AI assistant of yours. Its corrections are kept when the pack is built again. [Having the meanings reviewed](../words/practice-pack.md#meanings-reviewed).
- **Words: better first meanings.** The meaning shown with a word is one its sentences use: Arabic رجل is "man", not "to go on foot". Chinese and Japanese sentences are cut into real words, and phrases such as 没有人 "nobody" are words of a deck. Build the pack again to have this; Chinese and Japanese sentences already here can be cut again with no download. [When the pack is out of date](../words/practice-pack.md#when-the-pack-is-out-of-date).
- **How a word is read in its sentence.** In a book, a video, a text or Words, a tapped word shows the sound it has in that sentence, and says when that is only the most likely one, or a guess. English is given in the phonetic alphabet; the other languages in Latin letters have no such line. [The panel](../books/unglossed.md#the-panel).
- **Texts.** A word you tap can go to your words, a part of a text can go to the review, and, in the app, a text shared from another app is read there. [Texts](../texts/_index.md).
- **Glosses.** A Chinese word of one character, a preposition of several words, and a Persian future, passive or "not" get the right meaning more often. A phrase ends inside an expression, a name or an abbreviation far less often. What was glossed before stays as it is, with your corrections. [Glossing with Parseh itself](../books/glossing-with-parseh.md).
- **In the app and on a phone.** Held sideways, no text lies under the camera's notch. The guide's top buttons can be pressed. A long shelf does not move under your finger as it opens. After you load a backup of everything, every book opens: the device makes the readers that are missing. A book without its reader opens in seconds also when the paired computer is off. With large letters, a gloss cloud stays above Android's bar when the device is held sideways. If the app ever says that Parseh could not start, one touch now really tries again; if the screen comes back, install the newest version over the app, and do not clear its data.
- **For whoever makes ready-made practice packs.** One command builds a pair on a computer, tries it and publishes it. Parseh itself does not offer these packs yet: the next version will. [Making the ready-made packs](../words/ready-made-packs.md).

## a0.8.10 — 1 January 2027

- **Glossing by Parseh: both translators, and it says so.** quickmt and NLLB-200 are not one or the other: Parseh's glossing reads each sentence with both, and each checks the other. **Settings → Reading help** now says it above their rows, names the one that is missing, and **Get everything** gets both. What you choose there is only whose translation is shown to you, and its button says that: **Show this one**. [The translators](../lookup-and-languages/reading-help.md#the-translators).
- **Better glosses with one translator.** With only one of the two installed, Parseh went back to taking each meaning from the dictionaries, word by word. Now one is enough for it to read the whole sentence. What was glossed before stays as it is: **gloss a stretch** with **re-gloss** ticked does it again. [Glossing with Parseh itself](../books/glossing-with-parseh.md).
- **The dictionary in the language's own words, used.** A word that only that dictionary explains, such as پشت‌صحنه, had no meaning for the glossing. Its explanation is now translated: it gives the word's meaning, and shows which words of the translation are that word's.
- **No word left out in silence.** When a sentence's translation is divided among its chunks, a chunk could lose its *not*, or its only word. Parseh now sees it and takes that chunk's own words instead. Where a meaning is put together word by word and nothing explains one of the words, its place is shown as **[…]**.
- **Phrases cut in the right place.** A chunk no longer ends in the middle of a preposition of several words: قبل از ضبط stays whole, as do *à cause de la pluie* and *in spite of the rain*. This is for what is cut from now on.

## a0.8.9 — 31 December 2026

- **Mostly for whoever wants to work on Parseh.** The check of the whole code can be
  made from a copy of the repository on any computer: it no longer needs anything that was only on the author's.
  `docs/releasing.md` and `tests/README.md`, in the repository, say how.
- **The app, when Android closes Parseh during a build.** The build of a book's reader now ends with it, and Parseh makes
  the reader again at its next start, also after an edit. The build used to go on by itself, beside the new one. This needs the
  app's build 14.

## a0.8.8 — 31 December 2026

- **You choose which computer does the heavy work.** Glossing, transcribing, building, estimating and aligning can run on this computer or on a paired one, and the page lists them before you press, with what each has and how long a gloss takes there where that was measured. It says where the work is while it runs, and afterwards which computer made a gloss or a transcript. Nothing changes by itself: a computer that does not answer is said, and you choose again. Until now a job left only a computer that could not do it. [Where it runs](../getting-started/several-computers.md#where-it-runs).
- **The writing model installs whole, in one press.** Its step in **Settings → Reading help** and its card in **Settings → Models** say the two things it is made of, the model and the program it runs in, which are here and how big they are. One press installs what is missing, and a line says how far it is. On most computers the program comes ready-made, so no compiler is needed. [What gets installed](../lookup-and-languages/models.md#what-gets-installed).
- **An assistant's review, as far as you choose.** **Have an AI assistant review the glosses…** now asks how much the assistant reads: only what Parseh doubted, also what looks odd, or everything. Each choice says how many passages it would send and about how many tokens that costs. The button is on the Dictionary page too, for an entry Parseh glossed. [A review of Parseh's glosses](../studio/skills.md#a-review-of-parsehs-glosses).
- **A dictionary in the language's own words keeps its words.** A sense of the Persian, Arabic, Hindi or Catalan Wiktionary lost the words its page writes as links and labels, so a line could end in «و ، .». The words and the labels are kept now. A dictionary built before says *Built by an older Parseh* in **Settings → Reading help**: press **Rebuild** there. [The dictionary in the language's own words](../lookup-and-languages/dictionaries.md#the-dictionary-in-the-languages-own-words).
- **The Dictionary acts on the word's own language.** **Translate** and **Gloss with Parseh** are offered for what is written in the language of the word you looked up, and no longer for an English definition of it. [The Dictionary door](../lookup-and-languages/dictionary-door.md).
- **Two computers that sync.** Of two edits of the same thing, the one made last stays, also when Parseh hears of the other one later. A glossing, an alignment or a review lent to another computer says so when an edit made meanwhile won, and what to do again; it used to say done. A sync no longer stands still while another program writes a lot to the same disk. Texts, a list of names, Your words and the studio's list of documents follow a sync when you come back to their tab. [Several computers](../getting-started/several-computers.md).
- **Adding a file in the app, when Parseh is killed.** If Android ends Parseh while it adds a book, a deck, a document or a video, the page says afterwards how the add stands: added, or not finished, with a way to start again. **Replace it** is kept or asked again, and **Keep both** never makes a third copy. A book whose reader was not made yet gets it at the next start, and the page and the shelf say so meanwhile. What the add had unpacked, which can be as large as the film, is cleared at the next start, for a deck too. A replace that was cut short is finished then: the book or the video that was being replaced is put back on the shelf, or, where the new one is already in its place, the old copy goes once its recording has been carried over.
- **Easier to read, easier to tap.** Small grey words, links and what an empty field says are dark enough to read on every page and in every theme, in the guide and in a page the studio exports too. In the app, the buttons, fields and links of the Dictionary, the Texts, the lists of names, Words and the studio are large enough for a finger, and the study card fits the screen with Android's letters at their largest. In Words on a phone held sideways, what an answer says stands under the exercise and no longer lies over the buttons, the first press on **Check** answers with the keyboard up, and the sentence stays under the bar. With Android's largest letters, **Again**, **Hard**, **Good** and **Easy** stay inside their buttons.
- **Pages that stay still.** The text no longer moves down while the bar arrives as a page opens, nor in the app's editor, nor when a video cannot play. While a phrase's cloud is open, a book no longer goes after the narration and a video no longer slides to the line being played. On a phone, a tap on a phrase and a finger held on a word always answer. A press on a link is no longer lost when the page was about to load itself again, as a shelf does when a sync has changed it: in the first moment after a phone was unlocked, the page could stay where it was.
- **Work that goes on.** **Get everything**, an install, a count or a download goes on after a stop, after Parseh was killed or after an answer was lost on the way, and its page says where it stands. A second tab no longer stops a YouTube recording going on in the first. An edit saved while a book is being built stays in the reader.

## a0.8.7 — 27 December 2026

- **Parseh itself writes the glosses.** Beside the LLM, a book or a video can now be glossed by Parseh, on this computer, with no chatbot and nothing sent anywhere, in every language Parseh reads and for English glossed in another language. It reads each sentence with what is installed, chooses a meaning for each word and unit in that sentence, and writes the transliteration, the vocabulary line and the meaning. What it writes is a first draft, at its best for a first reading and for correcting by hand. A compound verb, an idiom or a verb split in two is read as one unit, before the single words. [Glossing with Parseh itself](../books/glossing-with-parseh.md), [in a video](../videos/glossing-with-parseh.md).
- **Gloss a stretch.** The button that was **gloss with an LLM**, in the reader's header and the player's bar, is **gloss a stretch**, and its first row, **who glosses**, chooses **an LLM** or **Parseh itself**. Pick chapters, paragraphs or captions, or type a video's times. The sheet says about how long it will take on this computer before it starts, and the time left while it runs. The job goes on when you close the page; **stop** and **go on** when you like. A chunk somebody glossed is kept unless you tick **re-gloss**, which asks before it replaces anything. [The sheet](../books/glossing-with-parseh.md#the-sheet), [The job](../books/glossing-with-parseh.md#the-job).
- **Adding a book or a video with Parseh itself.** **Add a book** and **Add a video** can start Parseh on the whole of it at once, or make the draft and let you pick a part. Where this computer lacks what the language needs and a paired one has it, they offer to send the work there. [When a book is added](../books/glossing-with-parseh.md#when-a-book-is-added), [when a video is added](../videos/glossing-with-parseh.md#when-a-video-is-added).
- **What Parseh chose in this sentence.** Where you look a word up, in a book, a video, the Vocabulary list or a Words sentence, a block says what Parseh itself chooses there: the unit whole (*خفه شد*, one unit of 2 words, *to shut up · he, she, past*), what chose the meaning, the definition and the other meanings, with the vocabulary line ready to take. In Words it gives nothing away before you answer. [What Parseh chose in this sentence](../books/unglossed.md#what-parseh-chose-in-this-sentence), [in Words](../words/studying.md#the-sentence).
- **What Parseh was not sure of, and its review.** A gloss Parseh was not sure of is underlined with dots, and a tap or the pointer says why; a gloss without the mark is not one Parseh vouches for. **Have an AI assistant review the doubtful passages…** prepares a folder of those passages alone, for the stretch you picked or for the whole, which an assistant of yours reads and answers. Parseh checks each answer, lists every change and lets you take it back. [A review of Parseh's glosses](../studio/skills.md#a-review-of-parsehs-glosses).
- **The names of a book.** Parseh keeps a list of the names it meets in a book or a video and glosses each the same way throughout. **names** opens it: add a name, correct how it is shown, or say **Not a name**. A gloss already made changes only when you ask for those passages again. [The names of a book](../books/glossing-with-parseh.md#the-names-of-a-book).
- **Texts.** A new door on the home page, beside Books and Videos, for something short: a message, a paragraph, a news item. Paste it, and Parseh glosses it chunk by chunk and keeps it; **Make it a book…** takes it further.
- **The Dictionary door.** A new door on the home page searches every dictionary this computer holds for a language, each under its own name. An entry can be translated, or glossed by Parseh as a book is, when you ask. **Open in the Dictionary**, under a word of a book, a video, a text or a Words sentence, brings the word with its sentence, and with the language's analyzer the entries of that reading come first. [The Dictionary door](../lookup-and-languages/dictionary-door.md).
- **Dictionaries in the language's own words.** **Settings → Reading help** offers dictionaries that explain a language's words in the language itself: its Wiktionary, with a second one for Turkish, Arabic and Chinese. The Chinese one, from Taiwan's Ministry of Education, is shown only whole, as the Ministry wrote it. Parseh's glossing reads them, and the Dictionary door shows them. [The dictionary in the language's own words](../lookup-and-languages/dictionaries.md#the-dictionary-in-the-languages-own-words).
- **Online dictionaries.** For Persian (Dehkhoda), Turkish (the TDK's dictionary), French (TLFi), Catalan (DCVB) and Arabic (the Doha Historical Dictionary), the Dictionary door can also look a word up online. Nothing is asked before you press, only the word is sent, and one switch turns them off. Dehkhoda is read in your own Firefox, through the Parseh link extension, which asks your permission for that site when it is updated; in the app, in a view of the app's own. [Online dictionaries](../lookup-and-languages/dictionary-door.md#online-dictionaries), [Dehkhoda and the extension](../videos/firefox-link.md#dehkhoda-pages-for-the-dictionary-door).
- **Written entries (AI model).** For Persian, Arabic, Turkish, Hindi and Japanese, Parseh comes with entries for words, phrases and compound verbs that the dictionaries do not give, written by an AI model and checked by a second. They are not a published dictionary, and stand apart under their own name in the Dictionary door, the dictionary panel of books and videos and the Vocabulary list. A Words pack built with them has more words; a pack you already have says it is behind and offers **Build it again**. [Written entries](../lookup-and-languages/dictionaries.md#written-entries), [in a pack](../words/practice-pack.md#written-entries).
- **The lookup: old, new or both.** How a word as written is brought back to its entry in the language's own dictionaries can now be chosen per language: the established lookup, the new one, or both. Under an answer, **What the other lookup finds** asks the other there and then. [The lookup](../lookup-and-languages/dictionaries.md#the-lookup).
- **What a pair needs, in one press.** At the top of **Settings → Reading help**, each pair you read has a card with the parts Parseh's glossing uses, what each adds and what is installed. **Install what this pair needs** says the sizes, then fetches them all. [Reading help](../lookup-and-languages/reading-help.md).
- **Settings → Models.** The page that was **Sentence model** holds every optional model: a light sentence model, which weighs the meanings against the sentence; a writing model in three sizes, asked only what it answered right on this computer; and LaBSE, as before. Every card says its size and how long a page takes here. [Models](../lookup-and-languages/models.md).
- **The transliteration line.** A chunk's sound is read in its whole sentence, in books, videos and Words alike: Persian's ezafe from the sentence's grammar, the vowels a text writes first. **Settings → Linguistic analysis** offers **Arabic · vowels**, an optional vocaliser for the short vowels an Arabic text leaves out. [Linguistic analysis](../lookup-and-languages/linguistic-analysis.md#what-they-are-used-for).
- **From another device.** A device glosses nothing itself: a computer paired with it, which accepts jobs, does the glossing, prepares the review and takes its answers in, reads a word in its sentence for the Dictionary, and works out what Parseh chose. **Both the device and the computer need this version.** [Jobs](../getting-started/several-computers.md#jobs), [the review from a device](../books/glossing-with-parseh.md#a-review-by-an-ai-assistant).
- **The app.** Android's Back closes one thing at a time: the open cloud or sheet first, then the page. After the app is updated, it brings the readers of the books it holds up to this version in the background, one at a time; a book opens with its old reader until its turn has come.
- **Language data, explained.** For whoever wants to improve a language or add one: each kind of data Parseh keeps about a language has a page that says how it was made and how to make it for a new language, in `docs/language-data/`, in Parseh's folder. [Adding a language](../lookup-and-languages/adding-a-language.md).

## a0.8.6 — 22 December 2026

- **Words: a Persian pack builds again.** In a0.8.5, on a computer with the Persian analyzer installed, building a Persian pack stopped near its end and the pair's page said only *The last build failed: 'at'*. A word with a spoken ending written apart, *خونه تون*, was the cause: the build asked where the analyzer had chosen its sound, and the analyzer had not. The build passes such a word over now and the line reads it as before, *xune-tun*. Nothing else changes in a0.8.6; a pack built before is as it was. Build the pack again from the pair's page.

## a0.8.5 — 21 December 2026

- **Words: sentences of your own.** **Your sentences** on a pair's page lists the sentences you wrote yourself, with their translations; **Add a sentence…** opens a page where Parseh shows the sentence's words, the pack's ones marked, and proposes what it can find in the translation. You say which words the sentence counts for, the meaning of each — one of the pack's or one you type — and its words in the translation: lines drawn between the two on a computer, a sheet to tap on a phone and in the app. A word you wrote a sentence for is asked in it first, still at random (**Your sentences first** on the pair's page), with your meaning as the answer and **Edit…** in its ⓘ. They are kept apart from the practice pack, so no rebuild loses them: a word the pack no longer has says the sentence *needs a look*. **Edit…**, **Delete** and **Delete all…** beside them, and they travel to your other devices with the sync. [Your own sentences](../words/your-sentences.md).
- **Words: a topic and its levels chosen together.** **What to study**, opened from **Change…** beside the line that says what Study studies, from **Choose what to study…** under the levels and from **Study…** on a topic, chooses a topic and its levels in one place, every crossing with its count of words, new and due; **Every topic** and **Every level** are choices like the others, and your books, your videos and Added by me are topics. The study page says the choice over the exercise — *food, levels 1 and 3: 14 words, 3 due* — and when it runs out offers the nearest wider choice. The choice is the pair's, kept with its settings and on your other devices. On a computer it is a table; on a phone and in the app a sheet. [What to study](../words/levels-and-topics.md#what-to-study).
- **Words: Another sentence.** On **Choose the meaning**, before you answer, **Another sentence** shows the same word in another of its sentences, with the meaning of the one in front while it has another, your own sentences and books first, never one already shown, as many times as the word has sentences; the earlier ones stay above the card without their translation, one at a time on a phone. After the answer every sentence shown has its translation, its source, its copy buttons and its own **Bad sentence**; the word gets one answer. [Another sentence](../words/studying.md#another-sentence).
- **Words: your own books and videos first, and the rest at random.** A word's sentences from your own books and videos come first, then Tatoeba and the other collections, Wiktionary, translations through a third language, each a little less often; every sentence can come, never the same one twice running. New words of a level come at random, the commoner ones more often, and reviews due in a random order. A pack says when your books or videos changed after it was built. [The six sources](../words/origin.md#the-five-sources-and-how-far-to-trust-each), [Levels](../words/levels-and-topics.md#levels).
- **Words: Study again.** A word you have studied can go back to learning: it is due now and first in your next session, with its answers kept, and **Undo** right after. On a computer it is in the word's row of Your words; on a phone and in the app, on the word's page. [Studying a word again](../words/your-words.md#study-again).
- **Words: Cram… on topics and sets.** Beside **Study** on every topic and every set of yours: the words you have met, or every word of the topic, in a new order, a wrong one coming back until it is right, and nothing kept of the answers. [Cram](../words/levels-and-topics.md#cram).
- **Words: the dictionary's entries.** After every answer, the word asked shows **In the dictionary**: all its entries, the line its card's meaning comes from marked, the other meanings the pack teaches marked lightly, a meaning not in the dictionary said so, with the source and licence. The same block ends a tapped word's cloud after the answer, replaces Senses on a word's page, and is one press away after a match and in **Add a word**. Your words has a row for each sense a word is studied in. A pack behind for a reason other than its sentences offers **Build it again** beside **Get the sentences again…**. [In the dictionary](../words/studying.md#in-the-dictionary).
- **Words: little words are taught as what they are.** A preposition, a conjunction or a pronoun now has its own meaning from the dictionary, the one its sentences give it — Persian *در* is *in* first and *door* apart, *و* is *and* and no longer *two*, *که* *that*, *به* *to*, *با* *with*, *برای* *for*, *یک* *one*, the pronouns *I*, *you*, *he* — and a content word never gets such a little word as a meaning. A name is taught as a name, with its capital (*جان* *John*), apart from the word's other meanings. Persian's verb prefix and endings written apart (*می دانم*, *گربه ای*) belong to their verb or word in every sentence, your books' too, so *می* is no longer "wine" in *می دانم*. A tapped word's cloud opens on the meaning it has in that sentence, marked **Here**, with the others under **Elsewhere it also means**; a pack built with the word analyzer also says what the word is there (**Here: a preposition.**) and that *را* has no translation of its own, and the pair's page says whether the analyzer built it; a tap on *می* or *دانم* in *می دانم* opens *دانستن*. [Where the sentences come from](../words/origin.md), [The sentence, its words and its translation](../words/studying.md#the-sentence).
- **Words: a picture is a picture of the meaning the card teaches.** A word's pictograms are found by its spelling, so a word of several meanings could show a picture of another one — *دور* "far" a ring, *پیش* "ago" two discs "next to". Each picture is now compared with the meanings the card teaches when the pack is assembled: a card shows only a picture of its meaning, no two pictures of a match show one meaning, and a word with no such picture is asked in its other ways. [Which exercise a word gets](../words/studying.md#which-exercise-a-word-gets).
- **Words: a tapped word opens the compound it stands in.** A tap on a piece of a compound in a sentence — *تماس* or *گرفتم* in *تماس گرفتم*, *rufe* or *an* in *rufe … an* — opens the whole word first, both pieces lit, and the word alone under it, before the answer as after it; a piece written in two words is marked on both, the dictionary finds a compound the practice pack does not mark, and a whole expression is never offered for one word when its other words are not in the sentence. A book's and a video's look-up do the same: the compound first, then each word alone. [The sentence, its words and its translation](../words/studying.md#the-sentence).
- **Words: the pages reviewed.** The pair's page puts Study first, then Your words and your sets, the practice pack only when it asks for something, then the levels; its explanations are folded, each heading saying what it offers. A set's name opens its words, with **Study** and **More…** beside it. Forgetting and resetting with another device offer their two choices one under the other, each saying what it does; **Forgotten recently** is a choice of How far, reached from a line at the top of Your words; the headings of Your words stay in sight. A word's page and Your words have **← Italian** at the top, a word keeps its own case in its heading, dates are written *3 days ago* or *17 Nov* everywhere, and after a wrong choice the right word goes into the blank. In the app, sheets on a wide screen are centred. Your words counts the meanings beside the words (*14 words, 16 meanings*); a tapped word's cloud says a meaning once where the dictionary's block says them all; **Study again** is offered only where it changes something; a set, like a book, is **Removed from this device only**. [What a pair's page holds](../words/_index.md#what-a-pairs-page-holds), [Your words](../words/your-words.md).
- **Words: Your words.** **Forget all words…** on Your words resets the whole pair, the same as **Reset this pair…** in the pair's settings, and Your words then offers **Bring back**; How far, Comes back and Last answer each wrap in their own column at every width. [Resetting the pair](../words/your-words.md#resetting-the-pair).
- **Words: the study page on a phone and in the app.** Android's back closes a word's readings, the Words pages' sheets and a book's or a video's Vocabulary list, instead of leaving the page; **Hide transliterations** and **Written | Spoken** stand together in one group beside the card's label, one size and one type, never over it.
- **Words: the transliteration line reads more words, and shows how they are said.** A word written alike for several words is no longer a gap: the line shows the most plausible reading — the meaning the card teaches, else the one the sentence calls for, else the one most of the dictionary says — with a dotted line under it, and a hover, a tap or the keyboard opens the others, each with its meaning. **Written | Spoken**, beside **Hide transliterations**, shows the line as it is said: Persian as in everyday speech in Tehran, Japanese particles, Chinese tone changes; the choice is kept for the pair. [The sentence, its words and its translation](../words/studying.md#the-sentence).
- **Words: the Persian line reads further, and a noun and its verb are studied apart.** The transliteration line under a Persian sentence says the ezafe after a preposition (*beyn-e mā*, *pošt-e sar*) and, as a guess its sheet names, where the analyzer found one when the pack was assembled; *تو* before a place is *tu*, "in"; endings and verbs written apart are read with their word (*nemi-še*, *xune*, *xāne-i*); numbers and Latin words are written as they are. Fewer words are left a gap — on one real Persian–English pack, 4.6 % of words where it was 6.9 % — and the pair's page counts the gaps the card shows. In every language, a word's noun and its verb, or noun and adjective, are now two meanings to learn, each with its own sentences (*pesce* and *pescare*, *rent* as *affitto* and *noleggiare*); the card and the word's page say which is which (*noun*, *verb*), and a word you had studied whole keeps its schedule on its first meaning, the other starting new. A sound the line guesses is drawn in italic in every language, its sheet saying why, and the pair's page says the share of words the line cannot read. A pack built before says so, with **Build it again**. [The sentence, its words and its translation](../words/studying.md#the-sentence).
- **Persian: how a word is said, where the dictionary has no sound.** **Settings → Reading help** offers KaamelDict, a list of how 116,000 Persian words are said (10 MB, no meanings). With it a word Parseh's dictionary lacks — a name, a loanword — has its sound in a book's and a video's dictionary panel, the Vocabulary list, and the Words door's line, cloud, **In the dictionary**, Your words and cards, each with a small label, **sound from KaamelDict**, and *no meaning* where there is none. On one Persian–English pack the sentences whose line leaves a word unread went from 29 % to 13 %. A sound the list gives two ways, or made from a word of the list with an ending, is drawn in italic, as the line's other guesses. [Sounds of words the dictionary lacks](../lookup-and-languages/reading-help.md#sounds-of-words-the-dictionary-lacks).
- **Words: the Arabic line.** The transliteration line under an Arabic sentence reads it by the sentence: small words by their own sound (*lam*, *min*), the vowel marks it writes, the names of the sentences, the article with its sun letters, *-at* before a joined word, and each verb's person and mood by the words before it or the English, the other persons a tap away. Far fewer gaps (one word in a hundred, from six), and in a dialect its own dictionary first. Under Arabic and Persian sentences alike, a name only the translation shows is read from its letters, as a guess. [The sentence, its words and its translation](../words/studying.md#the-sentence).
- **Words: the line in Hindi, Chinese and Japanese.** Under a Hindi sentence, a word the dictionary does not hold is read by its letters, as a guess in italic, instead of a gap, and the line says *liye*, *āī* and the spoken *vo*, *ye*. Under a Chinese sentence, traditional characters are read as their simplified twins, 得 地 只 着 长 by the words around them, a word in 儿 with *-r* (*zhèr*), and the toneless syllables of *péngyou*, *dōngxi*. Under a Japanese sentence, katakana stays katakana inside a word (*スペインご*), 何 is *なに* or *なん* by the next word, 日本 *にほん*, 明日 *あした*, and a number is read with its counter (三人 *さんにん*, ９月 *くがつ*). A word of the line is never broken across two rows.
- **Words: an optional sentence model.** **Settings → Sentence model** installs LaBSE, a model that reads a sentence beside its translation in 109 languages, with PyTorch to run it, on a computer: about 2.2 GB to download, with **Stop**, **Go on** and **Remove…**. Once it is there, a pair's practice pack has a tick, **Build with the sentence model**, on to begin with: the few sentences joined through English whose two sides say different things are left out, with the few words only they gave; faithful translations come first; and each word is matched with its translation by the model. The build takes about twice as long and needs about twice the memory. A phone, a tablet and the app never run it: a pack carries what it gave. [The sentence model](../words/sentence-model.md).
- **Words: sentences got again for a new collection, every source credited and chosen in Settings.** Sentences fetched before a collection was offered — Persian–English sentences fetched before Mizan (a0.8.4) — now say so on the pair's page and in **Settings → Reading help**, and one press of **Get the sentences again…** or **Rebuild** adds it. Settings' **Sentences people translated** credits every source the sentences hold, each with its licence, and its **Get it** and **Rebuild** open the same choice of collections as the pair's page. Sentences and dictionaries made by an older Parseh in a way this one would not say so, with the button that brings them up to date. [Settings → Reading help](../lookup-and-languages/reading-help.md#the-sentences-and-their-sources), [The sentences and the practice pack](../words/practice-pack.md).
- **The Vocabulary list has a door wherever a book or a video is open**: in a video's header at every window width (at the end of the title's line in a narrower window), and first in the ⚙ panel's first part on a phone and in the app; a video with no vocabulary lines says what gives it some. [The vocabulary list](../books/vocabulary.md).
- **The Books page lists what is on the shelf, however it came or went.** A book deleted on another computer, or removed from this one only, leaves this computer's Books page by itself, and a book that arrives from another computer before it is built is on it at once; a page left open in a tab is drawn again when you come back to it, and so is the phone's shelf. A card still showing a book that has gone no longer offers what cannot be done: its **✕** says *“hp1” was already deleted on bruno-kubuntu*, with one button, **OK**, and the card goes. For a book kept on another computer only, the box says where it is, and **Delete on every device** deletes it there. The box now says what happens on the other devices: the thing is deleted at their next sync and kept there for a day. [Deleting with a paired device](../getting-started/several-computers.md#deletions), [Taking a book off the shelf](../books/library.md#taking-a-book-off-the-shelf).

## a0.8.4 — 15 December 2026

- **Words: Your words.** A pair's page has **Your words (N)**: every word you have met in the pair — studied, added by hand and waiting, or counted as known by the placement test — each with how far you are, when it comes back and when you last answered it. A search bar finds a word by its spelling, its sound or a meaning, with accents and the ways a letter is written folded together; filters choose a stage, a level or a topic, and the list orders by when a word comes back, by the alphabet or by the last answer. It fits a phone, a narrow window and the app, which gives it its own bar. [Your words](../words/your-words.md).
- **Words: forget a word, reset a pair, and bring them back.** **Forget this word**, on a word's page, deletes its answers and its schedule, and it comes again as a new word; **Reset this pair…**, in the pair's settings, starts the whole pair again and offers the placement test once more, keeping the practice pack. Each says first what will go, and with another device you choose **on every device** or **on this device only**. For 30 days, on the computer or device where you did it, **Bring back** puts it back as it was. [Forgetting a word](../words/your-words.md#forgetting-a-word), [Resetting the pair](../words/your-words.md#resetting-the-pair), [Bringing them back](../words/your-words.md#bringing-them-back).
- **Words: sets of your own.** A set is a topic you fill yourself — Colours, say — from **+ Add a word**, a word's page or a row of Your words. Its words come when you study the set, in the order you put them in, from **Study** beside it or from the Topics card; in your other sessions they are ordinary words. Deleting a set takes away the grouping only: every word stays as you learned it. [Sets of your own](../words/studying.md#sets).
- **Words: a pair without English is built with English's help.** Tatoeba has few sentences translated straight between two languages that are not English (about 270 for Persian–Italian), and the dictionaries are Wiktionary's English edition. So a pair such as Persian glossed in Italian is now built from each language's sentences with English, the English dictionary's translation tables, which name a word's meanings in the other language, and the dictionary of the language of the meanings, whose word forms let *devo* or *libri* count as forms of a meaning the tables name. A meaning that no table names is left out for such a pair, unless it is a form of one that is named. The card says what this weighs before anything is fetched — each piece, where it comes from, its licence and its sizes — and, without a network or room on the disk, which piece the pack went without and why, with **Build it again**. [A pair without English](../words/practice-pack.md#without-english).
- **Words: a word is what its sentence says.** A compound verb (*سفارش دادم*), a German separable verb or an English phrasal verb is one word in every sentence: every piece is marked, its meaning is the one this sentence gives it, a tap on any piece after the answer opens the whole word, and no card asks one of its pieces alone. No meaning is a small word of the gloss language such as *non* or *il*, and the pack checks itself at the end of a build: when too many of its meanings are such words, or too many meanings shown on a sentence are not in its translation, the card says so in one line, with the numbers. A pack built before says so, with **Build it again**. [The sentence, its words and its translation](../words/studying.md#the-sentence), [The pack checks itself](../words/practice-pack.md#the-check).
- **Words: names read from the translation.** Under a Persian or Arabic sentence, a name the dictionary does not know (*tām*, *šikāgo*) is read from its letters when the sentence's translation, in any language written in Latin letters, writes it: a guess, drawn so, its vowels taken from that spelling. [The sentence, its words and its translation](../words/studying.md#the-sentence).
- **Words: the Arabic line.** The transliteration line under an Arabic sentence reads it by the sentence: small words by their own sound (*lam*, *min*), the vowel marks it writes, the names of the sentences, the article with its sun letters, *-at* before a joined word, and each verb's person and mood by the words before it or the English, the other persons a tap away. Far fewer gaps (one word in a hundred, from six), and in a dialect its own dictionary first. [The sentence, its words and its translation](../words/studying.md#the-sentence).
- **Words: the Persian line.** The transliteration line under a Persian sentence says the ezafe (*ketāb-e xub*, *xāne-ye man*) where the sentence writes it, with a kasra or ۀ; where the sentence does not write it, the line does not say it. It reads *hastand* and *budand* too, and a cloze's gap keeps the kasra written right after its word. [The sentence, its words and its translation](../words/studying.md#the-sentence).
- **Words: the translation once.** Where an exercise shows a sentence's translation as its cue — a blank, building the sentence, the whole sentence, recall — it is not shown a second time after the answer; **the meaning**, whose cue never shows it, shows it after the answer. **Copy the translation** is there in both. [The sentence, its words and its translation](../words/studying.md#the-sentence).
- **Words: the words of a picture card open after the answer.** On choose the picture, choose the word, the word for a picture and match with pictures, every word opens once you have answered, as a sentence's words do: the pack's entry, then the dictionary's entries and the sentences that hold it. Nothing opens before. [After the answer](../words/studying.md#after-the-answer).
- **Words: when a machine's reading is made.** The card of **Show a machine's reading** says it in order: the readings are made when the pack is assembled and kept in it; this computer's or device's translator reads a sentence itself only where the pack has none, and keeps that reading nowhere; and after the answer it can translate any sentence. [Where an exercise came from](../words/origin.md).
- **A translator that cannot run says why, where you asked.** When a translator refuses a sentence because the computer has too little memory free — NLLB-200 needs the most — the reader, the video player and the Words door say so in place of the reading: how much is free now, the translators of the pair that need less, and a link to the pair's translators in **Settings → Reading help**, where each row says the memory it needs beside what is free. [NLLB-200](../lookup-and-languages/translator-nllb.md).
- **Words: Mizan, sentences from English novels and their Persian translations.** A Persian–English pair, either way, can now fetch some 266 000 more translated sentences from Mizan (59 MB, from OPUS), each pair checked once, before Parseh shipped, for its two sides saying the same thing and for words run together or split; where you study Persian they come after every sentence written in Persian, since its side is the translation, and like every collection it can be left out on the pair's page. The licences page now also cites OPUS's papers as OPUS asks, for Global Voices and for the frequency lists' OpenSubtitles. [Sentences from other collections](../words/practice-pack.md#sentences-from-other-collections).
- **On a phone, a fill-in's bank says how it works.** Under the bank of words of a fill-in exercise, in the reader, the decks and the Words door, one line says *Tap a blank to choose its word.* A computer still picks a word and then its blank. [On a phone](../getting-started/mobile-mode.md#the-exercise-decks).

## a0.8.3 — 12 December 2026

- **More translators, and the choice.** On a computer, two more translators can be got from Settings → **Reading help**: **quickmt** (one model per language with English, run on the computer) and **NLLB-200 distilled 1.3B** (one model for every pair of the eleven languages, so a Persian book glossed in Italian gets a machine's reading too; its licence allows non-commercial use only). In the Android app, **OPUS-MT's large models** can be got beside Mozilla's. Each row says the size before anything is fetched, the memory it needs, where it runs and its licence; where two are here for a pair, **Use this one** chooses which makes the line, and the line names the one that made it. If one fails, the next one here makes the line. Nothing compares them: the new ones' lines say that a machine made the reading and that no person checked it. [The translators](../lookup-and-languages/reading-help.md#the-translators).
- **Words: after the answer, what a book's reader offers.** Once an exercise is answered, a tap on a word the pack does not teach shows the dictionary's entries and other sentences somebody translated, as a book's reader does; **Translate it on this computer** (or **on this device**) has a translation model read the sentence then, a translated one too; on another device, **Translate it on** *the computer's name* asks a paired computer's translator, and the page says so in words if it does not answer in 30 seconds. Nothing of it is shown before the answer, or kept. [After the answer](../words/studying.md#after-the-answer).
- **Watch it on YouTube, and why.** Under a YouTube video playing in Parseh's player, one line says that a play here most likely earns the video's maker nothing, with **Watch it on YouTube ↗** and **why?**, which says what we found. **hide** puts it away for a video; the link stays in the **⚙**. Not in the Android app. [Watch it on YouTube](../videos/the-player.md#watch-it-on-youtube).
- **Words: the pack carries the computer's machine readings.** A computer with quickmt or NLLB-200 makes the machine's reading of every sentence nobody translated when it assembles a pair's pack, and the pack keeps it, so a phone or another device draws it on **Show a machine's reading** with no translator of its own, credited to the translator that made it, with its own caution. The pair's card says how many the pack carries, by whom and how much room they take, and offers **Make the machine's readings** for a pack that has none, with **Stop** and **Start again**. [The pack's readings](../words/origin.md#pack-readings).
- **Words: choose your books and videos.** A pair's page has a card, **Your books and videos**: untick a badly glossed video to stop its sentences at once, with no rebuild, or leave it out of every later build; **Books only** leaves out every video, a later one too, and the card counts the words left with no sentence. [Choosing your books and videos](../words/practice-pack.md#choosing-your-books-and-videos).
- **Words, mended after its evaluation.** Readers went through thousands of the door's exercises, and what they found is mended. A sentence shows a meaning only where its words are that meaning's; a word's own meaning on a card is the dictionary's; fewer pictures, matched more strictly, and none as a hint for a word of several meanings; **Choose the meaning** shows its picture only after the answer, and a match names no topic. Level 1 sentences are short; CoVoST's sentences translated from English and Global Voices' half-sentences come last; a few sentences are blocked. A meaning the dictionaries tag vulgar, offensive or a slur is hidden wherever the word is shown, with the sentences filed under it; the word stays with its other meanings, though a few such meanings may still get through. Typed answers: a letter typed on another keyboard counts, an accent left out is *Right — mind the spelling*, a spoken form is another word, and after a miss on a gap or a built sentence the page says when **I was right** is for you; once a typed gap is answered, **Other words that fit** lists the pack's other words of its meaning. The credit line names the answer only after it, and a machine's reading is said to be often wrong. The transliteration line under a Persian or Arabic sentence reads more of its words, and its gap for a word it cannot read says so. A pack built before says so, with **Build it again** ([Studying](../words/studying.md), [Where an exercise came from](../words/origin.md), [The practice pack](../words/practice-pack.md#when-the-pack-is-out-of-date)).
- **Finding what is on your computer, in the app.** Every list of what a device can take has the same bar: find by title or language, filter by language and by where a thing is, see what is new, with the lists grouped by language and folded; you come back to the same place. In the studio, **Take all N shown** brings every document shown at once. [What a device holds](../getting-started/several-computers.md#choosing).
- **A YouTube video on YouTube's own page, beside Parseh, in Firefox.** With the **Parseh link** extension installed in Firefox on the computer Parseh runs on, a YouTube video plays in a YouTube tab of its own, and the transcript still follows it and drives it: a tap on a line, the pause on hover, the speed. **Play on YouTube ↗** opens the tab, **Play here instead** brings Parseh's own player back. [A YouTube video beside Parseh, in Firefox](../videos/firefox-link.md).
- **Every download has a bar, Stop and Start again**: the reading help, the ARASAAC pictograms, a practice pack from your computer, the files a device takes. Stop keeps what arrived, Start again goes on from there, and a download goes on when you leave its page or Parseh restarts. [Downloads](../getting-started/working-indicator.md#downloads).
- **The app's reading help offers every pair** the computer's page offers, through a **Glossed in** picker on each language (English glossed in Italian, for one), and the pictograms come in every language ARASAAC has words in.
- **In the Android app, a YouTube video plays in a player of its own**, which tells YouTube which app it is in. Nothing else changes: the transcript follows it and drives it, a tap on the picture is YouTube's player, and what Parseh draws over the picture stays there — the line being said on the whole screen, **⛶**, the controls, a word's cloud. A film or a sound of your own plays as before.
- **Settings → Devices says how each sync ended**: when it went through and what came, or why it failed and when the one before succeeded. A good sync clears the old error; the app's **Your computers** says the same. A page no longer waits a second or two while a sync writes what it received. [Watching a sync](../getting-started/several-computers.md#watching-a-sync).
- **The channel on YouTube.** On a YouTube video's page, the channel's name beside the title opens the channel on YouTube, in a new tab; on a phone it is in the **⚙**'s **This video**. A video added before learns the address the next time its page is opened, if YouTube answers; until then the name is shown without a link. [The player](../videos/the-player.md).
- **A long video sent to another computer to be transcribed comes back whole.** The review of a video of an hour and more could not be kept on disk; it was then forgotten a quarter of an hour later, so the film stopped playing in the review and the page said the transcription was not here any more. It is kept now, and pauses and comes back like any other. A film whose sound stops short of its length is said in words and not transcribed, and a transcript that is one line over and over is not offered as one. When the speech model starts repeating one line, the part from there is transcribed again with other settings, and only a transcript that still repeats is refused. [Adding a video](../videos/adding-a-video.md).
- On a tablet or phone held sideways, the Words study page no longer has the answer column over the exercise. A practice pack fetched from a computer no longer fails when you leave its page, nor starts again from zero.

## a0.8.2 — 7 December 2026

- **Words: a computer takes another's practice pack.** A computer paired with one that already built a pair's pack no longer has to build its own: the pair's card offers **Get it from …** first, and from then on the sync keeps that pack up to date, as in the app. A pack a computer built itself is still replaced only on a tap. [From another computer](../words/other-devices.md#from-another-computer).
- **Words: delete a practice pack.** **Delete the practice pack…** on a pair's card gives its room back; what you learned, the pair's settings and the sentences stay, and the pack can be built or fetched again. [Deleting the pack](../words/practice-pack.md#deleting-the-pack).

## a0.8.1 — 7 December 2026

- **Words: the sentence and its translation.** The sentence, its translation and the cue each stand on a line of their own, and the translation a person wrote is shown after you answer. A tap on a word of the sentence opens its entry, even with the computer away, and **Copy the sentence** and **Copy the translation** are two buttons. A compound — *دوست داشتن*, *anrufen … an* — is asked as one thing: every piece of it is marked, and closed until the answer. [The sentence, its words and its translation](../words/studying.md#the-sentence).
- **Words: the meanings are right.** A word is taught only with a meaning its sentence's translation actually gives (*باشه* is *OK* only where it answers someone), a verb's helpers are no longer taught as *be* (*شد*, *دارم*), and compound verbs are found in all their forms. A practice pack built before this is called *behind* on its pair's page, with **Build it again**; another device gets the new pack with the next sync. [When the pack is out of date](../words/practice-pack.md#when-the-pack-is-out-of-date).
- **Types of exercise**, per pair: tick the kinds a pair asks, among them the new **Match** and **Match with pictures** — about four words you have met, of one topic where there are enough, to pair with their meanings or their pictograms. [Types of exercise](../words/settings.md#types-of-exercise) · [The match](../words/studying.md#the-match).
- **Recall**, a way of practising chosen per pair: for a language you already read well, the card shows a sentence in the other language with the word marked, you write it — or say it — in the language you study, and **Show the answer** says whether the word is in what you wrote. [How this pair is practised: recall](../words/settings.md#recall).
- **Levels ticked several at once**, on a pair's page and inside a topic; none ticked is every level. A glossed book or video, as a topic, gives its own sentences as questions first, and **Only sentences from this book** (or video) asks nothing else. [Levels and topics](../words/levels-and-topics.md).
- **Choosing the pair** takes two languages and never the same one twice; a pair that cannot be opened says why, in the chooser. The topics are folded under one heading with a search, everyday ones first. [A pair of languages](../words/_index.md#a-pair-of-languages) · [Topics](../words/levels-and-topics.md#topics).
- **What another device holds is your choice.** At pairing it asks: **Everything**, or **What I choose** — with the library's sizes. Each thing is *On this device*, *On this device, without its recordings*, or *On <computer>*, in the same words on every page; **Take** brings one, **Leave on <computer>** gives its room back, ticks by language and kind bring whole shelves, and **N new on <computer>** says what came since. **Settings → What this device holds** is one list, Words pairs included, with the room left. On the computer, **Settings → Devices** says what each device holds, with **Also on <device>…**. [What a device holds](../getting-started/several-computers.md#choosing).
- **On an iPad**, a book's narration plays from the line tapped and jumps where you tap, and a video's film too. The red line under a narration comes only when a jump really failed, and says why. A book built before gets this when its reader is rebuilt, which an update does. [Troubleshooting](troubleshooting.md).
- In a phone's or tablet's browser, the **⚙**'s last theme, **On this device**, says what of a book or video is kept there, its recordings and their sizes, with **Keep on this phone**. [Phone and tablet](../getting-started/mobile-mode.md#the-books).
- In the app, Android's back closes a word's cloud instead of leaving the exercise, and the answer bar and the floating ✎ keep clear of the system's bars and the reader's dock. **Settings → Devices** no longer scrolls sideways on a narrow screen.
- A computer that no longer counts another as its partner says so — *pair them again* — instead of now and then seeming not to answer at all.

## a0.8.0 — 6 December 2026

- **Words, a new door.** It teaches a language's most frequent words, level by level, from real sentences a person translated — on Tatoeba, in Wiktionary, or in a book or video you glossed — with no chatbot and no machine translation in what it shows. Your computer builds a **practice pack** for each pair of languages from free collections, with levels, topics and pictograms; each word due comes back as one of eight kinds of exercise, and a placement test says where to start. Any exercise can be copied into a deck with **Copy into a deck…**. [Words](../words/_index.md) · [The practice pack](../words/practice-pack.md) · [Studying words](../words/studying.md).
- **A machine's reading** of a sentence nobody translated, when you ask for it: a translation model on your own computer or device reads it, and nothing of it is kept or synced. [A machine's reading](../words/origin.md#a-machines-reading).
- **Sync asks no questions.** A thing changed on two computers since they last agreed is settled by itself: the newer change wins, and the version it replaced is kept for a day and written as a diff file. **Settings → Devices → Settled by sync** says so in one line, with **Put this computer’s back**. Opening an editor while another device holds a newer version offers **Take its version** or **Keep editing this one**. [Changed on both](../getting-started/several-computers.md#the-choice).
- **Deleting with a paired device** asks how: **Delete on every device**, or **Remove from this device only**, which keeps it on the others (and says why when it cannot yet). A deck is deleted as one thing. Deleted on one computer and changed on another — a deck reviewed on the desktop while deleted on the laptop — it comes back whole on both, instead of leaving stray exercises behind. [Deleting with a paired device](../getting-started/several-computers.md#deletions).
- A sync of many small files — a deck of five hundred new exercises — takes a handful of calls instead of one per file.
- **Words in the app: the practice pack comes from a computer.** A practice pack is made on a computer only. In the app, a pair's page lists the paired computers that have its pack, with its size and the room left, and **Get it from …** fetches it on a tap; when that computer builds the pack again, the next sync brings the new one, with no question and one line on **Settings → Devices**. Not on mobile data unless you allow it, and not with too little room: the page says why, with **Sync now with …**. [Words on another device](../words/other-devices.md#in-the-app).
- **In the Android app, useful from the first moment.** The hub, Words, Settings and the decks show what they knew at the last launch at once, faded, and fill in as the fresh answers come; whether a computer answers is never taken from last time. The start's tidying, the LaTeX drawings among it, waits until the pages and the syncs are done. Every page has one bar. [As it was when you last opened it](../getting-started/the-hub.md#last-known).

## a0.7.5 — 3 December 2026

- **Work cut off by a restart goes on.** When Parseh stops in the middle of something — closed, a computer turned off, the app stopped by Android — it carries on once it starts again: a download of the reading help (and **Get everything** as a whole), the files another device fetches from a computer, a film being sent to another device (from the last piece that arrived), and loading a backup (only the parts still missing). A job sent to a computer that restarted goes back into the queue for whichever computer takes it. The page of that work says *Resumed after Parseh restarted*, with **Cancel**; a backup whose file has gone offers **Choose the backup again**. [After a restart](../getting-started/working-indicator.md#after-a-restart).
- **On mobile data, it waits for Wi-Fi.** On another device, work that goes on by itself after a restart waits for Wi-Fi while the device is on mobile data, and says *Waiting for Wi-Fi — 340 MB left* with **Go on over mobile data**. The setting **Resume large downloads on mobile data**, off until you turn it on, lets all of it go on over any network. What you start yourself is never held back. [On mobile data](../getting-started/working-indicator.md#mobile-data).
- **A sync is one line from start to end**, the same on both sides, and between its steps it says what it waits for — *Getting ready to sync…*, *Waiting for the other computer…*, *Saving* — instead of seeming over and starting again. A sync cut off by a crash is finished after the next start (*Finishing a sync cut off earlier…*) while the pages already open. [Watching a sync](../getting-started/several-computers.md#watching-a-sync).
- On a slow phone or tablet Parseh starts sooner and answers taps while a book is being added: the reader is built in a process of its own, and the long work in the background gives way to the pages.
- An add that is over, opened again from the shelf, is a fresh add page with *Added: Title — Open* at its top for a day, and back goes up to the shelf, no longer to the end of the add that is finished.
- A tap on a sheet while it is still sliding in lands where you tapped; it was sometimes lost.
- In the app, back still goes up when a page's own handling of it fails, instead of doing nothing.
- A computer that became reachable during a sync is no longer synced with a second time as soon as that sync ends.

## a0.7.4 — 2 December 2026

- On another device, leaving the page that adds a book, a video, a deck or a backup and opening it again while the file is still being added no longer starts the work again: each visit used to unpack the file once more, which made a long book take far longer on a slow device. The page follows the work already under way.

## a0.7.3 — 1 December 2026

- The Android app’s notification follows every piece of background work: a job on a computer with what the computer is doing and how far it has got, and the device’s own long work (building readers, bringing things in, fetching speech packs, dictionaries and analyzers). The app asks for notifications at the first pairing with a computer. [In the app’s notification](../getting-started/several-computers.md#in-the-apps-notification).
- **Find on every shelf**: the videos, a channel's page, the books, and their pages on a phone or tablet have a search that filters as you type — a few letters of a title, a channel, an author, a language, a word of the blurb, with accents, vowel marks and the two spellings of a Persian or Arabic letter not mattering —, an order (**Recently added**, **Recently opened**, **Title**), and for videos a list of the channels to jump to; each channel's videos open and shut under it, remembered on that device. The studio's library searches the same way and gains **Recently opened**. [Finding a video](../videos/finding-a-video.md#finding-a-video), [Finding a book](../books/library.md#finding-a-book).
- The hub's count pills (*3 decks*, *60 due*) are as tall as their text again, instead of tall boxes on a wide window.
- The Persian words of Parseh's own pages — the پ of the home button, the name پارسه and the hub's doors — come already shaped in Nastaliq, in a small face of their own, and look as they did. A page no longer shapes Nastaliq to draw them: on another device that held a hub for seconds, taps and back included. A book's fourth level and a title in its own language are still drawn in Nastaliq on a computer.
- In the Android app, a Persian book has no **Nastaliq** level, and no page uses that face: a book opens without waiting for it. A Nastaliq level shown on a computer stays as it is there. [Hiding a level](../books/levels.md#hiding-a-level).
- A video’s language can be changed afterwards, from **video info** on a computer and the player’s **⚙** on another device; sync carries it as a move, without sending the film again. [Video info](../videos/video-info-and-drafts.md#language).
- Adding a video stops and asks when its transcript looks like another language than the one chosen — Persian letters under English, say. [Adding a video](../videos/adding-a-video.md).
- The language chosen on another device’s **Add a video** survives a reload or the app being closed, and starts on your language, or the last video’s, never on English by default.
- **Send to a chatbot…** hands a prompt over as a file, and the chatbot is asked to answer with a file, `parseh-answer.json`. **Choose the answer file** takes it back, on the computer and in the app; in the app, an answer shared to Parseh from the chatbot app opens the page that waits for it. [Sending it to a chatbot](../videos/adding-a-video.md#sending-it), [In the Parseh app](../videos/adding-a-video.md#in-the-app).
- **Or copy it in parts** cuts a long prompt between captions, never inside one, to fit the chatbot you name (ChatGPT, Claude, Gemini, a browser, or a size of your own); a copy is ticked only when it reached the clipboard whole. [Sending it to a chatbot](../videos/adding-a-video.md#sending-it).
- **In batches**: the chatbot answers 40 captions a message, the page says which batch arrived and gives the exact *next* and *send the missing ones* messages; **Paste** adds to the answer instead of replacing it, and an answer that arrived cut is said. [The answer](../videos/adding-a-video.md#the-answer).
- An answer that misses captions is kept, and the video can be added with them **left to gloss in the player**. In the app, the prompt, the parts copied and every answer received come back after Android stopped Parseh, and the prompt is not made again unless what it was made from changed. [The answer](../videos/adding-a-video.md#the-answer).
- A tap just after a sheet or a dialog closes is no longer lost: for the fifth of a second it took to fade away, it caught every tap, so a button pressed then seemed to do nothing.
- Parseh's pages open faster everywhere: every answer of its server used to wait about 40 ms for the network to acknowledge its first half, and a page asks for a dozen. On another device, Settings and the hub's backup tag no longer wait, after a start, for Parseh to look through the whole shelf: they show what is known at once and fill in the rest when the look is over.
- In the Android app, **back goes to the page above** (a deck to Exercises, an add to its shelf, a reader to Books), never to whatever page came before; every page that is not a shelf has **⌂** beside ← to go home; and neither waits for the server: a page that is waiting on something is left at once, with what you typed kept. [← and ⌂](../getting-started/the-hub.md#back-and-home).
- On another device that is slow to open a video, its ✎ tools no longer refuse every cut, join and edit with *no such video* until the page is opened again.
- A sync’s bar no longer shows full for a book that has only begun to arrive and then drops back: it shows the books before it until the book’s own bytes are counted.
- On another device, a document that was still being sent when its page was reloaded or the app was closed comes back as *did not finish; choose it again*, no longer as a row that says *Failed to fetch* and offers nothing.

## a0.7.2 — 30 November 2026

- **Get YouTube’s subtitles** fills the transcript on a computer or device, with original track choices and word times. [Adding a video](../videos/adding-a-video.md).
- See what sync is sending or receiving, how many items there are, and how many bytes of a large file have arrived. [Watching a sync](../getting-started/several-computers.md#watching-a-sync).
- A first sync names what it brings, and an interrupted one picks up from its saved progress.
- Parseh now tells the Android app what it is syncing, fetching or sending, so the app’s notification can follow along, also while the screen is locked.
- The hub opens before its counts arrive, the shelves reuse reader summaries, and the first sync scan gives the pages time to load.
- The first time the app opens it uses sepia, also on a device updated from a0.7.1 that had never chosen a palette. Your choice in **Colours** follows you afterwards.
- A Markdown file chosen on the device stays selected while it is being added.
- A finished job shows its result and a link on the page when Android notifications are refused.
- **Review later** reports a shared file’s counts even when Parseh has already picked it up. [From other apps](../books/review-later.md#from-other-apps).
- **About** names the Android app’s real version, and the help for HEIC pictures and Chinese word division gives the steps available on the device.
- Chinese word proposals load their part-of-speech weights only when tags are asked for, so they use less memory on builds that include them.

## a0.7.1 — 28 November 2026

### Ready for the Android app

An Android app is coming, built in its own repository from this version. It carries Parseh inside it and shows only
the mobile pages, on phones and tablets, upright and sideways, by touch. This version is everything the app needs from
Parseh: an **app mode** the app starts Parseh in, and nothing else does. With it off — on every computer, and in a
phone's browser reaching a computer — nothing changes.

In the app, a device is a Parseh of its own, useful with no computer at all: it adds books someone else made, videos,
documents and exercise decks; edits a document in an editor made for a small screen, a deck and its exercises, a video
and a book (their words, notes and vocabulary, never a narration's times); studies; and keeps its own settings. When
there is a computer, the device pairs with it and keeps one shelf with it, calling it — a device never has to be
reachable — and sends it the heavy work: a transcript, a book's reader, a document's PDF. A computer asked to record a
YouTube video it cannot record by itself shows the job in **Activity**, waiting for a person, with *Record it now*. A
device can keep a book, a video or a deck on the computer only, to save room, fetch it back, and watch a film from the
computer.
[Several computers, one shelf](../getting-started/several-computers.md).

### Review later from other apps

Another app can send words, chunks and sentences, with their meanings, to **Review later**: on Android from the share
sheet, and on a computer as a `.parseh-later.json` file opened with **Import…** on the Review later page. They are kept,
synced and removed like the chunks flagged in Parseh, grouped under the app that sent them.
[From other apps](../books/review-later.md#from-other-apps).

### Fixed

Something a computer had only received from one partner was passed on to the next partner as deleted; it now travels
as it is. Removing a thing from a device, and every sync, no longer waits seconds on a slow disk.

## a0.7.0 — 25 November 2026

### This computer on plain http://localhost

The computer Parseh runs on now opens it at `http://localhost:7654/`, which
browsers count as secure, so there is no certificate to accept and no warning;
a phone or another computer still reaches it over `https://`, on the same port.
The first time the old `https://localhost` address is opened, what the browser
kept there — settings, reading places, timing edits not yet saved — is carried
to the new address, and from then on the old one simply sends the browser on.
An app installed from the old address has to be installed again, and the page
says so ([Moving to localhost](../getting-started/starting-and-stopping.md#moving-to-localhost)).

### Several computers, one shelf

Two computers with Parseh installed can now be **paired** in the new **Settings → Devices**: one shows a code (and a QR
code), the other types it, and from then on they keep each other up to date whenever both are on and can reach each
other — no server in between. A thing changed on one goes to the other with no question. A thing changed on **both** is
never merged: sync asks once, on whichever computer you open next, whether to keep this computer's version or the
partner's, shows under each button the diff of what it would throw away, and afterwards gives that diff back as a file.
The question waits in Settings → Devices and as a banner on the thing's own page. A deletion is always asked, many at once
as one question with the list. Anything a sync replaced is kept for a day and can be put back, and a computer left
unopened for a while can be made identical to a partner after one summary of what it will lose. An editor that is open
holds its document, video or deck against sync until it closes. Heavy jobs can be lent between computers, behind two
switches that start off. A book's reader and PDF, a document's PDF and its LaTeX drawings travel with the source they
were built from, so a computer without LaTeX reads what another built — and it can ask a partner to build a document's
PDF, or to make the drawings no computer has made yet, with one button on the page. Sync is not a backup: a deletion, once answered,
travels.
[Several computers, one shelf](../getting-started/several-computers.md).

## a0.6.3 — 23 November 2026

### The vocabulary as a list

A book's reader and a video's player have a **Vocabulary** panel (the door beside *⚑ later*, the **V** key, or the gear's
row on a phone): every word of the vocabulary lines of this chapter or the whole book — of the whole video, or up to where
you are — once each, with its romanisation, its meanings and how often it comes. A click goes to the chunk it is in, the next
click to the next one. The list sorts as the words come, in the language's own alphabetical order or by frequency, filters,
copies as a table, prints, hides its meanings to test yourself, and makes the words' cards one after another. It reads
vocabulary lines written as plain text too, and says how many it could not read.
[The vocabulary as a list](../books/vocabulary.md).

### Arabic dialects, further

A **studio document**, an **exercise deck** and a **book made by an agent** can say which Arabic they are written in, as
books and videos could: a *Written in* choice on the document page and the deck's head, and the prompts and skills name the
dialect. **Settings → Languages** shows each of the four dialects under Arabic, feature by feature, and the cards of books,
videos and channels say their dialect. In a dialect text, phrases are cut with the dialect's own small words; a standard
word is romanised as the dialect says it (*qalb* is *ʾalb* in Egyptian) and without its case ending (*kitāb*, not
*kitāban*); tidying a transcript knows the dialect's question words (*fēn*, *šū*, *wēn*). **Egyptian** and **Levantine**
have sentences people translated, a download of their own on Settings → Reading help, shown before standard Arabic's and
labelled; Gulf and Moroccan have too few yet, and the panel says so. Adding a video in a dialect says which of YouTube's
transcript tracks to paste.
[Arabic dialects](../lookup-and-languages/dictionaries.md#arabic-dialects).

### Backups of everything

**Settings → Backups** keeps a copy of **your settings** — reading places, review-later flags, level names, your own
prompts and languages, the LaTeX themes — and loads one back by merging: what only the copy has is added, the later
reading place wins, and where the two differ otherwise you choose; device codes and this computer's own details are
never in it. **One backup of everything** — the four shelves, the cards and the clip tray and your settings — moves Parseh
to a new computer in one file. Every place that offers a backup says when the last one was made. **A book's recordings**
— its `audio/` folder, timings and alignment — are now in the books' backup and in the backup of everything, and a
backup is packed in Parseh's own folder, never in the system's temporary folder, which can be too small for it.
[Backups](../getting-started/backups.md).

### No terminal on any page

No page tells you to type a command any more. **Settings → Updating Parseh** lists the packages this Parseh lacks and
adds them; **Settings → Reading help** fetches the Chinese word models; the library has a button that writes its list
again; and what cannot be installed from the pages yet — TeX itself — is said plainly. Each page links to its own page
of this guide, and a book's card says how many of its chunks are glossed. The add pages say when sense groups fell back
to whole sentences and why; a video started empty fetches its title and channel; Japanese and Chinese say why there is
no "propose"; and saving the same card to Anki twice asks first.
[Updating Parseh](../getting-started/updating.md).

### Pictures in any common format

A document and a deck take **WebP** and **GIF** pictures as well as PNG, JPEG and SVG — an animated GIF moves on the page,
and its first frame goes on paper — and a **HEIC** photo from a phone is turned into an upright JPEG as it comes in. Two
packages, Pillow and pillow-heif, are installed for them, by the installers and by the update from Settings.
[Pictures and recordings](../studio/editor-media.md).

### Smaller things

A book's text may hold **%**, **&**, **$** and TeX's other special characters: Parseh writes them for TeX itself, and a
chunk holding one can be edited like any other. A document, a deck, a book or a deck of cards downloads under its **real
name**, in any script. When a book's PDF could not be made, the page says why in plain words. In a dialect, phrases are cut
with the dialect dictionary's word classes too. The video player's link to the hub is پ, as on every other page.
[A book's files](../books/files.md).

### Move text, by the words' own times

When **move text** gives a line its new first words, the line now begins when that word was **heard**, from the word times
speech to text kept, and the card says so before you choose; the share of letters moved is only the fallback, for captions
that came with no word times. A transcript without full stops shows where the speaker paused — a bar after the word, a mark on
a line that runs on — and **next open line** walks those lines.
[Where a sentence ends](../videos/moving-text.md#where-a-sentence-ends).

### When something goes wrong

**Settings → About**, on the computer, has a section of its own: the last lines of this run's log and of the run before —
which a restart no longer empties — and **Copy a report**, the version, the system, what is installed and the last error, with
tokens, codes, addresses and your folder's name taken out, for the issue page. On Windows the log is written to a file too,
and Ctrl-C or an update that has to be undone no longer loses its lines. A deck now names an exercise file it cannot read.
[Reporting a fault](troubleshooting.md#reporting-a-fault).

### Nothing of yours written over

A settings file of yours that can no longer be read is set aside under a dated name, never written over, and the hub says
which and where; a deck whose files cannot be read shows as a damaged card instead of disappearing. Two tabs or two devices
editing one book or one video no longer lose an edit. An update that raises the format of your files keeps a copy of them, and
**Settings → Updating Parseh** can put them back.
[Where things live](../getting-started/where-things-live.md) · [Updating Parseh](../getting-started/updating.md).

### A dialect is never read as standard Arabic

The gloss prompts of a book or a video in Egyptian, Levantine, Gulf or Moroccan Arabic no longer carry the standard-Arabic
analyzers' reading, and new text in a dialect is cut into phrases without them.
[Linguistic analysis](../lookup-and-languages/linguistic-analysis.md).

### The connection to a model service is gone

**Settings → LLM Integration**, the direct connection to a model service for reviewing a transcript, is removed. Reviewing a
transcript with a chatbot of your choice, by copying a prompt and pasting its answer, stays, with the skills, the Whisper
second pass and LM likelihood.
[Reviewing a transcript](../lookup-and-languages/transcript-review.md).

## a0.6.2 — 10 November 2026

### Chunks side by side

A book's chunks level and a video's glosses below the line can be drawn **side by side**: the chunks follow one another along
the line and wrap as text does, each one a small column — its text, how it is read, what it means — and the vocabulary of the
sentence comes under the columns, each entry beginning with its chunk. It is a choice of the page, off until you make it:
**⚙ page → Chunks laid out** in a book, **⚙ page → Phrases laid out** in a video (under *Glosses below the line*), **In rows**
or **Side by side**. Everything the rows did still works in the columns: the click that plays, the pencil, the dictionary,
review later, a phrase's tools in a video. Hover mode is as it was.
[In a book](../books/reader.md#chunks-side-by-side) · [in a video](../videos/the-player.md#phrases-side-by-side).

### The studio library's bar

The bar over the studio's library had grown into a long row of buttons. It now has four controls: **+ New**, **With an LLM ▾** (the prompt, and
pasting an answer), **Open / import ▾** (upload a file, open one where it is) and **Backup ▾** (the whole library, and loading
one back), each entry with a line saying what it does. The two actions on the documents the search and the filters leave —
*Download N shown* and *Make drawings of N shown* — moved to a row of their own beside them.
[The library](../studio/library.md).

## a0.6.1 — 3 November 2026

### Catalan

Parseh teaches **Catalan** (`ca`, *català*): books, videos and documents in it, its own conventions for a chatbot and its own
"How to read this" page, a studio starter, a dictionary from Wiktionary that takes apart `l'home`, `menjar-lo`, `porta'l`
and `dona-m'ho`, verb entries (infinitive, present, past participle), the linguistic analysis, Whisper's speech to text and exact word times from an aligner of its own.
[Writing Catalan](../dialect/languages/catalan.md).

### Arabic dialects

An Arabic book or video can say it is written in **Egyptian, Levantine, Gulf or Moroccan Arabic** (on the add page, or later in
its dictionary panel). Its words are then looked for in that dialect's own dictionary, a small download of its own on Settings →
Reading help, and with that dialect's rules — the *b-* of the present, the future's *ha-*, the negation's *ma-…-š*, the article
fused with a preposition — before the standard ones, and the gloss prompts name the dialect. On sentences held out from the work,
the right entry comes first for about 85% of a dialect's words, against 33–64% when they were read as standard Arabic.
[Arabic dialects](../lookup-and-languages/dictionaries.md#arabic-dialects).

### Languages, in Settings

**Settings → Languages** lists every language and what it has, feature by feature, and what would add what is missing. A
language of your own is added there from a form, starting from a related language, and each piece of prose it needs — its
conventions, its "How to read this" page, its starter, its rules — has a prompt for a chatbot and a box that takes the answer
back, checked before it is written. [Adding a language](../lookup-and-languages/adding-a-language.md#from-settings).

## a0.6.0 — 2 November 2026

### Persian as it is spoken, read better

Reading Persian written as it is said now holds up on a full dictionary. `نمیرم`, `نمیشه` and `نرو` find their verbs,
since a negative is known by its affirmative; `پدرم` and `روزش` are no longer read as something else; `پاش`, `بچم` and `میام`
lead with what they mean in speech; many more spoken spellings are read, such as `چندتا`, `یه‌چیزی` and `وقتیکه`; the commonest
verbs and words now show how they are said in speech (میام, *mi-yām*); and in a book, what a nearly always formal word could
also be is one small row you can open. On spoken sentences judged by hand the right word now comes first for 92% of the words,
against 79% on the dictionary alone, and Turkish goes from 84% to 97%, with [the analyzers](../lookup-and-languages/linguistic-analysis.md#what-they-add-measured) on.
[Dictionaries](../lookup-and-languages/dictionaries.md).

### Linguistic analysis

The dictionary panel can now say **what each word is in this sentence**. A chip beside the word gives its part of speech, and
the entry of that part of speech says **fits this sentence** and can come first, so `ran` in *They ran home* leads with *run*, and
a word the dictionary missed is looked up under its lemma. This comes from optional analyzers you get on **Settings → Linguistic
analysis**: UDPipe for English, German, Spanish, French, Italian, Hindi and Persian, Farahidi for Arabic and Starlang for Turkish. Getting one
changes nothing: you choose, one at a time, whether Parseh listens to it for the dictionary, for cutting new text into phrases and for the
gloss prompts, and **Try it** shows a sentence of yours with and without it. Your text and your edited chunks are never changed, and
whatever goes wrong, Parseh does what it did before.
[Linguistic analysis](../lookup-and-languages/linguistic-analysis.md).

### Glosses below the line, on a phone too

a0.5.8's **Glosses below the line** (a row for each phrase under its line, the gloss as text, not in a cloud) was a
computer's. The video's ⚙ sheet on a phone has the row now, in *Watching & reading*. On a phone each row stands its phrase
over its gloss; a tap on the line replays it; a tap on the phrase in its row opens the cloud as the phrase's tools — **copy**,
**review later**, the dictionary. Held sideways, with the video on the whole screen, the subtitle over the picture is the line
alone, and a tap on one of its phrases opens the gloss in the cloud, as before
([Glosses below the line](../videos/the-player.md#glosses-below-the-line)).

## a0.5.8 — 1 November 2026

### Glosses below the line

The video player showed a phrase's gloss in a cloud when you pointed at it. **Glosses below the line**, in the ⚙ panel's
*Watching & reading*, draws it **as text under the line**, the way a book's chunks level does:
a row for each phrase, the phrase on the side the language reads from and, beside it, its transliteration, vocabulary line,
meaning and note — and the reading, in Japanese. Pointing at a phrase of the line lights its row; pointing at the phrase in
its row opens the cloud as the phrase's **tools** (**+ card**, **⧉ copy**, **✎ edit**, **review later**, the four colours),
without the gloss it would say twice. A phrase written with ✎ changes its row and its line together. The choice is kept on
this device, and a phone keeps its tap and its sheet
([Glosses below the line](../videos/the-player.md#glosses-below-the-line)).

### Making lines end where sentences do

A video's captions are cut where YouTube or the speech model cut them, often in the middle of a sentence, and a video already
on the shelf let you move **where a line starts** but never **what is in it**. **Move text between lines**, in the ⚙ panel's *Watching & reading* (and the **M** key, and a **move text** button in a window wide enough for one), is a mode
in which **a click on a word** opens a card with two choices — **End the line here**, which sends the words after it down to
the start of the next line, and **Start a line here**, which sends the words before it up to the end of the line above. Each
says how many words it moves and **lights them while it is pointed at**; one that cannot be made is greyed, with the reason.
Whole phrases cross with their glosses (and their review later flags); a word inside a phrase **cuts** it at a space, as ✂ does,
leaving the second half's meaning to write. The words of the transcript are the same before and after, in `annotations.json`
and `transcript.txt` together, and the move is refused, in the checker's words, if it would break the video. Nothing hears the
sound, so the new start of the line that gained or lost its first words is **worked out from the words** and said to be: **▶
hear the join** plays across it and **fine-tune the start** opens [the timings](../videos/the-timings.md) sheet on that line.
**Undo** (or Ctrl+Z) puts the two lines back exactly, as long as they were not written to since
([Moving text between lines](../videos/moving-text.md)).

## a0.5.7 — 28 October 2026

### Check as I answer

A document's page checked its exercises when you pressed **Check exercises** at the foot. **⚙ → Exercises → Check as I
answer** now checks each **the moment you have answered it**, with its explanation: a single choice when you pick an
option, a true/false exercise when its last question is answered, a fill-in when every blank is filled, a matching when
every place is. An exercise with no end of its own — *choose all*, an ordering, a sentence to build — has a **Check this
exercise** button instead; a follow-up keeps **Check step**. Changing an answer checks again, and the score under **Check
exercises** follows each check (*3 / 8 correct · 5 not checked yet*). It is off to begin with, and a choice of the device
([how](../getting-started/page-settings.md#check-as-i-answer)).

### Make drawings of N shown, without getting in the way

The library's **Make drawings of N shown** (a0.5.6) did its work inside Parseh's server: the click waited while every
document was read, the drawings were made at the same priority as the browser, and a large library slowed the rest of
Parseh. It is now done by **a helper program of its own at the lowest priority** your computer has, with the TeX it starts.
The button answers at the click and the bar says *Looking through the documents* (a count of documents) before it says
*Making the LaTeX drawings* (a count of drawings), each moving as it goes and saying how many are being made; it makes as
many side by side as half your cores (four at most) and waits for memory when little is free; it ends when Parseh does. In
a trial with 3,000 drawings in 150 documents on two cores the click was answered in a few milliseconds instead of 1.6
seconds, and the slowest request of the rest of Parseh went from 0.6 s to 0.03 s
([Make drawings of N shown](../studio/documents-in-and-out.md#make-drawings-of-n-shown)).

## a0.5.6 — 28 October 2026

### Make the drawings of many documents at once

A document with LaTeX drawings made the drawings it lacked while you looked at it, a few at a time, under a bar of its own
that lost its way beyond forty or so. The library has a new button, **Make drawings of N shown**, beside **Download N
shown**: it makes **every drawing the documents shown need, without opening one**. The server counts the distinct drawings
not made yet — one that two documents share, once — and makes them in the background, side by side. The bar is the
**Working** list every page has and the hub shows in its panel (*Making the LaTeX drawings of 12 documents · Gamma 6 · 41
of 63*): it counts **drawings, not bytes**, so it is a true share of the work however much there is, and it moves with each
drawing that is over. **Stop** begins no new one and keeps what was made; a page opened while it runs picks it up; a drawing
that cannot be made is counted, and said with its document when it is over
([Make drawings of N shown](../studio/documents-in-and-out.md#make-drawings-of-n-shown)).

### A drawing's place in an exercise, said clearly

A chatbot that took the rule for a document into an exercise wrote a LaTeX drawing on lines of its own **after a one-line
prompt**, and the exercise came back refused with one *unrecognized line* for every line of the drawing, none of which said
what to do. A drawing in an exercise is **part of the prompt**: the prompt is written `prompt: |`, and every line of it,
the drawing's fences and its LaTeX too, is indented under it. The exercises' prompt and the skill now say so, with an
example, and a drawing found between the fields is **one message** that says it: *a LaTeX drawing goes inside the prompt,
not between the fields* (on a Jolly card, inside one of its four fields)
([LaTeX in exercises](../dialect-exercises/latex.md), [what each message means](../dialect-exercises/container.md#needs-attention)).

## a0.5.5 — 28 October 2026

### A drawing in a follow-up, and a chatbot that knows the themes

A LaTeX drawing written in a step of a follow-up the way a drawing is written everywhere else, with four colons, ended the
step at its closing line and the whole follow-up was refused (*unrecognized line: ::::*). It is read as the drawing it is now;
one colon more, like every other fence of a step, is still how a page writes it. Three other faults went with it. **✎** on a
drawing inside an exercise, or inside a step, rewrote lines at the top of the page — the front matter among them — instead of
the drawing: it now rewrites the drawing where it stands, indented and fenced as it was. A follow-up the parser refuses
made the page's script stop, and the form's preview said *Preview unavailable* rather than what was wrong. And a page whose
only drawings are inside exercises had the **LaTeX drawings** box unticked in the prompt dialogs
([LaTeX in exercises](../dialect-exercises/latex.md), [Follow-up questions](../dialect-exercises/follow-up.md#how-it-is-written)).

What a chatbot is taught of themes changed too: each theme is said with its packages and **what each is for** — the ones it
ticks and the ones its own lines load, so a theme of yours that loads `xskak` is a theme for chess boards, not a bare name — and
the model is told to choose the theme by the commands a drawing needs, to write no `\usepackage` of its own, and to use no
command that none of the themes has. The exercises' prompt says where a drawing may stand in an exercise and, for a follow-up,
that a step's drawing has five colons. A theme made, changed or removed after you downloaded the skill makes the skill *older
than this Parseh* ([Skills for your chatbot](../studio/skills.md)).

## a0.5.4 — 26 October 2026

### The ⚙ sheet on a phone, in themes

On a phone the page's settings used to be one long list, two rows in view at a time, with **Colours** and **Interface** at
the far end of it. The ⚙ sheet now **opens on a list of themes** — **Levels & reading**, **Listening**, **Looking a word
up**, **Text**, **Zoom**, **Colours**, **Interface** — each with one line under its name saying **what it is set to now**
(*With vowels, Chunks · no glosses*; *1×, skip 10 s · keeps going*; *English text 20 px*; *Mobile pages*), all in view at
once. A tap on a theme slides the sheet to its rows alone, with **‹** and the phone's back gesture to return to the list;
**Aa** still opens the sheet on **Text**. The sheet rests half the screen high, because a change of text, levels, zoom or
colours shows on the page above it; **drag its head up, or tap the small bar on it, and it is tall** — and Parseh
remembers that on this device. A computer's panel, a popover with every row in one list, is as it was
([The ⚙ settings of a page](../getting-started/page-settings.md#on-a-phone-the-list-of-themes-then-one-theme)).

### Follow-up questions: a chain of exercises

A new kind of exercise, **Follow-up questions**, for asking about a text in stages. Its steps are exercises of any other type,
written inside it with one more colon on their fences (`::::exercise` … `::::`), and the learner answers them **one after
the other**: **Check step**, the step's own explanation between it and the next, **Next step**, and a strip that says *Step 2
of 3*. At the end the chain says its result in words (*2 of 3 steps right*). The editor has it as the last tile of **Add
exercise…**, with a **Steps** list you can drag, move with ↑ ↓ or by typing a place, edit, copy, delete (with an Undo),
tick and move together; **+ New step…** opens the type's own form in a frame over the chain's, and **+ From this page…**
makes a chain of the exercises the page already has, taking them off the page in the same undoable step if you wish. In a
deck a follow-up is **one exercise**: it is studied a step at a time, the four ratings come after the last step, and the
history keeps how many steps were right; **Make a follow-up chain of these…** does it from the ticked exercises of a deck,
and **+ Add all exercises** from a page. A cram counts it right only if every step was. On paper the steps are numbered
frames, each laid out as its type is. Each of the eleven starters has one, about language
([Follow-up questions](../dialect-exercises/follow-up.md)).

### LaTeX drawings: what was compiled, and why it did not work

A LaTeX drawing that could not be made said why in a sentence and nothing more, and **Draw the sample** in **Settings →
LaTeX drawings** said less. Now a frame of a block that went to LaTeX, and the sample, have two buttons: **The .tex that
was compiled**, the exact document LaTeX was given, and **The whole log**, everything it wrote, with the lines the
sentence was made from marked and the view scrolled to them. Each has a **Copy**. They are kept with the drawing, so
nothing is made a second time to show them. The sample shows both even when it succeeds, above **The whole preamble**.
Drawings kept by an earlier Parseh are made again once, with them.

A drawing that failed inside a *package* — a missing font, say — used to be answered *LaTeX stopped without saying
why*, because LaTeX writes such a message with the package's file name in front of it and Parseh was reading only
the block's. It now reads a message from any file, says which file asked, names a missing font with the package that
has it, and says *LaTeX made no page* for a compile that ends without one. Some TeX Live packages do not list what they need:
getting **xskak** alone left a drawing failing on the next missing file, one at a time. The catalogue has one row for it,
under **Games**, that gets its fonts and the other packages it loads in one go
([LaTeX drawings](../dialect/latex-drawings.md#when-it-cannot-be-drawn)).

## a0.5.3 — 22 October 2026

### Looking for a pictogram, and adding it

The pictograms Parseh keeps (**Settings → Pictograms (ARASAAC)**) can now be looked through and used by hand. A frame
over the page takes a word, in any language you fetched or in one, and shows the pictograms for it as thumbnails, best
match first, with a preview of the one you choose: the picture as large as the screen allows, what it means, the words
it has in every language, and what ARASAAC says of it. **The Settings page only looks.** The **editor's Pictograms…**
puts one in as a figure at the cursor, a copy in the document's own pictures, and writes ARASAAC's credit as the last
paragraph, once. **The exercise form**, in the editor and in a deck, has a *Pictogram…* beside each picture field's
*Upload…*, and one in its bar for the field you were last in: a small picture inside a line of text, or a figure in a
jolly card. The pictograms ARASAAC marks as about violence or sex are left out unless you tick a box, and the frame says
how many were left out ([Pictograms](../studio/pictograms.md)).

An embed added to a page you had not clicked into (a figure, a recording, a video, an exercise) used to land above the
page's front matter and make it no language at all; it now goes below it.

### The Pictograms page after a download or an update

The Pictograms page of Settings could go on saying *Part of it is here* after a download or an update had ended, until
the page was loaded again: its last answer said the job was over beside what the folder held a moment before the
job's last write. Parseh now looks at the job before it looks at the folder, so an answer that says the job is over
describes the folder as the job left it ([Pictograms](../studio/pictograms.md)).

## a0.5.2 — 21 October 2026

### Open a file from your computer

The studio can open a Markdown or zip file that lives anywhere on the computer Parseh runs on, without copying it into
the library, from any device Parseh lets in. **Open a file…** on the library page browses that computer (or takes a path
you type or paste); the file opens in the
studio's own pages, as a copy in a temporary folder, and the file itself changes only when you save. A bar under the
title says whether the file holds what the page holds, and a save is atomic and writes only what changed: a zip comes
back with every other entry byte for byte, a Markdown file keeps its line ends. A Markdown file that has gained
pictures, recordings or tags is saved as a zip beside it, with the Markdown and its `images/` and `audio/` inside, when
you say so ([Opening a file from your computer](../studio/open-files.md)).

## a0.5.1 — 14 October 2026

### Spoken Persian in the dictionary

The dictionary panel reads a Persian word written as it is said (خونه, میگم, اینجوری, دوس دارم,
خاهر) as the formal word it stands for, and says so: a tinted card with a pill, the word as
written and the word it was read as, the reason in words, its pieces and its sound; two readings
of one word are numbered, the likelier first. It is in the book's panel, the player's, the
phone's sheet and the review of a transcript, and needs nothing to install or switch on
([Spoken Persian](../lookup-and-languages/dictionaries.md#spoken-persian)).

### Double-click lands on the text, and the preview in its own tab

In the editor, a double-click on a word of the preview selects that word in the
source and scrolls the source to it, as in Overleaf
([Double-click to land on the text](../studio/editor.md#double-click)).
**Preview in its own tab**, in the gear's **Editor** group or with **Own tab ↗**
over the preview, gives the whole window to the source and draws the finished page
in another tab of the browser, from what you type, unsaved changes included; a
double-click there lands the editor on the text too
([The preview in its own tab](../studio/editor.md#own-tab)).

### The LaTeX, with what it needs to compile elsewhere

**Download ▾** of a studio document has a new line, **LaTeX + media (.zip)**,
beside **LaTeX (.tex)**: the `.tex` of the last build with its pictures, its
fonts and its LaTeX drawings, so that it compiles in Overleaf or anywhere. Each
drawing is there as the compiled PDF `main.tex` includes and as the `.tex` it
was made from, for whoever wants to change it, and a `README.txt` says how to
compile ([Taking the LaTeX away](../studio/pdf.md#taking-the-latex-away)).

### The doors' pages say less

The page of each door of the [hub](../getting-started/the-hub.md) — the hub
itself, **Books**, **Videos**, **Exercises**, **Review later** and
**Settings**, on a computer and on a phone — no longer has a line of
description under its title: the doors' cards on the hub say what each one is,
and the page is what you came for. The books' page and the videos' page are
titled **Books** and **Videos**, and no longer *Ilya Frank reading editions* and
*Frank-method videos*. The pages inside Settings (network, updating, LLM
integration, LM likelihood, speech to text, reading help, LaTeX drawings, your
prompts, skills, pictograms and About) have lost theirs too; where a line said
something the page did not (that transcription runs on this computer and the
audio stays there, that nothing is fetched from ARASAAC until you press a
button, that Parseh's own prompts are not listed), it is now in the page's own
note.

### The transcript is never held back

**Use this transcript** used to be refused while a chatbot review still waited for
answers, after the model's settings had changed, and, with one message for every cause,
when a single choice did not fit. It is now there whenever no tool is running, and what
does not fit is left out alone and said: the word stays as Whisper wrote it. A pasted
answer is read the same way: a row that does not fit, or a line without a label, no longer
takes the whole answer with it.

### An answer read loosely says so

Parseh reads a chatbot's answer generously, and used to say nothing of where
that generosity was needed: a line picked out of a reply of several, a label
given twice, a row without its **sure** or **unsure**, a change that reached past
the word. Now such a word wears a **≈**, its card and panel say in a sentence
what was forgiven, and **Ask again for this word** asks the model for it alone;
**≈ N read loosely** lists them all and one button asks again for every one.
A sure edit whose answer was read loosely is not taken by **Accept the sure
edits**. A change the model made that could not be used no longer passes for
"the model agrees": the word has **✗ no answer** and the model's own words as the
reason. It holds for every method, including the connected model, the
likelihood comparison and Whisper's second look, which says why when it failed
([When an answer had to be read loosely](../lookup-and-languages/transcript-review.md#when-an-answer-had-to-be-read-loosely)).

### The model's answers, one by one

A review used to leave you with a transcript full of ✎ words to open one by one,
and said nothing of the words the model had looked at and left alone: the
importer threw those rows away, reason and all. Now every word the model was
asked about ends in one of four outcomes, **✎ changed**, **✔ agrees with
Whisper**, **? not sure either way** or **✗ no answer**, with the model's
reason, in the transcript, in the word's panel and in a summary line above it.
**Go through the answers** opens by itself when an answer comes in and shows one
word at a time (the caption with the word marked, what Whisper heard, what the
model proposes and why) with **Accept**, **Keep Whisper's word**, **Write my
own**, **Skip** and **Back**, and at the end what will change. **Accept the sure
edits, then look at the rest** and **Accept all the edits** take them together.
A chatbot's workspace answer now says **sure** or **unsure** for every row, in a
fifth column the prompt asks for; an answer without it is still read. The
external panel shows five steps and where you are in them
([Go through the model's answers](../lookup-and-languages/transcript-review.md#go-through-the-models-answers)).

### The reasoning workspace is not divided unless you ask

An external chatbot review by **Reasoning workspace** (copy and paste) used to
cut a long transcript into several prompts, one batch at a time. The workspace
ZIP already holds the whole transcript, which is the point of a workspace, so
it is now one prompt, and the prompt only says where everything is. **Divide
into several prompts**, under the method and off by default, gives it parts
again, for a chatbot that cannot open files
([Use an external chatbot](../lookup-and-languages/transcript-review.md#use-an-external-chatbot)).
**Suspect words** and **Whole text** are divided as before.

The same goes for the connected model: its reasoning workspace used to be handed
the transcript in small regions, one tool conversation each. It now gets the
whole transcript as one region, with the tool calls and the time its regions
would have had together, and **Divide the reasoning workspace into regions**
(off, among the review tools) brings the regions back for a model that cannot
hold so much.

## a0.5.0 — 7 October 2026

### One panel of settings on every page: ⚙ page

A book's reader, a video's player, a studio document and its editor, and an
exercise deck with its study and cram screens each have a **⚙ page** button in
the bar — a plain **⚙** on a phone — and one panel behind it with every setting
of that page. A row is a name, a sentence and a control; a group says whether
its settings are saved on this device or follow you to your other devices. On a
phone the panel is a sheet from the foot of the screen, half the screen high,
with the text still showing above it, and it takes the place of the **⋯**
menu. **Aa** opens it at its **Text** group, and the type controls of the
studio — the sliders in a document's toolbar, and the sheet's own theme menu —
are in it now: there is one set of sliders, and one theme. The **Browser |
Mobile** switch moved into its **Interface** group on the pages that have it
(the hub keeps its own in its bar), and the page's **◐** button is on every
bar now. It is not the hub's **⚙ Settings**, which is still for Parseh itself.
See [The ⚙ settings of a page](../getting-started/page-settings.md).

### Page zoom

Everything on a page — the bars, the buttons, the clouds, the sheets, the
subtitles — can be made bigger or smaller together, from 70 to 200 % in a
browser's own steps, for the whole of Parseh on this device: the hub, the
shelves, Settings and the pages. It is for the places that have no **Ctrl +**
and **Ctrl −**, the installed app and a phone. A step that would make the page
narrower than 320 pixels is refused, with the reason, so a phone held upright
goes up to 110 % and held sideways to 200 %. It was made and tried in Chromium;
Firefox and Safari have not been tried yet. See [Page zoom](../getting-started/page-settings.md#page-zoom).

### Levels have names

The buttons that show and hide a book's levels carry names — **With vowels**,
**Chunks**, **Plain** and **Nastaliq** in a Persian book, **Sentence** and
**Chunks** in an English one, **Furigana**, **Kana only**, **Chunks**,
**Plain** and **Vertical** in a Japanese one — and no numbers, under the word
*levels*; the sentence a level's tooltip says is reworded to say what it shows.
You can call a level anything of up to twelve characters in the panel, one name
for each language, and it follows you to your other devices. See [Levels and
their names](../books/levels.md).

### Diacritics

A Persian or an Arabic book, and a video whose lines hold vowel marks, can put
the small marks that write the vowels, the doubling and the silent stop away
from the screen: the first two levels of a book, and the lines of a video. The
third level, **Plain**, is as it was; the files, the search, the cards and the
PDF are untouched, and so is what the cloud's **copy** button and a card
carry. It is a switch in the panel, on this device. See [Diacritics](../books/levels.md#diacritics).

### Review later

Flag a chunk of a book or a phrase of a video without stopping — the cloud's
**review later**, the **L** key, a **⚑** beside the pencil, a held finger on a
touch screen — and it wears a dotted line, in every level and in a video's
phrases and subtitles. A button, **⚑ later**, opens the list: go
to a chunk, remove it (with an **Undo**), make its card or the cards one after
another, **Test myself**, **Copy the list**. The hub has a door, **Review
later**, and a page with every flag from every book and video. The flags are
yours: they follow you to your other devices, a phone keeps its own until it
can tell the computer, and none is ever written into a book or its bundle. See
[Review later](../books/review-later.md).

### Plainer names on the page's own buttons

**continuous** is **keep going**, and is remembered now; the **gap** is **between
repeats**; **⌃ bars** is **⌃ hide bars** (and **⌄ show bars**); in a book, **follow**
is **highlight** and **scroll to it** is **keep in view**, and both are drawn only
while **listen** is on; in the player, **follow** is **keep in view**, **pin** is
**keep video**, **◫ side** is **beside the text**, and **kana** and **pinyin** are
**kana only** and **pinyin only**. **hover ⏸** is **Pause while a gloss is open**
and **stop at a change** is **Wait at each new chapter**, and the two now live in
the panel only. In a document the sliders read **Persian text size**, **Latin
text size**, **Text width**, **Line spacing** and **Headword size**, and the
sheet's drag button reads **✥ dragging on**. See [The reader](../books/reader.md),
[Playing and listening](../books/listening.md) and [The video player](../videos/the-player.md).

### The foot's GitHub link, and the name in Chorus

The **GitHub** link at the foot of the hub, of Settings and of the guide leads to
Parseh's own repository; Licences, About and the README keep the link to the
author's profile. The name **Parseh** in the bar of every page of Parseh and in the hub's
title is set in TeX Gyre Chorus, the face the website sets it in.

### Fixed

Two pages writing the settings file at the same moment no longer make one of the
writes fail — the reading place, the flags and the settings take turns. On a
phone, **◐** on a document's page set the colours and left the sheet as it was;
the studio's pages now follow the same colours as the rest, at once, on every
device.

## a0.4.4 — 6 October 2026

### Parseh has a home of its own on GitHub

Parseh's repository moved to the **parseh-io** organisation
(`github.com/parseh-io/Parseh`). Nothing you keep changes. **Settings →
Updating Parseh** now asks the new place for the newest release; a Parseh
from before the move asks the old address, which GitHub sends on to the new
one, so it finds this release too — and when it cannot, **A zip of your own**
takes the release's zip by hand. See [Updating Parseh](../getting-started/updating.md).

### The guide at parseh.io/guide

The guide has an address of its own, <https://parseh.io/guide/>, under a slim
bar with Parseh's logo that leads to **parseh.io**, Parseh's site. A page
exported from Parseh now links there in its foot, for good; a page exported
before this version still says the old `github.io` address, which no longer
answers. The guide installed with Parseh is read from your computer and is
unchanged. See [This guide](../getting-started/this-guide.md).

On Android, Chrome offers to install Parseh with Parseh's own icons again: they
had been named at an address that stopped answering when the guide was
published another way, and an app whose icons cannot be fetched is not built.

### A friendlier Settings

**LLM Integration**, **LM likelihood** and **About** had lost their stylesheet:
their forms were drawn bare and the links of their feet ran together. They look
like the other doors now, and end in a foot like theirs, with the links that
reach the guide. On **Speech to text** the **Whisper program** is the first
thing on the page, since every model runs on it. **About** adds a few rough
numbers for the pleasure of it — cards answered, videos and books on the
shelves, and since when Parseh has been here — counted from what is on the
computer, with nothing recorded. See [About Parseh](../getting-started/about.md).

### a0.4.2 and a0.4.3 come with it

Those two versions were finished and not released on their own: this release
carries both, and their entries follow.

## a0.4.3 — 5 October 2026

### More Whisper models

**Settings → Speech to text** lists standard and language-specific Whisper
models, filters them by language, and remembers a preferred installed model for
each language. Persian and Hindi have separate fast and accuracy-oriented
choices. Models install independently, with cancellation, resume and verified
files; these labels do not guarantee better recognition on every recording.

See [Speech to text](../lookup-and-languages/speech-to-text.md).

### A transcript workspace with reusable tools

Transcription now opens straight into editing, with no review-method gate.
Try correction tools on the same pending draft, keep manual edits and locks,
and use the transcript when ready. **Settings → Speech to text** has an
**Automatically run a second Whisper pass** checkbox; the second pass can
also run later for remaining suspect words, a section, or one selected word.
It adds audio-based alternatives without changing original text or timestamps.
See [Adding a video](../videos/adding-a-video.md#speech-to-text).

### Check, pause and continue a transcript

Select a section or review one word with LM likelihood while keeping the full
surrounding context. Lock checked words before another review, or choose
**Select best for all** to put the latest method's first choices into the
pending draft. The similar-sound filter starts enabled and can be turned off
for another pass. **Save & pause** keeps the review on disk; **Continue pending
transcription** on Videos restores it after a browser or server restart.
Settings and ordinary review controls are shorter, with technical details
folded away. **Settings → About** shows version, installation information and
the locations of `serve.sh` and the Windows launcher. See
[LM likelihood](../lookup-and-languages/lm-likelihood.md) and
[About Parseh](../getting-started/about.md).

### Review a transcript before using it

Whisper results now open directly in the transcript workspace. Inspect low ASR
scores without sending text anywhere, or ask an already configured LLM for
validated word-level proposals; accept or reject them in a pending draft.
Only **Use this transcript** fills the box. **Settings → LLM Integration**
adds a reusable OpenAI-compatible connection, Ollama/Unsloth/generic presets,
served-model discovery, remote model selection, local credential controls and a connection test.
Short sentence replies, word-count progress, local failure recovery, a single
retry action, keyboard word edits and inspectable LLM responses keep review
under your control. A downloadable correction skill can be installed and
invoked through Unsloth's Agent Skills API.
Saved Studio share links load installed model variants/options through the API.
Separate review models and skills support a whole-text check, including confident
Whisper words and spans split across ASR pieces. See
[Reviewing a transcript](../lookup-and-languages/transcript-review.md).
Word playback pauses shortly after the selected span. Installed dictionaries
add a separate suspect-word cue using the readers' base-form rules, and the
inspector compares meanings for the original, Whisper alternatives and proposed
LLM replacements.
The existing faster-whisper backend exposes native beam alternatives where
they map exactly to a source word, with sequence scores labeled separately
from word probabilities. The low-ASR-score threshold remains 0.5. An additional reasoning workspace
review gives a tool-capable model a temporary blanked transcript and CSV evidence,
first skimming unblanked text and then resolving numbered entries with isolated
Python. Its model selection is separate; existing review methods remain available.
Each of the three methods also supports an external chatbot through a copied
prompt and pasted answer. No configured endpoint is needed. Workspace review
can download its text/CSV files for an external service with file/code tools.
Imported proposals are checked and remain in the pending draft until accepted
and explicitly used.
An additional [LM likelihood](../lookup-and-languages/lm-likelihood.md)
method searches raw model probabilities for candidate words and ranks the original,
every Whisper alternative and those candidates using fixed original context.
Select installed GGUF weights separately from chat models. Its isolated CPU/GPU
worker reports numerical scores, candidate origins and incomplete coverage;
changes still require explicit acceptance and Use.

### Colour meaningful parts of a word

Studio can colour a stem, affix, radical or ending without splitting the
word. Select the exact letters and use the split **colour** control; another
selection may receive another colour, and **No colour** removes only the
selected part. Persian and Arabic keep their cursive joining, Unicode
graphemes stay whole, and the word remains one unit for copying, search,
glosses and its pronunciation cloud. The same colours reach the PDF and a
downloaded HTML page. Word clouds now contain linguistic annotations only;
colour is an authoring operation. See [Colours and
pronunciation](../dialect/colours-and-pronunciation.md#colouring-part-of-a-word)
and [the editor](../studio/editor.md#insert-at-cursor).

### Exact word times while adding a video

Speech to text can now keep the word boundaries it heard while you correct a
transcript. Settings offers an optional, per-language exact-word-time network:
it is local, hash-checked before it is installed, and leaves Whisper's captions
unchanged. The add page remembers whether to use it; Whisper still works when
it is absent or switched off. The editor uses a recorded word at a new caption
boundary, preserves a start you set yourself, offers undo and redo, and can
tidy from ordinary text cues or from recorded pauses. The captured audio is
not retained. See [Speech to text](../lookup-and-languages/speech-to-text.md),
[Adding a video](../videos/adding-a-video.md#speech-to-text) and
[Mending the transcript](../videos/mending-the-transcript.md).

### Target-language cards stay in reading order

A Markdown or exercise-deck card made from a book or video now marks its
target and every context line as target language automatically. This keeps
right-to-left punctuation and line wrapping in their correct reading order;
Anki cards and fields that already contain markup stay unchanged. See
[the reader](../books/reader.md#making-a-card).

### Keyboard skipping in Mobile mode

On a keyboard, Mobile mode's ← and → now do the same chosen-seconds move as
↺ and ↻. Shift keeps a book reader's subparagraph keys, while a video skips.
See [Mobile mode](../getting-started/mobile-mode.md).

## a0.4.2 — 30 September 2026

### The meaning under a phrase is a gloss

When an LLM glosses a stretch, each phrase's meaning now says what *that*
phrase says, in the order of the text, instead of a fluent translation of the
sentence cut into as many pieces as there are phrases. Every gloss prompt
carries the rule, with an example: see [What the meaning
says](../books/glossing-with-an-llm.md#what-the-meaning-says) for a book and
[the same for a video](../videos/glossing-with-an-llm.md#what-the-meaning-says).
Glosses an LLM wrote before a0.4.2 may not be aligned: **re-gloss** redoes a
stretch.

### One prompt kit, and a row of controls for it

Every prompt Parseh hands to a chatbot is assembled from three parts (the
instructions, the answer contract, the data), opens with a line saying which
prompt it is and which Parseh made it, and each page that copies one now says
how long it is before you copy it. The buttons around a prompt are one row,
drawn once, on the studio's prompt page, the exercise dialog, the add-a-video
page, the transcript tidy, the player, the reader and Ask LLM. A reader built
before a0.4.2 shows the new row after **rebuild the reader**.

### A video's vocabulary in the books' entries

A video's vocabulary line may now use the books' entries (`\dw`, `\vb`, `\bw`,
`\pw`), drawn as the reader draws them, and the prompts for a video ask the
chatbot for them (a plain line still works and looks as it did). The four buttons that insert them, in a book's chunk sheet and in a
video's ✎ form, say what they write and show an example. See [Editing a
phrase](../videos/editing-a-phrase.md).

### A book made by an agent, in place

A book can be made by an agent of your choice working in the book's own
folder, which Parseh makes for you: the library shows it as **being made**,
its reader shows the batches as they arrive, you steer it by writing asks, and
**Finish** ends the making. Nothing to copy into a terminal. The folder holds
`AGENTS.md`, the whole method (the tools with their full paths, the shape of an
annotation, the checks), made from the ten parts of one method, and the same
method as a project skill, so that any agent that can work in a folder can make
the book. Every device you let in can do all of it, bar opening the folder on
the computer's own screen; the text may be given **a part at a time**, a file or
pasted, and the agent takes each part before its next batch. You can write the
instructions again from the page. See [A book made by an
agent](../books/made-by-an-agent.md).

### Prompts of your own

Before **copy the prompt**, on every page that has one, a menu keeps the prompts
you write: one added after Parseh's, or one in place of it, for a language or
for all, saved and deleted there, with a line that says when Parseh's own has
changed since you started from it. **Settings → Your prompts** exports and
imports them as files. The LLM prompt page's Edit prompt, Save custom prompt and
Reset to default are gone: the menu does it, and the custom prompt you had is in
it as *my studio prompt (from before a0.4.2)*. See [Your own
prompts](../studio/your-prompts.md).

### The studio's prompt, in parts you tick

The prompt that asks a chatbot for a document is built from boxes you tick (a
short answer, a lesson, a vocabulary study, or your own set), with a level and a
length, and says its size as you tick; the exercise dialog ticks beforehand
what the page already uses and the exercise types you want. See [The LLM prompt
page](../studio/llm-prompt.md).

### The transliteration in IPA, and the short vowels

A prompt has options you set for that prompt: the scheme of the transliteration
(the language's usual one, or IPA) and, for Persian and Arabic, whether the
chatbot writes the short vowels. A book's or a video's own file keeps the scheme
it was made in, and an answer that only added the short vowels is written with
its gloss. See [Glossing a book with an
LLM](../books/glossing-with-an-llm.md) and [the same for a
video](../videos/glossing-with-an-llm.md).

### A worked example in every language's conventions

Each of the eleven languages' conventions now carries a worked example, one
vocabulary convention for books and videos, and its IPA variant, and the
sources sidebar's paragraph left the prompts for the guide. See [Adding a
language](../lookup-and-languages/adding-a-language.md).

### Skills for your chatbot

Parseh builds three skills on request, from the same parts as its prompts:
**parseh-gloss**, **parseh-markdown** and **parseh-book**. **Settings → Skills**
downloads them with the steps to install each in the tools that take skills, and
the row's **copy the request for the skill** copies a short request, a few lines
instead of the whole prompt. See [Skills for your chatbot](../studio/skills.md).

### A sound in a video's place

A recording, from a file or a link, can stand where a video stands: it plays in
the player with its waveform, keeps its timings, and travels in a bundle and a
backup like a video. See [Adding a video](../videos/adding-a-video.md).

### Notes on a video's phrases

The note a model leaves on a phrase can be edited or taken off in the ✎ form,
and a **✱ notes** button in the browser player lights every phrase that has one,
to see where an LLM may have flagged a doubt. See [Editing a
phrase](../videos/editing-a-phrase.md).

### Flashcards that turn

On a vocabulary or opposites flashcard the example, the notes and the source go
by default on the side the card turns to; a `-side` field and a box in the
exercise form say otherwise. See
[Flashcards](../dialect-exercises/flashcards.md).

### Pictograms (ARASAAC)

**Settings → Pictograms (ARASAAC)** fetches ARASAAC's pictograms and the words
that name them, only when you ask, with their licence said first and their credit
kept beside them. The studio does not use them yet. See
[Pictograms](../studio/pictograms.md).

## a0.4.1 — 29 September 2026

### Speech to text

Optional, local, and made on this computer. While you add a video, Parseh can
write its transcript with Whisper: nothing is sent to a speech-recognition
service and nothing is installed until you ask. It has a door of its own in
Settings, [Speech to text](../lookup-and-languages/speech-to-text.md), where
you get the program and one of two models — faster-whisper / large-v3-turbo
(recommended: faster and lighter) or large-v3 (higher accuracy, larger and
slower) — with what each costs said before it starts. The processor is a
separate choice: the CPU always works, and an NVIDIA graphics card is used
only when Parseh has proved it can be; the page says exactly what is missing
when it cannot (for this version of the program, the driver and cuBLAS for
CUDA 12 — cuDNN is not needed), and a button looks again. Any device that
has been let in may get, stop or remove it: only files Parseh pins, each
checked against its hash, can ever be fetched. Everything lives in the new
`stt/` folder, which updates and going back leave exactly as it is
([Updating Parseh](../getting-started/updating.md#what-it-keeps)).

On the Add a video page, once it is set up, the transcript step has a block
that writes the transcript for you: pick the model (only what is installed)
and how it is processed (Automatic, CPU, or an NVIDIA graphics card once it
is ready), and press Transcribe. A film on this computer is read straight
from its file, so nothing is played and any browser or device will do. A
YouTube video is loaded in a frame on the page and recorded through this tab
while it plays, in real time, from its beginning (Chrome or Edge on a
computer; the page says what you need to turn on, and says plainly when your
browser cannot). The words arrive in the transcript box, timed to the video,
ready to edit; the video is never added by itself, a transcript you wrote is
never replaced without asking, and a prompt you had prepared for an LLM is
taken away because it is out of date. A YouTube video that was recorded keeps
its waveform when you add it. Nothing is installed or fetched by opening the
page, pasting a transcript works exactly as it did, and a video already added
has none of this. See [Adding a video](../videos/adding-a-video.md#speech-to-text)
and [A film on this machine](../videos/a-film-on-this-machine.md#speech-to-text).
The recording of the tab is one piece of code now, shared by the waveform and
the transcript; and, on the way, after a waveform was drawn, stopping the tab
share no longer pauses the video or puts its speed back.

### Hover ⏸ in a book

A video has long had a switch, **hover ⏸**, that makes it wait while you read
a gloss. A book read aloud has the same now, in its reader on the computer
(beside **hover**) and on a phone (under ⋯, **Listening**). Turn it on and
opening a gloss cloud pauses the narration; it goes on a third of a second
after the cloud closes, so moving from one word to the next does not make it
stutter. A narration you paused yourself is never started by it, the
dictionary's sheet on a phone still waits it out once, and in **loop** the
silence between repeats waits too. It is off to begin with and remembered on
that device only. See [Playing and listening](../books/listening.md).

### Edit times by ear, where you are listening

While you listen and hear that the alignment was lost, you no longer have to
go through the narration panel to fix it. A book's header has a new button,
**edit times by ear**, right after **edit times**. It opens the sheet that
moves the boundaries over a picture of the sound, on the recording the text
is following and at the subparagraph you are on, so the boundary to move is
already in front of you ([Fixing the timings](../books/timings.md)). A
video's **the timings** does the same: it now opens at the caption under the
playhead instead of always at the first ([The timings](../videos/the-timings.md)).
A book built before needs **rebuild the reader** to get the button (an update
does it for you). Neither exists in the mobile mode, which never edits.

### Try again, and pages that are only slow

The page that says Parseh cannot be reached no longer looks as if Try again
did nothing: press it and it says *Trying…* while it waits, and if the computer
still does not answer it tells you when it tried; if you came from another
page, **Go back** is there too. And a page Parseh has not kept on this device
no longer says it cannot be reached just because the computer is slow to make
it: follow a link to a big document and the page you are on stays as it is
while the computer works, up to half a minute, for as long as the computer is
answering; then the new page opens. When the computer really answers nothing,
the message comes after about four seconds (two and a half when Parseh has
already said the computer is away), as before. A link opened where no Parseh
page is open, or from a tab behind another, has nobody to ask and still says
it early, and Try again on that page cannot wait for a slow computer: go back
and follow the link again from a Parseh page. Downloads made on demand — a
document's HTML page, its zip, a book's zip, a backup, an Anki deck, a deck's
export — were checked from another address with the app's worker in control,
with the computer made slow on purpose and stopped on purpose: they wait, say
what is being made, and say in words when the computer cannot be reached
([Parseh as an app](../getting-started/mobile-mode.md),
[Troubleshooting](../reference/troubleshooting.md)).

## a0.4.0 — 28 September 2026

### LaTeX drawings

What MathJax cannot draw — a reaction with `mhchem`, a molecule with
`chemfig`, a TikZ drawing, a plot — LaTeX itself draws now: in a block
between `::::latex` and `::::`, four colons, so that it may stand in a
Jolly card's field too, or inline, `[...]{latex}`, right inside a line of
prose or an exercise's option, sitting on that line's own baseline. Each is
compiled on its own and becomes one picture: the same drawing on the page,
in the PDF, in an HTML export and on a phone. A page never waits for them:
it opens at once, and the drawings not made yet come in under a bar. One that cannot be made shows
its source and a line saying why, with the button that mends it. The
editor has a sheet for writing one — its preview beside the source and
scaled to fill its pane, the drawing made as you type, a caption for a
block, size and position folded away unless you have set them — and **✎** on
a drawing opens it again. A block may carry a caption,
`caption="…"` in its braces, set under it as a picture's is. The guide
shows its examples beside what they draw, and the exercises have a page of
their own for them ([LaTeX in exercises](../dialect-exercises/latex.md)). A
drawing kept while you are
only trying it out is not kept for long: it is a document or an exercise
being saved that keeps a drawing, so trying a few before settling on one
leaves nothing behind ([LaTeX drawings](../dialect/latex-drawings.md)).

### Themes, in Settings

**Settings → LaTeX drawings**, in the same look as the rest of Settings,
keeps named themes: packages ticked from a list, the languages Parseh
teaches, a font, a preamble of your own, and the compiler. A fresh Parseh
has *default*, *chemistry* and *drawing*, and now also packages for
linguists and poets — syntax trees, dependency arcs, the IPA, pinyin over
Chinese characters. A theme is exported as a file and imported — its whole
preamble shown first; a rename says how many blocks name the theme, and
where, then rewrites every one. The same page gets the TeX packages a theme
needs into Parseh's own `texmf/`. A package a theme uses beyond the base is
Parseh's own even on a computer whose TeX has every package: a drawing uses
it only once Parseh has got it, and **Remove…** really takes it away. The
table lists every package the themes use — Parseh's own, each missing one
saying *Not installed*, what it costs and its own **Get it**, asked of the
TeX Live repository by itself and downloaded only when you press it, one at
a time; and the base, marked as coming with the computer's TeX, with
nothing to get or remove. **Edit** on a theme takes the page to its editor. **Forget drawings nothing uses** shows a bar while it works, and no
longer keeps the drawings of a deck sitting in the trash. The page also
sets how long a drawing may take
([Themes](../dialect/latex-drawings.md#themes)).

### Flashcards that are asked both ways

A flashcard's **Which side appears first** has two more choices beside
*Front* and *Back*: **Both (random)**, which draws the side each time the
card is shown — on the page, in an exported page, in a deck — and **Both
(repeat)**, which shows the front, with a small note under the card that a
deck will ask both sides, and in a deck becomes two cards, one asking each
way, linked to each other. Editing or deleting one of the two asks whether to
change both or only this one, which unlinks them; and once one side has been
answered the other waits until the next day. On paper both act as *Front*.
The exercise form, the deck's own forms and the card sheets of books and
videos offer the four choices, and the sheet's **⇄ both** now makes a real
pair ([Which side comes first](../dialect-exercises/flashcards.md#which-side-comes-first),
[a card in a deck](../dialect-exercises/in-a-deck.md)).

### A deck's exercises, filtered by where they came from

Beside a deck's text and tag filters, **Sources** narrows Browse to the
exercises one or more Markdown documents, books, videos or notes made — or
to the ones written in the deck itself. Each choice says how many matching
exercises it has, and the choices themselves narrow with the other filters,
so a source with nothing left to show is not offered
([Browsing a deck](../exercises/deck-page.md)).

### The transliteration cloud on an exported page

On a page exported for a website, pointing at a word of the target
language opens the cloud — its transliteration, the kana, the colours —
and what is changed there changes the open page only, and is gone with the
tab; the first click says once, at the top of the page, *Changes made here
are not saved*. The words of this guide that carry a transliteration or a
reading open the same cloud, each in its own language
([A page for a website](../studio/web-page.md)).

### The phone's video: the size of the subtitles

On a phone, the subtitles over a video on the whole screen have a text size
of their own, apart from the transcript's: an **Aa** button in the corner of
the whole screen opens it, and the subtitles grow or shrink at once while the
video plays. The size is remembered on that phone; the transcript's own size
keeps its slider on the first line of the header, where the book reader's
is ([Browser and Mobile](../getting-started/mobile-mode.md#the-videos)).

### Wider sliders for books and videos

The **Aa** sliders of a book and of a video reach about half as far again as
they did, at both ends: larger and smaller text and glosses, a narrower or a
much wider column, tighter and looser lines, and a reading from far smaller to
three times its size. Where one end would stop being readable, the extra
went to the other end ([The reader](../books/reader.md),
[The player](../videos/the-player.md)).

### An export to HTML, with a bar

**Download → HTML page, for a website (.html)**, and a deck's **Export selected
to HTML**, show a bar while the page is being made, however long it takes,
and save the file when it is ready. From another device the export could
land on *Parseh cannot be reached* if it was slow; it never does now, and a
failure is said in words with **Try again**
([A page for a website](../studio/web-page.md)).

### Deleting a document

The library's cross and the document page's **Delete document** ask in
Parseh's own window, as a deck's delete does, and the document leaves the
list at once ([The library](../studio/library.md)).

### Going back

Documents, notes, decks, bundles and shelves are kept in a new shape, since
a latex block may be in them: a0.3.3 does not know one. Going back says so
first, under *What may not survive going back*
([Updating Parseh](../getting-started/updating.md)).

### Settings, one bar on every page

Every page of **Settings** — Reading help, Network, Updating Parseh — starts
with the same bar of doors, the page you are on marked, each door saying who
may change what is behind it; moving from one page to another never needs
the hub. **Network**, the oldest of them, is laid out as the others now
([Other devices](../getting-started/other-devices.md)).

## a0.3.3 — 25 September 2026

### Estimate the next N seconds

On the sheet of a book's **by ear** and of a video's **the timings**, a small
box beside **estimate the rest** reads **the next [ ] s**. Type a number of
seconds in it — 90, or 1:30 — and the button becomes **estimate the next 90
seconds**: the same guess, **by the text** or **by the sound** as the switch
says, over a shorter stretch — from the line in hand to the boundary closest
to that many seconds after it, on either side, and that boundary stays where
it is. Nothing outside the stretch moves, and a shorter stretch is a shorter
wait by the sound. **E** runs whatever the button reads. Empty, it is
**estimate the rest**, as ever; a box that holds anything but seconds is
refused in words and estimates nothing. The number is not remembered: every
sheet opens on the rest. It is explained in full for
[books](../books/timings.md#only-the-next-few-seconds) and for
[videos](../videos/the-timings.md#only-the-next-few-seconds).

## a0.3.2 — 25 September 2026

### Updating Parseh from Settings

**Settings → Updating Parseh** puts another version of Parseh in place of
the one you have, and keeps everything that is yours: the books, the
videos, the documents, the decks with every answer ever given, the Anki
cards and clips, the dictionaries and models, your settings, the
certificate and the devices you let in. **Check now** asks GitHub for the
newest release, and **Download** fetches it, checked against its checksum;
or choose a release's zip you already have. **Look once a day** asks by
itself, and is off until you tick it.

Before anything happens the page says **which way it goes** — newer, older
(*going back*), or the same version again, all three allowed — which files
it writes and deletes, and any file of Parseh's that was changed by hand,
which is kept in a backup and listed. **A file of yours that an update
replaced** — one you had put where the new version ships a file of the same
name — goes back where it was, byte for byte, when you later install a
version without that name (going back, most often); the page lists it under
*Yours, put back*. Going back to a version that would
read some of your data in an older shape waits until you tick that you
understand, and copies the small files of your content first. While it
runs the page shows each step; afterwards the report stands at the top,
with **Back to where you were**. An update that fails puts everything back
and says in words which step it stopped in and why, with the technical line
beneath in small type. An update that is interrupted is finished
or undone the next time Parseh starts. Only the computer installs one: a
phone may look, and is told why it may not. A Parseh installed before this
version cannot update itself yet — install this one afresh from its zip,
once ([Updating Parseh](../getting-started/updating.md)).

**The app on a phone is told.** The next time it reaches the computer it
takes the new version and says so once, in a line at its foot — *Parseh
was updated to*, and the number — and nothing you kept is lost. *Change
what is kept* calls the files an update changed *updated*, not damaged,
and fetches nothing again for them
([Browser and Mobile](../getting-started/mobile-mode.md#the-books)).

### Releases, and the version on the hub

Each version of Parseh is now a **release** on GitHub: one zip,
`parseh-<version>.zip`, holding the program and nothing else — no tests,
no content — with a list of its own files inside, which is what an update
reads. That zip is how Parseh is installed now
([Installing Parseh](../getting-started/installing.md)). And Parseh says
**which version it is**: at the foot of the [hub](../getting-started/the-hub.md#the-foot)
(on a phone, on a line of its own at the very foot), on **Settings**, and
in the first line the server writes as it starts. A book or a video
downloaded as one file names the version that wrote it.

### The reading help moves into Settings

The page that fetches dictionaries, translated sentences, translation
models and character components is now **Settings → Reading help**, at
`/settings/reading-help/`. The old address still opens it, so a reader
built before, or a page kept on a phone, needs no rebuild.

![The reading-help page: the cards of two languages on the shelf, each row with its state, its size and what it would add](../lookup-and-languages/shots/reading-help.png){width=90 align=center}

It is laid out **by language**: a card for each language on your shelf,
saying what it has and what it could have, with **Get everything** and what
that costs; the other languages one line each; and a card for what they
all share. Each row's state is a sign and a word — *Installed*, *Built by an
older Parseh*, *Not yet* and the rest — with the licence of what it holds
and, not yet installed, a small example of what it would add. Sizes are said
**before** anything is fetched, and nothing starts that the disk has no room
for. A download shows a bar with **the time left**, has a **Stop**, and
**carries on** from where it stopped. **Get everything** runs on the
computer, one download after another, so a phone may lock its screen.

**Who may change what** is now a property of each setting: one that decides
who may reach Parseh, what it exposes or what it runs is changed on the
computer only. So a phone let in may get and remove a dictionary, but not
touch **Network** or update Parseh — each says why, with a lock — and the
pairing code is shown on the computer alone
([The reading-help page](../lookup-and-languages/reading-help.md),
[From a phone or another computer](../getting-started/other-devices.md)).

### A language you add is yours

A language added with `lib/newlang.py` is kept in `config/languages.json`,
beside your settings, where an update cannot take it away, and its Anki
note types take ids Parseh's own languages never use
([Adding a language](../lookup-and-languages/adding-a-language.md)).

### Only Parseh's own pages change anything

A page on another site, open in the same browser, could make the browser
send Parseh a request that changed something — stop it, delete a book,
empty the clip tray. Now anything that changes Parseh must come from one of
Parseh's own pages; any other request is refused, in words, and changes
nothing. Reading is as it was: a link from anywhere still opens a Parseh
page, and `./serve.sh stop` still stops it
([Troubleshooting](troubleshooting.md#starting-parseh-and-installing-it)).

### Offline only when the computer is really gone

Parseh says **offline** only when it is sure the computer cannot be reached:
at once when the phone has no network, within a few seconds when the
computer refuses, and after 45 seconds of silence when it answers nothing at
all — which is what a computer that is off or asleep looks like over
Tailscale. A slow answer is never offline: while one is late, a quiet
**checking…** stands where the chip would and everything goes on as usual.
**Refreshing a page always asks again** — the browser's reload, a pull down
from the top, or the new **↻** beside the *offline* chip, which in the app
on an iPhone or an iPad, with neither of the other two, is the only refresh
there is ([Browser and Mobile](../getting-started/mobile-mode.md#the-books)).

### Estimating the rest by the sound

**estimate the rest** (**E**) — on the sheet that moves a book's boundaries
by ear, and on a video's **the timings** — has a switch beside it: **by the
text** or **by the sound**. **by the text** is the guess it always made, a
slice of what is left for each piece in proportion to its text. **by the
sound** reads the picture of the sound instead and puts each boundary in a
pause it shows, where the length of the text allows, following the pace of
the speech as it changes. It hears where the voice stops and starts, never
which word is which: a better first guess to correct by ear, not an
alignment. When it is done it says how many boundaries sit in a pause it
heard. It takes a few seconds for an hour of recording, and up to about a
minute for four; meanwhile **stop estimating** (or Esc) gives the wait up
and keeps whatever you moved by hand.

It needs a picture of the sound, and is greyed where there is none, saying
why: on a YouTube video, draw the sound first; a book's reader built before
it gains it with **rebuild the reader**. It also needs one more package,
NumPy, which the installer adds, and so does an update from Settings that
brings it. The choice is
remembered in this browser, for books and videos alike
([Fixing the timings](../books/timings.md#estimate-the-rest-by-the-text-or-by-the-sound),
[The timings](../videos/the-timings.md#estimate-the-rest-by-the-text-or-by-the-sound)).

### A page for a website opens on Sepia

A document, or a deck's exercises, exported as **one HTML page** now opens
on **Sepia**, the warm paper made for reading, whatever the studio was
showing when you made it and whatever the student's computer or phone
prefers, even opened straight from the disk. That is only where it starts:
**Aa** still offers **Paper**, **Sepia** and **Dark**, and the page forgets
the choice when its tab is closed
([A page for a website](../studio/web-page.md#what-the-page-has)).

### The dictionary in a sheet, on a phone

On a phone, the dictionary no longer opens inside the gloss cloud, where it
was a small box scrolling inside the page and over the word. It rises from
the foot of the screen in a **sheet**, as *Keep on this phone* does: as tall
as the entry, up to most of the screen — even under a video pinned at the
top — and only the sheet scrolls. The word you looked up stays marked:
where there is room above the sheet the page moves it there, and where there
is not the sheet covers it, and closing the sheet shows it again. Each
word's senses are
**numbered, one to a line**, its part of speech a small label beside it; and
Persian, Arabic and every other language are set in their own type and
direction. **Swipe it down, tap beside it, or go back** to close it, and
nothing is left open. A video, or a book being read aloud, waits, paused,
while it is up; on the whole screen the sheet covers the subtitles, and
going back closes the sheet and leaves the video where it was.

The gloss cloud is the gloss, as it always was, and a chunk is glossed when
anything is written under it — a meaning, a transliteration or a vocabulary
line: it opens its gloss beside the word, and **dictionary**, beside *copy*,
opens the sheet. With the dictionary switched on, only a chunk with nothing
written under it opens the sheet at a tap, with no cloud. And a book or a
video with **few glosses** — fewer than half of all its chunks — shows which
chunks are glossed, so you can tell which a tap will gloss: where every
phrase already has a faint dotted line (a video's transcript, a book's first
pass in hover mode) the glossed ones have it darker, elsewhere in a book the
glossed chunks get a faint dotted line, and over the whole-screen subtitles
the glossed phrase's line is almost white. The cloud's **copy** and
**dictionary** are a finger's size now; a video's cloud on a phone no longer
offers the colour marks, which wrote into the video, and its transcript no
longer shows the **+** between captions that writes a note
([Browser and Mobile](../getting-started/mobile-mode.md#the-dictionary-on-a-phone)).

## a0.3.1 — 24 September 2026

### A blank's cloud in the browser too

A fill-in's blank and a matching exercise's box open **the cloud of the
bank's words** in the browser interface as well, as they do on a phone: click
the blank, then the word. Dragging is still there, and so is a word clicked
and then its blank — which puts the word there and opens no cloud. On a
document's page, in a deck, and in a page exported for a website
([Placement](../dialect-exercises/placement.md#moving-the-blocks),
[Matching](../dialect-exercises/matching.md#on-the-page)).

### The lines around a subtitle, and the dictionary under any gloss

On a phone, a video on the whole screen can show **the caption before and
the caption after** the one being said, above and below it in the same
cloud, a little smaller and greyer; every phrase in them opens its gloss at
a tap. The button beside the ⛶ in the corner turns them on and off, and the
choice is kept. And the gloss cloud of a book and of a video has
**dictionary** beside *copy*: it opens the dictionary for a phrase that has
a gloss too, which the cloud never did by itself — and, a version later, in
a sheet of its own ([The dictionary in a sheet, on a phone](#the-dictionary-in-a-sheet-on-a-phone);
[Browser and Mobile](../getting-started/mobile-mode.md#the-videos)).

### Flashcards to cut out and fold

In a document's PDF a flashcard is **a card to cut out and fold**: a frame
with round corners, its front in the left half and its back in the right,
drawn as the page draws them — the picture, the recording, the main field
bold and the others grey — and a dashed line between the two to fold it on
([Flashcards](../dialect-exercises/flashcards.md#on-paper)).

## a0.3.0 — 23 September 2026

### A book that comes onto the phone by itself

On Android, in Chrome, **Keep on this phone** no longer needs you to stay on
the page. A book now comes by **the phone's own download** — its text first,
then its recordings — with Android's notification saying how far it has got,
and the button says *Keeping… 43% — you can leave this page*: go to another
page, close Parseh, lock the phone. **Cancel** on the notification stops the
whole keep and leaves what had come; a second book waits for the first and
says so; a book that needs, for a moment, more room than the phone has free
says so before it starts, with **Keep it anyway** and **Not now**. If it
finishes while Parseh is closed, the notification says so, a tap on it opens
the book, and the next page you open says it once at its foot. *Kept on this
phone* lists a book still coming as *coming — 43%*, with **Stop**. And a keep
that stops part-way keeps what had come and says why, each reason in its own
words: stopped, a file the computer no longer has, or no room.

**The button no longer goes back to *Keep on this phone* in the middle of a
keep**, on any phone: it says *Keeping…* until the keep is over. On the iPad,
and in a browser without that download of its own, keeping is as it was: stay
on the page until it says the book is on this phone
([Browser and Mobile](../getting-started/mobile-mode.md#the-books)).

### The videos and the studio's pages on a phone

The mobile interface ([Browser | Mobile](#browser--mobile), below) now has
**the videos and the studio's pages** too: a shelf of **channels**, with a
channel's videos one tap inside it — the browser's own shape, instead of one
long list of every video of every channel — the player itself with its
transcript and glosses (the video at the left and the transcript at the right
when the phone is turned, with a divider you drag, and a full-screen button
that lays the line being said over the video — tap a phrase in it and its
gloss opens), and the studio's library and documents, to read, with their
exercises still answerable.

**The narration is moved from the foot of the screen.** ↺, ⏯ and ↻ float in
the corners a thumb reaches, with the speed beside them; they fade when you
stop touching the screen. Hold ↺ or ↻ to choose how far they carry (1 · 2 ·
5 · 10 · 15 · 30 · 60 seconds — one and two for going back over the phrase
you have just heard, in a video as in a book), and tap the speed to choose
how fast the narration plays. The computer's reader has ↺ ↻ now too, with **Shift+←** and
**Shift+→** — and **the speed no longer falls back to 1× by itself** when the
recording changes. The controls **keep their order in a book that reads right
to left**: time does not run backwards in Persian, so ↺ stays behind and ↻
stays ahead, wherever the words go. ⏯ shows **‖** and **▶** — the marks the
rest of Parseh uses, and not the one an Android phone drew as an orange
emoji. **A video keeps its own speed** now, apart
from a book's — watching and listening are different habits — and the speed
you tap is the speed shown **at once**, instead of a change late.

**The whole screen, on a video, is Parseh's own.** ⛶ used to hand the screen
to YouTube's frame, which took it whole: no subtitles could be drawn over it
and the way out was a bar that would not answer. Now the **page** goes full
screen and Parseh lays the video out on it — the picture on black, the line
being said at its foot, the controls where your thumb left them — and there
are **three ways out**, so nobody is shut in: the ⛶ in the corner, your
phone's back gesture, and a tap on the black beside the picture. A tap on a
word of the subtitle opens its gloss **over the subtitle**, where your finger
is. Where a phone refuses the whole screen, you get the same layout with the
browser's own bars, and it says so rather than doing nothing.

**A finger reaches what a key reached**: hold a finger on a word for *Card for
“word”*, *Copy the chunk*, *Copy the sentence*. And a **?** in the bar, on a
phone or a tablet, says what any button does when you tap it — the
explanations that only a mouse could read before.

**Parseh keeps your place.** The reading place of each book, the narration's
speed, the gap, the seconds and the theme are the computer's now, so a phone
goes on where the desk stopped — and it never moves you without asking.

### With the computer away

**It works with the computer away.** Keep a book, a video, a deck or a
document **on this phone**, and it opens, reads and plays with the computer
asleep, off, or a train away — the narration seeks as it always did.
*Kept on this phone* lists what you keep and gives the room back. Studying a
deck away is a **check-out**: take the deck out, study it on the train, and
every answer is sent home and scheduled as soon as the computer is there
([the mobile pages](../getting-started/mobile-mode.md)).

**Keeping was mended where it had never really worked.** A kept book would
open half-drawn in airplane mode and stop: one script every reader loads was
in no list, and the page never reached its text. A kept deck never showed an
exercise, because its exercises were asked for in a way no phone is allowed
to keep — now they come **with the deck**, with their pictures and their
recordings, one tick and nothing to choose, so *Cram all* works on a train.
A fully narrated book offered you no recording to keep at all where its
narration was written the older way, or was a `.webm`. And a kept book played
to the times it was built with rather than the ones you had corrected.

**A tick now means the file is really there.** *Change what is kept* looks at
**every file on the phone** before it draws a tick — the computer sends a
checksum with each one — and says so: *Looked at file by file: what is ticked
is whole on this phone.* A download cut off by a tunnel, or a refusal the
phone kept by mistake, is **unticked** and says *kept, but no longer whole —
tick it to fetch it again*. Beside it, *Change what is kept* and *Remove from
this phone* now share one line, half each. The recordings in that list say
**which chapters and sections** they cover, not only their paragraph numbers,
and the lines are narrower and against the left so there is room to scroll
with a thumb.

**And Parseh remembers that the computer was away.** Open a page after one
that said *offline* and it starts offline too, instead of pretending for a
few seconds that all is well. It still asks every time and puts itself right
at once if the computer is there.

**And the app says when it is ready.** Installing it puts the icon on the
home screen at once; Parseh then fetches the pages it needs to open with the
computer away, and says how far it has got — **Getting ready — 12 of 46** —
on the install page, which says **Ready** when they are all there, and on the
mobile hub, which says nothing once there is nothing left to fetch. On the
hub that line stands **at the foot, under the doors**, so it never pushes
them down and lets them spring back under your thumb
([Parseh as an app](../getting-started/mobile-mode.md#parseh-as-an-app)).

### Settings, and a phone let in with a code

The hub has a **⚙ Settings** door, and its first page is **Network**: who
may reach Parseh — this computer, a VPN, the Wi-Fi — the port it answers on,
and a certificate of your own, each changed with a button and taking effect
at once, with no terminal. A phone on the Wi-Fi is **let in once**, with a
short code shown on the computer
([Who may reach Parseh](../getting-started/other-devices.md#who-may-reach-parseh),
[Letting a phone in](../getting-started/other-devices.md#letting-a-phone-in)).

### Notes open at once, keep a folded run, and travel with the book

A note used to open the studio's whole document page inside the reader —
editor, scripts and all, about a megabyte of them, every time, and again for
every book. Now it opens as **the note and nothing else**: the studio's own
sheet, with its face, its colours and its marks, and no machinery behind it.
The reader and the player also **fetch the notes within a screen of where you
are**, so a mark opens the moment you press it, even from another room over a
slow connection. **Open in the studio** is in the window's head when the full
page is wanted, and a note that **holds an exercise** opens that full page
straight away, so nothing unanswerable is ever shown.

**A folded run no longer swallows its notes.** Folding a run of paragraphs
hid the seams and the marks in them. The fold bar now carries **a row of the
marks of every note inside the run** — the first three, then *+N more* — and
the row goes away when you open the run.

**And your notes go onto the phone with the book.** Keeping a book or a video
used to keep the text and the recordings and leave every note you had written
behind, so on a train each seam opened on nothing. *Keep on this phone* now
has **one line for all of them** — *its notes · 34 · about 280 kB* — ticked
unless you untick it: the marks are in their seams, the notes open looking
exactly as they look at the desk, and one that holds an **exercise** can be
answered away from the computer. The pictures in your notes come with them;
their recordings are a line of their own beside the narrations, so nothing
heavy is kept by surprise. Write a note at the desk afterwards and its mark is
there the next time the phone can reach the computer; delete one and the phone
gives the room back the next time you save that list, saying how many first
([Notes in the seams](../books/notes.md),
[Browser and Mobile](../getting-started/mobile-mode.md)).

### A frame off a film, and a video that will not play

**A film on this machine gives its frame straight away.** The picture is read
off the film itself, so there is no question about sharing the screen, nothing
to allow and no window to keep in view — and it works on a phone as on the
computer. A **YouTube** video's frame is still taken from a share of this tab,
which is a computer's affair: no phone browser shares a tab, and on a phone
the button now says exactly that instead of failing for a reason that was
never the real one
([Recordings and frames](../cards-and-anki/recordings-and-frames.md)).

**A video YouTube will not play says why.** A video that is gone, private, or
whose owner does not allow it to be played outside YouTube used to leave an
empty black box; now it says which of those it is, and what you can do.

**And it no longer says that on a phone that is online.** The player used to
put up *the video needs an internet connection* after six seconds, whatever
had really happened — and on a phone it happened often, because the app had
started fetching its own pages the instant any page loaded and was taking the
bandwidth YouTube's player needed. The fetching waits for the page now, and
keeps out of its way; the player waits for the video's own answer, gives it a
real chance, and then says what actually went wrong, with **Try again** and a
way out to YouTube.

### Picking a part of the book

The fold sheet, the sections sheet and a recording's **covers** used to
offer every paragraph of the book — or every subparagraph — in long lists,
twice over. They now show the book as an outline: its chapters, their
sections, and their paragraphs by number and first words. A click takes a
whole chapter, section or paragraph; **Shift**-click, or **stretch it to…**,
takes everything in between; and the pick is said in words (*chapter 2 · The
Wind · 14 paragraphs*). In the sections sheet you pick what you want to
name: a chapter, a paragraph, or a section's heading to rename or remove it.

What a recording covers is now written with its chapter (`2:1.1`), since
every chapter has a `1.1`. A recording of chapter 2 used to answer for
chapter 1's subparagraphs of the same numbers too. A recording saved before,
without the chapter, is read from its first label to the first matching
label after it — so in a book whose chapters each number from 1, a
recording of chapter 1 stays in chapter 1, where it used to run on into
every later chapter. See [Picking a part of
the book](../books/contents.md#picking-a-part-of-the-book).

### Licences

The foot of the hub, in both interfaces, now leads to **Licences**
(`/licences/`): what Parseh is under — the GNU GPL, version 3 or any later
version — with the licence's text, and, work by work, the fonts, MathJax
and the data the reading help downloads, each under its own licence. See
[Licences and credits](licences.md).

### These pages are the whole manual

The PDF manual that came before these pages is gone: they are the whole
manual now, and its old address, `/guide.pdf`, opens them instead
([This guide](#this-guide), below).

### Glossing a stretch with an LLM

A book's reader has **gloss with an LLM** in its header (and **gloss around
here with an LLM…** in the chunk sheet), and a video's player the same in
its bar. Pick a stretch — subparagraphs in the book's outline, or a first
and a last caption clicked in the transcript — and **copy the prompt**: it
carries the stretch as it stands, the chunks nobody has glossed marked to
do, the glossed ones as context, and the language's own conventions. Paste
the chatbot's reply back and press **fill from the answer**: the chunks are
written one by one, through the same door as a hand edit, and the report
says what was **filled**, **completed** and **replaced**, and what was
**kept**, **dropped** or left **unanswered**.

What is already glossed is never changed by an answer, whatever it says:
Parseh works that out itself, from the files as they are when you paste.
Two checkboxes widen it — **re-gloss what is already glossed** (which asks
you to press twice before it replaces anything) and **also fill the empty
boxes of partly glossed chunks** (which asks for every empty box of a chunk
that has a gloss, a vocabulary line left empty on purpose included) — and
an answer never writes half a gloss.
See [Glossing a stretch with an LLM](../books/glossing-with-an-llm.md) and
[Glossing captions with an LLM](../videos/glossing-with-an-llm.md).

### Deleting a gloss

**delete gloss**, in the chunk sheet and in the player's ✎ form, takes a
chunk's whole gloss off in one click — the text, the colour and the word
line stay — and **undo delete** puts it back, for as long as the page is
open. A deleted gloss counts as no gloss, so the next LLM prompt asks for
it: delete, copy, paste is how one chunk is glossed again. See
[Deleting a gloss](../books/writing.md#deleting-a-gloss) and, in the player,
[Deleting a gloss](../videos/editing-a-phrase.md#deleting-a-gloss).

### A blank gloss is legal everywhere

A chunk nobody has glossed used to be legal only in a book or a video
marked a draft, by a line in its `book.json` or `video.json` that had to be
taken out by hand at the end. There is no such mark any more: a blank chunk
is legal in every book and every video, for good. The checkers count blank
chunks in one note (*3 of 12 chunks have no gloss yet*) and list a chunk
half glossed as an error. The chunk sheet and the ✎ form save a gloss one
box at a time, and refuse only to empty, on its own, a box the language
requires — emptying every box is **delete gloss**. A cut or a join may leave
halves blank or half glossed, and a video bundle brought back with a half
glossed phrase is taken in, with a note. The **draft** tags on the cards and
the **draft** marks in the reader and the player are gone; a `"draft": true`
still in an older file is simply not read. See [Glosses still to
write](../books/adding.md#glosses-still-to-write) and [A video still being
glossed](../videos/video-info-and-drafts.md#drafts).

### A page for a website

A document, or a deck's chosen exercises, can now be **one HTML file** to
put on a website for students who have no Parseh, or to send: **Download ▾
→ HTML page, for a website (.html)** on a document's page, and **Export
selected to HTML** beside **Cram exercises** on a deck's page. The file
works with no server behind it, even opened from the disk. A document's
exercises can be answered and checked; a deck's page crams its exercises
as the cram page does. Pictures and recordings travel inside the file, a
clip cut down to its stretch where ffmpeg is installed, and a video stays
YouTube's player (which plays only on a website: opened from the disk, a
line under it says so and opens it on YouTube). **Aa** sets the size of the text and the theme. The page
holds none of the Markdown and nothing that edits, keeps nothing and sends
nothing, and its foot says it was exported from Parseh, with links to
Parseh on GitHub and to this guide. See [A page for a
website](../studio/web-page.md) and [Cram mode](../exercises/cram.md#as-a-page-for-a-website).

## a0.2.0 — 22 September 2026

### The books and the exercise decks on a phone, and as an app

The hub was the first mobile page; the books — a shelf, and every book's
reader as a reader only, with **↺ ↻** to move the narration by ten seconds
(or as many as you set) — and the exercise decks have followed: a cram of
your own picked from a deck, by tag or one by one, and **Next** in the very
place **Check** was. Every mobile page is made for a phone held sideways as
well as upright. And the mobile interface installs **as an app**: an icon on
the home screen, the whole screen for the page, no address bar
([Parseh as an app](../getting-started/mobile-mode.md#parseh-as-an-app)).

On a phone, a fill-in's blank and a matching exercise's box are filled the
other way round: tap the blank or the box, and a cloud offers the words of
the bank below ([Placement](../dialect-exercises/placement.md#moving-the-blocks),
[Matching](../dialect-exercises/matching.md#on-the-page)).

### Cram mode's Skip, and how it went

Cram mode has **Skip** too, as studying has, and its end now says how it
went and lists the exercises you got wrong at least once and the ones you
skipped — each shown solved at a click, and crammed again at one
([Cram mode](../exercises/cram.md#the-end)).

## Before a0.2.0

What was new when Parseh was first published, on 21 September 2026, before
it had a version number.

### Links between documents, by name

A link from one studio document to another used to name the target by a
code nobody could read. It now names it by its **name** — its title,
exactly as its `title:` line spells it:

```markdown
[the companion piece](doc:Verbs of motion)
[](doc:The shape of a Persian word)
```

The second, with nothing between its brackets, shows the other
document's title as it is now. What follows from that:

- **Names are unique.** No two documents of one library — the studio's,
  or the notes of one book or one video — share one. Whenever a save, a new document, **Paste LLM answer**,
  **Upload .md / .zip** or **Load from backup** would take a name already in
  use, nothing is written and a dialog opens, *This name is already in
  use*, with a field to rename the document already there, a field to
  rename the one coming in, or both. A name still taken is said under its
  field, and the dialog stays open.
- **Renames follow into every link.** As in Obsidian, change a document's
  title and every link that named it — in other documents, in itself, in
  the exercise decks — is rewritten to the new name, its shown text kept.
- **A link to a deleted document is left hanging.** It is drawn red and
  dashed, and works again the moment a document of that name exists — made,
  uploaded, restored or renamed.
- **↩ Linked from (N).** Beside **☰ Contents** on a document's page, it
  opens a drawer listing every document that links to this one, each with
  a few words around the link.
- **Doc link…** in the editor writes the link for you. Links written the
  old way still work, and were rewritten by name the first time the server
  met each library — the studio's when it started, a book's or a video's
  notes when they were first opened.
- **Two documents that shared a name were told apart then too.** Nothing
  forbade it before — a book's notes were all called *A note* — so that
  same first time, the oldest kept the name and each later one got a
  number after it, in its header: *A note 2*, *A note 3* and so on. A
  title that suddenly ends in a number is one of those: rename it as you
  like.

![The dialog a save opens when its name is taken: a field for each document, and what is wrong with a name said under it](shots/name-in-use.png){width=100 align=center}

All of it: [Names and links](../studio/names-and-links.md).

### The enlarged flashcard

**⤢ Enlarge** on a flashcard opens the same card over the page, laid out
exactly as it is on the page — every field where it sits there, a
right-to-left paragraph on the right, a Latin block to its side, every
line breaking where it breaks there — and then magnified as much as the
window allows. On a phone it is laid out a little narrower instead, so it
can be up to twice as large, though a line that is whole on the page stays
whole: only a paragraph that already wraps there may wrap at other words.
A click, Space or Enter turns it; Escape closes it. See
[Flashcards](../dialect-exercises/flashcards.md) and
[Studying](../exercises/studying.md).

### The RTL editor

For a document whose prose is a right-to-left language — a Persian
teaching English to Persians — **⇤ RTL editor** in the editor's bar sets
the whole source right to left, in the face of that language, every line
of it, a `prompt:` or `meaning:` with a Persian sentence included (a line
of Latin letters alone then reads as any right-to-left editor draws it);
**⇥ LTR editor** turns it back.
A document whose `lang:` is Persian or Arabic opens right to left by
itself, and the choice you make is remembered for each document. Only
the source box changes; the preview is drawn as before. See [Writing in
the editor](../studio/editor.md).

### Large print, and black and white

**PDF options ▾**, beside **Build PDF** on a document's page:

| Option | For |
|---|---|
| **Print size**: Normal · 11 pt, Large · 14 pt, Extra large · 17 pt, Maximum · 20 pt | Readers with low vision. Everything grows with the text, and the exercises a step larger still, with more room to write. |
| **Black and white — no colour, no grey (pictures keep their colours)** | Photocopies: the tints go white, coloured words print black. |

![PDF options ▾, open: the four print sizes and black and white](shots/pdf-options.png){width=95 align=center}

The choice is kept for each document, and the build badge says what a PDF
was built with (*17 pt · B&W*), and **built with other options —
rebuild** when the menu now says otherwise. Large print needs the TeX
package `extsizes`, which `./install.sh --pdf` installs (on Windows, your
TeX's package manager: MiKTeX Console, or the TeX Live Manager). See
[Printing to PDF](../studio/pdf.md).

### Exercises laid out for a pen

On paper, and only on paper:

- **Matching** — every entry of both columns in a frame of its own, the
  columns equally wide, with a gap between them for the line the student
  draws.
- **Construct the sentence** — the chunks in a row, each framed, and under
  them lines to write the whole sentence on: as many as it takes to hold
  one and a half times the sentence, measured as it is set.
- **True / false and yes / no** — each statement wraps in a column of its
  own, and the marks sit in a column at the right, level and aligned on
  every row.

See [Exercises on paper](../dialect-exercises/on-paper.md).

### Working…

Whatever takes a while — a book being built, an upload, a download being
packed, a backup, a restore, a narration being aligned, a studio PDF, a
dictionary being fetched — now shows on every page until it is over: a
pill in the corner says **Working:** and what, with **+N more** when there
are several. Click it for the list, each with its time, its progress where
it is counted and **open the page** it was started from; **shrink** folds
it to its spinner. The hub lists the same in a **Working…** panel under
its bar, and every stop button says what is still running before it stops
the server.

![The pill, opened on the page that started an upload](shots/working-pill.png){width=70 align=center}

See [The Working… indicator](../getting-started/working-indicator.md).

### The size of “all of it”

A narrated book's **download** sheet now says how big each of its three
shapes is, and **all of it** counts every recording — a book read in nine
parts carries nine files — where it used to count only the first. A
reader built before this says the old figure until **rebuild the reader**.
The player's **⤓** says the same of a film on this machine. See [Taking a
book away](../books/download.md).

### Browser | Mobile

The hub's top bar has a new switch. **Browser** is every page as it has
always been. **Mobile** is a streamlined set of pages for reading on a
phone, with no editing on them: a single column, big doors with their
counts, the language chips in one row, and the guide — and nothing that
edits or administers. The choice holds on every page and after a reload.
The hub was the first mobile page; the others followed it, version by
version, above.

![The hub in Mobile mode on a phone, with the Working… panel over the doors while an upload runs](shots/mobile-hub-working.png){width=60 align=center}

See [Browser and Mobile](../getting-started/mobile-mode.md).

### This guide

The hub's **guide** button opens these pages, at `/guide/`. The pages have
a list on the left, a search box that finds any word on any page, the
three themes, and working examples of everything the studio's Markdown can
hold.

- The installers compile the guide every time they run;
  `./install.sh --guide` compiles it alone.
- When Parseh serves it and the pages are missing, the front page offers
  **Compile the guide**; when they are older than their Markdown,
  **Compile the guide again**.
- Opened straight from the disk (`html-guide/index.html`), it needs no
  server at all.
- It can be published on GitHub Pages, and taken into a project of its
  own.

[Writing this guide](../writing-this-guide/_index.md) explains how the
pages are written, and [Compiling and
publishing](../writing-this-guide/compiling.md) how they are compiled and
published.

### New starter pages

**+ New** in the studio opens a new document on a page written afresh for
each of the eleven languages: a guided tour, in English, of everything a
document can hold — boxes, headings, target-language runs and blocks,
readings and colours, lemma headings, tables, footnotes, links by name,
formulas, pictures, a recording, a video, and one exercise of every kind —
with correct examples in that language. It ships with two pictures and a
short chime, which become the document's own when it is saved; delete what
you do not need. See [The library page](../studio/library.md) and [The
Markdown dialect](../dialect/_index.md).
