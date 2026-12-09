# Versie: fix-9
"""Headless Playwright-test voor DigiVoice (route 1, index.html).

Mockt window.claude.use (dictation / sample / downloads) en test:
laden zonder console-errors (360 en 1366 px), demo, verslag (gemockte sample),
pseudonimiseren, Word-export (geldige .docx), onderbreking + hervatten,
XSS-poging als tekst, sprekerschatting na Stop en wissen.

Gebruik:  python3 tests/test_digivoice.py   (optioneel CHROME=/pad/naar/chrome)
"""
import base64, io, os, pathlib, sys, zipfile

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
URL = (ROOT / "artifact" / "index.html").as_uri()   # fix-9: route 1 staat bevroren in artifact/
OUT = ROOT / "tests" / "out"
OUT.mkdir(exist_ok=True)

MOCK = r"""
(() => {
  const H = { p: [], f: [], s: [] };
  const M = window.__mock = { prompts: [], saves: [], startCalls: 0, stopCalls: 0, failNextStart: null };
  M.emit = (k, v) => H[k].forEach(fn => fn(v));
  const dictation = {
    start() { M.startCalls++; if (M.failNextStart) { const c = M.failNextStart; M.failNextStart = null; return Promise.reject({ code: c }); }
      return new Promise(r => setTimeout(() => { M.emit('s', { state: 'listening' }); r(); }, 30)); },
    stop() { M.stopCalls++; return new Promise(r => setTimeout(() => { M.emit('s', { state: 'idle', reason: 'stopped' }); r(); }, 30)); },
    onPartial(fn) { H.p.push(fn); }, onFinal(fn) { H.f.push(fn); }, onState(fn) { H.s.push(fn); },
  };
  M.report = "## Besproken onderwerpen\n- Planning: release schuift [01:41]\n\n## Besluiten\n1. Release 3.2 naar januari [02:14]\n\n## Actiepunten\n| Wie | Wat | Wanneer | Tijd |\n|---|---|---|---|\n| Deelnemer A | Planning rondsturen | vóór vrijdag | [02:14] |\n| Spreker 3 | Migratie | dinsdag | [03:03] |\n\n## Open punten\n- Certificaten [onzeker: wie pakt dit op] [03:30]\n- Onderbreking: [onderbreking 10:03–10:05 – niet opgenomen]\n\n## Volgende vergadering\nOver twee weken. <img src=x onerror=alert(1)> **vet**";
  const sample = async (input, opts = {}) => {
    M.prompts.push(typeof input === 'string' ? input : JSON.stringify(input));
    const txt = typeof input === 'string' ? M.report : 'Petra past de planning aan [02:14]. Deelnemer A stuurt hem rond.';
    if (opts.onText) { for (let i = 40; i < txt.length; i += 60) opts.onText({ text: txt.slice(0, i) }); }
    return { text: txt, truncated: false };
  };
  sample.json = async (input) => {
    M.prompts.push(String(input));
    const ids = [...String(input).matchAll(/^(f\d+):/gm)].map(m => m[1]);
    return { fragmenten: ids.map((id, i) => ({ id, spreker: (i % 2) + 1, twijfel: false })) };
  };
  const downloads = { async save({ filename, data }) {
    const buf = data instanceof Blob ? new Uint8Array(await data.arrayBuffer()) : new TextEncoder().encode(String(data));
    let bin = ''; buf.forEach(b => bin += String.fromCharCode(b));
    M.saves.push({ filename, b64: btoa(bin) });
  } };
  const caps = { dictation, sample, downloads };
  window.claude = { use: name => new Promise(r => setTimeout(() => r(caps[name] || null), 50)) };
  window.alert = () => { window.__alerted = true; };
})();
"""

results = []
def check(name, cond, info=""):
    results.append((name, bool(cond), info))
    print(("PASS " if cond else "FAIL ") + name + (f"  [{info}]" if info and not cond else ""))

def launch(p):
    exe = os.environ.get("CHROME")
    kw = {"headless": True}
    if exe:
        kw["executable_path"] = exe
    try:
        return p.chromium.launch(**kw)
    except Exception:
        return p.chromium.launch(headless=True, executable_path="/usr/bin/google-chrome")

def new_page(browser, w, h, mock=True):
    ctx = browser.new_context(viewport={"width": w, "height": h})
    page = ctx.new_page()
    errors = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    if mock:
        page.add_init_script(MOCK)
    page.goto(URL)
    page.wait_for_timeout(300)
    return page, errors

def click_text(page, text, role="button"):
    page.get_by_role(role, name=text, exact=True).first.click()

def no_hscroll(page):
    return page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")

with sync_playwright() as p:
    browser = launch(p)

    # ---------- 1. Laden 360 px, demo, verslag, export ----------
    page, errs = new_page(browser, 360, 780)
    check("360: header toont versie", "fix-8" in page.locator("#hdr").inner_text())
    check("360: geen horizontale scroll (start)", no_hscroll(page))
    page.locator(".modecard").first.click()   # Demo
    page.wait_for_timeout(100)
    check("demo: 4 gesprekken", page.locator(".convitem").count() == 4)
    check("demo: DEMO-label in header", "DEMO" in page.locator("#hdr").inner_text())
    page.screenshot(path=str(OUT / "360-start-demo.png"), full_page=True)
    page.locator(".convitem").first.click()
    page.wait_for_timeout(100)
    check("demo: werkruimte transcript", page.locator(".frag").count() > 10)
    check("demo: onderbreking zichtbaar", "onderbreking" in page.locator("#tlist").inner_text())
    check("demo: schatting gemarkeerd (~)", page.locator(".spk.est").count() > 0)
    check("360: geen horizontale scroll (transcript)", no_hscroll(page))
    page.screenshot(path=str(OUT / "360-transcript.png"), full_page=False)
    # zoeken
    page.fill("#tsearch", "release")
    page.wait_for_timeout(100)
    check("zoeken: treffers gemarkeerd", page.locator("mark.hit").count() >= 2, page.locator("#hitcount").inner_text())
    page.fill("#tsearch", "")
    # verslag
    page.locator("#tab-verslag").click()
    page.get_by_role("button", name="Maak verslag", exact=True).click()
    page.wait_for_timeout(100)
    dlg = page.locator("dialog[open]")
    check("verslag: melding onbenoemde sprekers", "onbenoemde sprekers" in dlg.inner_text())
    dlg.get_by_role("button", name="Toch doorgaan").click()
    page.wait_for_timeout(100)
    dlg = page.locator("dialog[open]")
    check("verslag: AI-bevestiging 'Dit gaat naar Claude'", "Dit gaat naar Claude" in dlg.inner_text())
    dlg.get_by_role("button", name="Verstuur").click()
    page.wait_for_timeout(500)
    rep = page.locator("#repbox")
    rtext = rep.inner_text()
    check("verslag: kop met toestemmingsregel", "Toestemming opname: iedereen mondeling akkoord" in rtext)
    check("verslag: onderbreking in kop", "Opname onderbroken: 1 keer" in rtext)
    check("verslag: actietabel", rep.locator("table").count() == 1)
    check("verslag: namen lokaal teruggezet (Deelnemer A -> Petra Vos)", "Petra Vos" in rep.locator("table").inner_text())
    check("verslag: [onzeker] gemarkeerd", rep.locator(".unsure").count() >= 1)
    check("verslag: tijdsmarkering klikbaar", rep.locator("button.ts").count() >= 3)
    check("XSS in AI-antwoord als tekst", rep.locator("img").count() == 0 and "<img src=x" in rtext)
    prompts = page.evaluate("window.__mock.prompts")
    pr = prompts[-1]
    check("prompt: transcript afgebakend", "<transcript>" in pr and "</transcript>" in pr)
    check("prompt: pseudonimiseren (geen 'Petra'/'Ahmed')", "Petra" not in pr and "Ahmed" not in pr and "Deelnemer A" in pr, pr[:200])
    check("prompt: onderbreking en aanvulling mee", "[onderbreking" in pr and "Aanvulling gebruiker" in pr)
    # rollenweergave
    page.get_by_role("button", name="Rollen", exact=True).first.click()
    check("rollen-weergave toont Deelnemer A", "Deelnemer A" in page.locator("#repbox table").inner_text())
    page.get_by_role("button", name="Namen", exact=True).first.click()
    # sprong naar transcript
    page.locator("#repbox button.ts").first.click()
    page.wait_for_timeout(300)
    check("tijdsmarkering springt naar transcript", page.locator(".frag.flash").count() == 1)
    # export
    page.locator("#tab-export").click()
    page.get_by_role("button", name="Download Word (.docx)").click()
    page.wait_for_timeout(500)
    saves = page.evaluate("window.__mock.saves")
    check("export: Word via downloads.save", len(saves) == 1 and saves[0]["filename"].endswith("– verslag.docx"), str([s["filename"] for s in saves]))
    if saves:
        raw = base64.b64decode(saves[0]["b64"])
        (OUT / "verslag.docx").write_bytes(raw)
        ok_zip = zipfile.ZipFile(io.BytesIO(raw)).testzip() is None
        check("docx: geldige zip", ok_zip)
        try:
            import docx
            d = docx.Document(io.BytesIO(raw))
            styles = [pp.style.name for pp in d.paragraphs]
            check("docx: opent met python-docx, kopstijlen", "Title" in styles and "Heading 1" in styles, str(set(styles)))
            check("docx: actiepunten als tabel", len(d.tables) == 1 and d.tables[0].cell(0, 0).text == "Wie")
            check("docx: XSS als letterlijke tekst", any("<img src=x" in pp.text for pp in d.paragraphs))
        except ImportError:
            check("docx: python-docx niet aanwezig (overgeslagen)", True)
        import shutil, subprocess, tempfile
        if shutil.which("soffice"):
            with tempfile.TemporaryDirectory() as td:
                src = pathlib.Path(td) / "v.docx"; src.write_bytes(raw)
                subprocess.run(["soffice", "--headless", "--convert-to", "txt:Text", "--outdir", td, str(src)], capture_output=True, timeout=120)
                outp = pathlib.Path(td) / "v.txt"
                check("docx: opent in LibreOffice", outp.exists() and "Actiepunten" in outp.read_text(errors="ignore"))
    check("export: badge geëxporteerd", "Geëxporteerd" in page.locator("main").inner_text())
    page.get_by_role("button", name="Download transcript (.txt)").click()
    page.wait_for_timeout(300)
    saves = page.evaluate("window.__mock.saves")
    txt = base64.b64decode(saves[-1]["b64"]).decode("utf-8") if saves else ""
    check("export: transcript .txt met toestemming en namen", "Toestemming opname" in txt and "Petra Vos:" in txt)
    page.get_by_role("button", name="Download verslag (.md)").click()
    page.wait_for_timeout(300)
    check("export: .md", page.evaluate("window.__mock.saves.length") == 3)
    # Vragen
    page.locator("#tab-vragen").click()
    page.fill("#askinp", "Wat doet Petra?")
    page.get_by_role("button", name="Vraag", exact=True).click()
    page.wait_for_timeout(400)
    chat = page.locator("#chatbox").inner_text()
    check("vragen: antwoord met namen terug", "Petra Vos stuurt" in chat, chat)
    lastp = page.evaluate("window.__mock.prompts.slice(-1)[0]")
    check("vragen: vraag gepseudonimiseerd", "Petra" not in lastp)
    check("360: geen console-errors (demo/verslag/export)", not errs, "; ".join(errs[:3]))

    # ---------- 2. Opnemen, onderbreking, hervatten, stop, sprekers ----------
    page.get_by_role("button", name="Terug").click()
    page.get_by_role("button", name="Nieuw gesprek").click()
    page.wait_for_timeout(100)
    start = page.get_by_role("button", name="Start opname")
    check("S1: Start uit zonder akkoord", start.is_disabled())
    check("S1: type vooringevuld Vergadering", page.locator('.tile[aria-checked="true"]').inner_text().strip().endswith("Vergadering"))
    check("S1: AI-tools herinnering", "opdrachtgever" in page.locator("main").inner_text())
    page.locator(".sticky-bottom .check input").check()
    start.click()
    page.wait_for_timeout(200)
    check("S2: status NEEMT OP", "NEEMT OP" in page.locator("#hdr").inner_text())
    check("S2: versie niet in header op 360 px", "fix-8" not in page.locator("#hdr").inner_text() and "fix-8" in page.locator("#ftr").inner_text())
    page.evaluate("window.__mock.emit('p',{text:'We gaan'})")
    page.evaluate("window.__mock.emit('f',{text:'We gaan de release bespreken.'})")
    page.evaluate("window.__mock.emit('f',{text:'<img src=x onerror=alert(1)> test'})")
    page.evaluate("window.__mock.emit('p',{text:'en dan de kosten'})")
    page.get_by_role("button", name="Besluit").click()
    live = page.locator("#live").inner_text()
    check("S2: live tekst + markering", "release bespreken" in live and "Besluit]" in live)
    check("S2: XSS in live transcript als tekst", page.locator("#live img").count() == 0 and "<img src=x" in live)
    page.screenshot(path=str(OUT / "360-opnemen.png"))
    # onderbreking door verborgen pagina (dictation idle/hidden)
    page.evaluate("window.__mock.emit('s',{state:'idle',reason:'hidden'})")
    page.wait_for_timeout(100)
    check("onderbreking: status ONDERBROKEN", "ONDERBROKEN" in page.locator("#hdr").inner_text())
    check("onderbreking: Hervat-knop + uitleg", page.locator(".intr-panel").count() == 1)
    check("onderbreking: partial bewaard als mogelijk onvolledig", "mogelijk onvolledig" in page.locator("#live").inner_text())
    page.screenshot(path=str(OUT / "360-onderbroken.png"))
    # automatisch hervatten bij terugkeer (visibilitychange)
    page.evaluate("""() => { Object.defineProperty(document, 'hidden', {configurable:true, get:()=>false});
        document.dispatchEvent(new Event('visibilitychange')); }""")
    page.wait_for_timeout(200)
    check("hervatten: automatisch na terugkeer", "NEEMT OP" in page.locator("#hdr").inner_text())
    livetxt = page.locator("#live").inner_text()
    check("hervatten: gat in transcript gemarkeerd", "[onderbreking" in livetxt and "niet opgenomen]" in livetxt)
    # tweede onderbreking: handmatig hervatten met knop
    page.evaluate("window.__mock.emit('s',{state:'idle',reason:'viewer_stopped'})")
    page.wait_for_timeout(100)
    page.get_by_role("button", name="Hervat opname").first.click()
    page.wait_for_timeout(200)
    check("hervatten: via knop", "NEEMT OP" in page.locator("#hdr").inner_text())
    page.evaluate("window.__mock.emit('f',{text:'Na de onderbreking gaan we verder.'})")
    # pauze
    page.wait_for_timeout(700)   # dubbel-tik-beveiliging (600 ms)
    page.get_by_role("button", name="Pauze").click()
    page.wait_for_timeout(700)
    check("pauze: status GEPAUZEERD", "GEPAUZEERD" in page.locator("#hdr").inner_text())
    page.get_by_role("button", name="Hervat opname").first.click()
    page.wait_for_timeout(700)
    check("pauze: hervat", "NEEMT OP" in page.locator("#hdr").inner_text())
    page.get_by_role("button", name="Stop opname").click()
    page.wait_for_timeout(300)
    check("stop: toast 'Verder opnemen' zichtbaar", "Verder opnemen" in page.locator("#toasts").inner_text())
    page.wait_for_timeout(10300)   # fix-7: automatische sprekerschatting wacht de 10 s van de toast af
    dlg = page.locator("dialog[open]")
    check("stop: automatische sprekerschatting vraagt eerst AI-bevestiging", dlg.count() == 1 and "Sprekers inschatten" in dlg.inner_text())
    dlg.get_by_role("button", name="Verstuur").click()
    page.wait_for_timeout(400)
    check("stop: status GESTOPT", "GESTOPT" in page.locator("#hdr").inner_text())
    check("sprekers ingeschat (Spreker 1/2, schatting)", page.locator(".spkbar .chip.est").count() == 2)
    check("transcript: XSS als tekst", page.locator("#tlist img").count() == 0 and "<img src=x" in page.locator("#tlist").inner_text())
    check("transcript: 2 onderbrekingsregels", page.locator("#tlist .sysline.gap").count() == 2)
    # spreker benoemen
    page.locator(".spkbar .chip").first.click()
    page.fill("#spnew", "Marieke")
    page.get_by_role("button", name="Koppel nieuwe naam").click()
    check("spreker benoemd in transcript", "Marieke" in page.locator("#tlist").inner_text())
    # fragment bewerken
    page.locator(".fragtext").first.click()
    page.get_by_role("button", name="Bewerk / splits").click()
    page.fill("#fedit", "We gaan de release vandaag bespreken.")
    page.get_by_role("button", name="Opslaan", exact=True).click()
    check("fragment bewerkt + kenmerk", "bewerkt" in page.locator("#tlist").inner_text())
    check("geen alert uitgevoerd", not page.evaluate("!!window.__alerted"))

    # ---------- 3. Plakken met XSS ----------
    page.get_by_role("button", name="Terug").click()
    page.get_by_role("button", name="Transcript plakken of uploaden").click()
    page.locator("main .check input").check()
    page.fill("#pastetxt", "[00:05] Jan: <img src=x onerror=alert(1)> hallo\n[00:09] Petra: <script>alert(2)</script> akkoord")
    page.get_by_role("button", name="Verwerk transcript").click()
    page.wait_for_timeout(200)
    tl = page.locator("#tlist")
    check("plakken: sprekers herkend", "Jan" in tl.inner_text() and "Petra" in tl.inner_text())
    check("plakken: XSS als tekst", tl.locator("img").count() == 0 and tl.locator("script").count() == 0 and "<img src=x" in tl.inner_text())

    # ---------- 4. Wissen ----------
    page.get_by_role("button", name="Privacy en instellingen", exact=False).click()
    page.get_by_role("button", name="Wis alles").click()
    dlg = page.locator("dialog[open]")
    check("wissen: eigen bevestigingsdialoog", "Alles wissen?" in dlg.inner_text())
    dlg.get_by_role("button", name="Wis definitief").click()
    page.wait_for_timeout(200)
    check("wissen: alles weg", page.evaluate("window.__digivoice.state.convs") == 0 and "Nog geen gesprekken" in page.locator("main").inner_text())
    check("360: geen console-errors (hele flow)", not errs, "; ".join(errs[:3]))
    page.context.close()

    # ---------- 5. Laptop 1366 px ----------
    page, errs = new_page(browser, 1366, 800)
    page.locator(".modecard").first.click()
    page.locator(".convitem").nth(3).click()   # Engelstalig
    page.wait_for_timeout(100)
    left = page.locator(".ws-left").bounding_box(); right = page.locator(".ws-right").bounding_box()
    check("1366: transcript en verslag naast elkaar", left and right and right["x"] > left["x"] + 300)
    check("1366: versie in header", "fix-8" in page.locator("#hdr").inner_text())
    page.get_by_role("button", name="Maak verslag", exact=True).click()
    page.wait_for_timeout(100)
    page.locator("dialog[open]").get_by_role("button", name="Toch doorgaan").click()
    page.wait_for_timeout(100)
    page.locator("dialog[open]").get_by_role("button", name="Verstuur").click()
    page.wait_for_timeout(400)
    pr = page.evaluate("window.__mock.prompts.slice(-1)[0]")
    check("EN: verslag in het Engels gevraagd", "in het Engels" in pr and "Follow-up" in pr and "Agreements" in pr)
    check("EN: knop Vertaal naar Nederlands", page.get_by_role("button", name="Vertaal naar Nederlands").count() == 1)
    page.get_by_role("button", name="Vertaal naar Nederlands").click()
    page.wait_for_timeout(400)
    check("EN: tabbladen Origineel/Nederlands", page.get_by_role("button", name="Origineel").count() >= 1)
    page.screenshot(path=str(OUT / "1366-werkruimte.png"))
    # Kopieer voor Confluence (ClipboardItem met text/html)
    page.context.grant_permissions(["clipboard-read", "clipboard-write"])
    page.locator("#tab-export").click()
    page.get_by_role("button", name="Kopieer voor Confluence").click()
    page.wait_for_timeout(300)
    html = page.evaluate("""async () => { try { const it = (await navigator.clipboard.read())[0]; return await (await it.getType('text/html')).text(); } catch (e) { return 'ERR ' + e; } }""")
    check("Confluence: opgemaakte HTML op klembord (h1/h2/table)", "<h1>" in html and "<h2>" in html and "<table>" in html, html[:120])
    check("Confluence: HTML geëscapet", "<img" not in html and "&lt;img" in html)
    # Donker thema leesbaar
    page.evaluate("document.documentElement.setAttribute('data-theme','dark')")
    page.wait_for_timeout(100)
    bg = page.evaluate("getComputedStyle(document.body).backgroundColor")
    check("donker thema actief", bg in ("rgb(18, 20, 23)",), bg)
    page.screenshot(path=str(OUT / "1366-donker.png"))
    check("1366: geen console-errors", not errs, "; ".join(errs[:3]))
    page.context.close()

    # ---------- 6. Zonder Claude (null-capabilities) ----------
    page, errs = new_page(browser, 360, 780, mock=False)
    page.wait_for_timeout(900)
    page.locator(".modecard").nth(1).click()   # Schoon
    check("zonder Claude: melding live opnemen niet beschikbaar", "niet beschikbaar" in page.locator("main").inner_text())
    page.get_by_role("button", name="Nieuw gesprek").click()
    page.locator(".sticky-bottom .check input").check()
    page.get_by_role("button", name="Start opname").click()
    page.wait_for_timeout(200)
    check("zonder Claude: terugval S5", "Geen live opname" in page.locator("main").inner_text())
    # demo-simulator
    page.wait_for_timeout(700)   # dubbel-tik-beveiliging
    page.get_by_role("button", name="Terug").click()
    page.locator(".modecard").first.click()
    page.get_by_role("button", name="Nieuw gesprek").click()
    page.locator(".sticky-bottom .check input").check()
    page.get_by_role("button", name="Start opname").click()
    page.wait_for_timeout(2500)
    check("demo zonder microfoon: gesimuleerde opname levert tekst", page.locator("#live .ln").count() >= 1)
    check("zonder Claude: geen console-errors", not errs, "; ".join(errs[:3]))
    page.context.close()
    browser.close()

failed = [r for r in results if not r[1]]
print(f"\n{len(results) - len(failed)}/{len(results)} geslaagd")
sys.exit(1 if failed else 0)
