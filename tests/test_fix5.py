# Versie: fix-9
"""Playwright-tests voor de infopagina's (fix-5 routes, fix-6 opbouw volgens docs/standaard-help-privacy-disclaimer.md).

Gebruik:  python3 tests/test_fix5.py   (optioneel CHROME=/pad/naar/chrome)
"""
import os, pathlib, sys
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
URL = (ROOT / "artifact" / "index.html").as_uri()   # fix-9: route 1 staat bevroren in artifact/
OUT = ROOT / "tests" / "out"; OUT.mkdir(exist_ok=True)
results = []
def check(name, cond, info=""):
    results.append((name, bool(cond))); print(("PASS " if cond else "FAIL ") + name + (f"  [{info}]" if info and not cond else ""))

def launch(p):
    exe = os.environ.get("CHROME") or "/usr/bin/google-chrome"
    try:
        return p.chromium.launch(headless=True, executable_path=exe)
    except Exception:
        return p.chromium.launch(headless=True)

scr = lambda pg: pg.evaluate("window.__digivoice.state.screen")
h1 = lambda pg: pg.locator("main h1").first.inner_text()

with sync_playwright() as p:
    browser = launch(p)
    for w, hgt in ((412, 900), (1366, 800)):
        ctx = browser.new_context(viewport={"width": w, "height": hgt}); errs = []
        for name, title in (("help", "Help"), ("privacy", "Privacy"), ("disclaimer", "Disclaimer")):
            pg = ctx.new_page()
            pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.goto(URL + "#" + name); pg.wait_for_timeout(500)
            check(f"{w}: #{name} opent het juiste scherm", scr(pg) == name and h1(pg) == title, (scr(pg), h1(pg)))
            check(f"{w}: #{name} versie fix-8 zichtbaar", "fix-8" in pg.locator("main").inner_text() + pg.locator("#hdr").inner_text())
            check(f"{w}: #{name} geen horizontale scroll", pg.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"))
            pg.screenshot(path=str(OUT / f"fix5-{name}-{w}.png"), full_page=(w == 412 and name != "help"))
            pg.close()
        pg = ctx.new_page()
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(URL); pg.wait_for_timeout(400)
        check(f"{w}: zonder hash startscherm", scr(pg) == "s0")
        # header-knop Help
        pg.locator("#helpbtn").click(); pg.wait_for_timeout(200)
        check(f"{w}: ?-knop opent Help en zet #help", scr(pg) == "help" and pg.evaluate("location.hash") == "#help")
        check(f"{w}: geen inhoudsopgave", pg.locator(".toc").count() == 0)
        # links onderaan de pagina naar de andere twee
        pg.locator(".infofoot .links").get_by_role("link", name="Privacy", exact=True).click(); pg.wait_for_timeout(200)
        check(f"{w}: link Help -> Privacy", scr(pg) == "privacy" and pg.evaluate("location.hash") == "#privacy")
        ext = pg.locator('main a[href^="http"]')
        check(f"{w}: externe links alleen DigidaveStore, https + noopener", ext.count() == 2 and all(ext.nth(i).get_attribute("href") == "https://bruindav.github.io/DigidaveStore/" and "noopener" in ext.nth(i).get_attribute("rel") for i in range(ext.count())))
        pg.locator(".infofoot .links").get_by_role("link", name="Disclaimer", exact=True).click(); pg.wait_for_timeout(200)
        check(f"{w}: link Privacy -> Disclaimer", scr(pg) == "disclaimer" and "8 december 2026" in pg.locator("main").inner_text())
        # browser-terug
        pg.go_back(); pg.wait_for_timeout(300)
        check(f"{w}: browser-terug -> Privacy", scr(pg) == "privacy", scr(pg))
        pg.go_back(); pg.wait_for_timeout(300)
        check(f"{w}: browser-terug -> Help", scr(pg) == "help", scr(pg))
        pg.go_back(); pg.wait_for_timeout(300)
        check(f"{w}: browser-terug -> startscherm", scr(pg) == "s0", scr(pg))
        # footerlinks
        pg.locator("#ftr").get_by_role("button", name="Disclaimer", exact=True).click(); pg.wait_for_timeout(200)
        check(f"{w}: footerlink Disclaimer", scr(pg) == "disclaimer" and pg.evaluate("location.hash") == "#disclaimer")
        check(f"{w}: app-footer zonder dubbele links op infopagina", pg.locator("#ftr .pagelinks").count() == 0)
        pg.locator(".infofoot .links").get_by_role("link", name="Help", exact=True).click(); pg.wait_for_timeout(200)
        check(f"{w}: infopagina-footerlink Help", scr(pg) == "help")
        pg.get_by_role("button", name="← Terug naar DigiVoice").click(); pg.wait_for_timeout(200)
        check(f"{w}: '← Terug naar DigiVoice' sluit pagina", scr(pg) == "s0" and pg.evaluate("location.hash") == "")
        pg.locator("#helpbtn").click(); pg.wait_for_timeout(200)
        # header-terugknop
        pg.get_by_role("button", name="Terug", exact=True).click(); pg.wait_for_timeout(200)
        check(f"{w}: header-terug naar app, hash leeg", scr(pg) == "s0" and pg.evaluate("location.hash") == "", (scr(pg), pg.evaluate("location.hash")))
        # Instellingen: korte samenvatting + link
        pg.get_by_role("button", name="Privacy en instellingen", exact=False).click()
        main = pg.locator("main").inner_text()
        check(f"{w}: Instellingen kort + link (geen lange tekst)", "Je gegevens in het kort" in main and "Wat gebeurt er met je gegevens" not in main)
        pg.get_by_role("button", name="Lees de privacyverklaring").click(); pg.wait_for_timeout(200)
        check(f"{w}: Instellingen -> #privacy", scr(pg) == "privacy")
        pg.get_by_role("button", name="Terug", exact=True).click(); pg.wait_for_timeout(200)
        check(f"{w}: terug van privacy -> Instellingen", scr(pg) == "s4", scr(pg))
        # hashchange van buitenaf
        pg.evaluate("location.hash = 'disclaimer'"); pg.wait_for_timeout(200)
        check(f"{w}: hashchange opent pagina", scr(pg) == "disclaimer")
        check(f"{w}: geen console-errors", not errs, "; ".join(errs[:3]))
        ctx.close()
    browser.close()

failed = [r for r in results if not r[1]]
print(f"\n{len(results) - len(failed)}/{len(results)} geslaagd")
sys.exit(1 if failed else 0)
