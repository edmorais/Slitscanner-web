# Slitscanner for the web: developer notes

How the web Slitscanner is built and tested. For how to use it, see
`README.md`.

The LÖVE Slitscanner (the 3.0 "Videolab" iteration) rebuilt as one HTML page:
the broadcast monitor on a DVCAM-style deck, the VFD, the viewfinder, the
setup panel and the guided tour. It adds what the LÖVE port had removed:
**video files** from your computer. Everything runs in the browser; files are
played locally and never uploaded.

Open `Slitscanner-standalone.html` in a browser, or use the published
artifact. **The camera only works in the standalone page**, because the
claude.ai viewer refuses camera access to artifacts. In the artifact, CAMERA
explains this and suggests the standalone page or a file. Video files, the
test signal and snapshots work in both.

## Carried over from the LÖVE build

| Control | What it does |
| --- | --- |
| MODE `M` | STATIC sweeps a write head over a still picture; SCROLL moves the picture and new slits enter at the edge |
| DIRECTION `D` | which way the picture goes, in both modes |
| SLIT `A` | read a column, or a row stood on its end (first row at the band's right edge, its left end at the top) |
| WIDTH `W` | 1, 2, 4 or 8 lines per step, centred on the slit and kept inside the frame |
| SPEED `PgUp` `PgDn` | one slit every N source frames, 1:1 to 1:100; held keys repeat |
| POSITION `←` `→` (`Shift` ×20) | move the slit; or drag or scroll on the viewfinder |
| STILL `Space` | freeze the scan (and pause a file) |
| CLEAR `R` | wipe the picture, reset the timecode |
| OUTPUT `1` `2` `3` | 960, 1280 or 1440 × 720 (4:3, 16:9, 2:1) |
| SNAP `S` | full-size PNG, numbered `slitscan_0001.png` onwards; the count persists, so names never repeat |
| SETUP `U` / `Tab` | mirror, flip; for a camera: device, requested resolution (480/720/1080), and the image controls the browser reports, with AUTO, RESTORE and PROBE |
| VF `V`, OSD `O`, HELP `F1` `?` | viewfinder inset, on-screen display, ten-step tour |

The VFD shows source lamps, the scan timecode, the speed as 1:N and FILL %.
Pointing at a key puts its job and shortcut on the VFD's bottom line. All
settings are saved in the browser and range-checked on load.

## New in the web version

- **Video files.** FILE `L`, the cassette, or drop a video anywhere on the
  page. Once loaded, the cassette is the tape: drag along it to scrub. The
  TAPE keys appear while a file is the source: REWIND `Home`, FRAME `,` `.`
  (each step lays down exactly one slit), RATE `P` (¼× to 4×) and LOOP. With
  loop off, the end of the tape turns STILL on. FILE returns to an
  already-loaded file without the picker.
- **One slit per real frame.** Camera and file frames arrive through
  `requestVideoFrameCallback`, so a 30 fps source lays 30 slits a second
  however fast the screen refreshes. The file's frame length is measured from
  the media timestamps and shown in SETUP. Browsers without the callback
  sample a file on a 30 fps grid of its own clock, and a camera on the
  decoder's frame count.
- **Camera image controls.** The setup panel builds a fader for each control
  the camera reports through `getCapabilities()`: exposure, shutter, ISO,
  brightness, contrast, saturation, sharpness, white balance, focus and zoom.
  Touching a fader turns its AUTO off.
- **Pre-roll.** On opening, the test signal is fast-forwarded through one full
  sweep (under 4 s), so the first view is a finished picture, not a black
  screen. The test card gained an amber line that rises and falls inside the
  circle, which a column slit draws as a sine wave.
- **FULL** `F` (fullscreen monitor) and **CLEAN** `H` (the picture alone, for
  projecting; `Esc` or a tap returns).

## Responsive layout

| Window | Arrangement |
| --- | --- |
| wide (≥ 940 px and wider than 1.22:1), or a phone on its side | monitor on the left, sized to the full height; the deck is a column on the right that scrolls inside itself |
| tablet or narrow desktop | monitor over deck, as in Videolab; the monitor is sized so monitor and deck fit the window where they can |
| phone upright | the monitor sticks to the top while the deck scrolls under it; keys become an even grid with 40 px touch height |

The screen always takes the output's aspect (4:3, 16:9 or 2:1).

## The installable app (PWA)

`build.py` writes a third output, `dist/pwa/`, the folder to upload to the
site. Every path in it is relative, so it works in any folder, for example
`www.eduardomorais.com/interactives/slitscanner/`. The server needs nothing
special beyond HTTPS: the manifest is `manifest.json`, which every server
sends as JSON (the Web Install API requires a JSON MIME type), and browsers
fetch `sw.js` past the HTTP cache by default.

    dist/pwa/index.html       the page, with the manifest, icons and local fonts linked
    dist/pwa/manifest.json    the app's description
    dist/pwa/sw.js            the service worker, with the build's file list and version
    dist/pwa/icons/           any and maskable icons (192, 512), apple-touch-icon,
                              favicons, the camera shortcut's icon
    dist/pwa/fonts/           the four typefaces (latin subsets, OFL) and fonts.css
    dist/pwa/screenshots/     wide and narrow, for the install dialog

**The manifest.**

- `"id": "/slitscanner"` is the app's permanent identity: never change it, or
  installed copies become a different app. It is an explicit path because
  Chromium resolves `id` against the site's origin, not the app's folder. An
  id of `"./"` came out as the site root (`https://site/`), which would make
  every app on the site the same app. `/slitscanner` stays unique wherever
  the folder is. The test checks the id Chromium actually computes.
- `start_url` and `scope` are `"./"`: the app's own folder.
- `display: standalone`, dark `theme_color` and `background_color`, any and
  maskable icons at 192 and 512, and wide (1280×720) and narrow (780×1688)
  screenshots with labels, for the richer install dialog.
- `file_handlers`: MP4, M4V, WebM, MOV, MKV and OGV open in the installed app
  (Chrome and Edge on desktop). The page takes them from `launchQueue` and
  loads them like a dropped file.
- `launch_handler: focus-existing`: a second launch, such as a file or the
  shortcut, goes to the open window rather than opening a second camera.
- `shortcuts`: **Scan the camera** opens `./?source=camera`, which starts
  the camera instead of the pre-roll.

**The INSTALL key.** It sits in the DISPLAY group and stays hidden unless
the page links a manifest, is the top-level page, is in a secure context, is
not already running as an app (any `display-mode` other than `browser`), and
one of the two install paths exists:

1. `navigator.install()`, the Web Install API (Chrome and Edge 158+). The
   key's click handler calls it with no arguments, which installs the
   current page's app. The call happens before anything is awaited, because
   the API needs the click's transient user activation. While the browser
   asks, the key is `aria-disabled` and further presses are ignored. Each
   outcome gets its own message: success, `AbortError` (cancelled),
   `NotAllowedError` (press again), `DataError` and anything else (can't
   install). The API can't tell a new install from opening an existing one,
   and neither can the page.
2. `beforeinstallprompt`, where `navigator.install()` is missing. The event
   is held (`preventDefault`), the key appears, and a press calls `prompt()`
   once. The event can't be reused, so the key then goes. Where
   `navigator.install()` exists, the event is left alone, so the browser's
   own install icon still works as usual.

The declarative `<install>` element was not used: the browser draws its
control and restricts its styling, which would break the deck's look.

**The service worker** caches the page and everything it loads (not the
screenshots) when it installs, and serves them cache-first. Navigations
inside the folder all get the page, so `./?source=camera` and `index.html`
work offline. The cache name carries a hash of the cached files, so every
build that changes one is an update. The new worker takes over at once
(`skipWaiting`, `clients.claim`) and deletes the old cache. The open page
keeps running and says that an update arrived. Video files and snapshots
never pass through the worker.

**The artifact and the standalone file** carry the same code but link no
manifest, so the key stays hidden and no worker is registered. The artifact
runs in a sandboxed frame on claude.ai, which can't register a worker or
install an app; `file://` pages can't either.

**Rebuilding the assets.** `tools/make_icons.py` draws the icons with cairo
(`pip install cairocffi`). `tools/make_screens.py` takes the two
screenshots from the built app after its pre-roll, with the INSTALL key
hidden, then rebuilds. The fonts in `assets/fonts/` come from the
`@fontsource` packages.

## Files

    src/app.html  src/app.css  src/app.js   markup, styles, scanner, install key
    src/sw.js                      the service worker (build.py fills in version and files)
    assets/icons/ assets/fonts/ assets/screenshots/   what the PWA build copies
    build.py                       inlines src/ into dist/Slitscanner.html (artifact),
                                   dist/Slitscanner-standalone.html (opens from disk)
                                   and dist/pwa/ (the installable app)
    tools/make_icons.py            draws the icons
    tools/make_screens.py          takes the install-dialog screenshots
    test/suite.py                  Playwright suite (sections can run alone)
    test/pwa.py                    manifest, service worker, install, file launch
    test/serve.py                  serves dist/pwa at localhost/interactives/slitscanner/
    test/shot.py                   one screenshot at a given size
    test/media/                    generated test videos (VP9, VP8, H.264) and a text file
    test/fonts.css                 the four typefaces inlined, served in place of Google Fonts

## Tests

    python3 build.py
    python3 test/suite.py                     # the standalone file; or: suite.py engine file keys ...
    SLIT_TARGET=pwa python3 test/suite.py     # the same suite against the served PWA
    python3 test/pwa.py                       # the PWA itself

All pass in headless Chromium 158 with Chromium's fake camera: **576 checks**
in the suite, against both the standalone file and the served PWA, and
**142 checks** in `pwa.py`. The suite has one check fewer than before
because this Chromium plays H.264: the MP4 test file now loads, and its
success branch has a single check where the refusal branch had two.

**The suite:**

- **engine (70):** pixel reads of the picture for every width × direction ×
  axis. They check which source columns or rows land where, that the band
  runs top to bottom, and that nothing is written beside it. Also: scroll
  shifts, sweep wrap, FILL counting, edge clamping, mirror, output sizes,
  SPEED pacing, STILL.
- **camera (18):** fake camera scans; 480 request restarts at 640×480; device
  list; faders from stubbed capabilities; AUTO off on touch; RESTORE; blocked
  permission message.
- **files (29):** size and measured 1/30 s frame length; ~1 slit per frame;
  five frame steps lay five slits and move five frames; rate, rewind,
  cassette scrub to 75 %, end of tape, switching away and back; portrait 9:16
  viewfinder; MP4 playback; refusal of a non-video; drop.
- **keys (73):** every key and every shortcut against its state, hold-repeat,
  viewfinder drag/wheel for columns and rows, clean feed, labels, VFD hints.
- **snapshots (9):** real downloads are full-size PNGs with the right
  numbering, which survives a reload; through a stand-in for the artifact's
  save dialog, a declined save says so and doesn't use up a number.
- **layout (310):** 14 window sizes from 360×640 to 2560×1440, each with and
  without the setup panel and in all three outputs: no sideways scroll, no
  control outside the window, no overlapping keys or captions, screen at the
  output's aspect, the side arrangement fits without scrolling, and the setup
  panel opens below a sticky monitor. Against the PWA, the INSTALL key is
  visible throughout, so this covers the six-key DISPLAY group.
- **help (44), persist (15), no-rVFC (6), fuzz (2):** every tour step rings
  its target without covering it. Settings survive a reload, hostile stored
  values fall back to defaults, and the page runs with storage blocked. The
  polling path works. 600 random clicks, keys, resizes, drags and scrubs ran
  without an error or a broken invariant.

**pwa.py (142):**

- **The manifest on disk:** id, start URL, scope, display, colours; every
  icon and screenshot exists at its declared size; screenshots within
  Chrome's size and aspect limits, with shapes matching their form factor;
  file handler, shortcut; every file the worker caches exists; the page
  links the manifest and loads no Google Fonts.
- **Chromium's own view,** through the DevTools protocol: the manifest
  parses with no errors, Chromium reports no installability errors, and the
  app's id is `origin/slitscanner`.
- **The service worker:** it takes control, holds one versioned cache with
  every app file and no screenshots, and serves the app, the shortcut URL and
  `index.html` offline with all four typefaces and no failed request. A
  changed `sw.js` replaces the cache, and the page says an update arrived.
- **INSTALL with the real `navigator.install()`:** the key shows; a click
  makes exactly one call, with no arguments, while the user activation is
  live; the key is `aria-disabled` while the browser asks, a second press
  doesn't call again, and the VFD says it is waiting.
- **Every outcome,** through a stand-in that follows the published error
  list: success, `AbortError`, `DataError`, `NotAllowedError` and a
  `TypeError` thrown at once each give their message, free the key, and
  allow another press.
- **`beforeinstallprompt`:** with `navigator.install()` removed, there is no
  key until the event comes. The event is held from the browser's banner;
  the key opens its prompt once and then goes, for both accepted and
  dismissed. With neither path, there is no dead key.
- **No key** in a standalone app window, in a frame, in the standalone file;
  no worker in the file either.
- **File launch:** a video handed over through `launchQueue` loads and
  scans; an unreadable one says so; an empty launch does nothing.
- **The camera shortcut** opens on the camera; SNAP downloads from the
  served app.

## What was and wasn't verified

**Verified:** everything above, in headless Chromium 158 (Playwright), with
the real typefaces, and with the PWA served over `localhost`, which browsers
treat as a secure context like HTTPS.

**Not verified:**

- **A real install.** Under automation, Chromium 158's `navigator.install()`
  never settles. It stayed pending with and without a click, in headless,
  new-headless and headed windows, and with a persistent profile, because no
  install dialog appears. So the tests confirm that the key makes the right
  call at the right moment, and they drive every outcome through a stand-in.
  They don't confirm the dialog itself, or what a real install, cancel or
  launch returns. Install it once from the site in Chrome or Edge 158+ to
  close this gap.
- **`display-mode` in a real app window.** The DevTools emulation of
  `display-mode` didn't apply, so the no-key-in-the-app check uses a stubbed
  `matchMedia`.
- **File handling from the operating system.** `launchQueue` was given a
  file by the test; the *Open with* menu of a real installed app was not
  tried.
- **A real webcam.** Only Chromium's fake camera, plus stubbed capabilities
  for the faders. Which controls appear depends on the camera and browser;
  Firefox and Safari report none.
- **Safari, Firefox and a real phone.** The polling path for browsers without
  `requestVideoFrameCallback` was tested by deleting it in Chromium. Safari's
  *Add to Dock* and *Add to Home Screen* use the manifest and the
  apple-touch-icon, but weren't tried.
- **The claude.ai viewer itself.** The camera refusal and the save dialog were
  tested against stand-ins that follow the published contract.
- **Changes from the LÖVE build.** The file names, test card details and
  output sizes follow the earlier conversation, not a fresh read of its
  source.
