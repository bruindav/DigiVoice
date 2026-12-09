// Versie: fix-9
// DigiVoice route 2 (PWA) – platform-adapters. Geen gebruikersdata, geen externe verbindingen.
// - Spraak: Web Speech API (webkitSpeechRecognition) met dezelfde interface als de artifact-capability `dictation`
// - Service worker: registratie + melding bij een nieuwe versie
// - Installeren: beforeinstallprompt
'use strict';
window.DVP = (() => {
  /* ---------- Spraak (Web Speech API) ----------
     Interface: start() → Promise, stop() → Promise, onPartial/onFinal/onState(fn), setLang('nl-NL'|'en-US').
     Chrome stopt een continue herkenning zelf na stilte; zolang er wordt opgenomen herstart de adapter automatisch,
     maar nooit in een snelle lus (max. 5 herstarts per 10 s) en niet als de pagina verborgen is. */
  function makeWebSpeech() {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) return null;
    const H = { p: [], f: [], s: [] };
    const emit = (k, v) => H[k].forEach(fn => { try { fn(v); } catch (e) { console.error(e); } });
    let r = null, want = false, listening = false, lang = 'nl-NL', lastErr = '', restarts = [];
    let pendingStart = null, pendingStop = null;
    const FATAL = ['not-allowed', 'service-not-allowed', 'audio-capture', 'language-not-supported'];
    function create() {
      const x = new SR();
      x.lang = lang; x.continuous = true; x.interimResults = true; x.maxAlternatives = 1;
      x.onstart = () => {
        listening = true; lastErr = '';
        if (pendingStart) { pendingStart.res(); pendingStart = null; }
        emit('s', { state: 'listening' });
      };
      x.onresult = e => {
        let interim = '';
        for (let i = e.resultIndex; i < e.results.length; i++) {
          const res = e.results[i]; const t = res[0] ? res[0].transcript : '';
          if (res.isFinal) emit('f', { text: t }); else interim += t;
        }
        emit('p', { text: interim });
      };
      x.onerror = e => {
        lastErr = (e && e.error) || 'error';
        if (pendingStart && FATAL.includes(lastErr)) {
          const code = lastErr === 'not-allowed' || lastErr === 'service-not-allowed' ? 'not_granted' : lastErr;
          pendingStart.rej({ code, message: lastErr }); pendingStart = null; want = false;
        }
      };
      x.onend = () => {
        listening = false;
        const t = Date.now(); restarts = restarts.filter(v => t - v < 10000);
        if (want && !document.hidden && !FATAL.includes(lastErr) && restarts.length < 5) {
          restarts.push(t);
          try { r = create(); r.start(); return; } catch (e) { /* valt door naar idle */ }
        }
        const wasWanted = want; want = false;
        if (pendingStop) { const f = pendingStop; pendingStop = null; emit('s', { state: 'idle', reason: 'stopped' }); f(); return; }
        if (pendingStart) { pendingStart.rej({ code: lastErr || 'ended' }); pendingStart = null; return; }
        if (wasWanted) emit('s', { state: 'idle', reason: document.hidden ? 'hidden' : (lastErr || 'ended') });
      };
      return x;
    }
    return {
      webSpeech: true,
      setLang(l) { if (typeof l === 'string' && /^[a-z]{2}-[A-Z]{2}$/.test(l)) lang = l; },
      start() {
        return new Promise((res, rej) => {
          if (listening) { want = true; res(); return; }
          want = true; restarts = []; lastErr = '';
          pendingStart = { res, rej };
          try { r = create(); r.start(); } catch (e) { pendingStart = null; want = false; rej({ code: 'start_failed', message: String(e && e.message || e) }); }
        });
      },
      stop() {
        want = false;
        return new Promise(res => {
          if (!r || !listening) { res(); return; }
          pendingStop = res;
          try { r.stop(); } catch (e) { pendingStop = null; res(); }
          setTimeout(() => { if (pendingStop === res) { pendingStop = null; res(); } }, 2000);   // nooit blijven hangen
        });
      },
      onPartial(fn) { H.p.push(fn); }, onFinal(fn) { H.f.push(fn); }, onState(fn) { H.s.push(fn); },
    };
  }

  /* ---------- Service worker ---------- */
  function registerSW(onUpdate) {
    if (!('serviceWorker' in navigator)) return;
    let refreshing = false;
    navigator.serviceWorker.addEventListener('controllerchange', () => { if (refreshing) return; refreshing = true; location.reload(); });
    navigator.serviceWorker.register('sw.js').then(reg => {
      const offer = w => { if (w && navigator.serviceWorker.controller) onUpdate(() => w.postMessage({ type: 'SKIP_WAITING' })); };
      if (reg.waiting) offer(reg.waiting);
      reg.addEventListener('updatefound', () => {
        const w = reg.installing; if (!w) return;
        w.addEventListener('statechange', () => { if (w.state === 'installed') offer(w); });
      });
      setInterval(() => { reg.update().catch(() => {}); }, 60 * 60 * 1000);
    }).catch(e => console.warn('service worker', e));
  }

  /* ---------- Installeren ---------- */
  let deferred = null; const installListeners = [];
  window.addEventListener('beforeinstallprompt', e => { e.preventDefault(); deferred = e; installListeners.forEach(f => f()); });
  window.addEventListener('appinstalled', () => { deferred = null; installListeners.forEach(f => f()); });
  const standalone = () => { try { return window.matchMedia('(display-mode: standalone)').matches || navigator.standalone === true; } catch (e) { return false; } };
  async function promptInstall() {
    if (!deferred) return 'unavailable';
    const e = deferred; deferred = null;
    try { await e.prompt(); const c = await e.userChoice; return c && c.outcome; } catch (err) { return 'error'; } finally { installListeners.forEach(f => f()); }
  }

  /* ---------- Blijvende opslag ---------- */
  async function persistStorage() {
    try { if (!navigator.storage || !navigator.storage.persist) return null; if (await navigator.storage.persisted()) return true; return await navigator.storage.persist(); }
    catch (e) { return null; }
  }
  async function isPersisted() { try { return navigator.storage && navigator.storage.persisted ? await navigator.storage.persisted() : null; } catch (e) { return null; } }

  return { makeWebSpeech, registerSW, canInstall: () => !!deferred, onInstallChange: f => installListeners.push(f), promptInstall, standalone, persistStorage, isPersisted };
})();
