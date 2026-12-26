# The read of the PAGE, seed 1234 (round three, 2026-12-26)

**What is read.** The Dictionary door's page: `dictdoor.search`, its first five entries in the order shown, with the way each names. It is read on a fresh sample: 60 forms a language that the lookup alone (`owndict.entries`, new lookup, typed alone) leaves unanswered. The forms are drawn by seed 1234 from the language's frequency list (ranks 1–30000, past the 2,000 forms, letters only), with `tools/lookup/page.py`. The same forms are read twice:

- **before:** the page as it was, the door running its own temporary ways where a dictionary had no entry;
- **after:** the door running none under the new lookup (91ecf84d), with the resolver steps built for them: M28/M28b, M29, M30, M31, M32.

**The readers.** Two blind readers, Opus 5.5, low effort. Each saw every distinct answer once ("judge"), and the forms whose answers differ as a shuffled pair ("pairs"). The items and the key are in `~/.cache/parseh-a087-dict3/work/read3/`.

- **Strict wrong** means either reader said wrong.
- **Better/worse** counts only where both readers agree.

Persian is measured under the new lookup, although its row is off. It is the language where the ways did most: 30 of its 60 forms were answered by them alone.

| | strict wrong before | after | right (both) before | after | differ | better | worse | readers split |
|---|---|---|---|---|---|---|---|---|
| fa | 11 | 4 | 12 | 15 | 18 | 10 | 5 | 1 |
| it | 0 | 0 | 2 | 3 | 3 | 1 | 1 | 0 |
| es | 1 | 0 | 1 | 0 | 2 | 1 | 1 | 0 |
| fr | 3 | 0 | 1 | 0 | 4 | 3 | 1 | 0 |
| de | 2 | 0 | 0 | 0 | 2 | 2 | 0 | 0 |
| tr | 1 | 0 | 2 | 0 | 3 | 1 | 2 | 0 |
| ca | 0 | 0 | 0 | 0 | 1 | 0 | 1 | 0 |
| **all** | **18** | **4** | **18** | **18** | **33** | **18** | **11** | **1** |

Persian's row is after M32: جوانمردانه answers as before (جوانمرد), so its pair is gone (the readers had it worse).

**Better (18).**
- fa: دبی, استراحتی, ناسلامتی, ریتا, پالم, قصه lose a wrong guess; بياي آمدن; ميبينمش, ميديدمش دیدن; اینصورت.
- it: ditele dire (before di).
- es: dá (before the letter d).
- fr: angels, was, ba' lose a wrong guess.
- de: singer, zuende lose a wrong guess.
- tr: lılar loses l.

**Worse (11), each with its class:**
- fa موقعيته: موقع lost. The spoken pass reads موقعیت است, and the Persian Wiktionary has no موقعیت.
- fa بياريم: بیارِن → یارستن. This is the bilingual dictionary's own form row, its first-person subjunctive. The spoken pass's آوردن comes only last.
- fa بسازی: بساز lost. The Persian Wiktionary has no ساختن (the bilingual's form row names it).
- fa کليدي: کلید lost. The analyzer's lemma is the word itself (كلیدی), so M28 has nothing to share.
- fa ميبرد: بریدن added as the third entry after two بردن. An order only.
- it candeline: candela lost. The analyzer reads candelina, which has no entry. A diminutive.
- es cds: CD lost (the analyzer's lemma).
- fr appellé: a misspelling, appeler lost (the analyzer's appeller).
- tr ben-: a trailing hyphen, ben lost.
- tr eee: the letter e lost.
- ca rosats: rosar lost (the analyzer's rosat, which has no entry).

**What the page leaves unanswered after (the stopping rule's sample).** Both readers' verdicts on the empty answers, per language:

| | none-rightly (both) | an entry exists (both) | split |
|---|---|---|---|
| fa | 21 | 17 | 1 |
| it | 45 | 11 | 1 |
| es | 51 | 8 | 1 |
| fr | 52 | 8 | 0 |
| de | 53 | 5 | 2 |
| tr | 55 | 5 | 0 |
| ca | 43 | 17 | 0 |

The "an entry exists" forms are the next round's causes. They have not been checked against the raw records yet.
