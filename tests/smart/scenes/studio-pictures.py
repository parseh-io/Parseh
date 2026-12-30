# SPDX-License-Identifier: GPL-3.0-or-later
"""PICTURES OF EVERY KIND TO PUT INTO A DOCUMENT OR A CARD (page/studio-pictures.mjs): a WebP of 40 by 20, a GIF of two frames, a
HEIC of 40 by 20 whose camera says to turn it, and a BMP."""
import base64
import io
import os

from scene import scene


def pictures():
    import pillow_heif
    from PIL import Image
    pillow_heif.register_heif_opener()
    blue, out = Image.new("RGB", (40, 20), (30, 120, 220)), {}

    def kept(name, im, kind, **how):
        b = io.BytesIO()
        im.save(b, kind, **how)
        out[name] = base64.b64encode(b.getvalue()).decode("ascii")
    kept("webp", blue, "WEBP")
    kept("bmp", blue, "BMP")
    kept("gif", Image.new("RGB", (30, 30), (230, 40, 40)), "GIF", save_all=True, append_images=[Image.new("RGB", (30, 30), (40, 200, 40))], duration=200, loop=0)
    phone, camera = Image.new("RGB", (40, 20), (255, 0, 0)), Image.Exif()
    phone.paste((0, 0, 255), (20, 0, 40, 20))
    camera[0x0112] = 6
    kept("heic", phone, "HEIF", exif=camera.tobytes(), quality=95)
    return out


@scene("studio/pictures: a document in the editor")
def document(s):
    os.environ["PATH"] = ""
    d = s.door()
    s.note("made", pictures())
    s.opens("/studio/doc/%s/edit" % s.note("doc", d.post("/studio/api/docs", {"markdown": "---\ntitle: Pictures\ntarget: fa\n---\n\nPictures of every kind.\n"}).json["meta"]["id"]))


@scene("studio/pictures: a deck")
def deck(s):
    os.environ["PATH"] = ""
    d = s.door()
    s.note("made", pictures())
    s.opens("/exercises/deck/%s/" % s.note("deck", d.post("/exercises/api/decks", {"name": "Pictures", "lang": "fa"}).json["deck"]["path"]))
