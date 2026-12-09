# Versie: fix-9
"""Playwright-tests voor fix-3: automatische schaal op mobiel (iframe met brede layout-viewport),
tekstgrootte, kleurpaletten (WCAG-contrast) en onthouden van die twee voorkeuren.

Gebruik:  python3 tests/test_fix3.py   (optioneel CHROME=/pad/naar/chrome)
"""
import os, pathlib, sys
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
URL = (ROOT / "artifact" / "index.html").as_uri()   # fix-9: route 1 staat bevroren in artifact/
OUT = ROOT / "tests" / "out"; OUT.mkdir(exist_ok=True)
results = []
def check(name, cond, info=""):
    results.append((name, bool(cond))); print(("PASS " if cond else "FAIL ") + name + (f"  [{info}]" if info and not cond else ""))

def lum(rgb):
    def f(c):
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = rgb
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)
def hex2rgb(h):
    h = h.strip().lstrip("#"); return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
def contrast(a, b):
    la, lb = lum(hex2rgb(a)), lum(hex2rgb(b)); return (max(la, lb) + .05) / (min(la, lb) + .05)

PAIRS = [("text", "bg"), ("text", "surface"), ("text", "surface2"), ("muted", "bg"), ("muted", "surface"),
         ("on-accent", "accent"), ("accent", "bg"), ("accent", "surface"), ("danger", "bg"), ("danger", "danger-soft"),
         ("on-danger", "danger"), ("warn", "bg"), ("text", "warn-bg"), ("text", "accent-soft"), ("ok", "bg")]

def launch(p):
    exe = os.environ.get("CHROME") or "/usr/bin/google-chrome"
    try:
        return p.chromium.launch(headless=True, executable_path=exe)
    except Exception:
        return p.chromium.launch(headless=True)

def page_for(browser, vw, vh, sw, sh, touch):
    ctx = browser.new_context(viewport={"width": vw, "height": vh}, screen={"width": sw, "height": sh}, has_touch=touch, is_mobile=touch)
    pg = ctx.new_page(); errs = []
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(URL); pg.wait_for_timeout(900)
    return ctx, pg, errs

st = lambda pg: pg.evaluate("window.__digivoice.state")
html_cls = lambda pg: pg.evaluate("document.documentElement.className")
# getBoundingClientRect geeft onder CSS-zoom al zichtbare (gezoomde) pixels
fits = lambda pg: pg.evaluate("""() => document.documentElement.scrollWidth <= innerWidth + 2
   && [...document.querySelectorAll('main *')].every(e => e.getBoundingClientRect().right <= innerWidth + 2)""")

with sync_playwright() as p:
    browser = launch(p)

    # (a) A54 in claude.ai-iframe: layout-viewport 980, screen 412, touch
    ctx, pg, errs = page_for(browser, 980, 2000, 412, 915, True)
    s = st(pg)
    check("(a) zoom ≈ 2.38", 2.3 <= s["zoom"] <= 2.45, s)
    check("(a) effectieve breedte ≈ 412", 405 <= s["effWidth"] <= 420, s)
    check("(a) mobiele layout (geen lay-mid/lay-wide)", "lay-mid" not in html_cls(pg) and "lay-wide" not in html_cls(pg), html_cls(pg))
    pg.locator(".modecard").first.click()
    pg.get_by_role("button", name="Nieuw gesprek").click()
    cols = pg.evaluate("getComputedStyle(document.querySelector('.tiles')).gridTemplateColumns.split(' ').length")
    check("(a) S1 typetegels 2 kolommen (mobiel)", cols == 2, cols)
    h_btn = pg.get_by_role("button", name="Start opname").bounding_box()["height"]
    check("(a) Start-knop groot weergegeven (≥ 120 px schermhoogte)", h_btn >= 120, h_btn)
    check("(a) past in de breedte", fits(pg))
    pg.screenshot(path=str(OUT / "fix3-a54-s1.png"))
    pg.get_by_role("button", name="Terug").click()
    pg.locator(".convitem").first.click()
    check("(a) werkruimte met tabs (transcript zonder verslagpaneel)", pg.locator(".ws-right.hidden").count() == 1 and pg.locator("#tab-transcript").is_visible())
    check("(a) werkruimte past in de breedte", fits(pg))
    pg.screenshot(path=str(OUT / "fix3-a54-transcript.png"))
    pg.get_by_role("button", name="Terug").click()
    # Aa-knop: Auto -> Groot -> Extra groot -> Normaal -> Auto
    pg.locator("#aabtn").click(); s = st(pg)
    check("(a) Aa: Groot = auto × 1.25", s["textSize"] == "large" and abs(s["zoom"] - 2.379 * 1.25) < 0.02, s)
    pg.locator("#aabtn").click(); s = st(pg)
    check("(a) Aa: Extra groot = auto × 1.5", s["textSize"] == "xl" and abs(s["zoom"] - 2.379 * 1.5) < 0.02, s)
    pg.locator("#aabtn").click(); s = st(pg)
    check("(a) Aa: Normaal = geen aanpassing", s["textSize"] == "normal" and s["zoom"] == 1, s)
    pg.locator("#aabtn").click()
    pg.locator("#aabtn").click()   # weer Groot
    pg.reload(); pg.wait_for_timeout(600)
    check("(a) tekstgrootte onthouden na herladen", st(pg)["textSize"] == "large", st(pg))
    check("(a) geen console-errors", not errs, "; ".join(errs[:3]))
    ctx.close()

    # (b) gewone mobiel 360 px (viewport = schermbreedte)
    ctx, pg, errs = page_for(browser, 360, 780, 360, 780, True)
    s = st(pg)
    check("(b) 360 mobiel: geen extra zoom", s["zoom"] == 1 and "lay-xs" in html_cls(pg), s)
    check("(b) past in de breedte", fits(pg))
    check("(b) geen console-errors", not errs, "; ".join(errs[:3]))
    ctx.close()

    # (c) laptop 1366, muis
    ctx, pg, errs = page_for(browser, 1366, 800, 1366, 768, False)
    s = st(pg)
    check("(c) laptop: geen zoom, brede layout", s["zoom"] == 1 and "lay-wide" in html_cls(pg), s)
    pg.locator(".modecard").first.click(); pg.locator(".convitem").first.click()
    l, r = pg.locator(".ws-left").bounding_box(), pg.locator(".ws-right").bounding_box()
    check("(c) twee kolommen", r["x"] > l["x"] + 300)

    # (d) kleurpaletten
    pg.get_by_role("button", name="Privacy en instellingen", exact=False).click()
    names = pg.evaluate("[...document.querySelectorAll('.palbtn')].map(b => b.dataset.palette)")
    check("(d) 7 paletten aangeboden", names == ["system", "licht", "nacht", "zee", "zand", "lavendel", "contrast"], names)
    worst = {}
    for name in names:
        pg.locator(f'.palbtn[data-palette="{name}"]').click(); pg.wait_for_timeout(50)
        for host in ([None, "light", "dark"] if name == "system" else [None]):
            if name == "system":
                pg.evaluate("t => t ? document.documentElement.setAttribute('data-theme', t) : document.documentElement.removeAttribute('data-theme')", host)
            v = pg.evaluate("""() => { const cs = getComputedStyle(document.documentElement); const o = {};
                for (const k of ['bg','surface','surface2','text','muted','border','accent','on-accent','accent-soft','danger','on-danger','danger-soft','warn','warn-bg','ok','focus'])
                  o[k] = cs.getPropertyValue('--' + k).trim(); return o; }""")
            if v["text"].startswith("light-dark"):
                # Systeem zonder host-thema: waarden opvragen via een testelement
                v = pg.evaluate("""() => { const o = {}; const el = document.createElement('div'); document.body.append(el);
                    for (const k of ['bg','surface','surface2','text','muted','accent','on-accent','accent-soft','danger','on-danger','danger-soft','warn','warn-bg','ok']) {
                      el.style.color = 'var(--' + k + ')'; const m = getComputedStyle(el).color.match(/\\d+/g).map(Number);
                      o[k] = '#' + m.slice(0, 3).map(x => x.toString(16).padStart(2, '0')).join(''); }
                    el.remove(); return o; }""")
            label = f"{name}{'/' + host if host else ''}"
            bad = [(a, b, round(contrast(v[a], v[b]), 2)) for a, b in PAIRS if contrast(v[a], v[b]) < 4.5]
            worst[label] = min(contrast(v[a], v[b]) for a, b in PAIRS)
            check(f"(d) {label}: contrast ≥ 4.5:1 voor alle tekstparen", not bad, bad)
            bodybg = pg.evaluate("getComputedStyle(document.body).backgroundColor")
            exp = "rgb(%d, %d, %d)" % hex2rgb(v["bg"])
            check(f"(d) {label}: achtergrond toegepast", bodybg == exp, f"{bodybg} vs {exp}")
        if name == "system":
            pg.evaluate("document.documentElement.removeAttribute('data-theme')")
        if name in ("zee", "zand", "contrast"):
            pg.screenshot(path=str(OUT / f"fix3-palet-{name}.png"))
    print("laagste contrast per palet:", {k: round(x, 2) for k, x in worst.items()})
    # opname-status in elk palet zichtbaar: demo-opname starten in palet Zee
    pg.locator('.palbtn[data-palette="zee"]').click()
    pg.reload(); pg.wait_for_timeout(900)
    check("(d) palet onthouden na herladen", st(pg)["palette"] == "zee" and pg.evaluate("document.documentElement.dataset.palette") == "zee")
    check("(d) localStorage bevat alleen voorkeuren", pg.evaluate("Object.keys(localStorage)") == ["digivoice.voorkeuren"]
          and set(pg.evaluate("Object.keys(JSON.parse(localStorage.getItem('digivoice.voorkeuren')))")) == {"palette", "textSize"})
    pg.locator(".modecard").first.click()
    pg.get_by_role("button", name="Nieuw gesprek").click()
    pg.locator(".sticky-bottom .check input").check()
    pg.get_by_role("button", name="Start opname").click(); pg.wait_for_timeout(400)
    col = pg.evaluate("getComputedStyle(document.querySelector('#statuspill')).color")
    check("(d) Zee: opname-status in rood/danger-kleur", col == "rgb(255, 143, 135)", col)
    pg.screenshot(path=str(OUT / "fix3-zee-opname.png"))
    check("(c/d) geen console-errors", not errs, "; ".join(errs[:3]))
    ctx.close()
    browser.close()

failed = [r for r in results if not r[1]]
print(f"\n{len(results) - len(failed)}/{len(results)} geslaagd")
sys.exit(1 if failed else 0)
