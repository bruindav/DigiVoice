# Versie: fix-14
"""Playwright-tests fix-13: uitschrijven houdt de opname bij (wachtrij ≤ 1), één statusregel in minuten,
wake lock bij Start, speler toont de duur, technische details.

Nepklok (page.clock) + nep-AudioWorklet (toonblokken op de nepklok) + gemockte Whisper-worker die
realistisch 0,55 s rekent per 1 s audio (zoals de A54 met WebGPU: ~1,8× realtime).
Kosten > 30 s audio = twee Whisper-passes (zoals echt), zodat te lange vensters zichtbaar duurder zijn.

Gebruik:  python3 tests/test_fix13.py   (optioneel CHROME=/pad/naar/chrome)
"""
import json, os, pathlib, re, socket, subprocess, sys, time, urllib.request
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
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

INIT = r"""
(() => {
  try { sessionStorage.setItem('dv-coi', '1'); } catch (e) {}
  localStorage.setItem('digivoice.spraakmodel', JSON.stringify({ model: 'base', consent: { 'onnx-community/whisper-base': true } }));
  // Whisper-worker: 0,55 s rekenen per 1 s audio; > 30 s audio kost een extra volledige pass (30 s)
  const Real = window.Worker; window.__runs = [];
  window.Worker = function (url, opts) {
    if (!String(url).includes('transcribe-worker.js')) return new Real(url, opts);
    const w = { onmessage: null, dead: false, terminate() { w.dead = true; } };
    const send = (d, ms) => setTimeout(() => { if (!w.dead && w.onmessage) w.onmessage({ data: d }); }, ms || 0);
    w.postMessage = m => {
      if (m.type === 'load') send({ type: 'ready', backend: 'webgpu' }, 100);
      if (m.type === 'run') {
        const secs = m.audio.length / 16000, passes = Math.ceil(secs / 30);
        const r = window.__ratio || 0.55, cost = passes === 1 ? Math.round(secs * 1000 * r) : Math.round(passes * 30 * 1000 * r);
        const n = window.__runs.length + 1; window.__runs.push({ secs, cost });
        const chunks = [{ start: 2, end: Math.max(3, secs - 2), text: `Venster ${n}.` }];
        send({ type: 'result', chunks, ms: cost, audioMs: Math.round(secs * 1000), backend: 'webgpu' }, cost);
      }
    };
    return w;
  };
  // Nep-AudioWorklet: elke 100 ms (nepklok) 100 ms aan samples op de echte samplerate; afwisselend toon en stilte
  if (window.AudioWorklet) AudioWorklet.prototype.addModule = () => Promise.resolve();
  let ph = 0, blk = 0;
  window.AudioWorkletNode = class extends GainNode {
    constructor(ctx) {
      super(ctx); this.port = { onmessage: null, postMessage() {} };
      this._iv = setInterval(() => {
        const sr = ctx.sampleRate, b = new Float32Array(Math.round(sr / 10)), loud = (blk++ % 40) < 32;
        for (let i = 0; i < b.length; i++) b[i] = (loud ? 0.3 : 0.002) * Math.sin(ph += 2 * Math.PI * 330 / sr);
        if (this.port.onmessage) this.port.onmessage({ data: b });
      }, 100);
    }
    disconnect() { clearInterval(this._iv); try { super.disconnect(); } catch (e) {} }
  };
  // Wake lock: tel aanvragen
  window.__wake = [];
  const fake = () => { const s = new EventTarget(); s.released = false; s.type = 'screen'; s.release = async () => { s.released = true; window.__wake.push('release'); s.dispatchEvent(new Event('release')); }; return s; };
  const wl = { request: async t => { window.__wake.push('request:' + t); return fake(); } };
  try { Object.defineProperty(Navigator.prototype, 'wakeLock', { configurable: true, get: () => wl }); } catch (e) {}
})();
"""

def launch(p):
    exe = os.environ.get("CHROME") or "/usr/bin/google-chrome"
    args = ["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream", "--autoplay-policy=no-user-gesture-required"]
    try: return p.chromium.launch(headless=True, executable_path=exe, args=args)
    except Exception: return p.chromium.launch(headless=True, args=args)

CSP_RE = re.compile(r"Content Security Policy|Refused to (execute|apply|load|connect)", re.I)
def secs(txt):
    m = re.search(r"(\d+):(\d\d)", txt); return int(m.group(1)) * 60 + int(m.group(2))
status = lambda pg: pg.evaluate("(document.getElementById('trstatus') || {}).textContent || ''")
lt = lambda pg: pg.evaluate("window.__digivoice.lt()")
def convs(pg):
    pg.evaluate("window.__digivoice.saveNow()"); pg.wait_for_timeout(200)
    return pg.evaluate("""() => new Promise(res => { const r = indexedDB.open('digivoice', 1); r.onsuccess = () => { const g = r.result.transaction('kv').objectStore('kv').get('convs'); g.onsuccess = () => res(JSON.parse(g.result || '[]')); }; })""")
def step(pg, ms, real=60):
    """Nepklok vooruit in stappen van 1 s, met korte echte pauzes zodat IndexedDB/promises bijkomen."""
    for _ in range(ms // 1000):
        pg.clock.run_for(1000); pg.wait_for_timeout(real)

try:
    with sync_playwright() as p:
        browser = launch(p)
        ctx = browser.new_context(viewport={"width": 360, "height": 800}); ctx.grant_permissions(["microphone"], origin=BASE.rstrip("/"))
        ctx.add_init_script(INIT)
        pg = ctx.new_page(); errs = []; csp = []
        pg.on("console", lambda m: (csp.append(m.text) if CSP_RE.search(m.text) else None, errs.append(m.text) if m.type == "error" else None))
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.clock.install()
        pg.goto(BASE); pg.wait_for_timeout(800); step(pg, 2000)
        check("versie fix-14 in de header", "fix-14" in pg.locator("#hdr").inner_text())
        pg.locator(".modecard").nth(1).click()
        pg.get_by_role("button", name="Nieuw gesprek").click()
        pg.locator(".sticky-bottom .check input").check()
        pg.get_by_role("button", name="Start opname").click()
        pg.wait_for_timeout(500); step(pg, 2000)
        wk = pg.evaluate("window.__wake")
        check("wake lock aangevraagd bij Start", wk[:1] == ["request:screen"], wk)

        maxq, texts, rec_status = 0, [], ""
        for i in range(36):   # 6 minuten opname (nepklok), incl. segmentrotatie na 5 min
            step(pg, 10000)
            q = lt(pg); maxq = max(maxq, q["q"]); texts.append(status(pg))
            if i == 9: rec_status = status(pg)
        ltinfo = lt(pg)
        runs = pg.evaluate("window.__runs")
        check("tijdens 6 min opname: wachtrij blijft ≤ 1 (incl. segmentrotatie)", maxq <= 1 and ltinfo["maxQ"] <= 1, (maxq, ltinfo["maxQ"], len(runs), [(e.get("seg"), e.get("start"), round(e.get("len",0),1), e.get("wait"), e.get("proc"), e.get("q")) for e in ltinfo["entries"]]))
        check("vensters ≤ 30 s → één Whisper-pass per venster", runs and all(r["secs"] <= 30 for r in runs), [round(r["secs"], 1) for r in runs])
        check("bijna alles al uitgeschreven tijdens de opname (≥ 10 vensters)", len(runs) >= 10, len(runs))
        check("statusregel tijdens opname: 'Tekst loopt ~N s achter' of 'bijna bij'", re.search(r"Tekst loopt ~\d+ s achter\.|Tekst is bijna bij\.", rec_status) and all(("achter" in t or "bijna bij" in t) for t in texts if t), (rec_status, texts[:4]))
        check("geen jargon (stukken/audiodelen) en geen hervat-knop tijdens opname", not any(re.search(r"stuk|audiodeel|wachtrij", t, re.I) for t in texts) and pg.locator("#trbtn").count() == 0, texts[:6])
        main = pg.locator("main").inner_text()
        check("opnamescherm 360 px: geen horizontale overloop", pg.evaluate("document.documentElement.scrollWidth <= 361"))

        pg.get_by_role("button", name="Stop opname").click(); pg.wait_for_timeout(500)
        seen = []
        for _ in range(60):
            step(pg, 1000, 40); t = status(pg)
            if t: seen.append(t)
            if not t and len(seen) > 0: break
        joined = " | ".join(seen)
        m = re.search(r"Uitschrijven: (\d:\d\d) van (\d:\d\d) klaar", joined)
        check("na Stop: één statusregel 'Uitschrijven: m:ss van m:ss klaar'", m and secs(m.group(2)) >= 355, joined[:300])
        check("na Stop: geen 'Audio voorbereiden' / 'nog N stukken'", "voorbereiden" not in joined.lower() and "stuk" not in joined, joined[:300])
        step(pg, 15000)
        cv = convs(pg)[0]
        check("twee segmenten (rotatie na 5 min), beide klaar", len(cv["audio"]) == 2 and all(a["done"] for a in cv["audio"]), [(a.get("ms"), a.get("live"), a.get("done")) for a in cv["audio"]])
        tl = pg.locator("#tlist").inner_text()
        check("transcript compleet en niets meer voorlopig", "Venster 1." in tl and "voorlopig" not in tl, tl[:200])
        check("na afloop geen statusregel en geen hervat-knop", status(pg) == "" and pg.locator("#trbtn").count() == 0, status(pg))

        # speler en kaart
        pg.get_by_role("tab", name="Audio", exact=False).first.click() if pg.get_by_role("tab", name="Audio", exact=False).count() else None
        card = pg.locator(".audiocard").first.inner_text() if pg.locator(".audiocard").count() else ""
        check("opnamekaart: duur en grootte, geen aantal delen", re.search(r"Opname · \d+:\d\d · ", card) and "deel" not in card.split("\n")[0], card[:120])
        pt = pg.locator("#playtime").inner_text() if pg.locator("#playtime").count() else ""
        pill = secs(pg.locator("#statuspill").inner_text())
        check("speler toont de totale duur (niet 0:00 / 0:00), gelijk aan de opnameduur", pt.startswith("0:00 / ") and 360 <= secs(pt.split("/")[1]) <= 375 and abs(secs(pt.split("/")[1]) - pill) <= 1, (pt, pill))
        wk = pg.evaluate("window.__wake")
        check("wake lock losgelaten na afloop", wk.count("release") >= 1 and wk.count("request:screen") >= 1, wk)

        # Technische details
        pg.get_by_role("button", name="Privacy en instellingen", exact=False).click(); pg.wait_for_timeout(300); step(pg, 1000)
        pg.locator("#diag summary").click(); pg.wait_for_timeout(200)
        dt = pg.locator("#diagtext").inner_text()
        check("Technische details: wake lock 'werkt', backend, regels per venster met wachttijd en rekentijd",
              "Scherm aan houden: werkt" in dt and "opname" in dt and "webgpu" in dt.lower() and len([l for l in dt.splitlines() if re.match(r"\s*\d+\s+\d", l)]) >= 10, dt[:600])
        check("Technische details bevatten geen gesprekstekst", "Venster" not in dt)
        check("geen CSP-schendingen", not csp, csp[:3])
        check("geen console-errors", not errs, "; ".join(errs[:3]))
        ctx.close()

        # Statusregel bij een vastgelopen uitschrijving: alleen dán de knop 'Uitschrijven hervatten'
        ctx = browser.new_context(viewport={"width": 360, "height": 800}); ctx.grant_permissions(["microphone"], origin=BASE.rstrip("/"))
        ctx.add_init_script(INIT); ctx.add_init_script("window.__stuck = true")
        ctx.add_init_script("""(() => { const W = window.Worker; window.Worker = function (u, o) { const w = new W(u, o); if (String(u).includes('transcribe-worker.js')) { const pm = w.postMessage; w.postMessage = m => { if (m.type === 'run' && window.__stuck) { const e = w.onmessage; setTimeout(() => e && e({ data: { type: 'error', message: 'kapot' } }), 200); return; } pm(m); }; } return w; }; })();""")
        pg = ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.clock.install(); pg.goto(BASE); pg.wait_for_timeout(800); step(pg, 1000)
        pg.locator(".modecard").nth(1).click()
        pg.get_by_role("button", name="Nieuw gesprek").click()
        pg.locator(".sticky-bottom .check input").check()
        pg.get_by_role("button", name="Start opname").click(); pg.wait_for_timeout(500)
        step(pg, 40000)
        pg.get_by_role("button", name="Stop opname").click(); pg.wait_for_timeout(300)
        step(pg, 20000)
        t = status(pg)
        check("vastgelopen: melding + knop 'Uitschrijven hervatten'", pg.locator("#trbtn").count() == 1 and "hervatten" in t.lower(), t)
        pg.evaluate("window.__stuck = false")
        pg.locator("#trbtn").click(); pg.wait_for_timeout(300)
        step(pg, 40000)
        check("na 'Uitschrijven hervatten': klaar, knop weg", pg.locator("#trbtn").count() == 0 and status(pg) == "" and "Venster" in pg.locator("#tlist").inner_text(), status(pg))
        check("geen paginafouten", not errs, "; ".join(errs[:3]))
        ctx.close()

        # Oorzaak A54: een oud gesprek wordt op de achtergrond uitgeschreven terwijl je een nieuwe opname start.
        # Vroeger blokkeerde dat de wachtrij de hele opname; nu krijgt de opname voorrang en gaat het oude gesprek daarna verder.
        ctx = browser.new_context(viewport={"width": 360, "height": 800}); ctx.grant_permissions(["microphone"], origin=BASE.rstrip("/"))
        ctx.add_init_script(INIT)
        ctx.add_init_script("if (!sessionStorage.getItem('t13')) { sessionStorage.setItem('t13', '1'); localStorage.setItem('digivoice.spraakmodel', JSON.stringify({ model: 'base', consent: { 'onnx-community/whisper-base': true }, liveTr: false })); } window.__ratio = 60;")
        pg = ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.clock.install(); pg.goto(BASE); pg.wait_for_timeout(800); step(pg, 1000)
        def back_home():
            for _ in range(4):
                if pg.evaluate("window.__digivoice.state.screen") == "s0": return
                pg.get_by_role("button", name="Terug", exact=True).first.click(); pg.wait_for_timeout(200)
        pg.locator(".modecard").nth(1).click()
        pg.get_by_role("button", name="Nieuw gesprek").click()
        pg.locator(".sticky-bottom .check input").check()
        pg.get_by_role("button", name="Start opname").click(); pg.wait_for_timeout(1500); step(pg, 30000)
        pg.get_by_role("button", name="Stop opname").click(); pg.wait_for_timeout(300); step(pg, 12000)
        check("oud gesprek wordt op de achtergrond uitgeschreven (traag)", lt(pg)["trBusy"], lt(pg))
        back_home()
        pg.get_by_role("button", name="Privacy en instellingen", exact=False).click(); pg.wait_for_timeout(300)
        pg.locator("#livetr").check(); pg.wait_for_timeout(200)
        back_home(); pg.evaluate("window.__ratio = 0.55")
        pg.get_by_role("button", name="Nieuw gesprek").click()
        pg.locator(".sticky-bottom .check input").check()
        pg.get_by_role("button", name="Start opname").click(); pg.wait_for_timeout(500)
        mq = 0
        for _ in range(18):
            step(pg, 10000); mq = max(mq, lt(pg)["q"])
        li = lt(pg); ph = [e.get("phase") for e in li["entries"]]
        check("nieuwe opname krijgt voorrang: oude uitschrijving stil gepauzeerd, wachtrij ≤ 1", "voorrang" in ph and ph.count("opname") >= 5 and mq <= 1 and li["maxQ"] <= 1, (mq, li["maxQ"], ph))
        check("geen melding 'Uitschrijven gestopt' bij het voorrang geven", "Uitschrijven gestopt" not in pg.locator("body").inner_text())
        pg.get_by_role("button", name="Stop opname").click(); pg.wait_for_timeout(300)
        for _ in range(12):
            step(pg, 10000)
            cs = convs(pg)
            if all(all(a["done"] for a in c["audio"]) for c in cs): break
        cs = convs(pg)
        check("na de opname: ook het oude gesprek alsnog volledig uitgeschreven", len(cs) == 2 and all(all(a["done"] for a in c["audio"]) for c in cs), [[a["done"] for a in c["audio"]] for c in cs])
        check("geen paginafouten (voorrang)", not errs, "; ".join(errs[:3]))
        ctx.close(); browser.close()
finally:
    srv.terminate()

failed = [r for r in results if not r[1]]
print(f"\n{len(results) - len(failed)}/{len(results)} geslaagd")
sys.exit(1 if failed else 0)
