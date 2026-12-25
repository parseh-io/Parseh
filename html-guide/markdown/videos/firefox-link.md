---
title: A YouTube video beside Parseh, in Firefox
linkTitle: Beside Parseh, in Firefox
weight: 2
description: In Firefox on the computer Parseh runs on, the Parseh link extension plays a YouTube video on YouTube's own page in a tab beside Parseh, with the transcript still following it — installing it, the two tabs side by side, what works and what is not offered, a Dehkhoda page read for the Dictionary door, what the extension does and never does.
---

In Firefox, on the computer Parseh runs on, a YouTube video can play on
**YouTube's own page**, in a tab of its own beside Parseh, instead of in the
player inside Parseh's page. A small Firefox extension, **Parseh link**,
links the two tabs: Parseh's page stays the one you read and work in — the
transcript, the glosses, the line being said, a click on a line, the pause
while a gloss is open, the speed — and the video plays in the other tab.

The same extension also reads, once, a page of the **Dehkhoda** dictionary
that Parseh's **Dictionary** door opened in a new tab when you pressed it
(see [Dehkhoda pages for the Dictionary door](#dehkhoda-pages-for-the-dictionary-door)).

This is for Firefox on this computer only. Every other browser, any device
that reaches this Parseh over the network, and the Android app keep the
player inside the page.

## Installing the extension

Open a YouTube video's page in Parseh, in Firefox, at the address Parseh
gives on this computer (`http://localhost:7654/…`). Where this Parseh
carries the extension, the **⚙** panel's **Playback** group has the row
**Install the Parseh link extension**, and so does the end of the
**why?** text under YouTube's player. Press it, and answer Firefox's
questions: it says what the extension may do — read YouTube's pages,
Parseh's pages on this computer, and Dehkhoda's pages (dehkhoda.ut.ac.ir)
— and asks you to confirm. Mozilla has
signed the extension; it is not in Mozilla's store.

If Firefox offers to **download** the file instead of installing it:

1. save it (`parseh-link.xpi`) anywhere;
2. open Firefox's **Add-ons and themes** page (`about:addons`), press the
   cog at the top, **Install Add-on From File…**, and choose the file.

Then reload Parseh's video page. When this Parseh carries a newer version
than the one installed, the same row says **Update the extension**.

If you later take away the extension's access to YouTube's pages (Firefox's
add-on page, **Permissions**), the video plays in Parseh's own player again
and the **⚙** panel says why (it offers no choice of where they play until
the access is back); the extension's own page (its **Preferences**
in `about:addons`) has a button that allows it again.

## Playing a video

With the extension installed, the box where the video would be is a small
panel:

- **Play on YouTube ↗** opens the video's page on YouTube in a new tab, at
  the place Parseh's page is at (click a line first to start there). Until
  that tab answers, the panel says it is waiting for it.
- Put the two tabs **side by side**: Firefox's split view, or the YouTube
  tab dragged out into a window of its own beside Parseh's.
- **Press play on YouTube** the first time: Firefox starts a video only after
  a press on its own page. From then on Parseh can start and stop it. If
  Firefox refuses a play asked from Parseh, the panel says **Press play on
  YouTube once**; Parseh does not keep trying.

Once the tabs are linked, the panel says where the video is and whether it
plays, and offers **Play here instead**. Everything in Parseh's page works
as it does with the player inside it:

| In Parseh's page | With the video in a YouTube tab |
|---|---|
| The line being said, lit and kept in view | Follows the YouTube tab |
| A click on a line | The YouTube tab goes there and plays |
| Pause while a gloss is open | Pauses and resumes the YouTube tab |
| ↺ ⏯ ↻ and the speed chip, Shift+← and Shift+→ | Drive the YouTube tab |
| The volume, muting | YouTube's own, in its tab |
| A card's sound, a card's frame, the waveform | Parseh pauses the YouTube tab, opens YouTube's player in its own box for the job alone, and takes it away after; the YouTube tab stays where it was |
| The whole screen, and the words over the picture | Not offered: the picture is in the other tab |

While YouTube plays an ad, the panel says **An ad is playing on YouTube**
and Parseh waits; nothing Parseh asks is done to the YouTube tab meanwhile.

After a reload, Parseh's page links again to the YouTube tab that is
already open on the video. When the link is lost — the YouTube tab was
closed, or went to another video — the panel says so and offers **Open it
again ↗** (or, for a tab that went to another video and is still open, **Open
this video on YouTube ↗**) and **Play here instead**; it never starts a player
by itself.

**Play here instead** pauses the YouTube tab and brings Parseh's own
player back, in this page and the next ones. The **⚙** panel's
**Playback** group has the same choice, **YouTube videos play: in a YouTube
tab / here**, kept in this browser.

## Dehkhoda pages for the Dictionary door

In the **Dictionary** door, a Persian word offers **Look up … in Dehkhoda**.
Dehkhoda's site does not let a program read it, so the word's page opens in
your own Firefox, and the extension reads it into Parseh:

- **One press, one page.** Each press opens that word's page on
  dehkhoda.ut.ac.ir in a new tab, and nothing else.
- **A check on the site.** If the site asks you to confirm you are a person,
  do it in that tab; Parseh's page says it is waiting for it.
- **Read once.** As soon as the tab shows the entry, or "No results found.",
  the extension reads it once and hands its text to the Dictionary door; the
  entry appears there under the dictionary's name.
- **Only the tab Parseh opened.** A Dehkhoda tab you open yourself is never
  read, and neither is any other page you go to in the tab Parseh opened.
- **A newer press, a closed tab.** Pressing again forgets the earlier tab.
  Closing the tab before its entry is read is said in the door, with the
  button again.

Without the extension (another browser, a device that reaches Parseh over
the network, an extension too old), the button opens the word's page on the
site in a new tab, and the door says that reading it into Parseh needs the
Parseh link extension in Firefox.

**Updating from an older version.** The version that reads Dehkhoda asks for
one more site. When you update (the row **Update the extension**), Firefox
will ask you to allow the extension to read dehkhoda.ut.ac.ir; allow it. If
you said no, or take it away later in the add-on's **Permissions**, the
extension's own page (its **Preferences** in `about:addons`) says so and has a
button that allows it again; the video link works either way.

## What the extension does, and never does

On the YouTube tab, it reads the video's time, its length, whether it
plays, waits or has ended, its speed, which video the page shows, and
whether YouTube says an ad is playing; and it carries out four things Parseh
asks: play, pause, go to a time, set the speed. It tells Parseh's page that
it is there, and passes these messages between the two tabs.

On a Dehkhoda tab that the Dictionary door opened, it reads the entry's text
once — the headword, its sound, its part of speech and the definition — and
hands it to that Parseh page only.

It never adds, hides, moves or changes anything on YouTube's page; never
skips, mutes, speeds up or jumps past an ad, and blocks nothing; never plays
anything by itself, hidden or muted; on Dehkhoda's site, never presses,
follows or opens anything, never loads a second word, and never reads or
keeps the site's cookies; never sends anything anywhere — no server,
Parseh's included, no statistics — and keeps nothing; and it takes orders
only from Parseh's pages at this computer's own addresses (`localhost`,
`127.0.0.1`, `[::1]`): the four video commands, and a Dehkhoda word on your
press.
