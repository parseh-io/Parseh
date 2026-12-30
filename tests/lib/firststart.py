# SPDX-License-Identifier: GPL-3.0-or-later
# THE FILES GIT IGNORES, as Parseh makes them.  The studio copies its faces into its own tree when it first starts: the
# bundled faces of lib/fonts into markdown/exlex/assets/fonts/ (envsetup.copy_bundled_fonts) and the faces its sheets
# name into markdown/app/static/fonts/ (server.ensure_web_fonts); the server writes the languages' stylesheet
# (languages.write_css).  Here by the product's own three functions, offline.
IGNORED_CODE = """
import sys
sys.path[:0] = ["markdown/exlex", "markdown/app", "lib", "."]
import envsetup, server, languages
envsetup.copy_bundled_fonts(False)
server.ensure_web_fonts()
languages.write_css()
"""
