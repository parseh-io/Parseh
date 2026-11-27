# SPDX-License-Identifier: GPL-3.0-or-later
# contact sheet: tools/sheet.py out.png w cols files...
import sys
from PIL import Image, ImageDraw
out, w, cols, files = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4:]
ims = []
for f in files:
    im = Image.open(f).convert('RGB'); h = int(im.height * w / im.width); ims.append((f, im.resize((w, h))))
rows = (len(ims) + cols - 1) // cols
rh = [max(im.height for _, im in ims[r*cols:(r+1)*cols]) + 22 for r in range(rows)]
sheet = Image.new('RGB', (cols * (w + 8), sum(rh)), 'white'); d = ImageDraw.Draw(sheet); y = 0
for r in range(rows):
    for c, (f, im) in enumerate(ims[r*cols:(r+1)*cols]):
        x = c * (w + 8); d.text((x + 2, y + 4), f.split('/')[-1][:60], fill='black'); sheet.paste(im, (x, y + 20))
    y += rh[r]
sheet.save(out)
