"""PWA and Web Install checks, in headless Chromium against dist/pwa served at
http://localhost:PORT/interactives/slitscanner/ (see serve.py).

   python3 build.py && python3 test/pwa.py
Exits non-zero on any failure."""
import json, pathlib, shutil, struct, sys, tempfile
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "test"))
from serve import serve, PWA

MEDIA = ROOT / "test" / "media"
fails, passes = [], 0

def check(ok, what):
    global passes
    if ok: passes += 1
    else:
        fails.append(what); print("FAIL", what)

def png_size(p):
    b = p.read_bytes()
    assert b[:8] == b"\x89PNG\r\n\x1a\n", p
    return struct.unpack(">II", b[16:24])

# --------------------------------------------------------------- manifest, on disk
m = json.loads((PWA / "manifest.json").read_text())
check(m.get("id") == "/slitscanner", "manifest: explicit, stable id")
check(m.get("start_url") == "./" and m.get("scope") == "./", "manifest: start_url and scope are the app's folder")
check(m.get("display") == "standalone", "manifest: standalone display")
for k in ("name", "short_name", "description", "background_color", "theme_color"):
    check(bool(m.get(k)), f"manifest: has {k}")
sizes = {(i["sizes"], i["purpose"]) for i in m["icons"]}
for want in (("192x192", "any"), ("512x512", "any"), ("192x192", "maskable"), ("512x512", "maskable")):
    check(want in sizes, f"manifest: icon {want}")
for group in ("icons", "screenshots"):
    for i in m[group]:
        f = PWA / i["src"]
        check(f.exists(), f"manifest: {i['src']} exists")
        if f.exists():
            w, h = png_size(f)
            check(i["sizes"] == f"{w}x{h}", f"manifest: {i['src']} is {i['sizes']} ({w}x{h})")
forms = {s["form_factor"] for s in m["screenshots"]}
check(forms == {"wide", "narrow"}, f"manifest: wide and narrow screenshots ({forms})")
for s in m["screenshots"]:
    w, h = map(int, s["sizes"].split("x"))
    check(320 <= min(w, h) and max(w, h) <= 3840 and max(w, h) / min(w, h) <= 2.3, f"manifest: screenshot {s['src']} within the size and aspect limits")
    check((w > h) == (s["form_factor"] == "wide"), f"manifest: screenshot {s['src']} shape matches its form factor")
fh = m["file_handlers"][0]
check(fh["action"] == "./" and "video/mp4" in fh["accept"] and ".webm" in fh["accept"]["video/webm"], "manifest: file handler for video files")
check(m["shortcuts"][0]["url"] == "./?source=camera", "manifest: camera shortcut")
sw_text = (PWA / "sw.js").read_text()
check("__VERSION__" not in sw_text and "__SHELL__" not in sw_text, "sw.js: version and file list filled in")
shell = json.loads(sw_text.split("const SHELL = ", 1)[1].split(";\n", 1)[0])
for rel in shell:
    check((PWA / ("index.html" if rel == "./" else rel)).exists(), f"sw.js: cached file {rel} exists")
idx = (PWA / "index.html").read_text()
check("fonts.googleapis.com" not in idx and "fonts/fonts.css" in idx, "index.html: fonts served with the app, not from Google")
check('<link rel="manifest" href="manifest.json">' in idx, "index.html: links the manifest")

def launch(p, extra=()):
    return p.chromium.launch(args=["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream",
                                   "--autoplay-policy=no-user-gesture-required", *extra])

def page(b, url, w=1280, h=800, init=None):
    ctx = b.new_context(viewport={"width": w, "height": h}, accept_downloads=True)
    if init: ctx.add_init_script(init)
    pg = ctx.new_page()
    pg.errors = []
    pg.on("pageerror", lambda e: pg.errors.append(str(e)))
    pg.on("console", lambda msg: pg.errors.append(msg.text) if msg.type == "error" else None)
    pg.goto(url)
    pg.wait_for_function("window.__slit")
    return pg

S = lambda pg, e: pg.evaluate(e)
base, stop = serve()
print("serving", base)

with sync_playwright() as p:
    b = launch(p)

    # ----------------------------------------------------------- Chromium's own view
    pg = page(b, base)
    cdp = pg.context.new_cdp_session(pg)
    man = cdp.send("Page.getAppManifest")
    check(not man.get("errors"), f"chromium: manifest parses without errors {man.get('errors')}")
    inst = cdp.send("Page.getInstallabilityErrors")
    check(inst.get("installabilityErrors") == [], f"chromium: installable {inst.get('installabilityErrors')}")
    origin = base.split("/interactives/")[0]
    got_id = (man.get("manifest") or {}).get("id")
    check(got_id == origin + "/slitscanner", f"chromium: the app's id is {origin}/slitscanner, not the site root ({got_id})")
    print("  app id:", got_id, flush=True)

    # ----------------------------------------------------------- the service worker
    S(pg, "navigator.serviceWorker.ready.then(() => true)")
    pg.wait_for_function("navigator.serviceWorker.controller !== null", timeout=10000)
    print("  service worker in control", flush=True)
    check(True, "sw: controls the page once installed")
    keys = S(pg, "caches.keys()")
    check(len(keys) == 1 and keys[0].startswith("slitscanner-"), f"sw: one versioned cache ({keys})")
    cached = S(pg, f"caches.open({json.dumps(keys[0])}).then(c => c.keys()).then(r => r.map(x => x.url))")
    for rel in shell:
        check(base + ("" if rel == "./" else rel) in cached, f"sw: {rel} cached")
    check(not any("screenshots/" in u for u in cached), "sw: screenshots not cached")
    # offline: the app, its fonts and the shortcut URL still open
    pg.context.set_offline(True)
    for url, what in ((base, "the app"), (base + "?source=camera", "the camera shortcut"), (base + "index.html", "index.html")):
        failed = []
        pg.on("requestfailed", lambda r: failed.append(r.url))
        pg.goto(url)
        pg.wait_for_function("window.__slit", timeout=10000)
        pg.wait_for_timeout(600)
        fonts = S(pg, "document.fonts.ready.then(() => [...document.fonts].filter(f => f.status === 'loaded').map(f => f.family))")
        check(all(f in fonts for f in ("Barlow Condensed", "Barlow", "Share Tech Mono", "VT323")), f"offline: {what} opens with all four typefaces ({sorted(set(fonts))})")
        check(not [u for u in failed if u.startswith(base)], f"offline: {what}: no request of the app failed {failed[:3]}")
    pg.wait_for_timeout(1500)
    check(S(pg, "__slit.written") > 0, "offline: the scanner runs")
    pg.context.set_offline(False)

    # ----------------------------------------------------------- an update
    old_key = keys[0]
    sw_path = PWA / "sw.js"
    original = sw_path.read_text()
    try:
        sw_path.write_text(original.replace("const VERSION = '", "const VERSION = 'next-"))
        S(pg, "navigator.serviceWorker.getRegistration().then(r => r.update())")
        pg.wait_for_function(f"caches.keys().then(k => k.length === 1 && k[0] !== {json.dumps(old_key)})", timeout=15000)
        check(True, "update: the new worker replaces the old cache")
        pg.wait_for_timeout(300)
        check("updated" in S(pg, "__slit.status()").lower(), f"update: the page says an update arrived ({S(pg, '__slit.status()')!r})")
    except Exception as e:
        check(False, f"update: {e}")
    finally:
        sw_path.write_text(original)
    check(not pg.errors, f"pwa page: no errors {pg.errors[:3]}")
    pg.context.close()

    print("  offline and update checked", flush=True)
    # ----------------------------------------------------------- INSTALL with the real navigator.install()
    record = """
      (() => {
        const real = Navigator.prototype.install;
        window.__calls = [];
        Navigator.prototype.install = function (...args) {
          const rec = { args: args.length, active: navigator.userActivation ? navigator.userActivation.isActive : null };
          window.__calls.push(rec);
          const p = real.apply(this, args);
          p.then(() => rec.outcome = 'resolved', e => rec.outcome = e.name);
          return p;
        };
      })();"""
    pg = page(b, base, init=record)
    check(S(pg, "!document.getElementById('ctl-install').hidden"), "install: the key shows where navigator.install() exists")
    check(S(pg, "getComputedStyle(document.getElementById('k-install')).display") != "none", "install: the key is visible")
    pg.click("#k-install"); pg.wait_for_timeout(300)
    calls = S(pg, "window.__calls")
    check(len(calls) == 1 and calls[0]["args"] == 0, f"install: one real call, for the current page, no arguments ({calls})")
    check(calls and calls[0]["active"] is True, "install: called while the click's user activation is live")
    # headless Chromium has no install dialog, so the real promise stays open,
    # as it does while a person reads the dialog
    check(S(pg, "__slit.pwa.installing"), "install: waiting while the browser asks")
    check(S(pg, "document.getElementById('k-install').getAttribute('aria-disabled')") == "true", "install: key marked aria-disabled while waiting")
    pg.click("#k-install", force=True); pg.wait_for_timeout(200)
    check(len(S(pg, "window.__calls")) == 1, "install: a second press while waiting doesn't ask again")
    pg.mouse.move(2, 2); pg.wait_for_timeout(200)     # off the key: its hover hint takes the line otherwise
    check("WAITING" in S(pg, "document.getElementById('vfd-st').textContent"), "install: the VFD says it is waiting")
    check(not pg.errors, f"install: no page errors {pg.errors[:3]}")
    pg.context.close()

    # every outcome the API can give, through a stand-in that follows the
    # published error list (resolve; AbortError, DataError, NotAllowedError
    # rejections; a TypeError thrown at once)
    outcomes = [("resolve", None, "INSTALLED"), ("reject", "AbortError", "NOT INSTALLED"),
                ("reject", "DataError", "CAN'T INSTALL"), ("reject", "NotAllowedError", "PRESS INSTALL AGAIN"),
                ("throw", "TypeError", "CAN'T INSTALL")]
    for how, name, want in outcomes:
        stub = f"""Navigator.prototype.install = function () {{
            window.__n = (window.__n || 0) + 1;
            if ('{how}' === 'throw') throw new {name or 'Error'}('stub');
            if ('{how}' === 'resolve') return new Promise(r => setTimeout(r, 150));
            return new Promise((_, j) => setTimeout(() => j(new DOMException('stub', '{name}')), 150));
          }};"""
        pg = page(b, base, init=stub)
        pg.click("#k-install"); pg.wait_for_timeout(500)
        txt = S(pg, "document.getElementById('osd-msg').innerText").upper()
        check(want in txt, f"install {how} {name or ''}: says {want!r} ({txt!r})")
        check(not S(pg, "__slit.pwa.installing") and S(pg, "document.getElementById('k-install').getAttribute('aria-disabled')") == "false", f"install {how} {name or ''}: the key is free again")
        if how != "resolve":
            pg.click("#k-install"); pg.wait_for_timeout(300)
            check(S(pg, "window.__n") == 2, f"install {how} {name or ''}: the key can be pressed again")
        check(not pg.errors, f"install {how} {name or ''}: no page errors {pg.errors[:2]}")
        pg.context.close()

    # ----------------------------------------------------------- the beforeinstallprompt fallback
    for outcome, want in (("accepted", "INSTALLED"), ("dismissed", None)):
        pg = page(b, base, init="delete Navigator.prototype.install;")
        check(S(pg, "document.getElementById('ctl-install').hidden"), f"bip {outcome}: no key until the browser offers an install")
        prevented = S(pg, f"""(() => {{
          const e = new Event('beforeinstallprompt', {{ cancelable: true }});
          e.prompt = () => {{ window.__prompted = (window.__prompted || 0) + 1; return Promise.resolve(); }};
          e.userChoice = Promise.resolve({{ outcome: '{outcome}', platform: 'web' }});
          window.dispatchEvent(e);
          return e.defaultPrevented;
        }})()""")
        check(prevented, f"bip {outcome}: the browser's own banner is held back")
        check(not S(pg, "document.getElementById('ctl-install').hidden"), f"bip {outcome}: the key shows")
        pg.click("#k-install"); pg.wait_for_timeout(300)
        check(S(pg, "window.__prompted") == 1, f"bip {outcome}: the key opens the browser's install prompt")
        if want: check(want in S(pg, "document.getElementById('osd-msg').innerText"), f"bip {outcome}: says it installed")
        check(S(pg, "document.getElementById('ctl-install').hidden"), f"bip {outcome}: the used prompt can't be reused, so the key goes")
        pg.context.close()
    # neither mechanism: no key at all
    pg = page(b, base, init="delete Navigator.prototype.install;")
    pg.wait_for_timeout(500)
    check(S(pg, "document.getElementById('ctl-install').hidden"), "no install API: no dead key")
    pg.context.close()

    # ----------------------------------------------------------- inside the installed app
    pg = page(b, base)
    cdp = pg.context.new_cdp_session(pg)
    try:
        cdp.send("Emulation.setEmulatedMedia", {"features": [{"name": "display-mode", "value": "standalone"}]})
        pg.wait_for_timeout(200)
        emulated = S(pg, "matchMedia('(display-mode: standalone)').matches")
    except Exception:
        emulated = False
    if not emulated:
        pg.context.close()
        pg = page(b, base, init="""const mm = window.matchMedia.bind(window);
          window.matchMedia = (q) => q.includes('display-mode: standalone')
            ? { matches: true, media: q, addEventListener() {}, removeEventListener() {} } : mm(q);""")
    check(S(pg, "document.getElementById('ctl-install').hidden"), f"standalone window: no INSTALL key ({'emulated' if emulated else 'stubbed'} display-mode)")
    pg.context.close()

    # ----------------------------------------------------------- inside a frame
    pg = page(b, base)
    S(pg, f"(() => {{ const f = document.createElement('iframe'); f.src = {json.dumps(base)}; f.style.cssText = 'width:900px;height:600px'; document.body.append(f); }})()")
    fr = pg.frame_locator("iframe")
    pg.wait_for_timeout(1500)
    frame = pg.frames[1]
    frame.wait_for_function("window.__slit")
    check(frame.evaluate("document.getElementById('ctl-install').hidden"), "in a frame: no INSTALL key (the API refuses subframes)")
    pg.context.close()

    # ----------------------------------------------------------- files opened with the app
    pg = page(b, base, init="""Object.defineProperty(window, 'launchQueue', { configurable: true,
        value: { setConsumer(fn) { window.__consumer = fn; } } });""")
    check(S(pg, "typeof window.__consumer") == "function", "file launch: the app takes launched files")
    S(pg, "(() => { const i = document.createElement('input'); i.type = 'file'; i.id = 'lq'; document.body.append(i); })()")
    pg.set_input_files("#lq", str(MEDIA / "clip.webm"))
    S(pg, "(() => { const f = document.getElementById('lq').files[0]; __consumer({ files: [{ getFile: async () => f }], targetURL: location.href }); })()")
    pg.wait_for_function("__slit.fileReady", timeout=8000)
    check(S(pg, "__slit.st.source") == "file", "file launch: a launched video loads and scans")
    S(pg, "__consumer({ files: [{ getFile: async () => { throw new Error('gone') } }] })")
    pg.wait_for_timeout(200)
    check("CAN'T OPEN FILE" in S(pg, "document.getElementById('osd-msg').innerText"), "file launch: an unreadable file says so")
    S(pg, "__consumer({ files: [] })")
    check(not pg.errors, f"file launch: no page errors {pg.errors[:3]}")
    pg.context.close()

    # ----------------------------------------------------------- the camera shortcut
    pg = page(b, base + "?source=camera")
    pg.wait_for_function("__slit.st.source === 'camera'", timeout=8000)
    check(True, "shortcut: ?source=camera opens on the camera")
    pg.context.close()

    # ----------------------------------------------------------- snapshot from the served app
    pg = page(b, base)
    with pg.expect_download() as dl:
        pg.click("#k-snap")
    check(dl.value.suggested_filename == "slitscan_0001.png", "served app: SNAP downloads a PNG")
    pg.context.close()

    # ----------------------------------------------------------- the other builds stay inert
    for name in ("Slitscanner-standalone.html",):
        pg = page(b, (ROOT / "dist" / name).as_uri())
        pg.wait_for_timeout(300)
        check(S(pg, "document.getElementById('ctl-install').hidden") and not S(pg, "__slit.pwa.on"), f"{name}: no manifest, no INSTALL key")
        check(S(pg, "!navigator.serviceWorker || navigator.serviceWorker.controller === null"), f"{name}: no service worker")
        pg.context.close()
    b.close()

stop()
print(f"\n{passes} passed, {len(fails)} failed")
sys.exit(1 if fails else 0)
