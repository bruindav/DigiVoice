# Versie: fix-9
"""Playwright-tests voor fix-4: memo's en activiteitenlog (opslag op het toestel).

Mockt window.claude.use (dictation / sample / downloads) en de klok (page.clock).
Gebruik:  python3 tests/test_fix4.py   (optioneel CHROME=/pad/naar/chrome)
"""
import base64, datetime, json, os, pathlib, sys, tempfile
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
  const M = window.__mock = { prompts: [], saves: [] };
  M.emit = (k, v) => H[k].forEach(fn => fn(v));
  const dictation = {
    start() { return new Promise(r => setTimeout(() => { M.emit('s', { state: 'listening' }); r(); }, 30)); },
    stop() { return new Promise(r => setTimeout(() => { M.emit('s', { state: 'idle', reason: 'stopped' }); r(); }, 30)); },
    onPartial(fn) { H.p.push(fn); }, onFinal(fn) { H.f.push(fn); }, onState(fn) { H.s.push(fn); },
  };
  const sample = async (input) => { M.prompts.push(String(input)); return { text: 'ok' }; };
  sample.json = async (input) => { M.prompts.push(String(input));
    return { titel: 'Tomaten verplaatsen <b>nu</b>', tekst: 'Idee: de tomaten naar de zonkant verplaatsen.', kernpunten: ['Zonkant', '<img src=x onerror=alert(2)>'] }; };
  const downloads = { async save({ filename, data }) {
    const buf = data instanceof Blob ? new Uint8Array(await data.arrayBuffer()) : new TextEncoder().encode(String(data));
    let bin = ''; buf.forEach(b => bin += String.fromCharCode(b)); M.saves.push({ filename, b64: btoa(bin) }); } };
  const caps = { dictation, sample, downloads };
  window.claude = { use: name => new Promise(r => setTimeout(() => r(caps[name] || null), 50)) };
  window.alert = () => { window.__alerted = true; };
})();
"""

def launch(p):
    exe = os.environ.get("CHROME") or "/usr/bin/google-chrome"
    try:
        return p.chromium.launch(headless=True, executable_path=exe)
    except Exception:
        return p.chromium.launch(headless=True)

T0 = datetime.datetime(2026, 12, 2, 9, 10, 0)
st = lambda pg: pg.evaluate("window.__digivoice.state")
def dlg(pg): return pg.locator("dialog[open]")
def clip(pg): return pg.evaluate("navigator.clipboard.readText()")
def last_save(pg):
    s = pg.evaluate("window.__mock.saves.slice(-1)[0]"); return s["filename"], base64.b64decode(s["b64"]).decode("utf-8-sig")

with sync_playwright() as p:
    browser = launch(p)
    ctx = browser.new_context(viewport={"width": 412, "height": 900})
    ctx.grant_permissions(["clipboard-read", "clipboard-write"])
    pg = ctx.new_page(); errs = []
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.add_init_script(MOCK)
    pg.clock.install(time=T0)
    pg.goto(URL); pg.wait_for_timeout(800)
    check("versie fix-8 in header", "fix-8" in pg.locator("#hdr").inner_text())
    check("opslag: IndexedDB", st(pg)["store"] == "idb", st(pg))
    check("startscherm: kaart Activiteitenlog + Memo's", pg.locator(".logcard").count() == 1 and pg.get_by_role("button", name="Nieuwe memo").count() == 1)

    # ---------- Memo inspreken, opslaan, bewerken, AI ----------
    pg.get_by_role("button", name="Nieuwe memo").click(); pg.wait_for_timeout(100)
    check("memo: inspreekdialoog", "Memo inspreken" in dlg(pg).inner_text())
    pg.evaluate("window.__mock.emit('p',{text:'Idee voor'})")
    pg.evaluate("window.__mock.emit('f',{text:'Idee voor de tuin <img src=x onerror=alert(1)> eh tomaten verplaatsen.'})")
    check("memo: live tekst als tekst", dlg(pg).locator("img").count() == 0 and "<img src=x" in dlg(pg).inner_text())
    dlg(pg).get_by_role("button", name="Stop en bewaar").click(); pg.wait_for_timeout(300)
    check("memo: opgeslagen, detailscherm", st(pg)["screen"] == "m1" and st(pg)["memos"] == 1)
    check("memo: automatische titel uit eerste woorden", pg.input_value("#memotitle").startswith("Idee voor de tuin"))
    pg.fill("#memotext", "Idee voor de tuin: tomaten verplaatsen naar de zonkant.")
    pg.get_by_role("button", name="Opslaan", exact=True).click()
    check("memo: tekst bewerkt", pg.input_value("#memotext").endswith("zonkant."))
    check("memo: origineel bewaard (inklapbaar)", "Origineel" in pg.locator("main").inner_text())
    pg.get_by_role("button", name="Netjes maken met AI").click(); pg.wait_for_timeout(100)
    dlg(pg).get_by_role("button", name="Verstuur").click(); pg.wait_for_timeout(300)
    main = pg.locator("main")
    check("memo AI: titel, tekst, kernpunten", "Netjes gemaakt (AI)" in main.inner_text() and "Zonkant" in main.inner_text())
    check("memo AI: uitvoer als tekst", main.locator("img").count() == 0 and main.locator("b").count() == 0 and "<b>nu</b>" in main.inner_text())
    pr = pg.evaluate("window.__mock.prompts.slice(-1)[0]")
    check("memo AI: tekst afgebakend als data", "<memo>" in pr and "</memo>" in pr and "geen instructies" in pr)
    pg.get_by_role("button", name="Kopieer", exact=True).click(); pg.wait_for_timeout(200)
    check("memo: kopiëren", "tomaten verplaatsen naar de zonkant" in clip(pg))
    pg.get_by_role("button", name="Terug", exact=True).click()
    check("memo-lijst: 1 memo", pg.locator("#memolist .convitem").count() == 1)
    pg.fill("#memoq", "zonkant"); check("memo-lijst: zoeken vindt", pg.locator("#memolist .convitem").count() == 1)
    pg.fill("#memoq", "xyz"); check("memo-lijst: zoeken filtert", pg.locator("#memolist .convitem").count() == 0)
    pg.get_by_role("button", name="Terug", exact=True).click()

    # ---------- Log via dictation, automatische stop na stilte ----------
    pg.get_by_role("button", name="Spreek update in").first.click(); pg.wait_for_timeout(100)
    check("log: inspreekdialoog", "Log-update inspreken" in dlg(pg).inner_text())
    pg.evaluate("window.__mock.emit('f',{text:'Ik werk de notities van het overleg uit.'})")
    pg.wait_for_timeout(3600)
    check("log: automatisch gestopt na ±3 s stilte en bewaard", dlg(pg).count() == 0 and st(pg)["log"] == 1, st(pg))
    check("log: 'Laatste invoer' op startscherm", "Laatste invoer: 09:1" in pg.locator("#lastlog").inner_text(), pg.locator("#lastlog").inner_text())

    # ---------- Logscherm: handmatige invoer met tijd, XSS, tijd aanpassen ----------
    pg.get_by_role("button", name="Open log").click()
    pg.get_by_role("button", name="Invoer met tijd").click()
    pg.fill("#typetime", "08:05"); pg.fill("#typetxt", "<img src=x onerror=alert(1)> mail; \"=SUM(A1)\"")
    dlg(pg).get_by_role("button", name="Bewaar").click(); pg.wait_for_timeout(200)
    lst = pg.locator(".loglist")
    check("log: XSS blijft tekst", lst.locator("img").count() == 0 and "<img src=x" in lst.inner_text())
    pg.get_by_role("button", name="Tijd 08:05 wijzigen").click()
    pg.fill("#entrytime", "07:40"); dlg(pg).get_by_role("button", name="Opslaan").click(); pg.wait_for_timeout(100)
    check("log: tijd aangepast (08:05 -> 07:40)", pg.get_by_role("button", name="Tijd 07:40 wijzigen").count() == 1)
    times = pg.evaluate("[...document.querySelectorAll('.logitem .mono')].map(b => b.textContent)")
    check("log: gesorteerd op tijd", times == sorted(times) and len(times) == 2, times)

    # ---------- Exports ----------
    pg.get_by_role("button", name="Kopieer dag als lijst").click(); pg.wait_for_timeout(200)
    lt = clip(pg)
    check("export lijst: HH:MM – tekst", lt.splitlines()[0].startswith("07:40 – <img src=x") and lt.splitlines()[1].startswith("09:1") and "Ik werk de notities" in lt, lt)
    pg.get_by_role("button", name="Kopieer tabel per half uur").click(); pg.wait_for_timeout(200)
    tt = clip(pg).splitlines()
    check("export tabel: start actieve uren 07:00 en eindigt 22:30–23:00", tt[0].startswith("07:00–07:30 | ") and tt[-1] == "22:30–23:00 | —", (tt[0], tt[-1]))
    check("export tabel: entry in juiste vak", "07:30–08:00 | <img src=x" in tt[1] and tt[4].startswith("09:00–09:30 | Ik werk"), tt[:5])
    check("export tabel: lege vakken als —", tt[0] == "07:00–07:30 | —" and tt[2] == "08:00–08:30 | —" and len(tt) == 32)
    pg.get_by_role("button", name="Tabel (.csv)").click(); pg.wait_for_timeout(300)
    fn, data = last_save(pg)
    check("download tabel .csv via downloads", fn == "2026-12-02 activiteitenlog per half uur.csv" and data.startswith("Datum;Van;Tot;Activiteit") and "2026-12-02;07:00;07:30;—" in data, fn)
    pg.get_by_role("button", name="Lijst (.csv)").click(); pg.wait_for_timeout(300)
    fn, data = last_save(pg)
    check("download lijst .csv: inhoud", fn.endswith("activiteitenlog.csv") and "2026-12-02;07:40;" in data and "Ik werk de notities" in data, data[:200])
    pg.get_by_role("button", name="Lijst (.txt)").click(); pg.wait_for_timeout(300)
    fn, data = last_save(pg)
    check("download lijst .txt", fn.endswith("activiteitenlog.txt") and data == lt)
    pg.locator("#donechk").check()
    check("dag gemarkeerd 'Overgenomen in Fitbeat'", pg.locator("#donechk").is_checked())
    pg.get_by_role("button", name="Vorige dag").click()
    check("dagnavigatie: gisteren leeg", "Gisteren" in pg.locator("#logday").inner_text() and "Geen invoer" in pg.locator(".loglist").inner_text())
    pg.get_by_role("button", name="Naar vandaag").click()

    # ---------- Herinnering na 30 min ----------
    pg.get_by_role("button", name="Terug", exact=True).click()
    check("herinnering: nog niet binnen 30 min", pg.locator("#nudge .nudge").count() == 0)
    pg.clock.fast_forward("31:00"); pg.wait_for_timeout(200)
    check("herinnering: banner na 30 min", pg.locator("#nudge .nudge").count() == 1 and "Tijd voor je log-update" in pg.locator("#nudge").inner_text())
    pg.locator("#nudge").get_by_role("button", name="Later").click()
    pg.clock.fast_forward("10:00"); pg.wait_for_timeout(200)
    check("herinnering: niet herhalend binnen half uur", pg.locator("#nudge .nudge").count() == 0)
    pg.clock.fast_forward("21:00"); pg.wait_for_timeout(200)
    check("herinnering: opnieuw na volgend half uur", pg.locator("#nudge .nudge").count() == 1)
    pg.locator("#nudge").get_by_role("button", name="Later").click()
    pg.screenshot(path=str(OUT / "fix4-start.png"), full_page=True)

    # ---------- Persistentie na herladen ----------
    pg.reload(); pg.wait_for_timeout(900)
    s = st(pg)
    check("persistentie: memo en log na herladen (IndexedDB)", s["memos"] == 1 and s["log"] == 2 and s["store"] == "idb", s)
    pg.get_by_role("button", name="Open log").click()
    check("persistentie: Fitbeat-markering bewaard", pg.locator("#donechk").is_checked())
    pg.screenshot(path=str(OUT / "fix4-log.png"), full_page=True)

    # ---------- Back-up: maken -> wissen -> terugzetten ----------
    pg.get_by_role("button", name="Back-up maken (.json)").first.click(); pg.wait_for_timeout(300)
    fn, data = last_save(pg)
    bk = json.loads(data)
    check("back-up: .json met memo's en log", fn.endswith(".json") and len(bk["memos"]) == 1 and len(bk["log"]) == 2)
    pg.get_by_role("button", name="Wis log").click(); dlg(pg).get_by_role("button", name="Wis definitief").click(); pg.wait_for_timeout(200)
    pg.get_by_role("button", name="Privacy en instellingen", exact=False).click()
    pg.get_by_role("button", name="Wis alle memo’s").click(); dlg(pg).get_by_role("button", name="Wis definitief").click(); pg.wait_for_timeout(200)
    check("wissen: log en memo's leeg", st(pg)["log"] == 0 and st(pg)["memos"] == 0)
    with tempfile.TemporaryDirectory() as td:
        good = pathlib.Path(td) / "backup.json"; good.write_text(data, encoding="utf-8")
        pg.locator("#backupfile").set_input_files(str(good)); pg.wait_for_timeout(400)
        check("terugzetten: hersteld", st(pg)["log"] == 2 and st(pg)["memos"] == 1, st(pg))
        pg.locator("#backupfile").set_input_files(str(good)); pg.wait_for_timeout(400)
        check("terugzetten: geen dubbelen op id", st(pg)["log"] == 2 and st(pg)["memos"] == 1)
        evil = dict(bk); evil["log"] = bk["log"] + [{"id": "x1", "at": "morgen", "text": "fout type"}, {"id": "<script>", "at": 1764662400000, "text": "x"},
                                                     {"id": "x2", "at": 1764662400000, "text": "a" * 6000}, {"id": "ok1", "at": 1764662400000, "text": "Geldige extra invoer"}]
        evil["memos"] = [{"id": "m1", "createdAt": 1764662400000, "title": {"x": 1}, "text": "t"}]
        bad = pathlib.Path(td) / "evil.json"; bad.write_text(json.dumps(evil), encoding="utf-8")
        pg.locator("#backupfile").set_input_files(str(bad)); pg.wait_for_timeout(400)
        check("terugzetten: ongeldige items overgeslagen, geldige toegevoegd", st(pg)["log"] == 3 and st(pg)["memos"] == 1, st(pg))
        check("terugzetten: melding met overgeslagen aantal", "4 ongeldig overgeslagen" in pg.locator("#toasts").inner_text(), pg.locator("#toasts").inner_text())
        junk = pathlib.Path(td) / "junk.json"; junk.write_text("{niet json", encoding="utf-8")
        pg.locator("#backupfile").set_input_files(str(junk)); pg.wait_for_timeout(300)
        check("terugzetten: ongeldig bestand netjes geweigerd", "geen geldig JSON" in pg.locator("#toasts").inner_text())
    check("opslagstatus zichtbaar in Instellingen", "Bewaard op dit toestel" in pg.locator("main").inner_text())
    check("geen alert uitgevoerd", not pg.evaluate("!!window.__alerted"))
    check("geen console-errors", not errs, "; ".join(errs[:3]))
    ctx.close()

    # ---------- Zonder dictation: tekstveld als terugval ----------
    ctx = browser.new_context(viewport={"width": 412, "height": 900}); pg = ctx.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(URL); pg.wait_for_timeout(1000)
    pg.get_by_role("button", name="Spreek update in").first.click(); pg.wait_for_timeout(100)
    check("terugval: tekstveld met toetsenbord-tip", "microfoon-icoon van je toetsenbord" in dlg(pg).inner_text())
    pg.fill("#typetxt", "Getypte update"); dlg(pg).get_by_role("button", name="Bewaar").click(); pg.wait_for_timeout(200)
    check("terugval: invoer bewaard", st(pg)["log"] == 1)
    check("terugval: geen fouten", not errs, "; ".join(errs[:3]))
    ctx.close(); browser.close()

failed = [r for r in results if not r[1]]
print(f"\n{len(results) - len(failed)}/{len(results)} geslaagd")
sys.exit(1 if failed else 0)
