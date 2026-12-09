# Versie: fix-9
"""Playwright-tests fix-6: opbouw van Help/Privacy/Disclaimer volgens docs/standaard-help-privacy-disclaimer.md
en contrast van de koppen in alle kleurpaletten.

Gebruik:  python3 tests/test_fix6.py   (optioneel CHROME=/pad/naar/chrome)
"""
import os, pathlib, re, sys
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
URL = (ROOT / "artifact" / "index.html").as_uri()   # fix-9: route 1 staat bevroren in artifact/
OUT = ROOT / "tests" / "out"; OUT.mkdir(exist_ok=True)
results = []
def check(name, cond, info=""):
    results.append((name, bool(cond))); print(("PASS " if cond else "FAIL ") + name + (f"  [{info}]" if info and not cond else ""))

def rgb(s): return tuple(int(x) for x in re.findall(r"\d+", s)[:3])
def lum(c):
    def f(v):
        v /= 255; return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2])
def contrast(a, b):
    la, lb = lum(a), lum(b); return (max(la, lb) + .05) / (min(la, lb) + .05)

def launch(p):
    exe = os.environ.get("CHROME") or "/usr/bin/google-chrome"
    try:
        return p.chromium.launch(headless=True, executable_path=exe)
    except Exception:
        return p.chromium.launch(headless=True)

EXPECT = {
    "help": ["Een opname starten", "Tijdens de opname", "Transcript teruglezen en verbeteren", "Sprekers benoemen", "Verslag maken", "Vragen stellen", "Exporteren", "Memo’s", "Activiteitenlog", "Back-up", "Tekstgrootte en kleuren", "Op je telefoon", "Lukt iets niet?"],
    "privacy": ["Waar je gegevens staan", "Wat er naar Claude gaat", "Microfoon en spraakherkenning", "Opslag op je toestel", "Toestemming van anderen (AVG)", "Diensten van anderen", "Wissen en exporteren", "Vragen"],
    "disclaimer": ["Geen garantie", "AI kan fouten maken", "Geen medisch hulpmiddel", "Opnames en je opdrachtgever", "Aansprakelijkheid", "Merken en onderdelen", "Wijzigingen"],
}
LEAD = {"privacy": "DigiVoice verzamelt geen gegevens over jou op een server. Hieronder staat precies wat er gebeurt.",
        "disclaimer": "DigiVoice is een gratis privéproject en een prototype. Gebruik is op eigen risico."}

with sync_playwright() as p:
    browser = launch(p)
    for w, hgt in ((412, 900), (1366, 800)):
        ctx = browser.new_context(viewport={"width": w, "height": hgt}); errs = []
        for name in ("help", "privacy", "disclaimer"):
            pg = ctx.new_page()
            pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.goto(URL + "#" + name); pg.wait_for_timeout(500)
            page = pg.locator(".infopage")
            first = page.locator(":scope > *").first
            check(f"{w} {name}: eerst '← Terug naar DigiVoice'", first.inner_text().strip() == "← Terug naar DigiVoice")
            check(f"{w} {name}: h1 + lead", page.locator("header h1").inner_text() == {"help": "Help", "privacy": "Privacy", "disclaimer": "Disclaimer"}[name]
                  and page.locator("header .lead").count() == 1 and (name not in LEAD or page.locator("header .lead").inner_text() == LEAD[name]))
            h2s = page.locator("section > h2").all_inner_texts()
            check(f"{w} {name}: vaste secties in volgorde", h2s == EXPECT[name], h2s)
            check(f"{w} {name}: geen inhoudsopgave/nummering", page.locator(".toc").count() == 0 and not any(re.match(r"^\d", x) for x in h2s))
            if name == "privacy": check(f"{w} privacy: kader 'Kort gezegd'", page.locator(".box").first.inner_text().startswith("Kort gezegd:"))
            if name == "disclaimer": check(f"{w} disclaimer: waarschuwingskader", page.locator(".box.warn").count() == 1 and "AI kan fouten maken" in page.locator(".box.warn").inner_text())
            meta = page.locator(".meta").all_inner_texts()
            check(f"{w} {name}: 'Laatst bijgewerkt' {'aanwezig' if name != 'help' else 'n.v.t.'}", (meta == ["Laatst bijgewerkt: 8 december 2026"]) if name != "help" else not meta, meta)
            foot = page.locator("footer.infofoot")
            links = foot.locator(".links a")
            check(f"{w} {name}: footer 3 links, huidige aria-current", links.all_inner_texts() == ["Help", "Privacy", "Disclaimer"]
                  and foot.locator('.links a[aria-current="page"]').inner_text() == {"help": "Help", "privacy": "Privacy", "disclaimer": "Disclaimer"}[name]
                  and foot.locator("[aria-current]").count() == 1)
            dd = foot.locator("a.dd")
            img = dd.locator("img")
            check(f"{w} {name}: 'Meer apps van digidave' met logo (data:-URI) naar DigidaveStore",
                  "Meer apps van digidave" in dd.inner_text() and dd.get_attribute("href") == "https://bruindav.github.io/DigidaveStore/"
                  and dd.get_attribute("target") == "_blank" and "noopener" in dd.get_attribute("rel")
                  and img.get_attribute("src").startswith("data:image/png;base64,") and pg.evaluate("document.querySelector('.dd img').naturalWidth") == 64
                  and pg.evaluate("document.querySelector('.infofoot .dd img').getBoundingClientRect().width") == 28)
            check(f"{w} {name}: leeskolom ≤ 620 px, 16px/1.6", pg.evaluate("document.querySelector('.infopage').getBoundingClientRect().width") <= 621 and pg.evaluate("getComputedStyle(document.querySelector('.infopage')).fontSize") == "16px"
                  and abs(float(pg.evaluate("parseFloat(getComputedStyle(document.querySelector('.infopage')).lineHeight)")) - 25.6) < 0.1)
            check(f"{w} {name}: geen horizontale scroll", pg.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"))
            pg.screenshot(path=str(OUT / f"fix6-{name}-{w}.png"), full_page=(w == 412))
            pg.close()
        check(f"{w}: geen console-errors", not errs, "; ".join(errs[:3]))
        ctx.close()

    # Contrast van h1/h2 (accent) op de achtergrond in alle 7 paletten (+ Systeem met host licht/donker)
    ctx = browser.new_context(viewport={"width": 1366, "height": 800}); pg = ctx.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(URL); pg.wait_for_timeout(400)
    worst = {}
    for pal in ["system", "licht", "nacht", "zee", "zand", "lavendel", "contrast"]:
        for host in ([None, "light", "dark"] if pal == "system" else [None]):
            pg.get_by_role("button", name="Privacy en instellingen", exact=False).click()
            pg.locator(f'.palbtn[data-palette="{pal}"]').click()
            pg.evaluate("t => t ? document.documentElement.setAttribute('data-theme', t) : document.documentElement.removeAttribute('data-theme')", host)
            pg.evaluate("location.hash = 'privacy'"); pg.wait_for_timeout(150)
            bg = rgb(pg.evaluate("getComputedStyle(document.body).backgroundColor"))
            h2 = rgb(pg.evaluate("getComputedStyle(document.querySelector('.infopage h2')).color"))
            h1 = rgb(pg.evaluate("getComputedStyle(document.querySelector('.infopage h1')).color"))
            lead = rgb(pg.evaluate("getComputedStyle(document.querySelector('.infopage .lead')).color"))
            txt = rgb(pg.evaluate("getComputedStyle(document.querySelector('.infopage section p')).color"))
            label = pal + ("/" + host if host else "")
            c2 = contrast(h2, bg); worst[label] = round(c2, 2)
            check(f"palet {label}: h1/h2 in accentkleur, ≥ 4.5:1 op achtergrond", c2 >= 4.5 and h1 == h2 and h2 != txt, (h2, bg, round(c2, 2)))
            check(f"palet {label}: lead gedempt, ≥ 4.5:1", contrast(lead, bg) >= 4.5 and lead != txt)
            if pal in ("zee", "zand", "contrast"): pg.screenshot(path=str(OUT / f"fix6-privacy-{pal}.png"))
            pg.get_by_role("button", name="← Terug naar DigiVoice").click()
    print("contrast koppen per palet:", worst)
    check("paletten: geen fouten", not errs, "; ".join(errs[:3]))
    ctx.close(); browser.close()

failed = [r for r in results if not r[1]]
print(f"\n{len(results) - len(failed)}/{len(results)} geslaagd")
sys.exit(1 if failed else 0)
