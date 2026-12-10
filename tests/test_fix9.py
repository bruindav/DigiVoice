# Versie: fix-14
"""Playwright-tests fix-9 (bijgewerkt fix-13/14): route 2 (PWA) in de repo-root; live meelezen via Web Speech.
Start zelf een lokale server (python3 -m http.server) zodat service worker en manifest werken.

Gebruik:  python3 tests/test_fix9.py   (optioneel CHROME=/pad/naar/chrome)
"""
import json, os, pathlib, re, socket, struct, subprocess, sys, tempfile, time, urllib.request
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "tests" / "out"; OUT.mkdir(exist_ok=True)
results = []
def check(name, cond, info=""):
    results.append((name, bool(cond))); print(("PASS " if cond else "FAIL ") + name + (f"  [{info}]" if info and not cond else ""))

def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p
PORT = free_port()
srv = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT), "--bind", "127.0.0.1"], cwd=str(ROOT), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
BASE = f"http://127.0.0.1:{PORT}/"
for _ in range(50):
    try: urllib.request.urlopen(BASE, timeout=1); break
    except Exception: time.sleep(0.1)

SR_MOCK = r"""
(() => {
  window.__srs = [];
  class FakeSR {
    constructor() { window.__srs.push(this); this.lang = ''; this.continuous = false; this.interimResults = false; }
    start() { window.__srLast = this; setTimeout(() => this.onstart && this.onstart(), 20); }
    stop() { setTimeout(() => this.onend && this.onend(), 20); }
    abort() { this.stop(); }
  }
  window.SpeechRecognition = FakeSR; window.webkitSpeechRecognition = FakeSR;
  window.__srEmit = (text, isFinal) => { const r = window.__srLast; const res = [{ transcript: text }]; res.isFinal = isFinal; r.onresult({ resultIndex: 0, results: [res] }); };
  window.__srEnd = err => { const r = window.__srLast; if (err) r.onerror({ error: err }); r.onend(); };
})();
"""

def launch(p):
    exe = os.environ.get("CHROME") or "/usr/bin/google-chrome"
    try: return p.chromium.launch(headless=True, executable_path=exe)
    except Exception: return p.chromium.launch(headless=True)

st = lambda pg: pg.evaluate("window.__digivoice.state")
dlg = lambda pg: pg.locator("dialog[open]")
CSP_RE = re.compile(r"Content Security Policy|Refused to (execute|apply|load)", re.I)

try:
    # ---------- manifest en iconen ----------
    man = json.loads(urllib.request.urlopen(BASE + "manifest.webmanifest").read())
    check("manifest: naam, start_url, scope, standalone, lang, kleuren", man["name"] == "DigiVoice" and man["short_name"] == "DigiVoice" and man["start_url"] == "./" and man["scope"] == "./"
          and man["display"] == "standalone" and man["lang"] == "nl" and man["theme_color"] == "#121417" and man["background_color"] == "#F7F1E8")
    sizes = {}
    for ic in man["icons"]:
        d = urllib.request.urlopen(BASE + ic["src"]).read()
        w, hgt = struct.unpack(">II", d[16:24]); sizes[(ic["sizes"], ic.get("purpose"))] = (d[:8] == b"\x89PNG\r\n\x1a\n", f"{w}x{hgt}" == ic["sizes"])
    check("manifest: iconen 192/512 + maskable 512 bestaan en kloppen", set(sizes) == {("192x192", "any"), ("512x512", "any"), ("512x512", "maskable")} and all(a and b for a, b in sizes.values()), sizes)
    for f in ("icons/apple-touch-icon.png", "icons/logo-mark.png", "sw.js", "help.html", "privacy.html", "disclaimer.html", "info.css", "app.js", "platform.js", "styles.css", "artifact/index.html"):
        check(f"bestand bestaat: {f}", urllib.request.urlopen(BASE + f).status == 200)

    with sync_playwright() as p:
        browser = launch(p)
        # ---------- laden, CSP, Web Speech, opslag ----------
        ctx = browser.new_context(viewport={"width": 412, "height": 900}); ctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=BASE.rstrip("/"))
        ctx.add_init_script(SR_MOCK)
        pg = ctx.new_page(); errs = []; csp = []
        pg.on("console", lambda m: (csp.append(m.text) if CSP_RE.search(m.text) else None, errs.append(m.text) if m.type == "error" else None))
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(BASE); pg.wait_for_timeout(1200)
        s = st(pg)
        check("PWA laadt: versie fix-14, IndexedDB, AI zonder sleutel", "fix-14" in pg.locator("#hdr").inner_text() and s["store"] == "idb" and s["ai"] == "nokey", s)
        check("CSP-meta aanwezig en strikt", "script-src 'self'" in pg.locator('meta[http-equiv="Content-Security-Policy"]').get_attribute("content") and "unsafe-inline" not in pg.content())
        # gesprek opnemen met Web Speech (gemockt)
        pg.locator(".modecard").nth(1).click()
        pg.get_by_role("button", name="Nieuw gesprek").click()
        pg.locator("details.more summary").click()
        pg.locator('input[name="s1capture"][value="live"]').check()   # fix-14: live meelezen is nu een keuze
        pg.locator(".sticky-bottom .check input").check()
        pg.get_by_role("button", name="Start opname").click(); pg.wait_for_timeout(300)
        check("Web Speech: opname loopt, continuous+interim, taal nl-NL", "NEEMT OP" in pg.locator("#hdr").inner_text()
              and pg.evaluate("[window.__srLast.continuous, window.__srLast.interimResults, window.__srLast.lang]") == [True, True, "nl-NL"])
        pg.evaluate("window.__srEmit('Hallo dit is', false)")
        pg.evaluate("window.__srEmit('Hallo dit is een test van de webapp.', true)")
        check("Web Speech: live tekst in transcript", "een test van de webapp" in pg.locator("#live").inner_text())
        n0 = pg.evaluate("window.__srs.length")
        pg.evaluate("window.__srEnd('no-speech')"); pg.wait_for_timeout(200)
        check("Web Speech: automatisch herstart na einde (stilte) tijdens opname", pg.evaluate("window.__srs.length") == n0 + 1 and "NEEMT OP" in pg.locator("#hdr").inner_text())
        pg.evaluate("window.__srEmit('Tweede zin na herstart.', true)")
        # terugknop tijdens opname: dialoog, niet sluiten
        pg.locator("#live").click()
        pg.go_back(); pg.wait_for_timeout(300)
        check("terug tijdens opname: dialoog 'Opname loopt', app blijft open", dlg(pg).count() == 1 and "Opname loopt" in dlg(pg).inner_text() and pg.url.startswith(BASE))
        dlg(pg).get_by_role("button", name="Blijf opnemen").click()
        pg.wait_for_timeout(700)
        pg.get_by_role("button", name="Stop opname").click(); pg.wait_for_timeout(400)
        check("Stop: transcript in werkruimte", "Tweede zin na herstart" in pg.locator("#tlist").inner_text())
        # AI-knoppen melden dat AI volgt
        check("AI-melding in werkruimte", pg.locator("#ainotice").count() == 1)
        pg.locator("#tab-verslag").click()
        pg.get_by_role("button", name="Maak verslag", exact=True).click(); pg.wait_for_timeout(200)
        check("AI-knop 'Maak verslag' zonder sleutel: 'Stel eerst je Claude-sleutel in'", "Stel eerst je Claude-sleutel in" in pg.locator("#toasts").inner_text() and dlg(pg).count() == 0)
        pg.locator("#tab-vragen").click()
        pg.get_by_role("button", name="Wat is er besloten?").click(); pg.wait_for_timeout(200)
        check("AI-knop bij Vragen toont melding, geen nep-antwoord", "Stel eerst je Claude-sleutel in" in pg.locator("#toasts").inner_text() and pg.locator(".msg").count() == 0)
        pg.wait_for_timeout(3500)   # opslaan (elke 3 s) en wachtende sprekerschatting
        # persistentie na herladen
        pg.reload(); pg.wait_for_timeout(1200)
        s = st(pg)
        check("IndexedDB: gesprek bewaard na herladen", s["convs"] == 1 and s["mode"] == "clean", s)
        pg.locator(".convitem").first.click()
        check("na herladen: transcript compleet", "een test van de webapp" in pg.locator("#tlist").inner_text() and "Tweede zin" in pg.locator("#tlist").inner_text())
        # 30-dagen-opruiming: oud gesprek in de opslag zetten
        pg.evaluate("""() => new Promise((res, rej) => { const r = indexedDB.open('digivoice', 1); r.onsuccess = () => { const db = r.result;
            const tx = db.transaction('kv', 'readwrite'); const os = tx.objectStore('kv'); const g = os.get('convs');
            g.onsuccess = () => { const arr = JSON.parse(g.result); const old = JSON.parse(JSON.stringify(arr[0])); old.id = 'oud1'; old.startedAt = Date.now() - 40 * 86400000; old.keepFrom = old.startedAt; old.title = 'Heel oud gesprek';
              arr.push(old); os.put(JSON.stringify(arr), 'convs'); }; tx.oncomplete = () => res(true); tx.onerror = () => rej(tx.error); }; r.onerror = () => rej(r.error); })""")
        pg.reload(); pg.wait_for_timeout(1200)
        check("30 dagen: oud gesprek verwijderd met melding", st(pg)["convs"] == 1 and "ouder dan 30 dagen automatisch verwijderd" in pg.locator("#toasts").inner_text() and "Heel oud" not in pg.locator("main").inner_text(), pg.locator("#toasts").inner_text())
        pg.wait_for_timeout(500)
        left = pg.evaluate("""() => new Promise(res => { const r = indexedDB.open('digivoice', 1); r.onsuccess = () => { const g = r.result.transaction('kv').objectStore('kv').get('convs'); g.onsuccess = () => res(JSON.parse(g.result).length); }; })""")
        check("30 dagen: ook uit de opslag verwijderd", left == 1, left)
        # gesprek-import uit export-.json (route-1-formaat)
        exp = {"versie": "fix-8", "titel": "Geïmporteerd overleg", "type": "vergadering", "taal": "nl", "start": "2026-12-08T10:00:00.000Z", "toestemming": "2026-12-08T10:00:00.000Z", "duurMs": 60000,
               "deelnemers": [{"id": "p1", "name": "Jan", "role": "architect"}], "sprekers": {"1": {"pid": "p1"}},
               "items": [{"kind": "frag", "id": "f1", "t": 1000, "text": "<img src=x onerror=alert(1)> Geïmporteerde zin.", "speaker": 1, "est": False, "edited": False, "incomplete": False, "notes": []},
                         {"kind": "evil", "id": "x", "t": 1, "text": "x"}, {"kind": "frag", "id": "f2", "t": 2000, "text": 12345}], "verslag": None}
        with tempfile.TemporaryDirectory() as td:
            f = pathlib.Path(td) / "gesprek.json"; f.write_text(json.dumps(exp), encoding="utf-8")
            pg.locator("#convfile").set_input_files(str(f)); pg.wait_for_timeout(500)
            check("import: gesprek-.json ingelezen (ongeldige items overgeslagen, XSS als tekst)", st(pg)["screen"] == "s3" and pg.locator("#tlist .frag").count() == 1
                  and "Jan" in pg.locator("#tlist").inner_text() and pg.locator("#tlist img").count() == 0 and "<img src=x" in pg.locator("#tlist").inner_text())
            bk = {"app": "DigiVoice", "soort": "backup", "memos": [{"id": "memo1", "createdAt": 1764662400000, "title": "Oude memo", "text": "Uit de artifact-versie"}], "log": [{"id": "log1", "at": 1764662400000, "text": "Oude log-invoer"}], "done": {}}
            f2 = pathlib.Path(td) / "backup.json"; f2.write_text(json.dumps(bk), encoding="utf-8")
            pg.get_by_role("button", name="Terug", exact=True).click()
            pg.get_by_role("button", name="Open log").click()
            pg.locator("#backupfile").set_input_files(str(f2)); pg.wait_for_timeout(500)
            check("back-up uit artifact-versie terugzetten (memo's/log)", st(pg)["memos"] == 1 and st(pg)["log"] == 1)
        check("geen CSP-schendingen tijdens gebruik", not csp, csp[:3])
        # CSP blokkeert inline script
        r = pg.evaluate("""() => new Promise(res => { let fired = false; document.addEventListener('securitypolicyviolation', () => { fired = true; });
            const s = document.createElement('script'); s.textContent = 'window.__inl = 1'; document.head.append(s);
            setTimeout(() => res([window.__inl === 1, fired]), 200); })""")
        check("CSP blokkeert een inline script", r == [False, True], r)
        errs[:] = [e for e in errs if not CSP_RE.search(e)]
        check("412: geen console-errors", not errs, "; ".join(errs[:3]))
        ctx.close()

        # ---------- terugknop-bescherming ----------
        ctx = browser.new_context(viewport={"width": 412, "height": 900}); ctx.add_init_script(SR_MOCK); pg = ctx.new_page()
        pg.goto("about:blank"); pg.goto(BASE); pg.wait_for_timeout(1000)
        pg.locator("main").click(position={"x": 5, "y": 5})   # eerste tik → wachtstap
        pg.get_by_role("button", name="Nieuwe memo").count()
        pg.locator(".memocard, .card").nth(1).get_by_role("button", name=re.compile("Alle memo")).click(); pg.wait_for_timeout(200)
        check("sub-scherm open (memo's)", st(pg)["screen"] == "m0")
        pg.go_back(); pg.wait_for_timeout(300)
        check("terug op sub-scherm → startscherm, app blijft open", st(pg)["screen"] == "s0" and pg.url.startswith(BASE))
        pg.locator("main").click(position={"x": 5, "y": 5})
        pg.go_back(); pg.wait_for_timeout(300)
        check("terug op startscherm → toast 'Druk nogmaals…', app blijft open", "Druk nogmaals op terug om te sluiten" in pg.locator("#toasts").inner_text() and pg.url.startswith(BASE))
        pg.go_back(); pg.wait_for_timeout(500)
        check("tweede keer binnen 2 s → app verlaten", pg.url == "about:blank", pg.url)
        pg.goto(BASE); pg.wait_for_timeout(800)
        pg.locator("main").click(position={"x": 5, "y": 5})
        pg.go_back(); pg.wait_for_timeout(2600)   # na 2 s zonder tweede druk: weer beschermd
        pg.go_back(); pg.wait_for_timeout(400)
        check("na > 2 s weer beschermd (opnieuw toast, app blijft open)", pg.url.startswith(BASE), pg.url)
        ctx.close()

        # ---------- service worker en offline ----------
        ctx = browser.new_context(viewport={"width": 412, "height": 900}); pg = ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(BASE); pg.wait_for_timeout(500)
        ok = pg.evaluate("navigator.serviceWorker.ready.then(r => !!r.active)")
        pg.reload(); pg.wait_for_timeout(800)
        check("service worker geregistreerd en actief, pagina gecontroleerd", ok and pg.evaluate("!!navigator.serviceWorker.controller"))
        check("cache-naam bevat fix-14", "digivoice-fix-14" in pg.evaluate("caches.keys()"))
        ctx.set_offline(True)
        pg.reload(); pg.wait_for_timeout(1000)
        check("offline: app opent (fix-14, startscherm)", "fix-14" in pg.locator("#hdr").inner_text() and "Activiteitenlog" in pg.locator("main").inner_text())
        pg.goto(BASE + "help.html"); pg.wait_for_timeout(500)
        check("offline: help.html opent", pg.locator("h1").inner_text() == "Help")
        ctx.set_offline(False)
        check("offline: geen fouten", not errs, "; ".join(errs[:3]))
        ctx.close()

        # ---------- installeren (gesimuleerd beforeinstallprompt) en ?-knop ----------
        ctx = browser.new_context(viewport={"width": 1366, "height": 800}); pg = ctx.new_page(); errs = []
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.goto(BASE); pg.wait_for_timeout(800)
        pg.evaluate("""() => { const e = new Event('beforeinstallprompt', { cancelable: true }); e.prompt = () => { window.__prompted = true; return Promise.resolve(); };
            e.userChoice = Promise.resolve({ outcome: 'accepted' }); window.dispatchEvent(e); }""")
        pg.wait_for_timeout(200)
        check("installeren: kaart met knop na beforeinstallprompt", pg.locator("#installbtn").count() == 1)
        pg.locator("#installbtn").click(); pg.wait_for_timeout(300)
        check("installeren: prompt getoond, kaart weg", pg.evaluate("!!window.__prompted") and pg.locator("#installbtn").count() == 0)
        pg.get_by_role("button", name="Privacy en instellingen", exact=False).click(); pg.wait_for_timeout(300)
        m = pg.locator("main").inner_text()
        check("Instellingen: installatie-uitleg, opslagstatus, 30 dagen", "App installeren" in m and "Opslag blijvend" in m and "30 dagen" in m)
        pg.get_by_role("button", name="Terug", exact=True).click()
        pg.locator("#helpbtn").click(); pg.wait_for_load_state(); pg.wait_for_timeout(300)
        check("?-knop opent help.html", pg.url.endswith("/help.html"))
        pg.goto(BASE + "#privacy"); pg.wait_for_timeout(600)
        check("#privacy verwijst door naar privacy.html", pg.url.endswith("/privacy.html"), pg.url)
        check("1366: geen console-errors", not errs, "; ".join(errs[:3]))
        ctx.close()

        # ---------- infopagina's volgens de standaard ----------
        EXP = {"help": "Lukt iets niet?", "privacy": "Vragen", "disclaimer": "Wijzigingen"}
        for w in (412, 1366):
            ctx = browser.new_context(viewport={"width": w, "height": 900}); errs = []
            for name, last in EXP.items():
                pg = ctx.new_page(); pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
                pg.goto(BASE + name + ".html"); pg.wait_for_timeout(300)
                wrap = pg.locator("main.wrap")
                first = wrap.locator(":scope > *").first
                h2 = wrap.locator("section > h2").all_inner_texts()
                ok = (first.inner_text().strip() == "← Terug naar DigiVoice" and first.get_attribute("href") == "./"
                      and wrap.locator("header h1").count() == 1 and wrap.locator("header .lead").count() == 1 and h2[-1] == last
                      and wrap.locator(".toc").count() == 0 and not any(re.match(r"^\d", x) for x in h2))
                check(f"{w} {name}.html: back-link, h1+lead, secties (laatste '{last}'), geen inhoudsopgave", ok, h2)
                links = wrap.locator("footer .links a")
                cur = wrap.locator('footer .links a[aria-current="page"]')
                img_ok = pg.evaluate("(() => { const i = document.querySelector('footer .dd img'); return i.complete && i.naturalWidth === 64; })()")
                check(f"{w} {name}.html: footer 3 links + aria-current + logo + DigidaveStore", links.all_inner_texts() == ["Help", "Privacy", "Disclaimer"] and cur.count() == 1
                      and cur.get_attribute("href") == f"{name}.html" and img_ok and wrap.locator("footer a.dd").get_attribute("href") == "https://bruindav.github.io/DigidaveStore/"
                      and "noopener" in wrap.locator("footer a.dd").get_attribute("rel"))
                meta = wrap.locator(".meta").all_inner_texts()
                check(f"{w} {name}.html: 'Laatst bijgewerkt' {'aanwezig' if name != 'help' else 'n.v.t.'}", (meta == ["Laatst bijgewerkt: 9 december 2026"]) if name != "help" else not meta, meta)
                acc = pg.evaluate("getComputedStyle(document.querySelector('h2')).color")
                check(f"{w} {name}.html: koppen in accentkleur", acc in ("rgb(11, 92, 173)", "rgb(125, 179, 240)"), acc)
                check(f"{w} {name}.html: leeskolom ≤ 620 px, geen horizontale scroll", pg.evaluate("document.querySelector('main.wrap').getBoundingClientRect().width <= 621 && document.documentElement.scrollWidth <= innerWidth + 1"))
                if w == 412: pg.screenshot(path=str(OUT / f"fix9-{name}.png"), full_page=True)
                pg.close()
            check(f"{w}: infopagina's zonder console-errors", not errs, "; ".join(errs[:3]))
            ctx.close()
        browser.close()
finally:
    srv.terminate()

failed = [r for r in results if not r[1]]
print(f"\n{len(results) - len(failed)}/{len(results)} geslaagd")
sys.exit(1 if failed else 0)
