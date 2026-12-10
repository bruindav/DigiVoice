# Versie: fix-14
"""Playwright-tests fix-11 (bijgewerkt fix-12/13: draait met "Uitschrijven tijdens opname" uit): opnemen (MediaRecorder) + lokaal uitschrijven (Whisper-worker gemockt).
Chrome krijgt een nep-microfoon met een toon (--use-fake-device-for-media-stream + --use-file-for-fake-audio-capture).
Start zelf een lokale server (python3 -m http.server).

Gebruik:  python3 tests/test_fix11.py   (optioneel CHROME=/pad/naar/chrome)
"""
import json, math, os, pathlib, re, socket, struct, subprocess, sys, tempfile, time, urllib.request, wave
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "tests" / "out"; OUT.mkdir(exist_ok=True)
results = []
def check(name, cond, info=""):
    results.append((name, bool(cond))); print(("PASS " if cond else "FAIL ") + name + (f"  [{info}]" if info and not cond else ""))

# nep-microfoon: 30 s toon met wisselende sterkte
TONE = OUT / "fix11-toon.wav"
with wave.open(str(TONE), "wb") as wv:
    wv.setnchannels(1); wv.setsampwidth(2); wv.setframerate(48000)
    frames = bytearray()
    for i in range(48000 * 30):
        amp = 0.4 if (i // 24000) % 2 == 0 else 0.15
        frames += struct.pack("<h", int(32767 * amp * math.sin(2 * math.pi * 440 * i / 48000)))
    wv.writeframes(bytes(frames))

def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p
PORT = free_port()
srv = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT), "--bind", "127.0.0.1"], cwd=str(ROOT), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
BASE = f"http://127.0.0.1:{PORT}/"
for _ in range(50):
    try: urllib.request.urlopen(BASE, timeout=1); break
    except Exception: time.sleep(0.1)

FAKE_WORKER = r"""
(() => {
  const Real = window.Worker; window.__trRuns = []; window.__trLoads = 0;
  window.Worker = function (url, opts) {
    if (!String(url).includes('transcribe-worker.js')) return new Real(url, opts);
    const w = { onmessage: null, onerror: null, dead: false, terminate() { w.dead = true; } };
    const send = (d, ms) => setTimeout(() => { if (!w.dead && w.onmessage) w.onmessage({ data: d }); }, ms || 0);
    w.postMessage = m => {
      if (m.type === 'load') { window.__trLoads++; [30, 70, 100].forEach((p, i) => send({ type: 'dl', file: 'onnx/encoder_model_quantized.onnx', loaded: p * 1e6, total: 100e6 }, 40 * (i + 1))); send({ type: 'ready' }, 200); }
      if (m.type === 'run') {
        const secs = m.audio.length / 16000; window.__trRuns.push({ secs, lang: m.lang, opts: opts && opts.type });
        const n = Math.max(1, Math.ceil(secs / 2)); let i = 0;
        const step = () => { if (w.dead) return; i++; w.onmessage({ data: { type: 'progress', done: i, total: n } });
          if (i < n) setTimeout(step, 120);
          else { const chunks = []; for (let k = 0; k < Math.max(1, Math.floor(secs / 2)); k++) chunks.push({ start: k * 2, text: `Deel ${window.__trRuns.length} zin ${k + 1}.` }); chunks.push({ start: 0.5, text: '[BLANK_AUDIO]' }); w.onmessage({ data: { type: 'result', chunks } }); } };
        setTimeout(step, 120);
      }
    };
    return w;
  };
})();
"""

def launch(p):
    exe = os.environ.get("CHROME") or "/usr/bin/google-chrome"
    args = ["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream", f"--use-file-for-fake-audio-capture={TONE}", "--autoplay-policy=no-user-gesture-required"]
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
def audio_keys(pg):
    return pg.evaluate("""() => new Promise(res => { const r = indexedDB.open('digivoice', 1); r.onsuccess = () => { const g = r.result.transaction('kv').objectStore('kv').getAllKeys(IDBKeyRange.bound('audio:', 'audio:\\uffff')); g.onsuccess = () => res(g.result); }; })""")

# fix-14: verslag via de (gemockte) Claude API in plaats van de oude testhaak _reportMade
def sse_report():
    ev = [{"type": "message_start", "message": {"id": "m", "type": "message", "role": "assistant", "model": "claude-sonnet-5-5", "content": [], "usage": {"input_tokens": 100, "output_tokens": 1}}},
          {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": "## Besproken onderwerpen\nNiet besproken\n"}},
          {"type": "message_delta", "delta": {"stop_reason": "end_turn"}, "usage": {"output_tokens": 10}}, {"type": "message_stop"}]
    return "".join(f"data: {json.dumps(e)}\n\n" for e in ev)
def fake_api(route):
    if route.request.method == "OPTIONS": route.fulfill(status=204, headers={"access-control-allow-origin": "*", "access-control-allow-headers": "*"}); return
    route.fulfill(status=200, headers={"access-control-allow-origin": "*", "content-type": "text/event-stream"}, body=sse_report())
def set_key(pg, key):
    pg.get_by_role("button", name="Privacy en instellingen", exact=False).click(); pg.wait_for_timeout(300)
    if key: pg.fill("#aikey", key); pg.locator("#aisave").click()
    else: pg.locator("#aiwipe").click()
    pg.wait_for_timeout(200); pg.get_by_role("button", name="Terug", exact=True).first.click(); pg.wait_for_timeout(300)
def make_report(pg):
    pg.locator("#tab-verslag").click(); pg.wait_for_timeout(200)
    pg.get_by_role("button", name=re.compile(r"^(Maak verslag|Opnieuw maken)$")).click(); pg.wait_for_timeout(300)
    for _ in range(4):
        if not pg.locator("dialog[open]").count(): break
        t = pg.locator("dialog[open]").inner_text()
        if "onbenoemde" in t: pg.get_by_role("button", name="Toch doorgaan").click()
        elif "Opnieuw maken?" in t: pg.locator("dialog[open]").get_by_role("button", name="Opnieuw maken").click()
        else: pg.get_by_role("button", name="Verstuur").click()
        pg.wait_for_timeout(300)
    pg.wait_for_timeout(800)
    pg.locator("#tab-transcript").click(); pg.wait_for_timeout(300)

try:
    with sync_playwright() as p:
        browser = launch(p)
        ctx = browser.new_context(viewport={"width": 412, "height": 900}, accept_downloads=True)
        ctx.route("https://api.anthropic.com/**", fake_api)
        ctx.grant_permissions(["microphone"], origin=BASE.rstrip("/"))
        ctx.add_init_script(FAKE_WORKER)
        ctx.add_init_script("localStorage.getItem('digivoice.spraakmodel') || localStorage.setItem('digivoice.spraakmodel', JSON.stringify({ liveTr: false }))")   # fix-12: test het fix-11-gedrag (uitschrijven na Stop)
        pg = ctx.new_page(); errs = []; csp = []
        pg.on("console", lambda m: (csp.append(m.text) if CSP_RE.search(m.text) else None, errs.append(m.text) if m.type == "error" else None))
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(BASE); pg.wait_for_timeout(1000)
        check("versie fix-14", "fix-14" in pg.locator("#hdr").inner_text())
        pg.locator(".modecard").nth(1).click()
        pg.get_by_role("button", name="Nieuw gesprek").click()
        pg.locator("details.more summary").click()
        check("S1: standaard 'Opnemen, daarna uitschrijven', live als keuze", pg.locator('input[name="s1capture"][value="record"]').is_checked()
              and "Kan piepen op Android" in pg.locator("details.more").inner_text())
        pg.locator(".sticky-bottom .check input").check()
        pg.get_by_role("button", name="Start opname").click(); pg.wait_for_timeout(2500)
        check("opname loopt, geen live tekst maar uitleg + niveaumeter", "NEEMT OP" in pg.locator("#hdr").inner_text() and pg.locator("#lvl").count() == 1
              and "De tekst komt na Stop" in pg.locator("main").inner_text())
        lv = pg.evaluate("parseFloat(document.getElementById('lvl').style.width)")
        check("niveaumeter beweegt (er komt geluid binnen)", lv > 0, lv)
        pg.get_by_role("button", name="Besluit").click()
        pg.wait_for_timeout(3500)
        pg.get_by_role("button", name="Stop opname").click(); pg.wait_for_timeout(1500)
        d1 = secs(pg.locator("#statuspill").inner_text())
        keys = audio_keys(pg); cv = convs(pg)[0]
        check("audio in IndexedDB (stukjes) + 1 audiodeel aan gesprek", len(keys) >= 1 and len(cv["audio"]) == 1 and cv["audio"][0]["chunks"] >= 1 and cv["audio"][0]["size"] > 1000 and cv["capture"] == "record", (keys, cv.get("audio")))
        check("audiokaart in werkruimte (duur en grootte, geen aantal delen; speler toont duur)", re.search(r"Opname · 0:0\d · ", pg.locator(".audiocard").inner_text()) and "deel" not in pg.locator(".audiocard strong").inner_text() and re.match(r"0:00 / 0:0[3-9]", pg.locator("#playtime").inner_text()), (pg.locator(".audiocard").inner_text()[:80], pg.locator("#playtime").inner_text()))
        # na 10 s: toestemming spraakmodel → uitschrijven (gemockte worker)
        pg.wait_for_timeout(10300)
        check("na Stop + 10 s: toestemming voor spraakmodel (Hugging Face, geen audio)", dlg(pg).count() == 1 and "Hugging Face" in dlg(pg).inner_text() and "Er gaat geen audio naartoe" in dlg(pg).inner_text())
        dlg(pg).get_by_role("button", name="Downloaden").click()
        seen = ""
        for _ in range(30):
            seen += pg.evaluate("(document.getElementById('trstatus') || {}).textContent || ''") + " | "
            pg.wait_for_timeout(100)
        pg.wait_for_timeout(1200)
        check("voortgang in één statusregel (download %, daarna minuten)", "Spraakmodel downloaden" in seen and "%" in seen and re.search(r"Uitschrijven: \d:\d\d van \d:\d\d klaar", seen), seen[:300])
        tl = pg.locator("#tlist").inner_text()
        runs = pg.evaluate("window.__trRuns")
        check("worker kreeg 16 kHz-audio van ca. de opnameduur, taal automatisch (Whisper herkent zelf)", len(runs) == 1 and abs(runs[0]["secs"] - d1) <= 2.5 and runs[0]["lang"] is None, (runs, d1))
        check("transcript met tijden, ruis-tokens weggefilterd", "Deel 1 zin 1." in tl and "[00:00]" in tl and "BLANK_AUDIO" not in tl, tl[:200])
        fr = pg.evaluate("[...document.querySelectorAll('#tlist .frag .ts, #tlist .sysline')].map(x => x.textContent)")
        check("markering staat tussen de fragmenten op tijd", any("Besluit" in x for x in fr), fr)
        # verder opnemen → tweede audiodeel, duur zonder de gestopte tijd
        pg.wait_for_timeout(1500)
        pg.locator("#contbtn").click(); pg.wait_for_timeout(4000)
        pg.get_by_role("button", name="Stop opname").click(); pg.wait_for_timeout(1500)
        d2 = secs(pg.locator("#statuspill").inner_text())
        check("verder opnemen: duur = beide opnames, zonder de gestopte tijd", d1 + 3 <= d2 <= d1 + 6, (d1, d2))
        pg.wait_for_timeout(10500)
        check("tweede keer geen toestemmingsvraag meer", dlg(pg).count() == 0)
        pg.wait_for_timeout(1500)
        runs = pg.evaluate("window.__trRuns"); cv = convs(pg)[0]
        check("alleen het nieuwe audiodeel uitgeschreven", len(runs) == 2 and len(cv["audio"]) == 2 and all(a["done"] for a in cv["audio"]), runs)
        tl = pg.locator("#tlist").inner_text()
        check("één transcript: deel 2 na de naad", tl.index("Deel 1 zin 1.") < tl.index("[opname gestopt") < tl.index("Deel 2 zin 1."))
        f2t = [x["t"] for x in cv["items"] if x["kind"] == "frag" and x["text"].startswith("Deel 2")]
        check("tijden deel 2 beginnen na deel 1", f2t and min(f2t) >= cv["audio"][1]["t"] and cv["audio"][1]["t"] >= d1 * 1000 - 1500, (f2t, cv["audio"]))
        # afspelen en springen
        pg.get_by_role("button", name=re.compile(r"^Luister vanaf")).last.click(); pg.wait_for_timeout(1200)
        pl = pg.evaluate("(() => { const a = document.getElementById('player'); return [a.src.startsWith('blob:'), a.currentTime, a.paused]; })()")
        check("tik op tijd: speelt het juiste stuk af (blob), positie na het eerste stuk", pl[0] and secs(pg.locator("#playtime").inner_text().split("/")[0]) >= d1 - 1, (pl, pg.locator("#playtime").inner_text()))
        with pg.expect_download() as dl:
            pg.get_by_role("button", name="Download audio").click()
        check("download audio (.webm)", dl.value.suggested_filename.endswith(".webm") and "audio" in dl.value.suggested_filename, dl.value.suggested_filename)
        # besluit 33: pin houdt audio vast; zonder pin weg zodra transcript + verslag klaar zijn
        pg.get_by_role("button", name="Audio bewaren").click()
        set_key(pg, "sk-ant-test-fix11"); make_report(pg)
        check("met 'Audio bewaren' blijft audio na verslag", len(audio_keys(pg)) >= 2 and pg.locator(".audiocard").count() == 1)
        pg.get_by_role("button", name="Niet meer bewaren").click()
        make_report(pg); set_key(pg, "")
        check("zonder pin: audio automatisch verwijderd na transcript + verslag, transcript blijft", len(audio_keys(pg)) == 0 and pg.locator(".audiocard").count() == 0
              and "Audio automatisch verwijderd" in pg.locator("#toasts").inner_text() and "Deel 2 zin 1." in pg.locator("#tlist").inner_text())
        # tweede gesprek: onderbreking (app op achtergrond) → nieuw audiodeel; handmatig verwijderen
        pg.get_by_role("button", name="Terug", exact=True).click()
        pg.get_by_role("button", name="Nieuw gesprek").click()
        pg.locator(".sticky-bottom .check input").check()
        pg.get_by_role("button", name="Start opname").click(); pg.wait_for_timeout(2500)
        pg.evaluate("() => { Object.defineProperty(document, 'hidden', { configurable: true, get: () => true }); document.dispatchEvent(new Event('visibilitychange')); }")
        pg.wait_for_timeout(800)
        check("onderbreking: status ONDERBROKEN", "ONDERBROKEN" in pg.locator("#hdr").inner_text())
        pg.evaluate("() => { Object.defineProperty(document, 'hidden', { configurable: true, get: () => false }); document.dispatchEvent(new Event('visibilitychange')); }")
        pg.wait_for_timeout(2500)
        check("terug: automatisch hervat", "NEEMT OP" in pg.locator("#hdr").inner_text())
        pg.wait_for_timeout(700)
        pg.get_by_role("button", name="Stop opname").click(); pg.wait_for_timeout(1500)
        cv2 = [c for c in convs(pg) if c["id"] != cv["id"]][0]
        check("onderbreking gaf een tweede audiodeel + onderbrekingsregel", len(cv2["audio"]) == 2 and "[onderbreking" in pg.locator("#tlist").inner_text(), cv2.get("audio"))
        pg.reload(); pg.wait_for_timeout(1500)
        check("na herladen: gesprekken + audio bewaard", st(pg)["convs"] == 2 and len(audio_keys(pg)) >= 2)
        pg.locator(".convitem").first.click(); pg.wait_for_timeout(300)
        check("na herladen: nog niet uitgeschreven → knop Uitschrijven", pg.locator("#trbtn").count() == 1)
        pg.get_by_role("button", name="Audio verwijderen").click(); dlg(pg).get_by_role("button", name="Verwijder audio").click(); pg.wait_for_timeout(600)
        check("handmatig 'Audio verwijderen' (met waarschuwing niet-uitgeschreven)", len(audio_keys(pg)) == 0 and "Audio verwijderd op" in pg.locator("main").inner_text())
        # instellingen: modelkeuze en opslag
        pg.get_by_role("button", name="Privacy en instellingen", exact=False).click(); pg.wait_for_timeout(500)
        m = pg.locator("main").inner_text()
        check("Instellingen: spraakmodel Base/Small, opslagruimte", "Small (alleen aanbevolen op laptop)" in m and "gebruikt" in m and "Spraakmodel" in m, m[-400:])
        pg.get_by_role("button", name="Small (alleen aanbevolen op laptop)").click()
        check("modelkeuze onthouden", "small" in pg.evaluate("localStorage.getItem('digivoice.spraakmodel')"))
        check("geen CSP-schendingen", not csp, csp[:3])
        check("412: geen console-errors", not errs, "; ".join(errs[:3]))
        ctx.close()

        # offline na (gemockte) modelcache: opnemen + uitschrijven zonder netwerk
        ctx = browser.new_context(viewport={"width": 412, "height": 900}); ctx.grant_permissions(["microphone"], origin=BASE.rstrip("/"))
        ctx.add_init_script(FAKE_WORKER)
        ctx.add_init_script("localStorage.setItem('digivoice.spraakmodel', JSON.stringify({ model: 'base', consent: { 'onnx-community/whisper-base': true }, liveTr: false }))")
        pg = ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(BASE); pg.wait_for_timeout(500)
        pg.evaluate("navigator.serviceWorker.ready.then(() => true)"); pg.reload(); pg.wait_for_timeout(800)
        ctx.set_offline(True); pg.reload(); pg.wait_for_timeout(1000)
        check("offline: app opent", "fix-14" in pg.locator("#hdr").inner_text())
        pg.locator(".modecard").nth(1).click()
        pg.get_by_role("button", name="Nieuw gesprek").click()
        pg.locator(".sticky-bottom .check input").check()
        pg.get_by_role("button", name="Start opname").click(); pg.wait_for_timeout(3000)
        pg.get_by_role("button", name="Stop opname").click(); pg.wait_for_timeout(12500)
        check("offline: opnemen + uitschrijven (model in cache, gemockt)", "Deel 1 zin 1." in pg.locator("#tlist").inner_text())
        check("offline: geen fouten", not errs, "; ".join(errs[:3]))
        ctx.set_offline(False); ctx.close()

        # echte worker: laadt transformers.js uit vendor/; model downloaden faalt in deze omgeving → nette melding
        ctx = browser.new_context(viewport={"width": 1366, "height": 800}); ctx.grant_permissions(["microphone"], origin=BASE.rstrip("/"))
        ctx.add_init_script("localStorage.setItem('digivoice.spraakmodel', JSON.stringify({ model: 'base', consent: { 'onnx-community/whisper-base': true }, liveTr: false }))")
        pg = ctx.new_page(); errs = []; csp = []
        pg.on("console", lambda m: (csp.append(m.text) if CSP_RE.search(m.text) else None, errs.append(m.text) if m.type == "error" else None))
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(BASE); pg.wait_for_timeout(800)
        ok = pg.evaluate("""() => new Promise(res => { const w = new Worker('transcribe-worker.js', { type: 'module' }); w.onerror = e => res('error: ' + e.message);
            w.onmessage = e => res(e.data); w.postMessage({ type: 'run', audio: new Float32Array(16000) }); setTimeout(() => res('timeout'), 15000); })""")
        check("echte worker: module + vendor/transformers.js laden (antwoordt 'model niet geladen')", isinstance(ok, dict) and ok.get("type") == "error" and "model niet geladen" in ok.get("message", ""), ok)
        pg.locator(".modecard").nth(1).click()
        pg.get_by_role("button", name="Nieuw gesprek").click()
        pg.locator(".sticky-bottom .check input").check()
        pg.get_by_role("button", name="Start opname").click(); pg.wait_for_timeout(2500)
        pg.get_by_role("button", name="Stop opname").click()
        msg = ""
        for _ in range(60):
            pg.wait_for_timeout(500)
            if pg.locator(".notice.err, .trstatus.err").count(): msg = pg.locator(".notice.err, .trstatus.err").first.inner_text(); break
        check("zonder internet naar Hugging Face: nette melding, audio bewaard", "spraakmodel kon niet worden gedownload" in msg and "audio is bewaard" in msg, msg)
        check("echte worker: geen CSP-schendingen", not csp, csp[:3])
        errs[:] = [e for e in errs if "huggingface" not in e.lower() and "Failed to load resource" not in e and "net::" not in e]
        check("1366: geen console-errors (behalve geblokkeerd netwerk)", not errs, "; ".join(errs[:3]))
        ctx.close(); browser.close()
finally:
    srv.terminate()

failed = [r for r in results if not r[1]]
print(f"\n{len(results) - len(failed)}/{len(results)} geslaagd")
sys.exit(1 if failed else 0)
