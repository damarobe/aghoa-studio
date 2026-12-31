"""Opens every page in Chromium and works the main controls.

    pip install playwright && playwright install chromium
    python tests/ui.py                        # CHROME=/path/to/chrome uses an installed browser
"""
import os
import sys

from playwright.sync_api import sync_playwright
from smoke import Server

ARGS = ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]
if hasattr(os, "geteuid") and os.geteuid() == 0:
    ARGS.append("--no-sandbox")


def main():
    bad = 0

    def check(name, ok):
        nonlocal bad
        bad += not ok
        print("ok  " if ok else "FAIL", name, flush=True)

    with Server() as s, sync_playwright() as p:
        b = p.chromium.launch(executable_path=os.environ.get("CHROME"), args=ARGS)
        g = b.new_page(viewport=dict(width=1360, height=820))
        errors = []
        g.on("pageerror", lambda e: errors.append(str(e)))

        def visit(page):
            g.goto(f"{s.url}/#{page}")
            g.reload()

        visit("simulate")
        g.wait_for_function("document.querySelector('#now')?.textContent.includes('evaluations')", timeout=60000)
        check("simulate: a run is shown", "Rastrigin" in g.inner_text("#name"))
        check("simulate: the 3D view runs", g.locator(".view .empty").count() == 0)
        g.select_option("#suite", "own")
        check("simulate: the formula field appears", g.locator("#formula").is_visible() and not g.locator("#fid").is_visible())
        g.fill("#formula", "sum((x - 1)**2)")
        g.press("#formula", "Tab")
        g.wait_for_function("document.querySelector('#name')?.textContent === 'Your formula'", timeout=60000)
        g.select_option("#suite", "17")
        check("simulate: the formula field goes away", not g.locator("#formula").is_visible())
        g.select_option("#d", "10")
        check("simulate: a study run can be chosen", g.locator("#study_run").is_visible())

        visit("theory")
        g.wait_for_selector("#share .main-svg")
        check("theory: four charts", g.locator(".chart .xaxislayer-above").count() == 4)

        visit("race")
        g.click("#go")                       # stop the race that starts by itself
        g.wait_for_function("document.querySelector('#go')?.textContent === 'Start race'", timeout=60000)
        g.fill("#runs", "2")
        g.press("#runs", "Tab")
        g.click("#go")
        g.wait_for_function("document.querySelector('#msg')?.textContent.startsWith('Finished')", timeout=180000)
        g.wait_for_selector("#tab table")
        check("race: a table of results", g.locator("#tab tbody tr").count() == 6)

        for tab, n in (("overview", 4), ("functions", 2), ("handover", 2)):
            visit("study/" + tab)
            g.wait_for_function(f"document.querySelectorAll('.chart .main-svg').length >= {n}", timeout=60000)
            check(f"study: {tab}", True)
        visit("study/tables")
        g.wait_for_function("document.querySelectorAll('table').length === 3", timeout=60000)
        check("study: tables", g.locator("table").first.locator("tbody tr").count() == 30)
        visit("study/replicate")
        g.click("#go")
        g.wait_for_function("document.querySelector('#msg')?.textContent.startsWith('Finished')", timeout=300000)
        check("study: replicate", g.locator("#rout tbody tr").count() >= 12)

        visit("neural")
        g.wait_for_selector("#go")
        check("neural lab opens", g.locator("canvas").count() == 2)
        g.click("#theme")
        g.set_viewport_size(dict(width=390, height=844))
        for page in ("simulate", "theory", "race", "study", "neural"):
            visit(page)
            g.wait_for_timeout(1500)
            check(f"{page}: fits a phone", g.evaluate("document.documentElement.scrollWidth <= innerWidth"))
        check("no script errors" + "".join("\n     " + e for e in errors), not errors)
        b.close()
    print("\nAll checks passed." if not bad else f"\n{bad} checks failed.")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
