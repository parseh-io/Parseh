# SPDX-License-Identifier: GPL-3.0-or-later
"""Makes lib/lang/zh.unihan.json, the table of traditional and simplified Chinese characters that lib/letters.py's
"unihan" provider reads, from Unicode's Unihan database (the owner's word of 12-25: "Yes, include it").

    python3 lib/unihantable.py <path to Unihan_Variants.txt>

Reads the two fields kSimplifiedVariant and kTraditionalVariant of Unihan_Variants.txt (from Unihan.zip at
https://www.unicode.org/Public/UCD/latest/ucd/) and writes, for each character, its counterparts in the other script
in the file's order, a character's own code point kept where the file lists it (后 is its own traditional form as
well as 後's simplified one: that is what makes 后 one of several, and lib/letters.py reads it so).
The file's Unicode version and date go into the table, and the Unicode licence's text is
lib/lang/zh.unihan.UNICODE-LICENSE.txt, beside it, as the licence asks.  Run again on a newer file to update both."""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "lang", "zh.unihan.json")


def read(path):
    """({traditional: [simplified]}, {simplified: [traditional]}, version, date) from Unihan_Variants.txt."""
    simp, trad, version, date = {}, {}, "", ""
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if line.startswith("#"):
                m = re.match(r"#\s*Unicode Version\s+(\S+)", line)
                version = m.group(1) if m else version
                m = re.match(r"#\s*Date:\s*(\S+)", line)
                date = m.group(1) if m else date
                continue
            parts = line.rstrip("\n").split("\t")
            if len(parts) != 3 or parts[1] not in ("kSimplifiedVariant", "kTraditionalVariant"):
                continue
            ch = chr(int(parts[0][2:], 16))
            to = [chr(int(u[2:].split("<")[0], 16)) for u in parts[2].split()]
            to = list(dict.fromkeys(to))
            if to != [ch]:
                (simp if parts[1] == "kSimplifiedVariant" else trad)[ch] = to
    return simp, trad, version, date


def main(argv):
    if len(argv) != 1:
        print(__doc__.strip().splitlines()[2].strip())
        return 2
    simp, trad, version, date = read(argv[0])
    data = {
        "_comment": "Each Chinese character's counterparts in the other script, from Unicode's Unihan database "
                    "(Unihan_Variants.txt, kSimplifiedVariant and kTraditionalVariant; a character's own code point kept where "
                    "the file lists it), made by lib/unihantable.py; "
                    "the Unicode licence is zh.unihan.UNICODE-LICENSE.txt beside it. Read by lib/letters.py's "
                    "provider \"unihan\": spellings to TRY in a dictionary, never applied to output.",
        "unicode_version": version, "date": date,
        "simplified": dict(sorted(simp.items())), "traditional": dict(sorted(trad.items())),
    }
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, separators=(",", ":"))
        fh.write("\n")
    print("%s: Unicode %s (%s), %d characters with a simplified form, %d with a traditional form"
          % (os.path.relpath(OUT), version, date, len(simp), len(trad)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
