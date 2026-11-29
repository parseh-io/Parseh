# Sending entries to Parseh's Review later: the exchange file

Parseh is a reader for learning languages. Its **Review later** list holds what a person wants to come back to: a
word with its gloss, a chunk of a sentence, a sentence with its translation. Since a0.7.1 any other app can add to
that list, by handing Parseh a small JSON file: the **Review later exchange file**. This page is the whole contract.
It is open: Parseh knows no sender by name, and nothing needs to be registered.

* File name: anything ending in **`.parseh-later.json`**
* MIME type: **`application/vnd.parseh.later+json`**
* Encoding: UTF-8 JSON, one object, at most **2 MB** (2 097 152 bytes)

## An example

```json
{
  "format": "parseh-later",
  "version": 1,
  "source": {
    "id": "org.example.reader",
    "name": "Example Reader",
    "link": "https://example.org/reader"
  },
  "entries": [
    {
      "key": "word-118",
      "lang": "fa",
      "glossLang": "en",
      "text": "لبخند زدن",
      "tr": "labxand zadan",
      "en": "to smile",
      "voc": "زدن zadan · pres. زن zan · past زد zad · لبخند labxand ‘to smile’",
      "sentence": "وقتی دیدمش لبخند زد.",
      "sentenceEn": "When I saw her, she smiled.",
      "group": "Tuesday's conversation",
      "link": "exreader://item/118"
    },
    {"lang": "it", "glossLang": "en", "text": "in bocca al lupo", "en": "good luck"}
  ]
}
```

A fuller one, with the cases this page describes, is in Parseh's repository at
`tests/fixtures/later-exchange/sample.parseh-later.json`.

## The fields

Lengths are in characters, counted after runs of whitespace are squeezed to one space (and, in the fields whose
lines are kept, after each line is squeezed and empty lines dropped).

| field | required | rule |
|---|---|---|
| `format` | yes | exactly `"parseh-later"`; anything else: *not a Review later file* |
| `version` | yes | an integer. `1` is read. Higher: refused, *made for a newer Parseh (version N); this one reads version 1*. Lower, or not an integer: refused |
| `source.id` | yes | the sender's reverse-DNS id, `^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+$`, at most 100. Never shown; it keeps one sender's entries apart from another's |
| `source.name` | yes | the sender's name as a person knows it, at most 60, not empty. Shown as the title of the sender's group on Review later |
| `source.link` | no | where the sender can be opened (see *Links*), at most 600 |
| `entries` | yes | a list of 1 to 1000 objects |
| `entries[].key` | no | the sender's own stable id for the entry, `^[A-Za-z0-9._:@%+=~/-]{1,120}$`. With it, sending the same key again **replaces** the entry (an edited meaning); without it, the entry is known by its language, text and meaning |
| `entries[].lang` | yes | the language of `text`, as a code such as `fa`, `ar`, `ja`, `en`, `it` (`^[A-Za-z][A-Za-z0-9_-]{0,15}$`). A code Parseh does not hold is kept and shown as the code |
| `entries[].glossLang` | no | the language of `en`, `voc` and `sentenceEn`, the same shape; empty means unsaid |
| `entries[].text` | yes | the word, chunk or sentence to review, plain text, not empty, at most 600 |
| `entries[].kana` | no | a reading (Japanese), at most 600 |
| `entries[].tr` | no | a transliteration, at most 600 |
| `entries[].en` | no | its meaning or gloss, in `glossLang`, at most 600 (the name is historical: any language) |
| `entries[].voc` | no | vocabulary lines, plain text, one entry per line, at most 1200, lines kept |
| `entries[].sentence` | no | the sentence the entry comes from, at most 800, lines kept |
| `entries[].sentenceEn` | no | that sentence's translation, in `glossLang`, at most 800, lines kept |
| `entries[].group` | no | where in the sender it belongs (a conversation, a chapter, a list), at most 300; shown where a book's entry shows its chapter |
| `entries[].link` | no | where this entry can be opened in the sender, at most 600 (see *Links*) |

* **Unknown fields are ignored**, at every level, so a sender may add its own. The version goes up only for a change
  an older Parseh would misread.
* **What is only too long is cut** to its limit. What is the wrong type (a number where text is asked, say) or the
  wrong shape, or a required field missing or empty, **refuses the whole file**, in words naming the entry:
  *entry 3: an entry has the text to review*. A field that is absent and one that is `null` are the same.
* `source.id` and `key` are identities, not texts: one longer than its limit is the wrong shape, and refused.
* Control characters are stripped. **Everything is plain text**: nothing is ever read as HTML or Markdown.
* A byte-order mark at the start is allowed.

**All or nothing.** A file with one bad entry is refused whole, and nothing of it is added.

## What Parseh makes of it

Each entry becomes one entry of the Review later list, grouped under the sender's `source.name`, with *from another
app* under it. It shows the text in its language and direction, `kana`, `tr`, `en`, `voc`, the sentence and its
translation, the `group`, and how long ago it arrived. It has no place in Parseh's books or videos, so it has no
*go to* button; the person can test themselves on it, copy it, and remove it, as any other entry.

**The id.** Parseh makes each entry's id itself, never from the sender:

    later:outside:@<source.id>:<h>

where `<h>` is the first 16 hexadecimal digits of the SHA-256 of the UTF-8 bytes of

    source.id + "\n" + ("k:" + key)                                   if the entry has a key
    source.id + "\n" + ("t:" + lang + "\n" + text + "\n" + en)        if it has none

with `text` and `en` taken **after** cleaning (whitespace squeezed, control characters gone, cut to their limits).
So:

* the same entry sent twice is one entry; an entry already listed word for word is left as it is;
* the same `key` sent with a new meaning replaces the old one;
* two senders can never write over each other's entries, even with the same keys and texts.

**The moment that orders it is when Parseh received it**, never a time the sender gives. So sending again something
the person removed brings it back: that is what sending again means.

## The three ways in

### On Android: the share sheet

The Parseh app (package **`io.parseh.app`**) receives `application/vnd.parseh.later+json`:

* `Intent.ACTION_SEND` with one file as `EXTRA_STREAM` (a `content:` URI you grant read access to), or the JSON
  itself as `EXTRA_TEXT`;
* `Intent.ACTION_SEND_MULTIPLE` with up to 20 files;
* `Intent.ACTION_VIEW` of a `.parseh-later.json` (a file opened from a file manager).

Set the MIME type on the intent. Address Parseh directly with `intent.setPackage("io.parseh.app")`, or let the
person choose it in the chooser (`Intent.createChooser`). Parseh **does not come to the front**: a toast says what
happened (*Added to Review later: 3 from Example Reader*, or why the file was refused) and the person stays in your
app. If Parseh is not running, the file is kept and added when it next opens (*Saved for Review later; Parseh adds it
when it next opens*). Plain text (`text/plain`) is not received: send the file.

```kotlin
val uri = FileProvider.getUriForFile(context, "$packageName.files", file)   // words.parseh-later.json
val send = Intent(Intent.ACTION_SEND).apply {
    type = "application/vnd.parseh.later+json"
    putExtra(Intent.EXTRA_STREAM, uri)
    addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
}
startActivity(Intent.createChooser(send, "Send to Review later"))
```

How the app hands the file to Parseh's server (an inbox folder of its own) is Parseh's own business and may change;
senders see only the intent. From a0.7.2 the server keeps a short-lived receipt by the inbox file’s unique
name. The receiver’s `POST /__later/inbox` still returns `{ok, files}` with the source and added/ignored counts
or the refusal for that name, including when startup or a foreground page already consumed the file. The sender’s
intent, the exchange format and the answer’s fields are unchanged.

### On a computer: Import…

On the Review later page, **Import…** (beside *Test myself* and *Copy the list*) takes one or more
`.parseh-later.json` files; on a computer a file can also be dropped on the list. The page says per file what
happened. This is also how a file made on a phone reaches a computer's Parseh.

### Parseh's own door

Parseh's server answers `POST /__later/receive`, with the file's bytes as the body and `Content-Type`
`application/vnd.parseh.later+json` (or `application/json`; anything else is 415). Over 2 MB is 413, refused before
it is read. It answers `{"ok": true, "source": {"id", "name"}, "added": n, "ignored": n, "live": n, "ids": [...]}`,
or 400 `{"ok": false, "error": "<words>"}` with nothing applied. It is the door Parseh's own pages and app use; it
takes requests only from Parseh's own pages and from programs on the same computer (never from a web page of
another site), and on a device only from the app that started it. It is described here for completeness: a sender
on Android uses the share sheet, and one on a computer writes a file the person imports.

## Links

`source.link` is drawn as a link on the sender's name, and `entries[].link` as *Open in <source.name>* on the
entry, only when it is safe to open:

* `https:` or `http:`, everywhere;
* in the Android app only, a custom scheme (`exreader://item/118`, `^[a-z][a-z0-9+.-]*:`) other than `javascript`,
  `data`, `file`, `content`, `blob`, `intent`, `about` and `vbscript`. The app hands it to Android as `ACTION_VIEW`,
  so your app opens at the entry.

Any other link is not drawn; the entry's text stays.

## What an older Parseh does

A Parseh older than a0.7.1 has no **Import…** and no share target: the file cannot reach it. An entry that reaches
one by sync from a newer Parseh is kept there unseen and unchanged, and the sync does not fail. A file of a newer version (2 and up) is refused by this one in words, and nothing of it is added.
