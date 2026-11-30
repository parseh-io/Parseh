---
title: The video index and channels
linkTitle: The index and channels
weight: 1
description: The videos page, the channels, finding a video by a few letters, what the tags on a card say, and taking a video off the shelf.
---

## Channels first, then videos

The videos page, `/youtube/`, is a tree of two levels: first a **channel**,
then a video of that channel. With a few dozen videos across several
channels, the channel is how you actually remember which one you want —
“the one from the bakery series” — and a flat list of forty titles in five
scripts is the page nobody reads. So the page shows the channels, each one
shut, and a channel's videos open under its card when you ask for them; and
when you remember a word of the title rather than the channel, a few letters
in the search field find it (below).

The channels are grouped under a heading per language, in the order of
Parseh's language registry (Persian first). Each heading gives the
language's English name, its own name in its own script, and how many
videos it holds.

Above the headings is the toolbox's row of **language chips** — **all**,
then one per language that has a video, each with its count. A chip hides
every heading and card of the other languages. The choice is the one
preference every page of Parseh shares: pick Japanese here and the books'
library, the hub and the add page start on Japanese too.

![A channel's page: three videos, in Chinese, Hindi and Persian](shots/channel.png)

## Finding a video

Above the channels is the **find bar**, the same on every shelf of Parseh —
the videos, the books, and on a phone or tablet too:

- **The search field** filters as you type. It looks in a video's titles —
  in its own language and in Latin letters —, its channel, its language (by
  its English name and by its own: *persian* and *فارسی* both find every
  Persian video) and its blurb. Every word you type must be found, in any
  order. Case, accents and vowel marks do not matter (*cafe creme* finds
  *Café crème*), nor do the two spellings of a Persian or Arabic letter
  (*کتاب علی* typed on a Persian keyboard finds *كتاب علي* written with
  Arabic letters), a missing half-space (*میخواهم* finds *می‌خواهم*), or
  the script of a digit. A search looks through every channel, open or
  shut: the videos it finds show under their channels, and the other
  channels and languages step aside until it is cleared. **Clear the
  search** (or **Escape** in the field) brings the shelf back; **/**
  anywhere on the page puts the cursor in the field. It all happens in the
  page, so it works with the computer away too.
- **The order**: **Recently added** (the default), **Recently opened** (the
  videos opened on this computer or device, the latest first) or
  **Title**. A channel moves as one, its newest — or last opened — video
  standing for it, and the videos inside it follow the same order; the
  languages keep theirs. The order is remembered on this device.
- **The channels**, a list of every channel with how many videos it has:
  pick one and the page goes to it and opens it. On a channel's own page
  the same list takes you to another channel's page.
- **Each channel folds**: its card has a button — **▸ 8 videos** — that
  shows its videos under it, and **▾ 8 videos** hides them again, without
  leaving the page. Which channels are open is remembered on this device.

The language chips go on working with the search: with Persian picked, a
search shows only the Persian videos it finds. When the chip hides all of
them, the page says so — *Nothing in the language picked matches “easy”;
10 videos in other languages do* — and offers **Show every language**
beside **Clear the search**.

## A channel is only a field

Nothing stores a channel. It is the `channel` field of each video's
`video.json`, grouped: a channel appears the moment its first video does,
and goes the moment its last one is taken away. A video whose `video.json`
names no channel is filed under **Unknown channel**, and every film added
from this machine without a channel of its own is filed under
**on this machine**.

A channel card says:

| Tag | Means |
|---|---|
| **3 videos** | how many videos of this language the channel has |
| **2 fully glossed** | how many have phrases under every caption and no phrase left blank — so a video that opens with a caption in another language, which carries no phrases, is not counted |
| **beginner**, **intermediate**… | the levels its videos are marked with |

A channel with videos in two languages has a card under each language, and
both cards open the same channel page.

## A channel's page

Click a channel card and its page, `/youtube/c/<channel>/`, lists its
videos, newest first, of every language it has them in — **‹ all
channels** goes back. Its find bar searches and orders them, and its list of
channels goes to another one. Each video card shows:

- the title in the video's own language (`title_native`), in its own script
  and direction — the Persian card above reads from the right;
- the channel;
- the title in Latin letters, and the channel again;
- the blurb, one sentence on what the video is;
- the tags.

| Tag | Means |
|---|---|
| **beginner** … **advanced** | its level, when it has one |
| **0:35** | about how long it is (the last caption's time) |
| **no annotations yet** | the directory has a `video.json` but no captions; the card is drawn quieter |
| **12 of 40 chunks glossed** | phrases, not captions, when some are still blank — a video [started empty](adding-a-video.md#start-it-empty) has a phrase under every caption and nothing written in them, so counting captions would call it finished ([A video still being glossed](video-info-and-drafts.md#drafts)) |
| **5 of 6 captions glossed** | how many captions carry phrases; a caption entirely in another language (the English opening of many lessons) never does |
| **6 captions glossed** | every caption carries phrases |
| **2026-09-05** | the day it was added |

Click anywhere on the card to open the [player](the-player.md). A video's
address is `/youtube/v/<id>/`, whatever its language: an id is unique
across languages, so the address does not name the folder.

Under the videos, **＋ Add a video** opens the add page, as on the list of
channels: one more video of the channel is added from there.

## Taking a video off the shelf

Point at a video card and a **✕** appears in its corner (it also appears
when you Tab onto it: the ✕ is the next stop after its card). It asks
first:

> Take “Persian at the greengrocer's…” off the shelf?
>
> It is moved to the trash beside the others, not deleted: nothing is
> lost, and it stops being part of the library.

It means exactly that. The video's whole directory — transcript, glosses,
notes, film, waveform — is moved to `youtube/videos/.trash/<id>-<date>-<time>/`,
a folder no page ever lists, and a message says where it went. To put it
back, move that folder back into its language's folder
(`youtube/videos/persian/<id>/`) and reload: the player reads its folders
afresh on every visit. There is no button for that way back, and no button
that empties the trash — both are deliberate acts with your file manager.

The same trash receives a video you replace when you add it again
([Adding a video](adding-a-video.md#the-answer)).

## The rest of the page

Below the channels:

- **＋ Add a video** — the page that adds one, from YouTube or from a film
  on this machine, glossed by an LLM or by you
  ([Adding a video](adding-a-video.md)).
- **⇆ Sync with Anki** — for cards you have edited inside Anki; the
  section *Cards and Anki* explains it.
- **⇩ Bring a video back** — takes back a video's zip, the one the
  player's ⤓ makes.
- **⇩ The whole shelf** — **Backup every video** and **Load from backup**.

The last two are explained in
[Taking videos away and bringing them back](downloads-and-backups.md).
With no video at all, the page says *No videos yet — add one below.*

The line at the foot of the page says where a video lives on the disk,
and that **＋ Add a video** adds one. (`youtube/PROMPT.md`, the recipe for
writing a video by hand in a session of a coding agent opened in the
project, is still there for whoever works on Parseh itself; everything it
does, the add page does from the browser.)
