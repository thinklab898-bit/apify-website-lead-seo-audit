from PIL import Image, ImageDraw, ImageFilter
import math

S = 2048
img = Image.new("RGBA", (S, S), (0, 0, 0, 255))
d = ImageDraw.Draw(img)

# --- background: diagonal gradient deep navy -> petrol blue ---
top = (9, 16, 30)
bot = (16, 49, 82)
for y in range(S):
    t = y / (S - 1)
    # ease
    t = t ** 0.85
    c = tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3))
    d.line([(0, y), (S, y)], fill=c + (255,))

# soft radial glow behind the lens (top-left light source)
glow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
gd = ImageDraw.Draw(glow)
gd.ellipse([S*0.02, -S*0.25, S*1.05, S*0.85], fill=(64, 190, 220, 46))
glow = glow.filter(ImageFilter.GaussianBlur(160))
img.alpha_composite(glow)
d = ImageDraw.Draw(img)

# subtle grid dots (data / web feel), low contrast
for gx in range(0, S, 128):
    for gy in range(0, S, 128):
        if (gx*7 + gy*13) % 5 == 0:
            d.ellipse([gx-3, gy-3, gx+3, gy+3], fill=(180, 225, 240, 18))

TEAL = (45, 212, 191)
CYAN = (56, 189, 248)
WHITE = (232, 244, 255)

cx, cy, r = 880, 820, 560
lw = 92

# shadow under lens
sh = Image.new("RGBA", (S, S), (0, 0, 0, 0))
sd = ImageDraw.Draw(sh)
sd.ellipse([cx-r-20, cy-r+40, cx+r+20, cy+r+80], outline=(0, 0, 0, 160), width=lw+50)
sh = sh.filter(ImageFilter.GaussianBlur(45))
img.alpha_composite(sh)
d = ImageDraw.Draw(img)

# lens inner fill (slightly darker glass)
glass = Image.new("RGBA", (S, S), (0, 0, 0, 0))
gg = ImageDraw.Draw(glass)
gg.ellipse([cx-r, cy-r, cx+r, cy+r], fill=(8, 26, 42, 120))
img.alpha_composite(glass)
d = ImageDraw.Draw(img)

# bars inside the lens
bars = [(620, 250, 210), (800, 380, 200), (980, 520, 210)]
colors = [(56, 189, 248), (45, 212, 191), (125, 232, 208)]
base_y = cy + 300
bar_layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
bd = ImageDraw.Draw(bar_layer)
for (x, h, w), col in zip(bars, colors):
    y0 = base_y - h
    bd.rounded_rectangle([x, y0, x + w, base_y], radius=46, fill=col + (255,))
# baseline of the chart
bd.rounded_rectangle([560, base_y + 34, 1240, base_y + 78], radius=22, fill=(210, 235, 250, 90))
img.alpha_composite(bar_layer)
d = ImageDraw.Draw(img)

# lens ring: gradient-ish by drawing arcs in segments with colour interpolation
segs = 180
for i in range(segs):
    a0 = 360 * i / segs
    a1 = 360 * (i + 1) / segs + 0.6
    t = i / segs
    # interpolate CYAN -> TEAL -> pale mint
    if t < 0.5:
        u = t / 0.5
        col = tuple(int(CYAN[k] + (TEAL[k] - CYAN[k]) * u) for k in range(3))
    else:
        u = (t - 0.5) / 0.5
        col = tuple(int(TEAL[k] + (200 - TEAL[k]) * u) for k in range(3))
    d.arc([cx-r, cy-r, cx+r, cy+r], a0, a1, fill=col + (255,), width=lw)

# top-left specular highlight on ring
hl = Image.new("RGBA", (S, S), (0, 0, 0, 0))
hd = ImageDraw.Draw(hl)
hd.arc([cx-r, cy-r, cx+r, cy+r], 195, 268, fill=(255, 255, 255, 200), width=34)
hl = hl.filter(ImageFilter.GaussianBlur(6))
img.alpha_composite(hl)
d = ImageDraw.Draw(img)

# handle
ang = math.radians(45)
hx0 = cx + (r + lw*0.15) * math.cos(ang)
hy0 = cy + (r + lw*0.15) * math.sin(ang)
hx1 = hx0 + 470 * math.cos(ang)
hy1 = hy0 + 470 * math.sin(ang)
hlay = Image.new("RGBA", (S, S), (0, 0, 0, 0))
ld = ImageDraw.Draw(hlay)
ld.line([(hx0, hy0), (hx1, hy1)], fill=(226, 240, 252, 255), width=150)
ld.ellipse([hx1-75, hy1-75, hx1+75, hy1+75], fill=(226, 240, 252, 255))
ld.ellipse([hx0-75, hy0-75, hx0+75, hy0+75], fill=(226, 240, 252, 255))
# shadow for handle
hs = hlay.filter(ImageFilter.GaussianBlur(30))
hs = Image.eval(hs, lambda v: v)
img.alpha_composite(hs, (14, 26))
img.alpha_composite(hlay)
d = ImageDraw.Draw(img)

# small check mark badge at bottom-right? keep clean: skip

# vignette
vig = Image.new("L", (S, S), 0)
vd = ImageDraw.Draw(vig)
vd.ellipse([-S*0.35, -S*0.35, S*1.35, S*1.35], fill=255)
vig = vig.filter(ImageFilter.GaussianBlur(300))
dark = Image.new("RGBA", (S, S), (0, 0, 0, 90))
img = Image.composite(img, dark, vig)

img = img.convert("RGB").resize((512, 512), Image.LANCZOS)
img.save("/workspace/work/apify-website-audit-actor/assets/icon-512.png", optimize=True)

# 1:1 preview at platform sizes
img.resize((160,160), Image.LANCZOS).save("/workspace/work/apify-website-audit-actor/assets/icon-160.png")
img.resize((64,64), Image.LANCZOS).save("/workspace/work/apify-website-audit-actor/assets/icon-64.png")
print("ok")
