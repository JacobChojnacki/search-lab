"""Film the README animations from real runs, frame by frame.

Needs `zto lab --no-browser` running, Playwright with Chromium, and ffmpeg.

    python scripts/film.py http://127.0.0.1:8765/ Images            # all of them
    python scripts/film.py http://127.0.0.1:8765/ Images flight     # only this one
"""
import subprocess
import sys
import tempfile

from pathlib import Path

from playwright.sync_api import sync_playwright

CLEAN = """body>header,.terrains,.about,.labs,.key,.transport,aside,.charts,.score,.averages,.panel .note,.panel .picture,.panel details{display:none!important}.gauge{margin-top:4px!important}
main{padding:14px!important;max-width:none!important}.top{display:block!important}.panels{gap:12px 14px!important}
.panel select{appearance:none;font-size:17px;border:0!important}.panel .now{font-size:16px;margin:5px 0 0}"""
FILMS = [  # file, tab, experiment (None: as it opens), width of the page, seconds of search, seconds of ending
    ("flight", "flight", None, 960, 7, 3),
    ("network", "network", None, 800, 6.5, 2),
    ("surface", "surface", 0, 720, 6, 1.5),
    ("maze", "maze", None, 720, 6, 1.5),
    ("tour", "tour", None, 720, 6, 1.5),
    ("harvest", "harvest", None, 720, 6, 1.5),
]
FPS = 15
LOOKS = [(-1.2, -0.6), (-3.4, -2.6), (0.6, 3.2), (1.0, -1.2), (2.2, -1.4), (3.6, 1.2), (2.4, -3.4), (3.4, -2.3), (2.5, -2.6), (2.7, -2.5)]  # a round of "The trap"


def film_game(browser, base, out):
    """Our own clock drives the page: animation frames and timers fire when T says so."""
    page = browser.new_page(viewport={"width": 1040, "height": 900}, color_scheme="light")
    page.goto(f"{base}#game")
    page.wait_for_function("document.getElementById('engine').textContent==='Ready' && Game.levels", timeout=90000)
    page.add_style_tag(content="body>header,#levels,#thick,#next,#tell,.row{display:none!important}main{padding:14px!important}*{transition:none!important}")
    page.evaluate("""() => { window.T = 0; window.later = []; requestAnimationFrame = () => 0; performance.now = () => T * 1000;
        setTimeout = (f, ms) => later.push([T + ms / 1000, f]); Game.start(2); }""")
    page.wait_for_timeout(300)
    with tempfile.TemporaryDirectory() as folder:
        for k in range(int((0.9 * len(LOOKS) + 6.5) * FPS)):
            t, turn = k / FPS, page.evaluate("Game.state.turn")
            if turn < len(LOOKS) and t >= 0.7 + 0.9 * turn:
                page.evaluate("p => Game.look(p)", list(LOOKS[turn]))
            page.evaluate("t => { T = t; later = later.filter(([at, f]) => at > T || (f(), false)); Game.tick(T * 1000); }", t)
            page.screenshot(path=f"{folder}/{k:04}.png", clip={"x": 0, "y": 0, "width": 1040, "height": 584})
        encode(folder, Path(out) / "game.gif", 0)
    page.close()


def encode(folder, target, margin):
    palette = "split[a][b];[a]palettegen=max_colors=96:stats_mode=diff[p];[b][p]paletteuse=dither=none:diff_mode=rectangle"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", f"{folder}/%04d.png",
                    "-vf", f"pad=iw+{2 * margin}:ih+{2 * margin}:{margin}:{margin}:white,{palette}", str(target)], check=True)
    print(target, target.stat().st_size // 1024, "KB")


def main(base, out, *only):
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
        if not only or "game" in only:
            film_game(browser, base, out)
        for name, tab, lab, width, run, rest in FILMS:
            if only and name not in only:
                continue
            page = browser.new_page(viewport={"width": width, "height": 900}, reduced_motion="reduce", color_scheme="light")
            page.goto(f"{base}#{tab}")
            ready = "document.getElementById('engine').textContent==='Ready' && S[K].runs.every(Boolean)"
            page.wait_for_function(ready, timeout=90000)
            if lab is not None:
                page.locator("#labs button").nth(lab).click()
                page.wait_for_timeout(1000)
                page.wait_for_function(ready, timeout=90000)
            page.add_style_tag(content=CLEAN)
            page.evaluate("window.T = 0; performance.now = () => T * 1000; dispatchEvent(new Event('resize'))")
            page.wait_for_timeout(500)
            with tempfile.TemporaryDirectory() as folder:
                total = int((run + rest) * FPS)
                for k in range(total):
                    t = k / FPS
                    page.evaluate("([t, u, s]) => { T = t; clock = u; GL.view.sway = s; shown = []; paint(); }",
                                  [t, min(1, t / run), 0.3 * (0.5 - abs(k / total - 0.5)) * 2 - 0.15])
                    page.locator("#panels").screenshot(path=f"{folder}/{k:04}.png")
                encode(folder, Path(out) / f"{name}.gif", 12)
            page.close()


if __name__ == "__main__":
    main(*sys.argv[1:])
