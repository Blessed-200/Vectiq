// ==UserScript==
// @name         NETMAP · mapeador de red (fetch / XHR / WebSocket / SSE)
// @namespace    vectiq
// @version      1.0.0
// @description  Solo lectura: registra y resume las llamadas de red de la página para mapear sus APIs. Exporta un mapa (.map.json) y las muestras crudas (.raw.jsonl.gz).
// @match        https://REEMPLAZA-POR-TU-DOMINIO/*
// @run-at       document-start
// @grant        none
// ==/UserScript==
/* NETMAP v1.0.0 — pegar en la Consola del navegador (F12) o instalar como userscript (Tampermonkey) con @run-at document-start.
   Qué hace: intercepta fetch, XMLHttpRequest, WebSocket, EventSource y sendBeacon SIN alterarlos; guarda en IndexedDB (sobrevive a recargas),
   resume cada endpoint (frecuencia, parámetros y valores, esquema JSON, muestras, qué clic/pantalla lo provocó) y exporta 2 archivos.
   Privacidad: enmascara cookies, tokens, contraseñas, correos, teléfonos, saldos e IDs de usuario; no guarda el cuerpo de endpoints de cuenta/pagos;
   no registra teclas ni el texto que escribes. Aun así, revisa el .map.json antes de enviarlo. */
(() => {
  'use strict';
  if (window.__NETMAP__) { console.log('%c[NETMAP] ya está activo → NETMAP.help()', 'color:#0a0'); return; }

  // ───────────────────────── CONFIGURACIÓN ─────────────────────────
  const CFG = {
    version: '1.0.0',
    sampleFirst: 6,          // cuerpos crudos guardados de las primeras N respuestas de cada endpoint
    sampleEvery: 25,         // y luego 1 de cada N (modo normal). En modo FULL se guardan todas
    maxBodyBytes: 600000,    // máximo por cuerpo guardado (se recorta)
    maxRawMB: 400,           // tope de crudos en IndexedDB (al llegar, solo sigue el mapa)
    mapSampleChars: 20000,   // tamaño máx. de cada muestra dentro del .map.json
    schemaFirst: 25, schemaEvery: 10, schemaMaxPaths: 1500, schemaMaxDepth: 9, arraySample: 40,
    wsSampleFirst: 12, wsSampleEvery: 150, wsKeepLast: 8,
    maxTimeline: 6000,
    captureClicks: true,
    ui: true,
    skipBodyPathRe: /\/(users?|accounts?|profile|balance|payments?|cashier|wallet|login|logout|auth|oauth|register|signup|password|tokens?|sessions?|kyc|deposit|withdraw|coupons?|tickets?|mybets|bethistory|history\/bets?)(\/|\?|$)/i,
    secretKeyRe: /^(x-)?(auth|authorization|cookie|set-cookie|token|access_?token|refresh_?token|id_?token|jwt|bearer|password|passwd|pwd|secret|api_?key|session(_?id)?|sid|csrf(_?token)?|xsrf(_?token)?|signature|otp|cvv|pan|iban|email|e-?mail|phone|mobile|login|username|user_?id|uid|balance|fingerprint)$/i,
    secretSubstr: /(token|password|secret|passwd|authoriz)/i,
  };
  const T0 = Date.now();
  const HOST = location.host;
  let paused = false;
  let full = { on: false, re: null, until: 0 };

  // ───────────────────────── utilidades ─────────────────────────
  const now = () => Date.now();
  const iso = (t) => new Date(t).toISOString();
  const safe = (f, d) => { try { return f(); } catch (e) { return d; } };
  const emailRe = /[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/g;
  const jwtRe = /eyJ[\w-]{10,}\.[\w-]{10,}\.[\w-]{5,}/g;
  const hexRe = /\b[0-9a-f]{40,}\b/gi;
  const maskStr = (s) => (typeof s === 'string') ? s.replace(jwtRe, '[JWT]').replace(emailRe, '[EMAIL]').replace(hexRe, '[HEX]') : s;
  const isSecretKey = (k) => CFG.secretKeyRe.test(k) || CFG.secretSubstr.test(k);
  function redactHeaders(h) {
    const o = {}; if (!h) return o;
    const put = (k, v) => { o[k.toLowerCase()] = isSecretKey(k) ? '[R]' : maskStr(String(v)).slice(0, 300); };
    try {
      if (typeof h.forEach === 'function' && !Array.isArray(h)) h.forEach((v, k) => put(k, v));
      else if (Array.isArray(h)) h.forEach(([k, v]) => put(k, v));
      else Object.keys(h).forEach((k) => put(k, h[k]));
    } catch (e) {}
    return o;
  }
  function redactJson(v, depth = 0) {
    if (depth > 12) return '[deep]';
    if (Array.isArray(v)) return v.map((x) => redactJson(x, depth + 1));
    if (v && typeof v === 'object') { const o = {}; for (const k of Object.keys(v)) o[k] = isSecretKey(k) ? '[R]' : redactJson(v[k], depth + 1); return o; }
    return maskStr(v);
  }
  function redactText(txt) {
    if (typeof txt !== 'string') return txt;
    const c = txt.trimStart()[0];
    if (c === '{' || c === '[') { const j = safe(() => JSON.parse(txt)); if (j !== undefined) return JSON.stringify(redactJson(j)); }
    return maskStr(txt);
  }
  function redactQuery(u) {
    try { const x = new URL(u, location.href); for (const k of [...x.searchParams.keys()]) if (isSecretKey(k)) x.searchParams.set(k, '[R]'); return x.toString(); } catch (e) { return String(u); }
  }
  const bytesOf = (s) => (typeof s === 'string') ? new Blob([s]).size : (s && s.byteLength) || (s && s.size) || 0;
  function ctxNow() { return { page: location.pathname + location.hash + location.search.slice(0, 120), click: S.lastClick && (now() - S.lastClick.ts < 4000) ? S.lastClick.text : '', mark: S.lastMark && (now() - S.lastMark.ts < 600000) ? S.lastMark.text : '' }; }

  // ───────────────────────── estado (resumen) ─────────────────────────
  let S = {
    meta: { version: CFG.version, host: HOST, startedAt: iso(T0), ua: navigator.userAgent, lang: navigator.language, sessions: 1 },
    sigs: {}, ws: {}, sse: {}, beacons: {}, hosts: {}, timeline: [], workers: [], errors: [],
    lastClick: null, lastMark: null, counters: { http: 0, ws: 0, wsmsg: 0, sse: 0, raw: 0 },
  };

  // ───────────────────────── IndexedDB ─────────────────────────
  const DBN = 'netmap::' + HOST;
  const IDB = {
    db: null, failed: false, q: [], rawBytes: 0, timer: null,
    open() {
      return new Promise((res) => {
        try {
          const r = indexedDB.open(DBN, 1);
          r.onupgradeneeded = () => { const d = r.result; d.createObjectStore('raw', { autoIncrement: true }); d.createObjectStore('meta'); };
          r.onsuccess = () => { IDB.db = r.result; IDB.flush(); res(true); };
          r.onerror = () => { IDB.failed = true; res(false); };
        } catch (e) { IDB.failed = true; res(false); }
      });
    },
    put(entry) {
      if (IDB.failed || IDB.rawBytes > CFG.maxRawMB * 1048576) return false;
      const sz = (entry.body ? entry.body.length : 0) + (entry.data ? entry.data.length : 0) + 400;
      IDB.rawBytes += sz; IDB.q.push(entry); S.counters.raw++;
      if (!IDB.timer && IDB.db) IDB.timer = setTimeout(IDB.flush, 1500);
      return true;
    },
    flush() {
      IDB.timer = null; if (!IDB.db || !IDB.q.length) return;
      const batch = IDB.q.splice(0, IDB.q.length);
      try { const tx = IDB.db.transaction('raw', 'readwrite'); const st = tx.objectStore('raw'); batch.forEach((e) => st.add(e)); } catch (e) {}
    },
    setMeta(k, v) { try { IDB.db.transaction('meta', 'readwrite').objectStore('meta').put(v, k); } catch (e) {} },
    getMeta(k) { return new Promise((res) => { try { const r = IDB.db.transaction('meta').objectStore('meta').get(k); r.onsuccess = () => res(r.result); r.onerror = () => res(undefined); } catch (e) { res(undefined); } }); },
    all() { return new Promise((res) => { const out = []; try { const r = IDB.db.transaction('raw').objectStore('raw').openCursor(); r.onsuccess = () => { const c = r.result; if (c) { out.push(c.value); c.continue(); } else res(out); }; r.onerror = () => res(out); } catch (e) { res(out); } }); },
    count() { return new Promise((res) => { try { const r = IDB.db.transaction('raw').objectStore('raw').count(); r.onsuccess = () => res(r.result); r.onerror = () => res(0); } catch (e) { res(0); } }); },
    clear() { return new Promise((res) => { try { const tx = IDB.db.transaction(['raw', 'meta'], 'readwrite'); tx.objectStore('raw').clear(); tx.objectStore('meta').clear(); tx.oncomplete = () => res(true); tx.onerror = () => res(false); } catch (e) { res(false); } }); },
  };
  let dirtyMark = '';
  function persistState() { IDB.flush(); const sig = S.counters.http + ':' + S.counters.wsmsg + ':' + S.counters.sse + ':' + S.timeline.length; if (sig === dirtyMark) return; dirtyMark = sig; const copy = { ...S, lastClick: null, lastMark: null }; IDB.setMeta('state', JSON.stringify(copy)); }
  const addMap = (a, b) => { for (const k of Object.keys(b || {})) a[k] = (a[k] || 0) + b[k]; return a; };
  function mergeSig(cur, old) {
    cur.count += old.count; addMap(cur.statuses, old.statuses); addMap(cur.methods, old.methods); addMap(cur.ctypes, old.ctypes); addMap(cur.kinds, old.kinds);
    cur.firstTs = Math.min(cur.firstTs, old.firstTs); cur.bytesSum += old.bytesSum; cur.maxBytes = Math.max(cur.maxBytes, old.maxBytes); cur.errors += old.errors;
    for (const k of Object.keys(old.params)) { const o = old.params[k]; const p = (cur.params[k] = cur.params[k] || { n: 0, d: {}, over: false }); p.n += o.n; p.over = p.over || o.over; for (const v of Object.keys(o.d)) { if (v in p.d) p.d[v] += o.d[v]; else if (Object.keys(p.d).length < 40) p.d[v] = o.d[v]; else p.over = true; } }
    for (const i of Object.keys(old.pathVals)) { const m = (cur.pathVals[i] = cur.pathVals[i] || {}); addMap(m, old.pathVals[i]); }
    for (const p of Object.keys(old.schema.paths)) { const o = old.schema.paths[p]; const e = cur.schema.paths[p]; if (!e) cur.schema.paths[p] = o; else { e.n += o.n; addMap(e.t, o.t); o.ex.forEach((x) => { if (e.ex.length < 6 && !e.ex.includes(x)) e.ex.push(x); }); if (o.min !== undefined) e.min = e.min === undefined ? o.min : Math.min(e.min, o.min); if (o.max !== undefined) e.max = e.max === undefined ? o.max : Math.max(e.max, o.max); } }
    cur.schema.n += old.schema.n; (old.ctx || []).forEach((c) => { if (cur.ctx.length < 12 && !cur.ctx.some((x) => x.k === c.k)) cur.ctx.push(c); });
    if (!cur.samples.length) cur.samples = old.samples;
  }
  function mergeState(old) {
    S.meta.sessions = (old.meta.sessions || 1) + 1; S.meta.startedAt = old.meta.startedAt; S.meta.lastResume = iso(now());
    addMap(S.counters, old.counters); addMap(S.hosts, old.hosts);
    for (const n of Object.keys(old.sigs)) { if (S.sigs[n]) mergeSig(S.sigs[n], old.sigs[n]); else S.sigs[n] = old.sigs[n]; }
    Object.assign(S.ws, old.ws); for (const k of Object.keys(old.sse || {})) S.sse[k] = S.sse[k] || old.sse[k]; for (const k of Object.keys(old.beacons || {})) S.beacons[k] = S.beacons[k] || old.beacons[k];
    S.timeline = (old.timeline || []).concat(S.timeline).slice(-CFG.maxTimeline); S.workers = (old.workers || []).concat(S.workers).slice(-60);
  }
  async function restoreState() {
    const txt = await IDB.getMeta('state'); if (!txt) return;
    try { const old = JSON.parse(txt); mergeState(old); dirtyMark = ''; console.log('%c[NETMAP] sesión anterior restaurada (' + Object.keys(S.sigs).length + ' endpoints)', 'color:#0a0'); } catch (e) { console.warn('[NETMAP] no se pudo restaurar', e); }
  }

  // ───────────────────────── firmas y parámetros ─────────────────────────
  function normSeg(s) {
    if (/^\d+$/.test(s)) return '{n}';
    if (/^[0-9a-f]{8}-[0-9a-f]{4}-/i.test(s)) return '{uuid}';
    if (/^[0-9a-f]{16,}$/i.test(s)) return '{hex}';
    if (s.length > 24 && /^[\w-]+=*$/.test(s)) return '{tok}';
    return s;
  }
  function parseUrl(u) { try { return new URL(u, location.href); } catch (e) { return null; } }
  function bodyParams(body, ctype) {
    // devuelve {k:v} escalares de nivel superior (JSON o x-www-form-urlencoded) + operationName GraphQL
    const out = {}; let op = '';
    if (typeof body !== 'string' || !body) return { out, op };
    const t = body.trimStart()[0];
    if (t === '{') {
      const j = safe(() => JSON.parse(body));
      if (j && typeof j === 'object') { for (const k of Object.keys(j)) { const v = j[k]; if (v === null || ['string', 'number', 'boolean'].includes(typeof v)) out['body.' + k] = String(v).slice(0, 80); else if (Array.isArray(v)) out['body.' + k] = '[array:' + v.length + ']'; else out['body.' + k] = '[obj]'; }
        if (typeof j.operationName === 'string') op = '#op:' + j.operationName; }
    } else if (/=/.test(body) && !/[\n]/.test(body.slice(0, 200))) {
      safe(() => { new URLSearchParams(body).forEach((v, k) => { out['body.' + k] = v.slice(0, 80); }); });
    }
    return { out, op };
  }
  function trackParam(sig, k, v) {
    const p = (sig.params[k] = sig.params[k] || { n: 0, d: {}, over: false });
    p.n++; if (isSecretKey(k.replace(/^body\./, ''))) { p.d['[R]'] = p.n; return; }
    if (v in p.d) p.d[v]++; else if (Object.keys(p.d).length < 40) p.d[v] = 1; else p.over = true;
  }
  function getSig(method, urlObj, extra, rawUrl, bodyOp) {
    const segs = urlObj ? urlObj.pathname.split('/').filter(Boolean) : [];
    const keys = urlObj ? [...new Set([...urlObj.searchParams.keys()])].sort() : [];
    const name = method + ' ' + (urlObj ? urlObj.host : '?') + '/' + segs.map(normSeg).join('/') + (keys.length ? '?' + keys.join('&') : '') + (bodyOp || '');
    let sg = S.sigs[name];
    if (!sg) {
      sg = S.sigs[name] = { count: 0, methods: {}, statuses: {}, ctypes: {}, firstTs: now(), lastTs: 0, deltas: [], bytesSum: 0, maxBytes: 0, params: {}, pathVals: {}, schema: { n: 0, paths: {} }, samples: [], ctx: [], stack: safe(() => (new Error().stack || '').split('\n').slice(3, 7).map((x) => x.trim()).join(' | '), ''), errors: 0, skipBody: false, kinds: {}, exampleUrl: redactQuery(rawUrl) };
      sg.skipBody = urlObj ? CFG.skipBodyPathRe.test(urlObj.pathname) : false;
    }
    return sg;
  }

  // ───────────────────────── esquema JSON ─────────────────────────
  function inferSchema(sg, j) {
    const sc = sg.schema; sc.n++;
    const walk = (v, path, d) => {
      if (Object.keys(sc.paths).length > CFG.schemaMaxPaths && !(path in sc.paths)) return;
      const t = v === null ? 'null' : Array.isArray(v) ? 'array' : typeof v;
      const e = (sc.paths[path] = sc.paths[path] || { n: 0, t: {}, ex: [], dist: 0 });
      e.n++; e.t[t] = (e.t[t] || 0) + 1;
      if (t === 'number') { e.min = e.min === undefined ? v : Math.min(e.min, v); e.max = e.max === undefined ? v : Math.max(e.max, v); }
      if ((t === 'string' || t === 'number' || t === 'boolean') && e.ex.length < 6) { const s = String(v).slice(0, 60); if (!e.ex.includes(s)) e.ex.push(s); }
      if (t === 'string') { e.maxLen = Math.max(e.maxLen || 0, v.length); }
      if (d >= CFG.schemaMaxDepth) return;
      if (t === 'array') { e.maxLen = Math.max(e.maxLen || 0, v.length); v.slice(0, CFG.arraySample).forEach((x) => walk(x, path + '[]', d + 1)); }
      else if (t === 'object') for (const k of Object.keys(v)) walk(v[k], path + '.' + k, d + 1);
    };
    walk(j, '$', 0);
  }

  // ───────────────────────── registro de HTTP ─────────────────────────
  function shouldStoreRaw(sg, status, size, isJson) {
    if (full.on && now() < full.until && (!full.re || full.re.test(sg._name || ''))) return true;
    if (status >= 400 || status === 0) return sg.count <= 40;
    return sg.count <= CFG.sampleFirst || sg.count % CFG.sampleEvery === 0;
  }
  function recordHttp(info) {
    if (paused) return;
    const u = parseUrl(info.url); const h = u ? u.host : '?';
    S.hosts[h] = (S.hosts[h] || 0) + 1; S.counters.http++;
    const bp = bodyParams(info.reqBody, info.reqCtype); const sg = getSig(info.method, u, null, info.url, bp.op);
    sg._name = undefined; // (no se serializa)
    const name = info.method + ' ' + (u ? u.host : '?') + '/' + (u ? u.pathname.split('/').filter(Boolean).map(normSeg).join('/') : '') + ((u && [...new Set([...u.searchParams.keys()])].length) ? '?' + [...new Set([...u.searchParams.keys()])].sort().join('&') : '') + (bp.op || '');
    sg.count++; sg.methods[info.method] = (sg.methods[info.method] || 0) + 1; sg.kinds[info.kind] = (sg.kinds[info.kind] || 0) + 1;
    sg.statuses[info.status] = (sg.statuses[info.status] || 0) + 1;
    const ct = (info.resHeaders['content-type'] || '').split(';')[0] || '?'; sg.ctypes[ct] = (sg.ctypes[ct] || 0) + 1;
    const t = info.ts; if (sg.lastTs) { sg.deltas.push(t - sg.lastTs); if (sg.deltas.length > 30) sg.deltas.shift(); } sg.lastTs = t;
    sg.bytesSum += info.bodyBytes || 0; sg.maxBytes = Math.max(sg.maxBytes, info.bodyBytes || 0);
    if (info.error) sg.errors++;
    if (u) {
      u.searchParams.forEach((v, k) => trackParam(sg, k, v.slice(0, 80)));
      u.pathname.split('/').filter(Boolean).forEach((s, i) => { if (/^\d+$/.test(s)) { const m = (sg.pathVals[i] = sg.pathVals[i] || {}); if (s in m) m[s]++; else if (Object.keys(m).length < 30) m[s] = 1; } });
    }
    Object.keys(bp.out).forEach((k) => trackParam(sg, k, bp.out[k]));
    const cx = ctxNow(); const ck = cx.page + '|' + cx.click + '|' + cx.mark;
    if (sg.ctx.length < 12 && !sg.ctx.some((c) => c.k === ck)) sg.ctx.push({ k: ck, ...cx, ts: iso(t) });
    // cuerpo
    let body = info.body; let isJson = false; let parsed;
    const redactedUrl = redactQuery(info.url);
    if (body != null && !sg.skipBody) {
      const c0 = body.trimStart()[0];
      if (ct.includes('json') || c0 === '{' || c0 === '[') { parsed = safe(() => JSON.parse(body)); isJson = parsed !== undefined; }
      if (isJson && (sg.schema.n < CFG.schemaFirst || sg.count % CFG.schemaEvery === 0)) safe(() => inferSchema(sg, redactJson(parsed)));
      const store = shouldStoreRaw({ count: sg.count, _name: name }, info.status, info.bodyBytes, isJson);
      const red = redactText(body);
      const snippet = red.slice(0, CFG.mapSampleChars);
      // muestras del mapa: primera, mayor, última
      const smp = { ts: iso(t), status: info.status, bytes: info.bodyBytes, body: snippet, trunc: red.length > snippet.length };
      if (sg.samples.length === 0) sg.samples.push(smp, null, null);
      if (!sg.samples[1] || (info.bodyBytes || 0) > (sg.samples[1].bytes || 0)) sg.samples[1] = smp;
      sg.samples[2] = smp;
      if (store) IDB.put({ k: 'http', sig: name, ts: t, dur: info.dur, method: info.method, url: redactedUrl, status: info.status, kind: info.kind, ctx: cx, reqH: info.reqHeaders, reqB: info.reqBody ? redactText(String(info.reqBody)).slice(0, 4000) : undefined, resH: info.resHeaders, bytes: info.bodyBytes, body: red.slice(0, CFG.maxBodyBytes), trunc: red.length > CFG.maxBodyBytes });
    } else if (store_meta_only(sg)) {
      IDB.put({ k: 'http', sig: name, ts: t, dur: info.dur, method: info.method, url: redactedUrl, status: info.status, kind: info.kind, ctx: cx, resH: info.resHeaders, bytes: info.bodyBytes, noBody: sg.skipBody ? 'endpoint de cuenta/pagos: cuerpo omitido' : 'sin cuerpo' });
    }
  }
  const store_meta_only = (sg) => sg.count <= 3;
  const interestingHeaders = ['content-type', 'content-length', 'content-encoding', 'cache-control', 'server', 'date', 'etag', 'x-cache', 'access-control-allow-origin', 'retry-after'];
  const pickRes = (h) => { const o = {}; try { interestingHeaders.forEach((k) => { const v = h.get ? h.get(k) : h[k]; if (v) o[k] = String(v).slice(0, 200); }); } catch (e) {} return o; };

  // ───────────────────────── fetch ─────────────────────────
  const _fetch = window.fetch;
  if (typeof _fetch === 'function') {
    window.fetch = function (input, init) {
      const ts = now(); const t0 = performance.now(); let meta;
      try {
        const isReq = typeof Request !== 'undefined' && input instanceof Request;
        const url = isReq ? input.url : String(input && input.url ? input.url : input);
        const method = ((init && init.method) || (isReq && input.method) || 'GET').toUpperCase();
        const hdr = (init && init.headers) || (isReq && input.headers) || null;
        let rb = init && init.body; let rbText;
        if (typeof rb === 'string') rbText = rb; else if (rb instanceof URLSearchParams) rbText = rb.toString(); else if (rb instanceof FormData) rbText = '[FormData:' + [...rb.keys()].join(',') + ']'; else if (rb) rbText = '[binary:' + bytesOf(rb) + 'B]';
        meta = { url, method, reqHeaders: redactHeaders(hdr), reqBody: rbText, reqCtype: (redactHeaders(hdr)['content-type'] || ''), isReq, reqClone: (!rb && isReq && method !== 'GET' && method !== 'HEAD') ? input.clone() : null };
      } catch (e) { meta = null; }
      const p = _fetch.apply(this, arguments);
      if (meta) p.then((res) => {
        try {
          const ct = (res.headers.get('content-type') || '').toLowerCase();
          const finish = (body, err) => recordHttp({ kind: 'fetch', ts, dur: Math.round(performance.now() - t0), url: res.url || meta.url, method: meta.method, reqHeaders: meta.reqHeaders, reqBody: meta.reqBody, reqCtype: meta.reqCtype, status: res.status, resHeaders: pickRes(res.headers), body, bodyBytes: body != null ? bytesOf(body) : Number(res.headers.get('content-length') || 0), error: err });
          if (res.type === 'opaque' || ct.includes('event-stream') || /^(image|video|audio|font)\//.test(ct)) return finish(null);
          const go = () => res.clone().text().then((b) => finish(b)).catch((e) => finish(null, String(e)));
          if (meta.reqClone) meta.reqClone.text().then((b) => { meta.reqBody = b; go(); }, go); else go();
        } catch (e) {}
      }, (err) => { try { recordHttp({ kind: 'fetch', ts, dur: Math.round(performance.now() - t0), url: meta.url, method: meta.method, reqHeaders: meta.reqHeaders, reqBody: meta.reqBody, status: 0, resHeaders: {}, body: null, bodyBytes: 0, error: String(err) }); } catch (e) {} });
      return p;
    };
  }

  // ───────────────────────── XMLHttpRequest ─────────────────────────
  const XP = XMLHttpRequest.prototype; const _open = XP.open, _send = XP.send, _setH = XP.setRequestHeader;
  XP.open = function (method, url) { try { this.__nm = { method: String(method || 'GET').toUpperCase(), url: String(url), h: {} }; } catch (e) {} return _open.apply(this, arguments); };
  XP.setRequestHeader = function (k, v) { try { if (this.__nm) this.__nm.h[k] = v; } catch (e) {} return _setH.apply(this, arguments); };
  XP.send = function (body) {
    try {
      const m = this.__nm; if (m) {
        m.ts = now(); m.t0 = performance.now();
        m.reqBody = typeof body === 'string' ? body : (body instanceof URLSearchParams ? body.toString() : (body instanceof FormData ? '[FormData:' + [...body.keys()].join(',') + ']' : (body ? '[binary:' + bytesOf(body) + 'B]' : undefined)));
        this.addEventListener('loadend', () => {
          try {
            let b = null; const rt = this.responseType;
            if (rt === '' || rt === 'text') b = this.responseText; else if (rt === 'json') b = this.response == null ? null : JSON.stringify(this.response);
            const rh = {}; (this.getAllResponseHeaders() || '').trim().split(/[\r\n]+/).forEach((l) => { const i = l.indexOf(':'); if (i > 0) rh[l.slice(0, i).trim().toLowerCase()] = l.slice(i + 1).trim(); });
            const res = {}; interestingHeaders.forEach((k) => { if (rh[k]) res[k] = rh[k].slice(0, 200); });
            recordHttp({ kind: 'xhr', ts: m.ts, dur: Math.round(performance.now() - m.t0), url: this.responseURL || m.url, method: m.method, reqHeaders: redactHeaders(m.h), reqBody: m.reqBody, reqCtype: (redactHeaders(m.h)['content-type'] || ''), status: this.status, resHeaders: res, body: b, bodyBytes: b != null ? bytesOf(b) : 0 });
          } catch (e) {}
        });
      }
    } catch (e) {}
    return _send.apply(this, arguments);
  };

  // ───────────────────────── WebSocket ─────────────────────────
  let wsSeq = 0;
  function frameInfo(d) {
    if (typeof d === 'string') return { text: d, size: d.length, bin: false };
    if (d instanceof ArrayBuffer || ArrayBuffer.isView(d)) {
      const u8 = d instanceof ArrayBuffer ? new Uint8Array(d) : new Uint8Array(d.buffer, d.byteOffset, d.byteLength);
      let text = null; try { const s = new TextDecoder('utf-8', { fatal: true }).decode(u8.slice(0, 200000)); if (/^[\x09\x0a\x0d\x20-\x7e -￿]*$/.test(s)) text = s; } catch (e) {}
      const head = Array.from(u8.slice(0, 16)).map((x) => x.toString(16).padStart(2, '0')).join(' ');
      return { text, size: u8.length, bin: true, head, zlib: (u8[0] === 0x78 || (u8[0] === 0x1f && u8[1] === 0x8b)) };
    }
    if (typeof Blob !== 'undefined' && d instanceof Blob) return { text: null, size: d.size, bin: true, head: 'blob' };
    return { text: String(d), size: 0, bin: false };
  }
  function wsKind(text) {
    if (typeof text !== 'string') return 'binary';
    const j = safe(() => JSON.parse(text.replace(/^\d+(?=[\[{])/, '').replace(/\x1e$/, '')));
    if (j && typeof j === 'object') { const o = Array.isArray(j) ? j[0] : j; const k = (o && (o.type || o.cmd || o.action || o.event || o.method || o.op || o.t || o.e || o.target)) || ''; return 'json' + (k ? ':' + String(k).slice(0, 40) : ''); }
    return 'text:' + text.slice(0, 12).replace(/[^\x20-\x7e]/g, '?');
  }
  function wsRecord(id, dir, d) {
    if (paused) return; const rec = S.ws[id]; if (!rec) return; S.counters.wsmsg++;
    const fi = frameInfo(d); const side = dir === 'in' ? rec.recv : rec.sent; const t = now();
    if (fi.bin && typeof Blob !== 'undefined' && d instanceof Blob) { d.slice(0, 16).arrayBuffer().then((ab) => { const u = new Uint8Array(ab); if (u[0] === 0x78 || (u[0] === 0x1f && u[1] === 0x8b)) rec.zlib = true; rec.binHead = Array.from(u).map((x) => x.toString(16).padStart(2, '0')).join(' '); }).catch(() => {}); }
    side.n++; side.bytes += fi.size; side.last = t; const sec = Math.floor(t / 1000); if (side.sec !== sec) { side.sec = sec; side.persec = 0; } side.persec++; side.peak = Math.max(side.peak || 0, side.persec);
    const kind = wsKind(fi.text); side.kinds[kind] = (side.kinds[kind] || 0) + 1;
    if (fi.bin) { rec.binary = (rec.binary || 0) + 1; if (fi.zlib) rec.zlib = true; }
    const txt = fi.text != null ? redactText(fi.text) : null;
    const smp = { ts: iso(t), size: fi.size, kind, text: txt != null ? txt.slice(0, 8000) : undefined, head: fi.head };
    if (side.samples.length < CFG.wsSampleFirst) side.samples.push(smp);
    side.lastN.push(smp); if (side.lastN.length > CFG.wsKeepLast) side.lastN.shift();
    const store = (full.on && now() < full.until && (!full.re || full.re.test(rec.url))) || side.n <= CFG.wsSampleFirst || side.n % CFG.wsSampleEvery === 0;
    if (store) IDB.put({ k: 'wsmsg', ws: id, url: rec.url, dir, ts: t, size: fi.size, kind, data: txt != null ? txt.slice(0, CFG.maxBodyBytes) : undefined, head: fi.head, ctx: ctxNow() });
  }
  if (typeof WebSocket === 'function') {
    window.WebSocket = new Proxy(WebSocket, {
      construct(target, args) {
        const ws = Reflect.construct(target, args); let id;
        try {
          id = 'ws' + (++wsSeq) + '_' + Date.now().toString(36); S.counters.ws++;
          S.ws[id] = { url: redactQuery(String(args[0])), protocols: args[1] || null, createdAt: iso(now()), ctx: ctxNow(), stack: safe(() => (new Error().stack || '').split('\n').slice(2, 6).map((x) => x.trim()).join(' | '), ''), recv: { n: 0, bytes: 0, samples: [], lastN: [], kinds: {} }, sent: { n: 0, bytes: 0, samples: [], lastN: [], kinds: {} } };
          ws.addEventListener('open', () => { S.ws[id].openedAt = iso(now()); S.ws[id].protocol = ws.protocol; S.ws[id].extensions = ws.extensions; });
          ws.addEventListener('close', (e) => { S.ws[id].closedAt = iso(now()); S.ws[id].close = { code: e.code, reason: String(e.reason || '').slice(0, 120), clean: e.wasClean }; });
          ws.addEventListener('error', () => { S.ws[id].errors = (S.ws[id].errors || 0) + 1; });
          ws.addEventListener('message', (e) => wsRecord(id, 'in', e.data));
          const _s = ws.send; ws.send = function (d) { try { wsRecord(id, 'out', d); } catch (e) {} return _s.apply(this, arguments); };
        } catch (e) {}
        return ws;
      },
    });
  }

  // ───────────────────────── EventSource, beacon, workers ─────────────────────────
  if (typeof EventSource === 'function') {
    window.EventSource = new Proxy(EventSource, { construct(target, args) {
      const es = Reflect.construct(target, args);
      try { const u = redactQuery(String(args[0])); const r = (S.sse[u] = S.sse[u] || { n: 0, bytes: 0, samples: [], firstTs: iso(now()), ctx: ctxNow() }); S.counters.sse++;
        const on = (e) => { r.n++; r.bytes += (e.data || '').length; if (r.samples.length < 12) r.samples.push({ ts: iso(now()), type: e.type, data: redactText(String(e.data || '')).slice(0, 4000) }); };
        es.addEventListener('message', on); ['update', 'data', 'tick'].forEach((n) => es.addEventListener(n, on)); } catch (e) {}
      return es; } });
  }
  if (navigator.sendBeacon) { const _b = navigator.sendBeacon.bind(navigator); navigator.sendBeacon = function (u, d) { try { const k = redactQuery(String(u)); const r = (S.beacons[k] = S.beacons[k] || { n: 0, sample: typeof d === 'string' ? redactText(d).slice(0, 600) : '[' + bytesOf(d) + 'B]' }); r.n++; } catch (e) {} return _b(u, d); }; }
  if (typeof Worker === 'function') window.Worker = new Proxy(Worker, { construct(t, a) { try { S.workers.push({ url: String(a[0]).slice(0, 300), ts: iso(now()) }); } catch (e) {} return Reflect.construct(t, a); } });

  // ───────────────────────── navegación y clics (contexto) ─────────────────────────
  const tl = (type, data) => { S.timeline.push({ ts: iso(now()), type, ...data }); if (S.timeline.length > CFG.maxTimeline) S.timeline.shift(); };
  ['pushState', 'replaceState'].forEach((f) => { const o = history[f]; history[f] = function () { const r = o.apply(this, arguments); safe(() => tl('nav', { url: location.pathname + location.hash + location.search.slice(0, 160) })); return r; }; });
  addEventListener('popstate', () => tl('nav', { url: location.pathname + location.hash + location.search.slice(0, 160) }));
  addEventListener('hashchange', () => tl('nav', { url: location.pathname + location.hash }));
  if (CFG.captureClicks) addEventListener('click', (e) => {
    try { let el = e.target; for (let i = 0; i < 4 && el && !(el.innerText || el.getAttribute && el.getAttribute('aria-label')); i++) el = el.parentElement; if (!el) return;
      const tag = el.tagName; if (/^(INPUT|TEXTAREA|SELECT)$/.test(tag)) return; // no registramos campos de formulario
      const text = ((el.getAttribute && el.getAttribute('aria-label')) || el.innerText || '').trim().replace(/\s+/g, ' ').slice(0, 80);
      S.lastClick = { ts: now(), text: text + ' <' + tag.toLowerCase() + (el.id ? '#' + el.id : '') + '>' }; tl('click', { text: S.lastClick.text, page: location.pathname + location.hash });
    } catch (x) {}
  }, true);
  addEventListener('visibilitychange', () => { tl('visibility', { state: document.visibilityState }); persistState(); });
  addEventListener('pagehide', persistState);

  // ───────────────────────── exportación ─────────────────────────
  const stamp = () => new Date().toISOString().replace(/[-:]/g, '').replace(/\..+/, '').replace('T', '-');
  function median(a) { if (!a.length) return null; const s = [...a].sort((x, y) => x - y); return s[Math.floor(s.length / 2)]; }
  function buildMap() {
    const sigs = Object.entries(S.sigs).map(([name, g]) => ({
      sig: name, count: g.count, methods: g.methods, kinds: g.kinds, statuses: g.statuses, contentTypes: g.ctypes, firstSeen: iso(g.firstTs), lastSeen: iso(g.lastTs),
      medianIntervalMs: median(g.deltas), avgBytes: g.count ? Math.round(g.bytesSum / g.count) : 0, maxBytes: g.maxBytes, errors: g.errors, bodyOmitted: g.skipBody || undefined,
      params: Object.fromEntries(Object.entries(g.params).map(([k, p]) => [k, { n: p.n, distinct: Object.keys(p.d).length + (p.over ? '+' : ''), values: Object.entries(p.d).sort((a, b) => b[1] - a[1]).slice(0, 25).map(([v, c]) => v + (c > 1 ? ' ×' + c : '')) }])),
      pathNumericSegments: g.pathVals, exampleUrl: g.exampleUrl, triggeredBy: g.ctx, firstCallStack: g.stack,
      jsonSchema: Object.fromEntries(Object.entries(g.schema.paths).map(([p, e]) => [p, { n: e.n, types: e.t, min: e.min, max: e.max, maxLen: e.maxLen, examples: e.ex }])), schemaFromResponses: g.schema.n,
      samples: (g.samples || []).filter(Boolean),
    })).sort((a, b) => b.count - a.count);
    return { netmap: CFG.version, exportedAt: iso(now()), runtimeMin: Math.round((now() - T0) / 6000) / 10, meta: S.meta, counters: S.counters, rawStoredApprox: IDB.rawBytes,
      hosts: Object.entries(S.hosts).sort((a, b) => b[1] - a[1]), endpoints: sigs, websockets: S.ws, eventSources: S.sse, beacons: S.beacons, workers: S.workers,
      timeline: S.timeline, resourcesLoaded: safe(() => performance.getEntriesByType('resource').map((r) => ({ u: redactQuery(r.name).slice(0, 260), t: r.initiatorType, ms: Math.round(r.duration) })).slice(-1500), []),
      scripts: safe(() => [...document.scripts].map((s) => s.src).filter(Boolean).slice(0, 80), []), page: { url: redactQuery(location.href), title: document.title } };
  }
  function download(blob, name) { const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = name; document.body.appendChild(a); a.click(); setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 4000); }
  async function gz(blob) { if (typeof CompressionStream === 'undefined') return { blob, ext: '' }; const r = await new Response(blob.stream().pipeThrough(new CompressionStream('gzip'))).blob(); return { blob: r, ext: '.gz' }; }
  async function exportAll(what) {
    persistState(); await new Promise((r) => setTimeout(r, 300));
    const base = 'netmap_' + HOST.replace(/[^\w.-]/g, '_') + '_' + stamp();
    const map = buildMap();
    download(new Blob([JSON.stringify(map, null, 1)], { type: 'application/json' }), base + '.map.json');
    let rawN = 0;
    if (what !== 'map') {
      const rows = await IDB.all(); rawN = rows.length;
      if (rows.length) { const parts = rows.map((r) => JSON.stringify(r) + '\n'); const { blob, ext } = await gz(new Blob(parts, { type: 'application/x-ndjson' })); setTimeout(() => download(blob, base + '.raw.jsonl' + ext), 700); }
    }
    console.log('%c[NETMAP] exportado: ' + base + '.map.json' + (rawN ? ' + .raw.jsonl.gz (' + rawN + ' registros)' : ''), 'color:#0a0;font-weight:bold');
    return { endpoints: map.endpoints.length, websockets: Object.keys(map.websockets).length, raw: rawN };
  }

  // ───────────────────────── API pública ─────────────────────────
  const API = {
    export: () => exportAll(), exportMap: () => exportAll('map'),
    mark(text) { S.lastMark = { ts: now(), text: String(text || '').slice(0, 120) }; tl('mark', { text: S.lastMark.text }); console.log('%c[NETMAP] marca: ' + S.lastMark.text, 'color:#06c'); },
    full(on = true, re = null, minutes = 120) { full = { on: !!on, re: re ? (re instanceof RegExp ? re : new RegExp(re, 'i')) : null, until: on ? now() + minutes * 60000 : 0 }; console.log('[NETMAP] modo FULL ' + (on ? 'ON ' + minutes + ' min' + (full.re ? ' filtro ' + full.re : ' (todo)') : 'OFF')); ui.refresh(); },
    pause(p = true) { paused = !!p; console.log('[NETMAP] ' + (paused ? 'PAUSADO' : 'grabando')); ui.refresh(); },
    status() { const n = Object.keys(S.sigs).length; console.log('[NETMAP] endpoints:', n, '| http:', S.counters.http, '| ws:', S.counters.ws, 'msgs:', S.counters.wsmsg, '| crudos:', S.counters.raw, '| ~', Math.round(IDB.rawBytes / 1048576) + ' MB'); return S.counters; },
    top(n = 25) { const rows = Object.entries(S.sigs).sort((a, b) => b[1].count - a[1].count).slice(0, n).map(([k, g]) => ({ endpoint: k.slice(0, 110), n: g.count, ms: median(g.deltas), KB: Math.round(g.bytesSum / Math.max(1, g.count) / 102.4) / 10, st: Object.keys(g.statuses).join(',') })); console.table(rows); return rows; },
    ws() { console.table(Object.entries(S.ws).map(([id, w]) => ({ id, url: w.url.slice(0, 90), in: w.recv.n, out: w.sent.n, KBin: Math.round(w.recv.bytes / 1024), peak_s: w.recv.peak || 0, open: !!w.openedAt && !w.closedAt }))); },
    async clear() { S = { ...S, sigs: {}, ws: {}, sse: {}, beacons: {}, hosts: {}, timeline: [], workers: [], errors: [], counters: { http: 0, ws: 0, wsmsg: 0, sse: 0, raw: 0 } }; IDB.q = []; IDB.rawBytes = 0; await IDB.clear(); console.log('[NETMAP] borrado'); ui.refresh(); },
    ui(on = true) { ui.show(on); },
    help() { console.log('%cNETMAP', 'font-weight:bold;font-size:14px', '\n  NETMAP.mark("Voleibol")   → pon una marca al cambiar de deporte/pantalla (muy útil)\n  NETMAP.export()           → descarga .map.json (mapa) y .raw.jsonl.gz (muestras)\n  NETMAP.exportMap()        → solo el mapa (pequeño)\n  NETMAP.full(true, /livefeed|GetGame/i, 120) → guarda TODAS las respuestas que coincidan, 120 min (para tipo "cinta")\n  NETMAP.full(false)        → vuelve al muestreo normal\n  NETMAP.top() / .ws() / .status() → resumen en consola\n  NETMAP.pause() / .pause(false) / .clear()'); },
    _state: () => S,
  };
  Object.defineProperty(window, 'NETMAP', { value: API, configurable: true });
  Object.defineProperty(window, '__NETMAP__', { value: true });

  // ───────────────────────── mini-panel ─────────────────────────
  const ui = (() => {
    let host, root, el = {};
    const css = '.b{all:initial;font:12px/1.3 system-ui,sans-serif;position:fixed;left:8px;bottom:8px;z-index:2147483647;background:#111c;color:#fff;border-radius:10px;padding:6px 8px;display:flex;gap:6px;align-items:center;backdrop-filter:blur(4px);box-shadow:0 2px 12px #0006}.b *{all:unset;box-sizing:border-box}.t{font:600 11px system-ui;opacity:.9;white-space:nowrap}.k{cursor:pointer;background:#fff2;padding:3px 7px;border-radius:6px;font:11px system-ui}.k:hover{background:#fff4}.on{background:#c33}';
    function build() {
      if (!CFG.ui || host || !document.body) return;
      host = document.createElement('div'); host.style.cssText = 'all:initial'; root = host.attachShadow({ mode: 'closed' });
      root.innerHTML = '<style>' + css + '</style><div class="b"><span class="t" id="t">NETMAP</span><span class="k" id="m">🏷 Marca</span><span class="k" id="e">⬇ Exportar</span><span class="k" id="f">⏺ Full</span><span class="k" id="p">⏸</span><span class="k" id="x">✕</span></div>';
      ['t', 'm', 'e', 'f', 'p', 'x'].forEach((i) => (el[i] = root.getElementById(i)));
      el.m.onclick = () => { const t = prompt('Marca (p. ej. el deporte/pantalla donde estás ahora):'); if (t) API.mark(t); };
      el.e.onclick = () => exportAll();
      el.f.onclick = () => API.full(!(full.on && now() < full.until));
      el.p.onclick = () => API.pause(!paused);
      el.x.onclick = () => show(false);
      document.body.appendChild(host); refresh();
    }
    function refresh() { if (!el.t) return; const n = Object.keys(S.sigs).length; el.t.textContent = (paused ? '⏸ ' : '● ') + 'NETMAP ' + n + ' ep · ' + S.counters.http + ' http · ' + S.counters.wsmsg + ' ws'; el.f.classList.toggle('on', full.on && now() < full.until); el.f.textContent = (full.on && now() < full.until) ? '⏺ FULL' : '⏺ Full'; }
    function show(on) { if (on) { build(); if (host) host.style.display = ''; } else if (host) host.style.display = 'none'; }
    setInterval(refresh, 1500);
    return { build, refresh, show };
  })();

  // ───────────────────────── arranque ─────────────────────────
  IDB.open().then(async (ok) => { if (ok) await restoreState(); else console.warn('[NETMAP] IndexedDB no disponible: solo se guardará el mapa en memoria'); });
  setInterval(persistState, 4000);
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => ui.build()); else ui.build();
  tl('start', { url: location.href.slice(0, 200) });
  console.log('%c[NETMAP] activo en ' + HOST + ' · F12 → NETMAP.help() · navega y pulsa ⬇ Exportar (o NETMAP.export())', 'color:#0a0;font-weight:bold');
})();
