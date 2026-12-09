# Versie: fix-13
"""Playwright-tests fix-12: uitschrijven tijdens de opname (PCM-vensters naar één worker-wachtrij),
cross-origin-isolatie via de service worker, WebGPU→WASM-terugval, herstel na herladen.
Whisper-worker gemockt (met vertraging). Nep-microfoon: toon uit een WAV-bestand.

Gebruik:  python3 tests/test_fix12.py   (optioneel CHROME=/pad/naar/chrome)
"""
import json, math, os, pathlib, re, socket, struct, subprocess, sys, time, urllib.request, wave
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "tests" / "out"; OUT.mkdir(exist_ok=True)
results = []
def check(name, cond, info=""):
    results.append((name, bool(cond))); print(("PASS " if cond else "FAIL ") + name + (f"  [{info}]" if info and not cond else ""))

TONE = OUT / "fix12-toon.wav"
with wave.open(str(TONE), "wb") as wv:
    wv.setnchannels(1); wv.setsampwidth(2); wv.setframerate(48000)
    fr = bytearray()
    for i in range(48000 * 20):   # 20 s, Chrome herhaalt het bestand
        amp = 0.4 if (i // 24000) % 3 else 0.05
        fr += struct.pack("<h", int(32767 * amp * math.sin(2 * math.pi * 330 * i / 48000)))
    wv.writeframes(bytes(fr))

def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p
PORT = free_port()
srv = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT), "--bind", "127.0.0.1"], cwd=str(ROOT), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
BASE = f"http://127.0.0.1:{PORT}/"
for _ in range(50):
    try: urllib.request.urlopen(BASE, timeout=1); break
    except Exception: time.sleep(0.1)

# Gemockte worker: elke opdracht duurt 1,5 s; antwoord met een fragment in de overlapzone (0,2 s) om ontdubbelen te testen
FAKE_WORKER = r"""
(() => {
  const Real = window.Worker; window.__runs = []; window.__loads = [];
  window.Worker = function (url, opts) {
    if (!String(url).includes('transcribe-worker.js')) return new Real(url, opts);
    const w = { onmessage: null, dead: false, terminate() { w.dead = true; } };
    const send = (d, ms) => setTimeout(() => { if (!w.dead && w.onmessage) w.onmessage({ data: d }); }, ms || 0);
    w.postMessage = m => {
      if (m.type === 'load') {
        window.__loads.push(m.device);
        if (m.device === 'auto' && window.__gpuFails) send({ type: 'webgpu_failed', message: 'geen adapter' }, 50);
        else send({ type: 'ready', backend: m.device === 'wasm' && window.__gpuFails ? 'wasm-4' : 'wasm-4', threads: 4 }, 100);
      }
      if (m.type === 'run') {
        const secs = m.audio.length / 16000; const n = window.__runs.length + 1; window.__runs.push({ secs, at: Date.now() });
        const chunks = [{ start: 0.2, end: 0.9, text: `Overlap ${n}.` }, { start: 2, end: 5, text: `Venster ${n} zin A.` }];
        if (secs > 16) chunks.push({ start: 15, end: 18, text: `Venster ${n} zin B.` });
        send({ type: 'progress', done: 1, total: 1 }, 700);
        send({ type: 'result', chunks, ms: 1500, audioMs: Math.round(secs * 1000), backend: 'wasm-4' }, 1500);
      }
    };
    return w;
  };
})();
"""
CONSENT = "localStorage.setItem('digivoice.spraakmodel', JSON.stringify({ model: 'base', consent: { 'onnx-community/whisper-base': true } }))"

def launch(p):
    exe = os.environ.get("CHROME") or "/usr/bin/google-chrome"
    args = ["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream", f"--use-file-for-fake-audio-capture={TONE}"]
    try: return p.chromium.launch(headless=True, executable_path=exe, args=args)
    except Exception: return p.chromium.launch(headless=True, args=args)

st = lambda pg: pg.evaluate("window.__digivoice.state")
dlg = lambda pg: pg.locator("dialog[open]")
CSP_RE = re.compile(r"Content Security Policy|Refused to (execute|apply|load|connect)", re.I)
def secs(txt):
    m = re.search(r"(\d+):(\d\d)(?::(\d\d))?", txt); a = [int(x) for x in m.groups() if x is not None]
    return a[0] * 60 + a[1] if len(a) == 2 else a[0] * 3600 + a[1] * 60 + a[2]
def convs(pg):
    pg.evaluate("window.__digivoice.saveNow()"); pg.wait_for_timeout(200)
    return pg.evaluate("""() => new Promise(res => { const r = indexedDB.open('digivoice', 1); r.onsuccess = () => { const g = r.result.transaction('kv').objectStore('kv').get('convs'); g.onsuccess = () => res(JSON.parse(g.result || '[]')); }; })""")
def wait_isolated(pg, ms=8000):
    t = time.time()
    while time.time() - t < ms / 1000:
        try:
            if pg.evaluate("window.crossOriginIsolated && !!navigator.serviceWorker.controller"): return True
        except Exception: pass
        pg.wait_for_timeout(250)
    return False
def new_conv(pg):
    pg.get_by_role("button", name="Nieuw gesprek").click()
    pg.locator(".sticky-bottom .check input").check()
    pg.get_by_role("button", name="Start opname").click()

try:
    with sync_playwright() as p:
        browser = launch(p)
        ctx = browser.new_context(viewport={"width": 412, "height": 900}); ctx.grant_permissions(["microphone"], origin=BASE.rstrip("/"))
        ctx.add_init_script(FAKE_WORKER); ctx.add_init_script(CONSENT)
        pg = ctx.new_page(); errs = []; csp = []
        pg.on("console", lambda m: (csp.append(m.text) if CSP_RE.search(m.text) else None, errs.append(m.text) if m.type == "error" else None))
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(BASE)
        iso = wait_isolated(pg)
        check("cross-origin-isolatie via service worker (COOP/COEP) na eenmalig herladen", iso and pg.evaluate("typeof SharedArrayBuffer === 'function'"))
        hdr = pg.evaluate("fetch('./app.js').then(r => [r.headers.get('cross-origin-embedder-policy'), r.headers.get('cross-origin-opener-policy')])")
        check("eigen responses krijgen COEP credentialless + COOP same-origin", hdr == ["credentialless", "same-origin"], hdr)
        check("versie fix-13", "fix-13" in pg.locator("#hdr").inner_text())
        pg.locator(".modecard").nth(1).click()
        new_conv(pg); pg.wait_for_timeout(1000)
        check("opnamescherm: uitleg 'uitschrijven terwijl je praat' + wachtrijstatus", "terwijl je praat" in pg.locator("main").inner_text() and pg.locator("#trstatus").count() == 1)
        pg.wait_for_timeout(33000)
        live = pg.locator("#live").inner_text()
        check("tijdens de opname: eerste venster (~30 s) uitgeschreven en zichtbaar als voorlopig", "Venster 1 zin A." in live and "voorlopig" in live and "NEEMT OP" in pg.locator("#hdr").inner_text(), live[:300])
        runs = pg.evaluate("window.__runs")
        check("venster ≤ 30 s incl. 1 s overlap (één Whisper-pass)", len(runs) == 1 and 24 <= runs[0]["secs"] <= 30, runs)
        pg.wait_for_timeout(6000)
        pg.get_by_role("button", name="Pauze").click(); pg.wait_for_timeout(1500)
        pg.wait_for_timeout(4000)   # pauze telt niet mee
        pg.get_by_role("button", name="Hervat opname").first.click(); pg.wait_for_timeout(5000)
        pg.get_by_role("button", name="Stop opname").click()
        seen = ""
        for _ in range(25):
            seen += pg.evaluate("(document.getElementById('trstatus') || {}).textContent || ''") + " | "
            pg.wait_for_timeout(200)
        pg.wait_for_timeout(2500)
        d = secs(pg.locator("#statuspill").inner_text())
        check("duur zonder pauze (~45 s)", 41 <= d <= 49, d)
        check("na Stop: alleen de rest, statusregel in minuten", re.search(r"Uitschrijven: \d:\d\d van \d:\d\d klaar", seen) and "stuk" not in seen, seen[:200])
        runs = pg.evaluate("window.__runs")
        check("totaal 3 opdrachten: venster 1, rest deel 1 (bij pauze), rest deel 2 — geen volledige herhaling", len(runs) == 3 and runs[1]["secs"] < 16 and runs[2]["secs"] < 9, runs)
        tl = pg.locator("#tlist").inner_text()
        check("ontdubbelen: overlap van venster 2 weggelaten, deel 2 begint vers", "Overlap 1." in tl and "Overlap 2." not in tl and "Overlap 3." in tl, tl[:400])
        check("na afloop: niets meer voorlopig", "voorlopig" not in tl)
        check("geen toestemmingsvraag (al gegeven) en geen extra uitschrijfronde", dlg(pg).count() == 0)
        pg.wait_for_timeout(9000)
        check("ook na het 10-s-venster geen extra ronde", len(pg.evaluate("window.__runs")) == 3)
        cv = convs(pg)[0]
        check("audiodelen: 2, beide klaar, s.live bijgehouden", len(cv["audio"]) == 2 and all(a["done"] for a in cv["audio"]) and cv["audio"][0]["live"] > 35, cv["audio"])
        f = [x for x in cv["items"] if x["kind"] == "frag"]
        check("fragmenten op volgorde en binnen de duur", [x["t"] for x in f] == sorted(x["t"] for x in f) and max(x["t"] for x in f) <= d * 1000 + 1500)
        pg.get_by_role("button", name="Privacy en instellingen", exact=False).click(); pg.wait_for_timeout(400)
        m = pg.locator("main").inner_text()
        check("Instellingen: 'Uitschrijven tijdens opname' (aan), batterij-uitleg, rekenen met 4 kernen, snelheid", pg.locator("#livetr").is_checked() and "batterij" in m and "Rekenen met: 4 kernen" in m and "realtime" in m, m[-500:])
        check("geen CSP-schendingen", not csp, csp[:3])
        check("geen console-errors", not errs, "; ".join(errs[:3]))

        # herladen midden in een opname: wat al is uitgeschreven blijft, de rest volgt uit de opgeslagen audio
        for _ in range(3):
            if st(pg)["screen"] == "s0": break
            pg.get_by_role("button", name="Terug", exact=True).click(); pg.wait_for_timeout(200)
        before = len(pg.evaluate("window.__runs"))
        new_conv(pg); pg.wait_for_timeout(34500)
        check("tweede gesprek: venster 1 al uitgeschreven tijdens opname", len(pg.evaluate("window.__runs")) == before + 1)
        pg.wait_for_timeout(500)
        pg.evaluate("window.__digivoice.saveNow()"); pg.wait_for_timeout(300)
        pg.reload(); pg.wait_for_timeout(6000)
        runs = pg.evaluate("window.__runs")   # na herladen opnieuw geteld
        cvs = convs(pg); c2 = [c for c in cvs if c["id"] != cv["id"]][0]
        fr2 = [x["text"] for x in c2["items"] if x["kind"] == "frag"]
        check("na herladen: al uitgeschreven tekst bewaard", any("Venster 1 zin A." in t for t in fr2), fr2)
        check("na herladen: rest automatisch uit opgeslagen audio (alleen het stuk na s.live)", len(runs) == 1 and runs[0]["secs"] < 8 and all(a["done"] for a in c2["audio"]), (runs, c2["audio"]))
        check("na herladen: niets meer voorlopig", not any(x.get("prov") for x in c2["items"]))
        ctx.close()

        # WebGPU lukt niet → automatisch WASM
        ctx = browser.new_context(viewport={"width": 1366, "height": 800}); ctx.grant_permissions(["microphone"], origin=BASE.rstrip("/"))
        ctx.add_init_script(FAKE_WORKER); ctx.add_init_script(CONSENT); ctx.add_init_script("window.__gpuFails = true")
        pg = ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(BASE); wait_isolated(pg)
        pg.locator(".modecard").nth(1).click()
        new_conv(pg); pg.wait_for_timeout(3000)
        pg.get_by_role("button", name="Stop opname").click(); pg.wait_for_timeout(4000)
        loads = pg.evaluate("window.__loads")
        check("WebGPU faalt → nieuwe worker met WASM, uitschrijven lukt", loads == ["auto", "wasm"] and "Venster 1 zin A." in pg.locator("#tlist").inner_text(), loads)
        check("WASM-keuze onthouden", json.loads(pg.evaluate("localStorage.getItem('digivoice.spraakmodel')")).get("forceWasm") is True)
        check("geen fouten", not errs, "; ".join(errs[:3]))
        ctx.close()

        # echte worker: geïsoleerd, laadt vendor/, kent WebGPU-afwezigheid (headless) → probeert WASM-model
        ctx = browser.new_context(viewport={"width": 1366, "height": 800}); pg = ctx.new_page(); csp = []
        pg.on("console", lambda m: csp.append(m.text) if CSP_RE.search(m.text) else None)
        pg.goto(BASE); wait_isolated(pg)
        r = pg.evaluate("""() => new Promise(res => { const w = new Worker('transcribe-worker.js', { type: 'module' }); w.onerror = e => res('error: ' + e.message);
            w.onmessage = e => res(e.data); w.postMessage({ type: 'run', audio: new Float32Array(16000) }); setTimeout(() => res('timeout'), 15000); })""")
        check("echte worker laadt in geïsoleerde context (vendor/transformers.js)", isinstance(r, dict) and "model niet geladen" in r.get("message", ""), r)
        gpu = pg.evaluate("(async () => !!(navigator.gpu && await navigator.gpu.requestAdapter()))()")
        print("info: WebGPU-adapter in headless Chrome:", gpu)
        check("echte worker: geen CSP-schendingen", not csp, csp[:3])
        ctx.close(); browser.close()
finally:
    srv.terminate()

failed = [r for r in results if not r[1]]
print(f"\n{len(results) - len(failed)}/{len(results)} geslaagd")
sys.exit(1 if failed else 0)
