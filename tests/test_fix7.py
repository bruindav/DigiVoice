# Versie: fix-9
"""Playwright-tests fix-7: verder opnemen in hetzelfde gesprek na Stop.

Gebruik:  python3 tests/test_fix7.py   (optioneel CHROME=/pad/naar/chrome)
"""
import os, pathlib, re, sys
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
URL = (ROOT / "artifact" / "index.html").as_uri()   # fix-9: route 1 staat bevroren in artifact/
OUT = ROOT / "tests" / "out"; OUT.mkdir(exist_ok=True)
results = []
def check(name, cond, info=""):
    results.append((name, bool(cond))); print(("PASS " if cond else "FAIL ") + name + (f"  [{info}]" if info and not cond else ""))

MOCK = r"""
(() => {
  const H = { p: [], f: [], s: [] };
  const M = window.__mock = { prompts: [], starts: 0 };
  M.emit = (k, v) => H[k].forEach(fn => fn(v));
  const dictation = {
    start() { M.starts++; return new Promise(r => setTimeout(() => { M.emit('s', { state: 'listening' }); r(); }, 30)); },
    stop() { return new Promise(r => setTimeout(() => { M.emit('s', { state: 'idle', reason: 'stopped' }); r(); }, 30)); },
    onPartial(fn) { H.p.push(fn); }, onFinal(fn) { H.f.push(fn); }, onState(fn) { H.s.push(fn); },
  };
  const sample = async (input, o = {}) => { M.prompts.push(String(input)); const t = '## Besproken onderwerpen\n- Punt [00:01]\n\n## Besluiten\nNiet besproken'; o.onText && o.onText({ text: t }); return { text: t }; };
  sample.json = async (input) => { M.prompts.push(String(input)); const ids = [...String(input).matchAll(/^(f\d+):/gm)].map(m => m[1]);
    return { fragmenten: ids.map((id, i) => ({ id, spreker: (i % 2) + 1 })) }; };
  const caps = { dictation, sample, downloads: { async save() {} } };
  window.claude = { use: name => new Promise(r => setTimeout(() => r(caps[name] || null), 50)) };
})();
"""

def launch(p):
    exe = os.environ.get("CHROME") or "/usr/bin/google-chrome"
    try:
        return p.chromium.launch(headless=True, executable_path=exe)
    except Exception:
        return p.chromium.launch(headless=True)

st = lambda pg: pg.evaluate("window.__digivoice.state")
dlg = lambda pg: pg.locator("dialog[open]")
def secs(txt):
    m = re.search(r"(\d+):(\d\d)(?::(\d\d))?", txt); a = [int(x) for x in m.groups() if x is not None]
    return a[0] * 60 + a[1] if len(a) == 2 else a[0] * 3600 + a[1] * 60 + a[2]
def final(pg, t): pg.evaluate("t => window.__mock.emit('f', {text: t})", t)

with sync_playwright() as p:
    browser = launch(p)
    ctx = browser.new_context(viewport={"width": 412, "height": 900}); pg = ctx.new_page(); errs = []
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.add_init_script(MOCK); pg.goto(URL); pg.wait_for_timeout(500)
    check("versie fix-7", "fix-8" in pg.locator("#hdr").inner_text())
    pg.locator(".modecard").nth(1).click()
    pg.get_by_role("button", name="Nieuw gesprek").click()
    pg.locator(".sticky-bottom .check input").check()
    pg.get_by_role("button", name="Start opname").click(); pg.wait_for_timeout(200)

    # knoppen op het opnamescherm: Pauze groot/neutraal, Stop secundair rood omrand, ≥44 px en ≥8 px afstand
    boxes = pg.evaluate("""() => ['notebtn','pausebtn','stopbtn'].map(id => { const r = document.getElementById(id).getBoundingClientRect(); return [r.left, r.right, r.top, r.height, r.width]; })""")
    check("S2: knoppen ≥ 44 px", all(b[3] >= 44 and b[4] >= 44 for b in boxes), boxes)
    gaps = [boxes[1][0] - boxes[0][1], boxes[2][0] - boxes[1][1]]
    check("S2: ≥ 8 px tussen Notitie/Pauze/Stop", all(g >= 8 for g in gaps), gaps)
    check("S2: Pauze is de grote knop, Stop rood omrand met label", "PAUZE" in pg.locator("#pausebtn").inner_text() and pg.locator("#stopbtn").inner_text().strip() == "Stop"
          and pg.evaluate("getComputedStyle(document.getElementById('stopbtn')).borderTopColor") == pg.evaluate("getComputedStyle(document.getElementById('stopbtn')).color"))
    pg.screenshot(path=str(OUT / "fix7-opnemen-412.png"))
    check("geen losse 'null'-tekst in voettekst tijdens opname", "null" not in pg.locator("#ftr").inner_text())
    final(pg, "Eerste deel van het gesprek."); final(pg, "Nog een zin in deel een."); final(pg, "Derde zin.")
    pg.wait_for_timeout(1300)
    pg.get_by_role("button", name="Stop opname").click(); pg.wait_for_timeout(300)
    d1 = secs(pg.locator("#statuspill").inner_text())
    toast_btn = pg.locator("#toasts").get_by_role("button", name="Verder opnemen")
    check("na Stop: toast met 'Verder opnemen'", toast_btn.count() == 1)
    starts = pg.evaluate("window.__mock.starts")
    toast_btn.click(); pg.wait_for_timeout(300)
    check("toast-knop: opname loopt weer (dictation gestart vanuit klik)", pg.evaluate("window.__mock.starts") == starts + 1 and "NEEMT OP" in pg.locator("#hdr").inner_text() and st(pg)["screen"] == "s2")
    check("akkoord niet opnieuw gevraagd, wel hint nieuwe deelnemers", dlg(pg).count() == 0 and "nieuwe deelnemers" in pg.locator("main").inner_text())
    check("timer loopt door (≥ eerdere duur)", secs(pg.locator("#bigtimer").inner_text()) >= d1)
    final(pg, "Tweede deel na per ongeluk stoppen.")
    pg.wait_for_timeout(1300)
    pg.get_by_role("button", name="Stop opname").click(); pg.wait_for_timeout(300)
    d2 = secs(pg.locator("#statuspill").inner_text())
    tl = pg.locator("#tlist").inner_text()
    check("één gesprek, één transcript", st(pg)["convs"] == 1 and tl.index("Eerste deel") < tl.index("Tweede deel"))
    check("naad gemarkeerd: [opname gestopt … – verder opgenomen …]", re.search(r"\[opname gestopt \d\d:\d\d – verder opgenomen \d\d:\d\d\]", tl) is not None, tl[:300])
    check("duur loopt door", d2 > d1, (d1, d2))
    # automatische sprekerschatting na 10 s (toast-venster)
    pg.wait_for_timeout(10300)
    check("na 10 s: AI-bevestiging voor sprekerschatting", dlg(pg).count() == 1 and "Sprekers inschatten" in dlg(pg).inner_text())
    dlg(pg).get_by_role("button", name="Verstuur").click(); pg.wait_for_timeout(300)
    check("sprekers ingeschat", pg.locator(".spkbar .chip.est").count() == 2)
    # spreker 1 handmatig benoemen; fragment 2 handmatig naar spreker 1
    pg.locator(".spkbar .chip").first.click(); pg.fill("#spnew", "Marieke"); dlg(pg).get_by_role("button", name="Koppel nieuwe naam").click()
    pg.locator(".fragtext").nth(1).click(); pg.get_by_role("button", name="Spreker", exact=True).click()
    dlg(pg).get_by_role("button", name=re.compile("^Marieke")).click(); pg.wait_for_timeout(100)
    manual = pg.evaluate("[...document.querySelectorAll('#tlist .frag')].map(f => f.querySelector('.spk') ? f.querySelector('.spk').textContent : '')")
    # verslag maken
    pg.locator("#tab-verslag").click()
    pg.get_by_role("button", name="Maak verslag", exact=True).click(); pg.wait_for_timeout(100)
    if dlg(pg).count(): dlg(pg).get_by_role("button", name="Toch doorgaan").click(); pg.wait_for_timeout(100)
    if dlg(pg).count(): dlg(pg).get_by_role("button", name="Verstuur").click()
    pg.wait_for_timeout(300)
    pr = pg.evaluate("window.__mock.prompts.slice(-1)[0]")
    check("verslag-input bevat naad als gat", "[opname gestopt" in pr and "verder opgenomen" in pr)
    check("verslag gemaakt, niet verouderd", "Besproken onderwerpen" in pg.locator("#repbox").inner_text() and pg.locator("#stalenote").count() == 0)
    # verder opnemen via de knop in de werkruimte
    pg.locator("#contbtn").click(); pg.wait_for_timeout(300)
    check("werkruimte-knop 'Verder opnemen' start opname", "NEEMT OP" in pg.locator("#hdr").inner_text())
    final(pg, "Derde deel met een nieuw punt."); pg.wait_for_timeout(700)
    pg.get_by_role("button", name="Stop opname").click(); pg.wait_for_timeout(300)
    pg.locator("#tab-verslag").click()
    check("verslag gemarkeerd als verouderd met 'Maak opnieuw'", pg.locator("#stalenote").count() == 1 and "Verouderd – het gesprek is aangevuld" in pg.locator("#stalenote").inner_text()
          and pg.locator("#stalenote").get_by_role("button", name="Maak opnieuw").count() == 1)
    check("verslag niet weggegooid", "Besproken onderwerpen" in pg.locator("#repbox").inner_text())
    pg.locator("#tab-export").click()
    check("export toont verouderd-melding", "verouderd" in pg.locator("main").inner_text())
    pg.locator("#tab-transcript").click()
    pg.wait_for_timeout(10300)   # automatische schatting alleen voor nieuwe fragmenten (AI al goedgekeurd)
    pg.wait_for_timeout(300)
    pr = pg.evaluate("window.__mock.prompts.slice(-1)[0]")
    flines = re.findall(r"^f\d+:.*$", pr, re.M)
    check("sprekerschatting alleen voor nieuwe fragmenten, met context", len(flines) == 1 and "Derde deel" in flines[0] and "Eerdere fragmenten met bekende spreker" in pr, flines)
    after = pg.evaluate("[...document.querySelectorAll('#tlist .frag')].map(f => f.querySelector('.spk') ? f.querySelector('.spk').textContent : '')")
    check("handmatige sprekernamen/correcties blijven", after[:len(manual)] == manual and "Marieke" in "".join(after), (manual, after))
    check("2 naden in transcript", pg.locator("#tlist .sysline.gap").count() == 2)
    pg.locator("#tab-verslag").click()
    pg.locator("#stalenote").get_by_role("button", name="Maak opnieuw").click(); pg.wait_for_timeout(200)
    if dlg(pg).count(): dlg(pg).get_by_role("button", name="Toch doorgaan").click(); pg.wait_for_timeout(300)
    check("'Maak opnieuw' maakt nieuw verslag, melding weg", pg.locator("#stalenote").count() == 0 and "Besproken onderwerpen" in pg.locator("#repbox").inner_text())
    # startscherm: knop per gesprek
    pg.get_by_role("button", name="Terug", exact=True).click()
    check("startscherm: 'Verder opnemen' bij gesprek", pg.locator(".convrow .contbtn").count() == 1)
    # geplakt transcript: nieuwe tijden sluiten aan
    pg.get_by_role("button", name="Transcript plakken of uploaden").click()
    pg.locator("main .check input").check()
    pg.fill("#pastetxt", "[10:00] Jan: Geplakte regel.\n[10:30] Petra: Nog een.")
    pg.get_by_role("button", name="Verwerk transcript").click(); pg.wait_for_timeout(300)
    pg.locator("#contbtn").click(); pg.wait_for_timeout(300)
    final(pg, "Live toegevoegd na plakken."); pg.wait_for_timeout(700)
    pg.get_by_role("button", name="Stop opname").click(); pg.wait_for_timeout(300)
    ts = pg.evaluate("[...document.querySelectorAll('#tlist .frag .ts')].map(x => x.textContent)")
    check("na geplakt transcript: verder opnemen, tijden lopen door", len(ts) == 3 and secs(ts[2]) > secs(ts[1]) and "[opname gestopt" in pg.locator("#tlist").inner_text(), ts)
    check("geen console-errors", not errs, "; ".join(errs[:3]))
    ctx.close()

    # demomodus zonder dictation: gesimuleerd verder opnemen
    ctx = browser.new_context(viewport={"width": 412, "height": 900}); pg = ctx.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(URL); pg.wait_for_timeout(1000)
    pg.locator(".modecard").first.click(); pg.locator(".convitem").first.click()
    n0 = pg.locator("#tlist .frag").count()
    pg.locator("#contbtn").click(); pg.wait_for_timeout(4000)
    check("demo: gesimuleerde opname loopt", "NEEMT OP" in pg.locator("#hdr").inner_text() and "Gesimuleerde opname" in pg.locator("main").inner_text())
    pg.get_by_role("button", name="Stop opname").click(); pg.wait_for_timeout(500)
    check("demo: nieuwe fragmenten achteraan + naad", pg.locator("#tlist .frag").count() > n0 and "[opname gestopt" in pg.locator("#tlist").inner_text())
    check("demo: geen fouten", not errs, "; ".join(errs[:3]))
    ctx.close(); browser.close()

failed = [r for r in results if not r[1]]
print(f"\n{len(results) - len(failed)}/{len(results)} geslaagd")
sys.exit(1 if failed else 0)
