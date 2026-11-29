# SPDX-License-Identifier: GPL-3.0-or-later
"""Join the two server responses for the hub's HTML contract tests.
The launcher and browser suites exercise shelfcounts.js in a real page."""
import re


def filled(page, counts):
    page = re.sub(r'<span class="tag" data-count-placeholder="[^"]*" aria-hidden="true"></span>', '', page)
    return re.sub(r'<template data-hub-count="(\w+)"></template>',
                  lambda m: counts[m[1]], page)
