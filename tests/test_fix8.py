# Versie: fix-9
"""Playwright-tests fix-8: opnameduur telt alleen echt opgenomen tijd (pauze, onderbreking en gestopte periode niet).
Gebruikt een nepklok (page.clock). Gebruik:  python3 tests/test_fix8.py
"""
import datetime, os, pathlib, re, sys
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
URL = (ROOT / "artifact" / "index.html").as_uri()   # fix-9: route 1 staat bevroren in artifact/
results = []
def check(name, cond, info=""):
    results.append((name, bool(cond))); print(("PASS " if cond else "FAIL ") + name + (f"  [{info}]" if info and not cond else ""))

MOCK = r"""
(() => {
  const H = { p: [], f: [], s: [] };
  const M = window.__mock = { prompts: [] };
  M.emit = (k, v) => H[k].forEach(fn => fn(v));
  const dictation = {
    start() { return new Promise(r => setTimeout(() => { M.emit('s', { state: 'listening' }); r(); }, 30)); },
    stop() { return new Promise(r => setTimeout(() => { M.emit('s', { state: 'idle', reason: 'stopped' }); r(); }, 30)); },
    onPartial(fn) { H.p.push(fn); }, onFinal(fn) { H.f.push(fn); }, onState(fn) { H.s.push(fn); },
  };
  const sample = async (input, o = {}) => { M.prompts.push(String(input)); const m = String(input).match(/\[(\d\d:\d\d)\] Na de onderbreking/); const t = '## Besluiten\n1. Iets [' + (m ? m[1] : '00:00') + ']'; o.onText && o.onText({ text: t }); return { text: t }; };
  sample.json = async () => ({ fragmenten: [] });
  const caps = { dictation, sample, downloads: { async save() {} } };
  window.claude = { use: name => new Promise(r => setTimeout(() => r(caps[name] || null), 50)) };
})();
"""
def secs(txt):
    m = re.search(r"(\d+):(\d\d)(?::(\d\d))?", txt); a = [int(x) for x in m.groups() if x is not None]
    return a[0] * 60 + a[1] if len(a) == 2 else a[0] * 3600 + a[1] * 60 + a[2]
def final(pg, t): pg.evaluate("t => window.__mock.emit('f', {text: t})", t)

with sync_playwright() as p:
    exe = os.environ.get("CHROME") or "/usr/bin/google-chrome"
    browser = p.chromium.launch(headless=True, executable_path=exe)
    ctx = browser.new_context(viewport={"width": 412, "height": 900}); pg = ctx.new_page(); errs = []
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.add_init_script(MOCK)
    pg.clock.install(time=datetime.datetime(2026, 12, 9, 10, 0, 0))
    pg.goto(URL); pg.wait_for_timeout(500)
    check("versie fix-8", "fix-8" in pg.locator("#hdr").inner_text())
    pg.locator(".modecard").nth(1).click()
    pg.get_by_role("button", name="Nieuw gesprek").click()
    pg.locator(".sticky-bottom .check input").check()
    pg.get_by_role("button", name="Start opname").click(); pg.wait_for_timeout(200)
    pg.clock.fast_forward("01:00"); final(pg, "Na een minuut opnemen.")
    pg.clock.fast_forward("01:00")                       # 2 min opgenomen
    pg.wait_for_timeout(700)
    pg.get_by_role("button", name="Pauze").click(); pg.wait_for_timeout(300)
    pg.clock.fast_forward("05:00")                       # 5 min pauze: telt niet
    check("pauze: timer staat stil op ~2:00", 115 <= secs(pg.locator("#bigtimer").inner_text()) <= 125, pg.locator("#bigtimer").inner_text())
    pg.get_by_role("button", name="Hervat opname").first.click(); pg.wait_for_timeout(300)
    pg.clock.fast_forward("01:00"); final(pg, "Na de pauze.")
    # onderbreking (verborgen) 3 min: telt niet
    pg.evaluate("window.__mock.emit('s',{state:'idle',reason:'viewer_stopped'})"); pg.wait_for_timeout(100)
    pg.clock.fast_forward("03:00")
    pg.get_by_role("button", name="Hervat opname").first.click(); pg.wait_for_timeout(300)
    pg.clock.fast_forward("00:30"); final(pg, "Na de onderbreking.")
    pg.wait_for_timeout(700)
    pg.get_by_role("button", name="Stop opname").click(); pg.wait_for_timeout(300)
    d1 = secs(pg.locator("#statuspill").inner_text())
    check("duur na stop ≈ 3:30 (zonder 5 min pauze en 3 min onderbreking)", 205 <= d1 <= 220, d1)
    pg.clock.fast_forward("10:00")                       # 10 min gestopt: telt niet
    pg.wait_for_timeout(200)
    if pg.locator("dialog[open]").count(): pg.locator("dialog[open]").get_by_role("button", name="Annuleer").click()   # automatische sprekerschatting na 10 s
    pg.locator("#contbtn").click(); pg.wait_for_timeout(300)
    check("verder opnemen: timer gaat verder vanaf de opnameduur", d1 <= secs(pg.locator("#bigtimer").inner_text()) <= d1 + 5, pg.locator("#bigtimer").inner_text())
    pg.clock.fast_forward("01:00"); final(pg, "Na verder opnemen.")
    pg.wait_for_timeout(700)
    pg.get_by_role("button", name="Stop opname").click(); pg.wait_for_timeout(300)
    d2 = secs(pg.locator("#statuspill").inner_text())
    check("duur na verder opnemen ≈ 4:30 (zonder 10 min stop)", 265 <= d2 <= 280, (d1, d2))
    ts = [secs(x) for x in pg.evaluate("[...document.querySelectorAll('#tlist .frag .ts')].map(x => x.textContent)")]
    check("tijdstempels oplopend en binnen de opnameduur", ts == sorted(ts) and ts[-1] <= d2 and 255 <= ts[-1], ts)
    tl = pg.locator("#tlist").inner_text()
    check("naad en onderbreking tonen kloktijden", re.search(r"\[opname gestopt 10:\d\d – verder opgenomen 10:\d\d\]", tl) and re.search(r"\[onderbreking 10:\d\d–10:\d\d – niet opgenomen\]", tl) and re.search(r"\[pauze 10:\d\d–10:\d\d\]", tl), tl[:400])
    pg.get_by_role("button", name="Terug", exact=True).click()
    check("startscherm: duur 4 min (niet 23)", "5 min" in pg.locator(".convitem").first.inner_text() or "4 min" in pg.locator(".convitem").first.inner_text(), pg.locator(".convitem").first.inner_text())
    pg.locator(".convitem").first.click()
    # verslag: kop-duur en klik op tijd springt naar fragment
    pg.locator("#tab-verslag").click()
    pg.get_by_role("button", name="Maak verslag", exact=True).click(); pg.wait_for_timeout(100)
    if pg.locator("dialog[open]").count(): pg.locator("dialog[open]").get_by_role("button", name="Verstuur").click()
    pg.wait_for_timeout(300)
    rep = pg.locator("#repbox").inner_text()
    check("verslag-kop: Duur ~5 min, niet incl. pauze/stop", re.search(r"Duur:\s*[45] min", rep) is not None, rep[:300])
    pg.locator("#repbox button.ts").first.click(); pg.wait_for_timeout(400)
    fl = pg.locator(".frag.flash")
    check("klik op tijd in verslag springt naar fragment 'Na de onderbreking'", fl.count() == 1 and "Na de onderbreking" in fl.inner_text(), fl.all_inner_texts())
    pg.locator("#tab-export").click()
    check("geen console-errors", not errs, "; ".join(errs[:3]))
    ctx.close()

    # demo blijft kloppen: tijden zonder de onderbreking, duur zonder gat
    ctx = browser.new_context(viewport={"width": 1366, "height": 800}); pg = ctx.new_page()
    pg.goto(URL); pg.wait_for_timeout(900)
    pg.locator(".modecard").first.click()
    check("demo vergadering: duur 5 min (zonder 2 min onderbreking)", "5 min" in pg.locator(".convitem").first.inner_text(), pg.locator(".convitem").first.inner_text())
    pg.locator(".convitem").first.click()
    ts = [secs(x) for x in pg.evaluate("[...document.querySelectorAll('#tlist .frag .ts')].map(x => x.textContent)")]
    check("demo: tijden oplopend, na onderbreking aansluitend (03:36 → 03:42)", ts == sorted(ts) and 216 in ts and 222 in ts and 342 not in ts, ts)
    check("demo: onderbreking toont kloktijden 10:03–10:05", "[onderbreking 10:03–10:05 – niet opgenomen]" in pg.locator("#tlist").inner_text())
    ctx.close(); browser.close()

failed = [r for r in results if not r[1]]
print(f"\n{len(results) - len(failed)}/{len(results)} geslaagd")
sys.exit(1 if failed else 0)
