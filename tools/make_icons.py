#!/usr/bin/env python3
"""Draw the app icons into assets/icons/.

The icon is the Slitscanner monitor in miniature: a graphite housing, a black
screen with the amber sine wave a column slit makes of the test card, the red
slit line across it, and the deck's seven amber slits below.

  icon-192.png, icon-512.png        purpose "any": rounded, transparent corners
  maskable-192.png, maskable-512.png purpose "maskable": full bleed, the design
                                      inside the 80 % safe circle
  apple-touch-icon.png (180)        full bleed; iOS rounds it
  favicon-32.png, favicon-16.png    the screen alone, legible at tab size
  shortcut-camera-96.png            the CAMERA key's red record dot
"""
import math, pathlib
import cairocffi as cairo

OUT = pathlib.Path(__file__).resolve().parent.parent / "assets" / "icons"
OUT.mkdir(parents=True, exist_ok=True)

def hexc(h, a=1.0):
    h = h.lstrip("#")
    return (int(h[0:2], 16) / 255, int(h[2:4], 16) / 255, int(h[4:6], 16) / 255, a)

AMBER = "#ffb340"; RED = "#ff3b2f"

def rrect(c, x, y, w, h, r):
    c.new_sub_path()
    c.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    c.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    c.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    c.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    c.close_path()

def housing_fill(c, y0, y1):
    g = cairo.LinearGradient(0, y0, 0, y1)
    g.add_color_stop_rgba(0, *hexc("#4a4e52"))
    g.add_color_stop_rgba(0.12, *hexc("#383b3e"))
    g.add_color_stop_rgba(0.75, *hexc("#2c2f32"))
    g.add_color_stop_rgba(1, *hexc("#232527"))
    return g

def screen(c, x, y, w, h, r, bars=26):
    """black screen with the stepped amber wave and the red slit"""
    rrect(c, x, y, w, h, r)
    c.set_source_rgba(*hexc("#000000")); c.fill_preserve()
    c.save(); c.clip()
    # faint glass sheen
    g = cairo.RadialGradient(x + w * .2, y, 0, x + w * .2, y, w * .9)
    g.add_color_stop_rgba(0, 1, 1, 1, .08); g.add_color_stop_rgba(.5, 1, 1, 1, 0)
    c.set_source(g); c.paint()
    # the wave, one vertical slit per step: the slit-scan of a rising and falling line
    bw = w / bars
    th = h * 0.17
    for i in range(bars):
        t = (i + 0.5) / bars
        cy = y + h * 0.5 - h * 0.27 * math.sin(t * 2 * math.pi * 1.25 + 0.5)
        c.rectangle(x + i * bw, cy - th / 2, bw * 0.78, th)
        c.set_source_rgba(*hexc(AMBER)); c.fill()
        c.rectangle(x + i * bw, cy + th / 2, bw * 0.78, th * 0.16)
        c.set_source_rgba(*hexc("#7a3d00")); c.fill()
    # the slit: a red line with a glow
    sx = x + w * 0.66
    for k, a in ((5.0, .10), (3.0, .18), (1.8, .35)):
        c.rectangle(sx - bw * 0.25 * k, y, bw * 0.5 * k, h)
        c.set_source_rgba(*hexc(RED, a)); c.fill()
    c.rectangle(sx - bw * 0.22, y, bw * 0.44, h)
    c.set_source_rgba(*hexc("#ff6a5f")); c.fill()
    c.restore()
    # bezel edge
    rrect(c, x, y, w, h, r)
    c.set_line_width(max(1, w * 0.012)); c.set_source_rgba(1, 1, 1, .07); c.stroke()

def monitor(c, S, cx, cy, size):
    """the whole design in a square of side `size` centred at cx, cy"""
    x0, y0 = cx - size / 2, cy - size / 2
    u = size
    # bezel (recess) and screen
    bx, by, bw, bh = x0 + u * .10, y0 + u * .12, u * .80, u * .58
    rrect(c, bx, by, bw, bh, u * .07)
    g = cairo.LinearGradient(0, by, 0, by + bh)
    g.add_color_stop_rgba(0, *hexc("#0f1011")); g.add_color_stop_rgba(1, *hexc("#1b1d1f"))
    c.set_source(g); c.fill()
    screen(c, bx + u * .045, by + u * .045, bw - u * .09, bh - u * .09, u * .035)
    # the deck's seven slits
    n, sw, gap = 7, u * .035, u * .028
    total = n * sw + (n - 1) * gap
    sx = cx - total / 2
    for i, a in enumerate((.25, .4, .6, 1, .6, .4, .25)):
        rrect(c, sx + i * (sw + gap), y0 + u * .775, sw, u * .11, sw * .3)
        c.set_source_rgba(*hexc(AMBER, a)); c.fill()

def surface(S):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, S, S)
    return s, cairo.Context(s)

def icon_any(S):
    s, c = surface(S)
    r = S * 0.2
    rrect(c, 0, 0, S, S, r)
    c.set_source(housing_fill(c, 0, S)); c.fill_preserve()
    c.set_line_width(S * 0.008); c.set_source_rgba(1, 1, 1, .12); c.stroke()
    monitor(c, S, S / 2, S / 2, S)
    return s

def icon_full(S, scale):
    """full bleed: the housing fills the square, the design scaled into it"""
    s, c = surface(S)
    c.rectangle(0, 0, S, S); c.set_source(housing_fill(c, 0, S)); c.fill()
    monitor(c, S, S / 2, S / 2, S * scale)
    return s

def favicon(S):
    s, c = surface(S)
    rrect(c, 0, 0, S, S, S * .18)
    c.set_source(housing_fill(c, 0, S)); c.fill()
    screen(c, S * .09, S * .09, S * .82, S * .82, S * .1, bars=8 if S <= 16 else 10)
    return s

def shortcut_camera(S):
    s, c = surface(S)
    rrect(c, 0, 0, S, S, S * .2)
    g = cairo.LinearGradient(0, 0, 0, S)
    g.add_color_stop_rgba(0, *hexc("#55595d")); g.add_color_stop_rgba(.5, *hexc("#404346")); g.add_color_stop_rgba(1, *hexc("#333639"))
    c.set_source(g); c.fill()
    c.arc(S / 2, S / 2, S * .22, 0, 2 * math.pi); c.set_source_rgba(*hexc(RED)); c.fill()
    return s

icon_any(192).write_to_png(str(OUT / "icon-192.png"))
icon_any(512).write_to_png(str(OUT / "icon-512.png"))
# maskable safe zone: a circle of 40 % radius; the design's corners stay inside it at 0.72
icon_full(192, 0.72).write_to_png(str(OUT / "maskable-192.png"))
icon_full(512, 0.72).write_to_png(str(OUT / "maskable-512.png"))
icon_full(180, 0.9).write_to_png(str(OUT / "apple-touch-icon.png"))
favicon(32).write_to_png(str(OUT / "favicon-32.png"))
favicon(16).write_to_png(str(OUT / "favicon-16.png"))
shortcut_camera(96).write_to_png(str(OUT / "shortcut-camera-96.png"))
print("icons:", ", ".join(sorted(p.name for p in OUT.glob("*.png"))))
