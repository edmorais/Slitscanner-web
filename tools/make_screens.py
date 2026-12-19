#!/usr/bin/env python3
"""Take the two screenshots the install dialog shows (manifest "screenshots"),
from the built app after its pre-roll, then rebuild so the manifest lists them.

  assets/screenshots/wide.png    1280 x 720, the computer arrangement
  assets/screenshots/narrow.png  780 x 1688 (390 x 844 at 2x), a phone upright
"""
import pathlib, subprocess, sys
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "test"))
from serve import serve

out = ROOT / "assets" / "screenshots"
out.mkdir(parents=True, exist_ok=True)
subprocess.run([sys.executable, str(ROOT / "build.py")], check=True)
base, stop = serve()
with sync_playwright() as p:
    b = p.chromium.launch()
    for name, w, h, scale, mobile in (("wide", 1280, 720, 1, False), ("narrow", 390, 844, 2, True)):
        ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=scale, is_mobile=mobile, has_touch=mobile)
        ctx.add_init_script("try{localStorage.clear()}catch(e){}")
        pg = ctx.new_page()
        pg.goto(base)
        pg.wait_for_function("window.__slit && __slit.written >= __slit.buf.width", timeout=60000)
        # the INSTALL key means nothing inside an install dialog
        pg.evaluate("document.getElementById('ctl-install').hidden = true; __slit.relayout()")
        pg.wait_for_timeout(2600)         # let the pre-roll message fade
        pg.screenshot(path=str(out / f"{name}.png"))
        ctx.close()
    b.close()
stop()
subprocess.run([sys.executable, str(ROOT / "build.py")], check=True)
print("screenshots:", ", ".join(sorted(p.name for p in out.glob("*.png"))))
