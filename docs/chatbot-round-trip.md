# The round trip with a chatbot (a0.7.3, P3)

A prompt leaves Parseh, a chatbot answers, the answer comes back and is checked. Until a0.7.2 both legs went through
the clipboard, in pieces cut only at blank lines, and a long video's answer had to arrive whole in one paste: on a
phone the clipboard or the chatbot app's input box cut the text without a word, the app was stopped while the person
was away, and the page made its prompt again on the way back. This note is the design, thought from the person's
side first; the code follows it.

## 1. The person's side

**On a phone, in the app.** The person is on the prompt step of *Add a video*.

1. **Send to a chatbot…** (the big button). Android's share sheet opens with one file,
   `parseh-prompt-<title>.md`, and the line "Follow the instructions in the attached file". They pick the
   ChatGPT, Claude or Gemini app; the chatbot reads the file. Nothing went through the clipboard.
2. The chatbot answers **with a file to download** (`parseh-answer.json`), as the prompt asks. In the chatbot app
   they open the file's menu and **share it to Parseh**, or download it. A chatbot that cannot make files answers
   in ```` ```json ```` blocks; its message can be shared to Parseh as text too (the apps' Share / Copy).
3. Shared to Parseh, the answer arrives at the door `POST /__answers/incoming`; Parseh opens the page that waits for
   it (the add they left), the answer already in its box and checked: "300 of 300 captions — complete". If they
   downloaded the file instead: **Choose the answer file** on that page.
4. **Check and add**. A complete answer is added. An answer that misses some captions is **kept** with the missing
   ones named: **Copy "send the missing ones"** gives the exact message for the chatbot, and the next answer
   pasted or chosen is **added** to the box (a caption given again replaces the first). Or **Add it with 12 left to
   gloss**: the video goes on the shelf with those captions' chunks blank, to gloss in the player.

The app may be stopped while they are in the chatbot app. When the page comes back it is on the same step with the
same prompt, the same choices, the parts already copied ticked and every answer received in its box: everything is
in the page's draft (`/__drafts`). The prompt is made again only when what it was made from changed, and the page then
says so.

**The two alternatives, on the same page**, under "Other ways":

* **Copied in parts** (the way out by the clipboard): the person says which chatbot (*ChatGPT*, *Claude*, *Gemini*,
  *a chatbot in a browser*, *other — so many characters*), remembered on this device, and the prompt is cut into
  parts that fit it. A part is cut between captions, never inside one: the captions' fence is closed at the end of
  a part and opened again in the next, and each part says which captions it holds and ends with the line
  `[End of part k of n]`, which the prompt asks the chatbot to look for (a part without it arrived cut).
* **In small batches** (the way back by the clipboard): the prompt asks the chatbot to answer in numbered batches
  of 40 captions, one message each, waiting for "next". The page knows every batch's range: "Batch 3 of 8 received
  — captions [80]–[119]", **Copy "next"** gives "next — batch 4 of 8: captions [120]–[159]", and every **Paste
  adds** to the box. Missing captions are listed by number with **Copy "send the missing ones"**.

**On a computer**, `/youtube/add/` offers the same three ways: **Send to a chatbot…** (the system's share where the
browser has it, else **Download the prompt file**), parts (the same presets), batches; and the answer by **Choose
the answer file**, by dropping the file on the answer box, or by pasting. Its draft stays in the browser as before.

**A stretch of a video or a book** (the region sheets, on the device and the computer) and **the studio's document
prompt** get the same first way: **Send to a chatbot…** and **Choose the answer file** (and a dropped file on a
computer). Their prompts are short; parts and batches are the video's.

## 2. What the prompt asks for

The prompt Parseh makes is unchanged; what is added is one closing section, written in one place
(`lib/roundtrip.js`, `RT.wayText`) and shown in the prompt as the person sends it:

* **one file** (the default): put the whole JSON answer into one downloadable file named `parseh-answer.json`,
  the JSON alone, every caption, however long; a chatbot that cannot make files answers in ```` ```json ````
  blocks over as many messages as it needs (the parser takes both: `lib/glossregion.json_blocks`);
* **batches**: N batches of 40 captions, their ranges listed, one ```` ```json ```` block per message beginning
  `Batch k of N — captions [a]–[b]`, waiting for "next";
* **parts**: the header of each part says not to answer before the last part.

The studio's document prompt already asks for a `.md` file; it gets nothing added.

## 3. The door for a shared answer — the contract with the Android shell (lane A)

```
POST /__answers/incoming?name=<the shared file's display name>
Cookie: parseh_app_key=<the launch key>          (the same cookie as every request of the app's WebView)
Content-Type: text/plain | application/json | text/markdown | text/x-markdown | application/octet-stream
Body: the raw bytes -- a shared file's content, or a shared text (EXTRA_TEXT) encoded as UTF-8
```

* **Where**: the app mode only (`404` otherwise), behind the launch key like every other request (`403`, one plain
  line, without it). Sent by the shell, not a browser: no `Origin`, no `Sec-Fetch-Site` (lib/crosssite.py lets a
  non-browser through).
* **Size**: at most **16 MB** (`413` before a byte is read); empty → `400`; not UTF-8 text (an image, a zip) → `400`
  in words; any other `Content-Type` (image/*, video/*, …) → `415`. A UTF-8 BOM is dropped. `name` is optional
  (default `shared answer`), cut to 120 characters, path separators removed.
* **What it does**: keeps the text (`config/answers/`, `lib/answers.py`, for 7 days, never synced), then finds the
  pages waiting for an answer: every draft whose value says `"waiting": {"href", "title"}` (an add flow on its
  prompt or answer step, a region sheet whose prompt went out). One waiting → the answer is given to it. Several or
  none → it is given to nobody yet.
* **A text that is no answer** (a0.8.11): every page that waits asked for JSON, so what holds no JSON object or list
  and is no `.json` file is given to nobody by itself, also with one page waiting. The page that opens asks what to do
  with it: **Read it in Texts** (`docs/texts.md`), or the page that waits. An answer that no page waits for is offered
  the same, after the ways of an answer. A text longer than Texts takes is not offered there, and the page says so.
* **The answer** (`200`, JSON):

  ```json
  {"ok": true, "token": "a1b2c3…", "chars": 412345, "name": "parseh-answer.json",
   "waiting": 1, "open": "/m/videos/add/?answer=a1b2c3…"}
  ```

  `open` is a path on the same engine: with one waiting page (and an answer), that page with `answer=<token>` added; with several,
  `/__answers/choose?token=<token>`, a short page listing them ("Which page is it for?"), each a link that gives
  the answer to that page and opens it; with none, the same page saying that no page is waiting, and that the
  answer is kept: the next page that asks for an answer offers it ("An answer arrived … Use it").
* **The shell**: posts every item shared to it (one request each, in order), then opens the `open` of the last one
  in its WebView, bringing the app to the front; on any other status it shows the answer's `error` (or the plain
  line) in a toast and opens nothing.

The page itself does the rest: a waiting page asks `GET /__answers/?for=<its draft key>` when it opens and when it
comes back to the screen, adds every answer given to it to its box, in the order they arrived, and claims them
(`POST /__answers/<token>/claim`), so an answer is never added twice and arrives even when the shell's `open` was
lost (the WebView recreated, the page reloaded).

The other doors, for the pages: `GET /__answers/<token>` (the text), `GET /__answers/?for=<key>` (those given to
that page, and those given to nobody), `POST /__answers/<token>/claim`, `DELETE /__answers/<token>`,
`GET /__answers/choose?token=…[&pick=<key>]`.

## 4. The checks: nothing cut without a word

* **Copy ticks only when the copy worked.** In the app the copy goes through `ParsehApp.copyText` (lane A), which
  takes any length the system clipboard takes, and when `ParsehApp.pasteText` is there the page reads the clipboard
  back and compares: "Only 14,212 of 21,034 characters reached the clipboard". A refused copy says so and selects
  the text to copy by hand.
* **Paste adds** to the answer box, never replaces it; a bare JSON paste is put in a fence of its own, so two pastes
  are two blocks and a caption the second gives again replaces the first.
* **An answer that arrived cut** is said: a ```` ```json ```` block that is not closed, or that does not parse,
  is named with the last caption it holds ("the pasted text ends in the middle of a block, after caption [117]").
* **Coverage**, asked of the server (`POST /youtube/api/coverage`, the same parser and the same matching as the
  add): how many captions are answered, which are missing, which block is broken, and each batch's state.

## 5. Kept, partial, complete

* `api/add` refuses an answer that misses captions, as before, unless it is sent with `"allow_missing": true`; then
  each missing caption is cut into blank chunks (as a video started empty is) and the answer's `blank` counts
  them. The page sends it only after the person chose **Add it with N left to gloss**.
* A draft may now hold a whole video's answer: `lib/drafts.py` keeps a value over 256 KB in a file of its own
  beside `drafts.json` (`config/drafts/`), and takes values up to 16 MB, so the file read and rewritten at every
  save stays small.

## 6. The chatbots' limits

The presets are the characters per part. They are conservative choices, **not measured** (measuring needs the
apps on an emulator; lane A measures them and the numbers go here and in `lib/roundtrip.js`):

| preset | characters per part |
|---|---|
| ChatGPT | 15,000 |
| Claude | 15,000 |
| Gemini | 10,000 |
| a chatbot in a browser | 30,000 |
| other | as the person types (default 8,000) |

A part says which part it is and ends with `[End of part k of n]`, so a part cut by an app's input box is noticed
by the chatbot, and the page's own read-back catches a cut clipboard.
