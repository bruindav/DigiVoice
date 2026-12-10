// Versie: fix-14
// DigiVoice route 2 (PWA) – platform-adapters. Geen gebruikersdata. Enige externe verbinding: de Claude API (alleen met eigen sleutel, fix-14).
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


  /* ---------- Opnemen met MediaRecorder (fix-11) ----------
     Zelfde interface als de spraak-adapters (start/stop/onState), plus segmenten:
     elke start (en elke 5 minuten) begint een nieuw, los afspeelbaar audiodeel; stukjes van 10 s worden direct
     via putChunk(segId, index, blob) opgeslagen, zodat bij een crash of app-wissel niets verloren gaat.
     Geen live tekst en dus ook geen piepjes of herstarts. */
  function makeRecorder(putChunk) {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia || !window.MediaRecorder) return null;
    const MIMES = ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4;codecs=mp4a.40.2', 'audio/mp4', 'audio/ogg;codecs=opus'];
    const mime = MIMES.find(m => { try { return MediaRecorder.isTypeSupported(m); } catch (e) { return false; } }) || '';
    const H = { s: [], seg: [], segend: [], err: [], pcm: [], pcmend: [] };
    const emit = (k, v) => H[k].forEach(fn => { try { fn(v); } catch (e) { console.error(e); } });
    const SEG_MS = 5 * 60 * 1000, SLICE = 10000;
    let stream = null, mr = null, seg = null, rot = null, actx = null, analyser = null, buf = null, listening = false, peak = 0;
    /* fix-12: PCM-tap voor uitschrijven tijdens de opname. Frames gaan via een AudioWorklet (of ScriptProcessor als terugval)
       naar deze thread en worden hier naar 16 kHz mono teruggebracht (gemiddelde per uitvoersample). */
    let tapOn = false, tapNode = null, sink = null, rs = { ratio: 3, acc: 0, cnt: 0, pos: 0, bound: 3 };
    function pcmIn(block) {
      if (!tapOn || !seg) return;
      const out = new Float32Array(Math.ceil(block.length / rs.ratio) + 2); let o = 0;
      for (let i = 0; i < block.length; i++) {
        rs.acc += block[i]; rs.cnt++; rs.pos += 1;
        if (rs.pos >= rs.bound) { out[o++] = rs.acc / rs.cnt; rs.acc = 0; rs.cnt = 0; rs.bound += rs.ratio; }
      }
      if (o) emit('pcm', { segId: seg.id, pcm: out.slice(0, o) });
    }
    async function openTap() {
      if (!tapOn || !actx) return;
      rs = { ratio: actx.sampleRate / 16000, acc: 0, cnt: 0, pos: 0, bound: actx.sampleRate / 16000 };
      const src = actx.createMediaStreamSource(stream);
      sink = actx.createGain(); sink.gain.value = 0; sink.connect(actx.destination);
      try {
        await actx.audioWorklet.addModule(new URL('pcm-worklet.js', document.baseURI).href);
        tapNode = new AudioWorkletNode(actx, 'pcm-tap', { numberOfInputs: 1, numberOfOutputs: 1, channelCount: 1 });
        tapNode.port.onmessage = e => pcmIn(e.data);
      } catch (e) {
        tapNode = actx.createScriptProcessor(4096, 1, 1);   // terugval voor oudere browsers
        tapNode.onaudioprocess = ev => pcmIn(ev.inputBuffer.getChannelData(0).slice(0));
      }
      src.connect(tapNode); tapNode.connect(sink);
    }
    async function openStream() {
      // fix-11: ruimte-opname. Ruisonderdrukking en echo-onderdrukking uit, anders filtert het toestel
      // stemmen op afstand (bv. uit de luidspreker van een laptop) weg. Whisper kan zelf goed met ruis om.
      stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: true, channelCount: 1 } });
      const tr = stream.getAudioTracks()[0];
      if (tr) tr.addEventListener('ended', () => { if (listening) fail('track_ended'); });
      try {
        actx = new (window.AudioContext || window.webkitAudioContext)();
        const src = actx.createMediaStreamSource(stream); analyser = actx.createAnalyser(); analyser.fftSize = 1024;
        src.connect(analyser); buf = new Float32Array(analyser.fftSize);
        if (actx.state === 'suspended') actx.resume().catch(() => {});
      } catch (e) { analyser = null; }
      try { await openTap(); } catch (e) { console.warn('pcm-tap', e); tapNode = null; }
    }
    function startSeg() {
      const id = 'a' + Date.now().toString(36) + Math.random().toString(36).slice(2, 7);
      let r;
      try { r = new MediaRecorder(stream, mime ? { mimeType: mime, audioBitsPerSecond: 32000 } : undefined); }
      catch (e) { r = new MediaRecorder(stream); }
      const sg = { id, n: 0, size: 0, mime: (r.mimeType || mime || 'audio/webm').split(';')[0] + (/opus/.test(r.mimeType || mime) ? ';codecs=opus' : ''), pending: [] };
      r.ondataavailable = e => {
        if (!e.data || !e.data.size) return;
        const i = sg.n++; sg.size += e.data.size;
        sg.pending.push(Promise.resolve().then(() => putChunk(sg.id, i, e.data)).catch(err => emit('err', { code: 'save_failed', message: String(err && err.message || err) })));
      };
      r.onerror = () => { if (listening) fail('recorder_error'); };
      r.start(SLICE); mr = r; seg = sg;
      emit('seg', { segId: id, mime: sg.mime });
      rot = setTimeout(rotate, SEG_MS);
    }
    function endSeg() {
      return new Promise(res => {
        const r = mr, sg = seg; clearTimeout(rot); mr = null; seg = null;
        if (sg) emit('pcmend', { segId: sg.id });
        if (!r) { res(); return; }
        r.onstop = async () => { await Promise.all(sg.pending); emit('segend', { segId: sg.id, size: sg.size, chunks: sg.n }); res(); };
        try { r.stop(); } catch (e) { res(); }
        setTimeout(res, 4000);   // nooit blijven hangen
      });
    }
    function rotate() { if (!listening) return; const old = endSeg(); startSeg(); return old; }
    function release() {
      try { stream && stream.getTracks().forEach(t => t.stop()); } catch (e) { }
      try { tapNode && tapNode.disconnect(); } catch (e) { }
      try { actx && actx.close(); } catch (e) { }
      stream = null; actx = null; analyser = null; tapNode = null; sink = null;
    }
    function fail(reason) { if (!listening) return; listening = false; endSeg().then(release); emit('s', { state: 'idle', reason }); }
    return {
      recorder: true, mime,
      setTap(on) { tapOn = !!on; },
      start() {
        return (async () => {
          if (listening) return;
          try { await openStream(); }
          catch (e) {
            const n = e && e.name;
            throw { code: n === 'NotAllowedError' || n === 'SecurityError' ? 'not_granted' : n === 'NotFoundError' ? 'no_microphone' : 'start_failed', message: String(e && e.message || e) };
          }
          listening = true; peak = 0;
          emit('s', { state: 'listening' });
          startSeg();
        })();
      },
      async stop() { if (!listening) { release(); return; } listening = false; await endSeg(); release(); emit('s', { state: 'idle', reason: 'stopped' }); },
      hide() { fail('hidden'); },
      level() {
        if (!analyser || !buf) return 0;
        analyser.getFloatTimeDomainData(buf); let sum = 0; for (let i = 0; i < buf.length; i++) sum += buf[i] * buf[i];
        const v = Math.sqrt(sum / buf.length); if (v > peak) peak = v; return v;
      },
      peak: () => peak,
      onPartial() { }, onFinal() { },
      onState(fn) { H.s.push(fn); }, onSegment(fn) { H.seg.push(fn); }, onSegmentEnd(fn) { H.segend.push(fn); }, onError(fn) { H.err.push(fn); },
      onPcm(fn) { H.pcm.push(fn); }, onPcmEnd(fn) { H.pcmend.push(fn); },
    };
  }

  /* ---------- Claude API (fix-14, besluit 36) ----------
     Direct vanuit de browser naar api.anthropic.com met de eigen sleutel van de gebruiker. Streaming (SSE) via fetch.
     De sleutel gaat alleen in de x-api-key-header; nooit in URL, console, DOM of logboek. Nooit automatisch herhalen. */
  function makeClaudeApi(opts) {
    const API = 'https://api.anthropic.com/v1/messages';
    const statusCode = (st, msg) => st === 401 ? 'bad_key' : st === 403 ? 'forbidden' : st === 404 ? 'bad_model' : st === 413 ? 'too_large'
      : st === 429 ? 'rate_limited' : (st === 529 || st === 503) ? 'overloaded' : st === 400 && /credit|balance|billing/i.test(msg) ? 'billing'
      : st === 400 ? 'bad_request' : st >= 500 ? 'server' : 'http';
    const typeCode = t => t === 'overloaded_error' ? 'overloaded' : t === 'rate_limit_error' ? 'rate_limited' : t === 'authentication_error' ? 'bad_key'
      : t === 'permission_error' ? 'forbidden' : t === 'not_found_error' ? 'bad_model' : t === 'request_too_large' ? 'too_large' : 'server';
    async function call(input, { signal, onText, tier, maxTokens } = {}) {
      const key = String(opts.getKey() || '').trim();
      if (!key) throw { code: 'no_key' };
      const models = opts.models();
      const model = tier === 'small' ? models.small : models.main;
      const messages = typeof input === 'string' ? [{ role: 'user', content: input }]
        : input.map(m => ({ role: m.role === 'assistant' ? 'assistant' : 'user', content: String(m.content || '') }));
      let res;
      try {
        res = await fetch(API, {
          method: 'POST', signal, cache: 'no-store', credentials: 'omit', referrerPolicy: 'no-referrer',
          headers: { 'content-type': 'application/json', 'x-api-key': key, 'anthropic-version': '2023-06-01', 'anthropic-dangerous-direct-browser-access': 'true' },
          body: JSON.stringify({ model, max_tokens: maxTokens || 8000, stream: true, messages }),
        });
      } catch (e) {
        if (e && e.name === 'AbortError') throw e;
        throw { code: navigator.onLine === false ? 'offline' : 'network' };
      }
      if (!res.ok) {
        let msg = '', type = '';
        try { const j = await res.json(); msg = String((j && j.error && j.error.message) || ''); type = String((j && j.error && j.error.type) || ''); } catch (e) { /* geen JSON */ }
        const code = statusCode(res.status, msg);
        throw { code: code === 'http' && type ? typeCode(type) : code, status: res.status, message: msg.slice(0, 200) };
      }
      const usage = { model, input: 0, output: 0, cacheRead: 0, cacheWrite: 0 };
      let text = '', stop = null, buf = '';
      const handle = block => {
        let data = '';
        for (const line of block.split('\n')) if (line.startsWith('data:')) data += line.slice(5).trim();
        if (!data) return;
        let ev; try { ev = JSON.parse(data); } catch (e) { return; }
        if (ev.type === 'message_start' && ev.message && ev.message.usage) {
          const u = ev.message.usage; usage.input = u.input_tokens || 0; usage.output = u.output_tokens || 0;
          usage.cacheRead = u.cache_read_input_tokens || 0; usage.cacheWrite = u.cache_creation_input_tokens || 0;
        } else if (ev.type === 'content_block_delta' && ev.delta && ev.delta.type === 'text_delta') {
          text += ev.delta.text || ''; if (onText) { try { onText(text); } catch (e) { console.error(e); } }
        } else if (ev.type === 'message_delta') {
          if (ev.delta && ev.delta.stop_reason) stop = ev.delta.stop_reason;
          if (ev.usage && typeof ev.usage.output_tokens === 'number') usage.output = ev.usage.output_tokens;
        } else if (ev.type === 'error') {
          const t = ev.error && ev.error.type;
          throw { code: typeCode(t), message: String((ev.error && ev.error.message) || '').slice(0, 200), partial: text };
        }
      };
      if (!res.body || !res.body.getReader) {   // terugval zonder stream-ondersteuning
        buf = await res.text(); buf.replace(/\r\n/g, '\n').split('\n\n').forEach(handle);
      } else {
        const reader = res.body.getReader(); const dec = new TextDecoder();
        try {
          for (;;) {
            const { value, done } = await reader.read();
            if (done) break;
            buf += dec.decode(value, { stream: true }).replace(/\r\n/g, '\n');
            let i; while ((i = buf.indexOf('\n\n')) >= 0) { const b = buf.slice(0, i); buf = buf.slice(i + 2); handle(b); }
          }
          if (buf.trim()) handle(buf);
        } catch (e) {
          if (e && (e.name === 'AbortError' || e.code)) throw e;
          throw { code: navigator.onLine === false ? 'offline' : 'network', partial: text };
        }
      }
      return { text, truncated: stop === 'max_tokens', usage };
    }
    return { call };
  }

  /* ---------- Service worker ---------- */
  function registerSW(onUpdate, canReload) {
    if (!('serviceWorker' in navigator)) return;
    let refreshing = false, wanted = false;
    // fix-12: herladen alleen na "Vernieuwen", of bij de eerste activering (voor cross-origin-isolatie) als de app dat toelaat
    navigator.serviceWorker.addEventListener('controllerchange', () => {
      if (refreshing) return;
      if (wanted || (canReload && canReload())) { refreshing = true; location.reload(); }
    });
    navigator.serviceWorker.register('sw.js').then(reg => {
      const offer = w => { if (w && navigator.serviceWorker.controller) onUpdate(() => { wanted = true; w.postMessage({ type: 'SKIP_WAITING' }); }); };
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
  async function estimate() { try { return navigator.storage && navigator.storage.estimate ? await navigator.storage.estimate() : null; } catch (e) { return null; } }
  async function isPersisted() { try { return navigator.storage && navigator.storage.persisted ? await navigator.storage.persisted() : null; } catch (e) { return null; } }

  return { makeWebSpeech, makeRecorder, makeClaudeApi, registerSW, canInstall: () => !!deferred, onInstallChange: f => installListeners.push(f), promptInstall, standalone, persistStorage, isPersisted, estimate };
})();
