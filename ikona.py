"""Rysuje ikone gry."""
import random
import sys

from PIL import Image, ImageDraw

img = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
d.rounded_rectangle((4, 4, 252, 252), 48, fill=(10, 18, 44, 255))
rng = random.Random(2)
for _ in range(70):
    x, y = rng.randint(20, 236), rng.randint(20, 236)
    d.point((x, y), fill=(255, 255, 255, 255))
d.ellipse((150, 30, 222, 102), fill=(205, 205, 200, 255))
for x, y, r in ((172, 52, 9), (198, 76, 7), (188, 45, 4)):
    d.ellipse((x - r, y - r, x + r, y + r), fill=(160, 160, 158, 255))
d.polygon([(94, 196), (114, 250), (134, 196)], fill=(255, 170, 40, 255))
d.polygon([(103, 196), (114, 228), (125, 196)], fill=(255, 240, 180, 255))
d.rectangle((100, 70, 128, 196), fill=(232, 120, 20, 255))
d.polygon([(100, 70), (114, 24), (128, 70)], fill=(240, 240, 245, 255))
for x in (80, 130):
    d.rectangle((x, 100, x + 18, 196), fill=(235, 235, 240, 255))
    d.polygon([(x, 100), (x + 9, 78), (x + 18, 100)], fill=(235, 235, 240, 255))
    d.rectangle((x, 112, x + 18, 118), fill=(180, 30, 20, 255))
img.save(sys.argv[1])
