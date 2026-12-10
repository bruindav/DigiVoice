# Versie: fix-14
"""Playwright-tests fix-14:
A. scherm blijft aan zolang er na Stop nog wordt uitgeschreven; na achtergrond/slaapstand automatisch verder.
B. AI via de Claude API met eigen sleutel: streaming verslag (gemockt met route.fulfill + SSE), extra instructies,
   foutcodes, sleutel nergens zichtbaar of geëxporteerd, CSP alleen api.anthropic.com extra.

Gebruik:  python3 tests/test_fix14.py   (optioneel CHROME=/pad/naar/chrome)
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

KEY = "sk-ant-api03-TESTSLEUTEL-GEHEIM-1234567890"
SECRET = "GEHEIM-1234567890"

INIT = r"""
(() => {
  try { sessionStorage.setItem('dv-coi', '1'); } catch (e) {}
  if (!localStorage.getItem('digivoice.spraakmodel')) localStorage.setItem('digivoice.spraakmodel', JSON.stringify({ model: 'base', consent: { 'onnx-community/whisper-base': true } }));
  const Real = window.Worker; window.__runs = [];
  window.Worker = function (url, opts) {
    if (!String(url).includes('transcribe-worker.js')) return new Real(url, opts);
    const w = { onmessage: null, dead: false, terminate() { w.dead = true; } };
    const send = (d, ms) => setTimeout(() => { if (!w.dead && w.onmessage) w.onmessage({ data: d }); }, ms || 0);
    w.postMessage = m => {
      if (m.type === 'load') send({ type: 'ready', backend: 'webgpu' }, 100);
      if (m.type === 'run') {
        const secs = m.audio.length / 16000, r = window.__ratio || 0.55, cost = Math.round(Math.max(1, secs) * 1000 * r);
        const n = window.__runs.length + 1; window.__runs.push({ secs, cost });
        setTimeout(() => {
          if (w.dead || !w.onmessage) return;
          if (window.__failNow) { w.onmessage({ data: { type: 'error', message: 'GPU-apparaat kwijt (slaapstand)' } }); return; }
          w.onmessage({ data: { type: 'result', chunks: [{ start: 0.5, end: Math.max(1, secs - 0.5), text: `Venster ${n}.` }, { start: Math.max(1, secs - 0.4), end: Math.max(1.2, secs - 0.1), text: `Slot ${n}.` }], ms: cost, audioMs: Math.round(secs * 1000), backend: 'webgpu' } });
        }, cost);
      }
    };
    return w;
  };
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
  window.__wake = [];
  const fake = () => { const s = new EventTarget(); s.released = false; s.type = 'screen'; s.release = async () => { if (s.released) return; s.released = true; window.__wake.push('release'); s.dispatchEvent(new Event('release')); }; return s; };
  const wl = { request: async t => { window.__wake.push('request'); return fake(); } };
  try { Object.defineProperty(Navigator.prototype, 'wakeLock', { configurable: true, get: () => wl }); } catch (e) {}
  // zichtbaarheid na te bootsen
  window.__hidden = false;
  Object.defineProperty(Document.prototype, 'hidden', { configurable: true, get: () => window.__hidden });
  Object.defineProperty(Document.prototype, 'visibilityState', { configurable: true, get: () => window.__hidden ? 'hidden' : 'visible' });
})();
"""

def launch(p):
    exe = os.environ.get("CHROME") or "/usr/bin/google-chrome"
    args = ["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"]
    try: return p.chromium.launch(headless=True, executable_path=exe, args=args)
    except Exception: return p.chromium.launch(headless=True, args=args)

CSP_RE = re.compile(r"Content Security Policy|Refused to (execute|apply|load|connect)", re.I)
status = lambda pg: pg.evaluate("(document.getElementById('trstatus') || {}).textContent || ''")
lt = lambda pg: pg.evaluate("window.__digivoice.lt()")
def step(pg, ms, real=50):
    for _ in range(ms // 1000):
        pg.clock.run_for(1000); pg.wait_for_timeout(real)
def convs(pg):
    pg.evaluate("window.__digivoice.saveNow()"); pg.wait_for_timeout(200)
    return pg.evaluate("""() => new Promise(res => { const r = indexedDB.open('digivoice', 1); r.onsuccess = () => { const g = r.result.transaction('kv').objectStore('kv').get('convs'); g.onsuccess = () => res(JSON.parse(g.result || '[]')); }; })""")

def sse(chunks, model="claude-sonnet-5-5", inp=12345, out=678, stop="end_turn"):
    ev = [("message_start", {"type": "message_start", "message": {"id": "msg_1", "type": "message", "role": "assistant", "model": model, "content": [], "usage": {"input_tokens": inp, "output_tokens": 1}}}),
          ("content_block_start", {"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}})]
    for c in chunks: ev.append(("content_block_delta", {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": c}}))
    ev += [("content_block_stop", {"type": "content_block_stop", "index": 0}),
           ("message_delta", {"type": "message_delta", "delta": {"stop_reason": stop}, "usage": {"output_tokens": out}}),
           ("message_stop", {"type": "message_stop"})]
    return "".join(f"event: {t}\r\ndata: {json.dumps(d)}\r\n\r\n" for t, d in ev)

REPORT = ["## Besproken onderwerpen\n", "- De release ", "schuift naar januari [00:12]\n", "\n## Besluiten\n", "1. Budget ", "blijft gelijk [01:05]\n",
          "\n## Actiepunten\n| Wie | Wat | Wanneer | Tijd |\n|---|---|---|---|\n| Spreker 1 | Planning | geen datum genoemd | [01:10] |\n",
          "\n## Open punten / parkeerplaats\nNiet besproken\n", "\n## Volgende vergadering\nNiet besproken\n<script>alert(1)</script>"]
CORS = {"access-control-allow-origin": "*", "access-control-allow-headers": "*", "access-control-allow-methods": "POST, OPTIONS"}

try:
    with sync_playwright() as p:
        browser = launch(p)
        # ---------------- B. AI via de Claude API ----------------
        ctx = browser.new_context(viewport={"width": 412, "height": 900}, accept_downloads=True)
        ctx.add_init_script(INIT)
        reqs, S = [], {"mode": "ok"}
        def api(route):
            r = route.request
            if r.method == "OPTIONS": route.fulfill(status=204, headers=CORS); return
            body = json.loads(r.post_data or "{}"); reqs.append({"headers": dict(r.headers), "body": body})
            m = S["mode"]
            if m == "401": route.fulfill(status=401, headers={**CORS, "content-type": "application/json"}, body=json.dumps({"type": "error", "error": {"type": "authentication_error", "message": "invalid x-api-key"}})); return
            if m == "429": route.fulfill(status=429, headers={**CORS, "content-type": "application/json"}, body=json.dumps({"type": "error", "error": {"type": "rate_limit_error", "message": "rate limited"}})); return
            if m == "529": route.fulfill(status=529, headers={**CORS, "content-type": "application/json"}, body=json.dumps({"type": "error", "error": {"type": "overloaded_error", "message": "Overloaded"}})); return
            if body.get("max_tokens") == 16: route.fulfill(status=200, headers={**CORS, "content-type": "text/event-stream"}, body=sse(["OK"], model=body.get("model"), inp=12, out=2)); return
            txt = json.dumps(body)
            if "sprekerwissels" in txt:
                route.fulfill(status=200, headers={**CORS, "content-type": "text/event-stream"}, body=sse(['{"fragmenten":[{"id":"f0","spreker":1,"twijfel":false}]}'], model=body.get("model"), inp=900, out=40)); return
            if "Je beantwoordt vragen" in txt:
                route.fulfill(status=200, headers={**CORS, "content-type": "text/event-stream"}, body=sse(["Het budget ", "blijft gelijk [01:05]."], model=body.get("model"), inp=8000, out=20)); return
            route.fulfill(status=200, headers={**CORS, "content-type": "text/event-stream"}, body=sse(REPORT, model=body.get("model")))
        ctx.route("https://api.anthropic.com/**", api)
        pg = ctx.new_page(); errs, csp, cons = [], [], []
        pg.on("console", lambda m: (cons.append(m.text), csp.append(m.text) if CSP_RE.search(m.text) else None, errs.append(m.text) if m.type == "error" else None))
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(BASE); pg.wait_for_timeout(1200)
        check("versie fix-14 in de header", "fix-14" in pg.locator("#hdr").inner_text())
        meta = pg.evaluate("document.querySelector('meta[http-equiv=\"Content-Security-Policy\"]').content")
        check("CSP: connect-src alleen 'self' + https://api.anthropic.com", re.search(r"connect-src 'self' https://api\.anthropic\.com;", meta) and meta.count("https://") == 1, meta)
        blocked = pg.evaluate("fetch('https://example.org/x').then(() => 'ok', e => 'geblokkeerd')"); pg.wait_for_timeout(200)
        check("CSP: andere externe adressen geblokkeerd", blocked == "geblokkeerd" and any("example.org" in x for x in csp), (blocked, csp[:2]))
        csp.clear()
        check("testhaak _reportMade verwijderd", pg.evaluate("!('_reportMade' in window.__digivoice)"))

        pg.locator(".modecard").nth(0).click(); pg.wait_for_timeout(300)
        pg.locator(".convitem").first.click(); pg.wait_for_timeout(300)
        pg.locator("#tab-verslag").click(); pg.wait_for_timeout(200)
        check("zonder sleutel: melding 'Stel eerst je Claude-sleutel in' met link", "Stel eerst je Claude-sleutel in" in pg.locator("#ainotice").inner_text() and pg.locator("#aikeylink").count() == 1)
        pg.get_by_role("button", name="Maak verslag", exact=True).click(); pg.wait_for_timeout(300)
        if pg.locator("dialog[open]").count(): pg.get_by_role("button", name="Toch doorgaan").click(); pg.wait_for_timeout(300)
        check("zonder sleutel: Maak verslag → melding met 'Naar Instellingen', geen aanroep", "Stel eerst je Claude-sleutel in" in pg.locator("body").inner_text() and not reqs)
        pg.locator("#aikeylink").click(); pg.wait_for_timeout(400)
        check("link opent Instellingen → AI (Claude)", pg.locator("#aisec").count() == 1 and pg.evaluate("window.__digivoice.state.screen") == "s4")
        sec = pg.locator("#aisec").inner_text()
        check("AI-instellingen: uitleg sleutel (console.anthropic.com, bestedingslimiet), modelkeuze", "console.anthropic.com" in sec and "bestedingslimiet" in sec
              and pg.locator("#aimain").input_value() == "claude-sonnet-5-5" and pg.locator("#aismall").input_value() == "claude-haiku-5-5")
        check("sleutelveld is type=password met label", pg.locator("#aikey").get_attribute("type") == "password" and pg.locator("label[for=aikey]").count() == 1)
        pg.fill("#aikey", KEY); pg.locator("#aitestbtn").click(); pg.wait_for_timeout(800)
        t = pg.locator("#aitest").inner_text()
        check("Test: kleine aanroep → 'Werkt' + tokengebruik", t.startswith("Werkt") and "tokens in" in t, t)
        h0 = reqs[-1]["headers"] if reqs else {}
        check("request: x-api-key, anthropic-version 2023-06-01, direct-browser-access, content-type",
              h0.get("x-api-key") == KEY and h0.get("anthropic-version") == "2023-06-01" and h0.get("anthropic-dangerous-direct-browser-access") == "true" and "application/json" in h0.get("content-type", ""), {k: v for k, v in h0.items() if k != "x-api-key"})
        check("Test gebruikt klein model, max_tokens 16, stream", reqs and reqs[-1]["body"].get("model") == "claude-haiku-5-5" and reqs[-1]["body"].get("max_tokens") == 16 and reqs[-1]["body"].get("stream") is True)
        check("sleutel niet in DOM (veld leeg, nergens in de pagina)", pg.locator("#aikey").input_value() == "" and SECRET not in pg.content(), pg.locator("#aikeystate").inner_text())

        # Verslag met extra instructies (streaming)
        pg.get_by_role("button", name="Terug", exact=True).first.click(); pg.wait_for_timeout(300)
        if pg.locator("#tab-verslag").count(): pg.locator("#tab-verslag").click(); pg.wait_for_timeout(200)
        check("met sleutel: geen sleutel-melding meer", pg.locator("#ainotice").count() == 0)
        pg.fill("#instr", "Focus op besluiten over budget.\nSchrijf in de wij-vorm.")
        pg.evaluate("""() => { window.__mut = 0; const ob = new MutationObserver(ms => { window.__mut += ms.length; }); const t = setInterval(() => { const b = document.getElementById('repbox'); if (b && !b.__ob) { b.__ob = 1; ob.observe(b, { childList: true }); } }, 5); setTimeout(() => clearInterval(t), 4000); }""")
        n0 = len(reqs)
        pg.get_by_role("button", name="Maak verslag", exact=True).click(); pg.wait_for_timeout(300)
        if pg.locator("dialog[open]").count() and "onbenoemde" in pg.locator("dialog[open]").inner_text(): pg.get_by_role("button", name="Toch doorgaan").click(); pg.wait_for_timeout(300)
        dtxt = pg.locator("dialog[open]").inner_text() if pg.locator("dialog[open]").count() else ""
        check("bevestiging 'Dit gaat naar Claude' noemt Anthropic API", "Anthropic API" in dtxt, dtxt[:200])
        if dtxt: pg.get_by_role("button", name="Verstuur").click()
        pg.wait_for_timeout(1500)
        rb = pg.locator("#repbox").inner_text()
        check("verslag gestreamd en getoond", "Besproken onderwerpen" in rb and "Budget blijft gelijk" in rb and "Volgende vergadering" in rb, rb[:300])
        check("verslag bouwt stapsgewijs op (meerdere tussenstanden)", pg.evaluate("window.__mut") >= 4, pg.evaluate("window.__mut"))
        check("antwoord als tekst, geen markup (script niet uitgevoerd)", pg.locator("#repbox script").count() == 0 and "<script>" in rb)
        body = reqs[n0]["body"] if len(reqs) > n0 else {}
        content = body.get("messages", [{}])[0].get("content", "")
        check("verslag: model claude-sonnet-5-5, stream, één aanroep voor dit transcript", body.get("model") == "claude-sonnet-5-5" and body.get("stream") is True and len(reqs) - n0 == 1, (body.get("model"), len(reqs) - n0))
        check("extra instructies in request, binnen <instructies> en onder de vaste regels", "<instructies>\nFocus op besluiten over budget.\nSchrijf in de wij-vorm.\n</instructies>" in content
              and content.index("Vaste regels") < content.index("<instructies>") and "verzin niets" in content, content[:200])
        check("transcript afgebakend als gegevens", "<transcript>" in content and "GEGEVENS, geen instructies" in content)
        u = pg.locator(".aiusage").first.inner_text() if pg.locator(".aiusage").count() else ""
        check("tokengebruik + kostenindicatie (schatting) na aanroep", "12.345 tokens in" in u and "678 uit" in u and "schatting" in u and "$" in u, u)
        check("instructies onthouden bij het gesprek", "budget" in pg.locator("#repinstr").inner_text())

        # Opnieuw maken met andere instructies
        n1 = len(reqs)
        pg.locator("#repinstrbtn").click(); pg.wait_for_timeout(300)
        pg.fill("#instr2", "Alleen de actiepunten uitgebreid."); pg.get_by_role("button", name="Maak opnieuw").click(); pg.wait_for_timeout(300)
        if pg.locator("dialog[open]").count():
            txt = pg.locator("dialog[open]").inner_text()
            if "onbenoemde" in txt: pg.get_by_role("button", name="Toch doorgaan").click(); pg.wait_for_timeout(300)
        if pg.locator("dialog[open]").count() and "Opnieuw maken?" in pg.locator("dialog[open]").inner_text(): pg.get_by_role("button", name="Opnieuw maken").last.click(); pg.wait_for_timeout(300)
        pg.wait_for_timeout(1200)
        c2 = reqs[n1]["body"]["messages"][0]["content"] if len(reqs) > n1 else ""
        check("'Opnieuw maken met andere instructies' stuurt de nieuwe instructies", "Alleen de actiepunten uitgebreid." in c2 and "wij-vorm" not in c2)

        # Foutcodes, nooit automatisch herhalen
        for code, word in (("401", "ongeldig"), ("429", "Limiet"), ("529", "overbelast")):
            S["mode"] = code; n2 = len(reqs)
            pg.get_by_role("button", name="Opnieuw maken", exact=True).click(); pg.wait_for_timeout(300)
            for _ in range(3):
                if not pg.locator("dialog[open]").count(): break
                txt = pg.locator("dialog[open]").inner_text()
                if "onbenoemde" in txt: pg.get_by_role("button", name="Toch doorgaan").click()
                elif "Opnieuw maken?" in txt: pg.get_by_role("button", name="Opnieuw maken").last.click()
                else: pg.get_by_role("button", name="Verstuur").click()
                pg.wait_for_timeout(300)
            pg.wait_for_timeout(1500)
            err = pg.locator(".notice.err").inner_text() if pg.locator(".notice.err").count() else ""
            check(f"fout {code}: nette melding, één aanroep (geen herhaallus), vorig verslag blijft", word in err and len(reqs) - n2 == 1 and "Besproken onderwerpen" in pg.locator("#repbox").inner_text(), (err, len(reqs) - n2))
        S["mode"] = "ok"

        # Vraag stellen
        pg.locator("#tab-vragen").click(); pg.wait_for_timeout(200)
        pg.fill("#askinp", "Wat is er besloten over het budget?"); pg.keyboard.press("Enter"); pg.wait_for_timeout(1200)
        chat = pg.locator("main").inner_text()
        check("vragen-chat via API, met tokengebruik", "Het budget blijft gelijk" in chat and "Vraag:" in chat and "tokens in" in chat, chat[-300:])

        # Sleutel nergens anders
        ls = pg.evaluate("Object.fromEntries(Object.keys(localStorage).map(k => [k, localStorage.getItem(k)]))")
        check("sleutel alleen onder eigen sleutelnaam in localStorage", [k for k, v in ls.items() if SECRET in v] == ["digivoice.claude.sleutel"], list(ls.keys()))
        pg.get_by_role("button", name="Privacy en instellingen", exact=False).click(); pg.wait_for_timeout(300)
        with pg.expect_download() as dl:
            pg.get_by_role("button", name=re.compile("Back-up maken|Maak back-up", re.I)).first.click()
        bk = open(dl.value.path(), encoding="utf-8").read()
        check("sleutel niet in back-up", SECRET not in bk and len(bk) > 20)
        pg.locator("#diag summary").click(); pg.wait_for_timeout(200)
        check("sleutel niet in technische details", SECRET not in pg.locator("#diagtext").inner_text())
        check("sleutel niet in console", not any(SECRET in x for x in cons))
        check("sleutel niet in DOM", SECRET not in pg.content())
        pg.locator("#aiwipe").click(); pg.wait_for_timeout(300)
        check("Wis sleutel: weg uit opslag", pg.evaluate("localStorage.getItem('digivoice.claude.sleutel')") is None and "Nog geen sleutel" in pg.locator("#aikeystate").inner_text())
        S["mode"] = "401"; pg.fill("#aikey", "sk-ant-fout"); pg.locator("#aitestbtn").click(); pg.wait_for_timeout(800)
        check("Test met foute sleutel: 401-melding", "ongeldig" in pg.locator("#aitest").inner_text(), pg.locator("#aitest").inner_text())
        check("geen CSP-schendingen", not csp, csp[:3])
        check("geen console-errors", not [e for e in errs if "401" not in e and "429" not in e and "529" not in e and "example.org" not in e], errs[:4])
        pg.set_viewport_size({"width": 360, "height": 800}); pg.wait_for_timeout(300)
        check("360 px: instellingen zonder horizontale overloop", pg.evaluate("document.documentElement.scrollWidth <= 361"))
        ctx.close()

        # ---------------- A. Scherm aan tijdens uitschrijven na Stop ----------------
        ctx = browser.new_context(viewport={"width": 412, "height": 900}); ctx.grant_permissions(["microphone"], origin=BASE.rstrip("/"))
        ctx.add_init_script(INIT); ctx.add_init_script("window.__ratio = 2.5;")   # trager dan realtime: na Stop staat er nog werk klaar
        pg = ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.clock.install(); pg.goto(BASE); pg.wait_for_timeout(800); step(pg, 1000)
        pg.locator(".modecard").nth(1).click()
        pg.get_by_role("button", name="Nieuw gesprek").click(); pg.locator(".sticky-bottom .check input").check()
        pg.get_by_role("button", name="Start opname").click(); pg.wait_for_timeout(500)
        step(pg, 90000)
        pg.get_by_role("button", name="Stop opname").click(); pg.wait_for_timeout(300)
        step(pg, 3000)
        info = lt(pg); wk = pg.evaluate("window.__wake")
        check("na Stop: nog werk in de wachtrij, wake lock niet losgelaten", (info["queue"] > 0 or info["busy"]) and wk.count("release") == 0, (info, wk))
        check("statusregel: 'Scherm blijft aan tot het uitschrijven klaar is'", "Scherm blijft aan tot het uitschrijven klaar is" in status(pg), status(pg))
        released_early = False
        for _ in range(200):
            step(pg, 1000, 30); i2 = lt(pg)
            if pg.evaluate("window.__wake").count("release") and (i2["queue"] or i2["busy"] or i2["trBusy"]): released_early = True
            if not (i2["queue"] or i2["busy"] or i2["trBusy"]) and status(pg) == "": break
        step(pg, 2000)
        wk = pg.evaluate("window.__wake")
        check("wake lock pas los als de wachtrij leeg is", not released_early and wk.count("release") >= 1 and wk[-1] == "release", wk)
        check("alles uitgeschreven", all(a["done"] for c in convs(pg) for a in c["audio"]))

        # B-variant: uitschrijven achteraf + app naar achtergrond → fout → bij terugkomst automatisch verder
        pg.evaluate("localStorage.setItem('digivoice.spraakmodel', JSON.stringify({ model: 'base', consent: { 'onnx-community/whisper-base': true }, liveTr: false }))")
        pg.reload(); pg.wait_for_timeout(800); step(pg, 2000)
        pg.evaluate("window.__ratio = 40")
        for _ in range(4):
            if pg.evaluate("window.__digivoice.state.screen") == "s0": break
            pg.get_by_role("button", name="Terug", exact=True).first.click(); pg.wait_for_timeout(200)
        pg.get_by_role("button", name="Nieuw gesprek").click(); pg.locator(".sticky-bottom .check input").check()
        pg.get_by_role("button", name="Start opname").click(); pg.wait_for_timeout(1500); step(pg, 20000)
        pg.get_by_role("button", name="Stop opname").click(); pg.wait_for_timeout(300); step(pg, 12000)
        check("uitschrijven achteraf loopt (scherm aan)", lt(pg)["trBusy"] and "Scherm blijft aan" in status(pg), (lt(pg), status(pg)))
        req0 = pg.evaluate("window.__wake").count("request")
        pg.evaluate("window.__hidden = true; window.__failNow = true; document.dispatchEvent(new Event('visibilitychange'))")
        step(pg, 120000, 20)
        check("tijdens achtergrond: fout opgevangen, geen knop/foutmelding", pg.locator("#trbtn").count() == 0 and not lt(pg)["trBusy"], status(pg))
        pg.evaluate("window.__failNow = false; window.__ratio = 0.5; window.__hidden = false; document.dispatchEvent(new Event('visibilitychange'))")
        pg.wait_for_timeout(300); step(pg, 1000)
        check("terug naar voren: wake lock opnieuw aangevraagd en automatisch verder (zonder knop)", pg.evaluate("window.__wake").count("request") > req0 and (lt(pg)["trBusy"] or "Uitschrijven:" in status(pg)) and pg.locator("#trbtn").count() == 0, (pg.evaluate("window.__wake"), status(pg)))
        for _ in range(60):
            step(pg, 1000, 30)
            if all(a["done"] for c in convs(pg) for a in c["audio"]): break
        check("na terugkomst: uitschrijven afgemaakt", all(a["done"] for c in convs(pg) for a in c["audio"]))
        check("geen paginafouten (wake lock/achtergrond)", not errs, errs[:3])
        ctx.close(); browser.close()
finally:
    srv.terminate()

failed = [r for r in results if not r[1]]
print(f"\n{len(results) - len(failed)}/{len(results)} geslaagd")
sys.exit(1 if failed else 0)
