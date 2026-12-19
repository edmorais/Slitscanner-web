#!/usr/bin/env python3
"""Inline src/ into three outputs:

   dist/Slitscanner.html             the artifact body (the publisher adds the skeleton)
   dist/Slitscanner-standalone.html  a complete page that opens from disk
   dist/pwa/                         the installable app: upload the folder's contents
                                     to any HTTPS folder, e.g. /interactives/slitscanner/

The PWA folder holds index.html, manifest.json, sw.js, icons/, fonts/ and
screenshots/. Every path is relative, so it works in any folder. The service
worker's cache name carries a hash of everything it caches, so each build that
changes a file is picked up as an update.
"""
import hashlib, json, pathlib, shutil

ROOT = pathlib.Path(__file__).resolve().parent
src = ROOT / "src"
assets = ROOT / "assets"
css = (src / "app.css").read_text()
html = (src / "app.html").read_text()
js = (src / "app.js").read_text()

TITLE = "Slitscanner"
DESC = ("A slit-scan camera for the browser: scan a webcam, a video file or a moving "
        "test card, and save the picture as a PNG. By Eduardo Morais.")
THEME = "#0d0e0f"

GOOGLE_FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com">\n'
                '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
                '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:'
                'ital,wght@0,500;0,600;0,700;0,800;1,700&family=Barlow:wght@400;500;600&family=Share+Tech+Mono'
                '&family=VT323&display=swap">\n')
META = (f'<title>{TITLE}</title>\n'
        '<meta name="description" content="Slitscanner: a slit-scan camera for the camera, video files '
        'and a test card, by Eduardo Morais.">\n')
APP = "<style>\n" + css + "</style>\n" + html + "<script>\n" + js + "</script>\n"
RESET = (":root{box-sizing:border-box;padding-top:env(safe-area-inset-top,0px);"
         "padding-bottom:env(safe-area-inset-bottom,0px)}body{margin:0;padding:0}"
         "[hidden]{display:none!important}")

def page(head_extra):
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
            f'<style>{RESET}</style>\n' + META + head_extra + "</head><body>\n" + APP + "</body></html>\n")

dist = ROOT / "dist"
dist.mkdir(exist_ok=True)
(dist / "Slitscanner.html").write_text(META + GOOGLE_FONTS + APP)
(dist / "Slitscanner-standalone.html").write_text(page(GOOGLE_FONTS))

# ------------------------------------------------------------------ PWA
pwa = dist / "pwa"
if pwa.exists():
    shutil.rmtree(pwa)
for sub in ("icons", "fonts", "screenshots"):
    if (assets / sub).exists():
        shutil.copytree(assets / sub, pwa / sub)

PWA_HEAD = (
    '<link rel="manifest" href="manifest.json">\n'
    f'<meta name="theme-color" content="{THEME}">\n'
    '<meta name="color-scheme" content="dark">\n'
    '<link rel="icon" href="icons/favicon-32.png" sizes="32x32" type="image/png">\n'
    '<link rel="icon" href="icons/favicon-16.png" sizes="16x16" type="image/png">\n'
    '<link rel="apple-touch-icon" href="icons/apple-touch-icon.png">\n'
    f'<meta name="apple-mobile-web-app-title" content="{TITLE}">\n'
    '<link rel="stylesheet" href="fonts/fonts.css">\n')
(pwa / "index.html").write_text(page(PWA_HEAD))

def png_size(p):
    b = p.read_bytes()
    return int.from_bytes(b[16:20], "big"), int.from_bytes(b[20:24], "big")

def icon(name, purpose):
    w, h = png_size(pwa / "icons" / name)
    return {"src": f"icons/{name}", "sizes": f"{w}x{h}", "type": "image/png", "purpose": purpose}

shots = []
for name, form, label in (("wide.png", "wide", "Slitscanner on a computer: the monitor beside the control deck"),
                          ("narrow.png", "narrow", "Slitscanner on a phone: the monitor above the control deck")):
    if not (pwa / "screenshots" / name).exists():
        continue      # first build: tools/make_screens.py takes them from it
    w, h = png_size(pwa / "screenshots" / name)
    shots.append({"src": f"screenshots/{name}", "sizes": f"{w}x{h}", "type": "image/png",
                  "form_factor": form, "label": label})

VIDEO_TYPES = {"video/mp4": [".mp4", ".m4v"], "video/webm": [".webm"], "video/quicktime": [".mov"],
               "video/x-matroska": [".mkv"], "video/ogg": [".ogv"]}
manifest = {
    # the app's permanent identity. Chromium resolves it against the site's
    # origin, not the app's folder: "./" would make every app on the site the
    # same app. "/slitscanner" stays unique wherever the folder is. Never
    # change it: installed copies are known by it.
    "id": "/slitscanner",
    "name": TITLE,
    "short_name": TITLE,
    "description": DESC,
    "start_url": "./",
    "scope": "./",
    "display": "standalone",
    "orientation": "any",
    "background_color": THEME,
    "theme_color": THEME,
    "lang": "en",
    "dir": "ltr",
    "categories": ["photo", "entertainment", "education"],
    "icons": [icon("icon-192.png", "any"), icon("icon-512.png", "any"),
              icon("maskable-192.png", "maskable"), icon("maskable-512.png", "maskable")],
    "screenshots": shots,
    "shortcuts": [{"name": "Scan the camera", "short_name": "Camera", "url": "./?source=camera",
                   "description": "Open Slitscanner scanning the camera",
                   "icons": [icon("shortcut-camera-96.png", "any")]}],
    # "Open with Slitscanner" for video files, once installed
    "file_handlers": [{"action": "./", "accept": VIDEO_TYPES, "launch_type": "single-client"}],
    # a second launch (a file, the shortcut) goes to the open window
    "launch_handler": {"client_mode": ["focus-existing", "auto"]},
    "prefer_related_applications": False,
}
(pwa / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")

# what the service worker keeps for offline use: the page and everything it
# loads, not the screenshots (only the install dialog shows those)
shell = ["./", "manifest.json", "fonts/fonts.css"]
shell += sorted(f"fonts/{p.name}" for p in (pwa / "fonts").glob("*.woff2"))
shell += sorted(f"icons/{p.name}" for p in (pwa / "icons").glob("*.png"))
digest = hashlib.sha256()
for rel in shell:
    f = pwa / ("index.html" if rel == "./" else rel)
    digest.update(rel.encode()); digest.update(f.read_bytes())
version = digest.hexdigest()[:12]
sw = (src / "sw.js").read_text().replace("__VERSION__", version).replace("__SHELL__", json.dumps(shell, indent=2))
(pwa / "sw.js").write_text(sw)

print(f"built artifact {len((dist / 'Slitscanner.html').read_bytes())} bytes, "
      f"pwa {sum(f.stat().st_size for f in pwa.rglob('*') if f.is_file())} bytes in "
      f"{sum(1 for f in pwa.rglob('*') if f.is_file())} files, cache {version}")
