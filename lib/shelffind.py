# SPDX-License-Identifier: GPL-3.0-or-later
"""FINDING THINGS ON A SHELF (a0.7.3, P1; docs/app-ui.md "Finding things on a shelf").

The markup every shelf gives lib/shelffind.js, which draws the find bar and does the finding, one script and one
style (lib/shelffind.css) for all of them: the computer's /books/ and /youtube/ (and its channel pages), the device's
/m/books/, /m/videos/ (channel cards, or the app's videos under their channels' headings) and /m/videos/<channel>/.

* `bar(kind, ...)` -- the place the bar is drawn in, with what the script needs to know: the kind of shelf (its
  words and the order remembered for it), the channels to jump to, whether the channel groups start shut.
* `item(words, added, title)` -- the attributes of one thing that can be found: what a search looks in (titles,
  native and translated, channel, language, blurb, author), when it was added, its title for the order.
* `head(lang, slug, title)` -- the attributes of a channel's heading (a channel card, or the app's heading): the
  things after it, up to the next heading, are its group, which folds.

Nothing here filters: the page carries every thing, and the finding is the browser's, so it works with no network.
"""
import html
import json

def esc(s):
    return html.escape(str(s or ""), quote=True)


def lang_words(L):
    """What a search for a language finds it by: its English name, its own name, its code."""
    return [L.name, L.native, L.code]


def item(words, added="", title="", opened=None):
    """` data-find-item ...`: the attributes of a thing a search can find."""
    text = " ".join(str(w) for w in words if w)
    out = ' data-find-item data-find="%s"' % esc(" ".join(text.split()))
    if added:
        out += ' data-find-added="%s"' % esc(added)
    if title:
        out += ' data-find-title="%s"' % esc(title)
    if opened:
        out += ' data-find-opened="%d"' % int(opened)
    return out


def head(lang, slug, title, last=False):
    """` data-find-head ...`: a channel's heading, whose group folds and is ordered as one."""
    return (' data-find-head="%s:%s" data-find-chan="%s" data-find-title="%s"%s'
            % (esc(lang), esc(slug), esc(slug), esc(title), " data-find-last" if last else ""))


def channels(chans, href):
    """The channels to jump to, once each by slug (a channel with videos in two languages is two groups and one
    channel): [{slug, name, n, href}] in the shelf's order."""
    seen, out = {}, []
    for c in chans:
        if c["slug"] in seen:
            seen[c["slug"]]["n"] += len(c["videos"])
            continue
        row = {"slug": c["slug"], "name": c["name"], "n": len(c["videos"]), "href": href(c["slug"])}
        seen[c["slug"]] = row
        out.append(row)
    return out


def bar(kind, chans=None, fold=None, current=None, cls=""):
    """The place the find bar is drawn in.  kind: 'videos' | 'books' (its words, and the key its order is
    remembered under); chans: channels() for a jump list; fold: 'shut' | 'open' (the channel groups' first state on
    this device), or None where nothing folds; current: the channel this page is."""
    attrs = ' data-shelf-find="%s"' % esc(kind)
    if chans:
        attrs += " data-channels='%s'" % esc(json.dumps(chans, ensure_ascii=False))
    if fold:
        attrs += ' data-fold="%s"' % esc(fold)
    if current:
        attrs += ' data-current="%s"' % esc(current)
    return '<div class="shelf-find%s" role="search"%s></div>' % ((" " + cls) if cls else "", attrs)


def assets(lib="/lib"):
    """The two tags a shelf page adds to its head (`lib`: the address of lib/, relative on the library page, which
    also opens off the disk)."""
    return ('<link rel="stylesheet" href="%s/shelffind.css">\n<script src="%s/shelffind.js" defer></script>\n'
            % (lib, lib))

