/**
 * Angefangene Kalkulationen ("Entwürfe"), für alle Gewerke.
 *
 * Eine Kalkulation wird nach jeder Änderung hier gesichert, ohne Nachfrage.
 * Die Angebotsseite zeigt sie im Tab "Entwürfe"; "Weiter" öffnet sie wieder
 * (`/estimate/{trade}?draft={id}`). Wird daraus ein Angebot, verschwindet sie.
 * Unberührt nach 30 Tagen fällt sie heraus.
 *
 * Im Browser (localStorage) und, seit Wave E P01 (calc_tool-18), auf dem
 * Server (`/api/calc/drafts`, Migration 087): eine auf dem Handy auf der
 * Baustelle begonnene Kalkulation liegt danach auch am Büro-PC. Der Browser
 * schreibt zuerst (Write-ahead-Cache, und das, was offline geht); was noch
 * nicht beim Server ist, steht in einer Warteschlange und wird gesendet,
 * sobald Verbindung besteht. Gleiche Entwurfs-ID auf beiden Seiten; die
 * neuere Änderung (`updatedAt`) gewinnt.
 *
 * Eintrag: { id, kind: 'folierung' | 'estimate', trade, title, sub, step,
 *            steps, net, updatedAt, payload }
 */
import { scopedKey, onAccountChange, currentScopeUser } from './userScope';

/* Je Konto: `sm_calc_drafts_v1:<user id>`. Der Schlüssel war global, und nach
   einem Kontowechsel im selben Browser sah der nächste Betrieb die Entwürfe
   (Kunde, Mengen, Preis) des vorigen und konnte daraus ein Angebot machen.
   Ohne angemeldetes Konto wird nichts gelesen und nichts geschrieben. */
const BASE_KEY = 'sm_calc_drafts_v1';
const MAX_AGE_MS = 30 * 24 * 60 * 60 * 1000;
export const DRAFTS_EVENT = 'sm-drafts';

function notify() {
  try { window.dispatchEvent(new Event(DRAFTS_EVENT)); } catch { /* kein window */ }
}
// Listen neu lesen, sobald ein anderes Konto angemeldet ist.
onAccountChange(notify);

function read() {
  const key = scopedKey(BASE_KEY);
  if (!key) return [];
  try { return JSON.parse(localStorage.getItem(key) || '[]') || []; } catch { return []; }
}
function write(list) {
  const key = scopedKey(BASE_KEY);
  if (key) {
    try { localStorage.setItem(key, JSON.stringify(list)); } catch { /* privat oder voll */ }
  }
  notify();
}

export function listDrafts() {
  const now = Date.now();
  const all = read();
  const fresh = all.filter((d) => now - new Date(d.updatedAt).getTime() < MAX_AGE_MS);
  if (fresh.length !== all.length) write(fresh);
  return fresh.sort((a, b) => new Date(b.updatedAt) - new Date(a.updatedAt));
}

export function getDraft(id) { return read().find((d) => d.id === id) || null; }

export function newDraftId() { return `d_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 6)}`; }

export function saveDraft(entry) {
  const list = read().filter((d) => d.id !== entry.id);
  list.push({ ...entry, updatedAt: new Date().toISOString() });
  write(list);
  queuePut(entry.id);
}

export function removeDraft(id) {
  write(read().filter((d) => d.id !== id));
  queueDel(id);
  // A pointer to a draft that is gone points at nothing.
  const cur = readCurrent();
  const left = Object.fromEntries(Object.entries(cur).filter(([, v]) => v !== id));
  if (Object.keys(left).length !== Object.keys(cur).length) writeCurrent(left);
}

/* Die laufende Kalkulation (ph-08). Neuladen, Zurück oder ein Abstecher
   woandershin ließen den Rechner leer, obwohl der Entwurf hier lag. Jetzt
   merkt sich der Rechner, welcher Entwurf gerade offen ist, und /estimate
   öffnet ihn wieder, bis daraus ein Angebot wird oder er verworfen wird. Je
   Konto, wie die Entwürfe selbst.

   Wave E P01 (calc_tool-02): eine Kalkulation für alle Gewerke, also ein
   Zeiger, nicht einer je Gewerk. Die alten Zeiger je Gewerk werden noch
   gelesen (der neueste noch vorhandene Entwurf), bis der erste neue
   geschrieben ist. */
const CURRENT_KEY = 'sm_est_current_v1';
const CALC = '_calc';
function readCurrent() {
  const key = scopedKey(CURRENT_KEY);
  if (!key) return {};
  try { return JSON.parse(localStorage.getItem(key) || '{}') || {}; } catch { return {}; }
}
function writeCurrent(map) {
  const key = scopedKey(CURRENT_KEY);
  if (!key) return;
  try { localStorage.setItem(key, JSON.stringify(map)); } catch { /* privat oder voll */ }
}
const newest = (a, b) => new Date(b.updatedAt) - new Date(a.updatedAt);
/** The draft id of the open calculation, if it still exists. */
export function currentDraftId() {
  const cur = readCurrent();
  if (cur[CALC]) return getDraft(cur[CALC]) ? cur[CALC] : null;
  const old = Object.values(cur).map((v) => getDraft(v))
    .filter((d) => d && d.kind === 'estimate').sort(newest);
  return old[0]?.id || null;
}
export function setCurrentDraft(id) {
  const cur = readCurrent();
  if (cur[CALC] !== id || Object.keys(cur).length !== 1) writeCurrent({ [CALC]: id });
}
export function clearCurrentDraft() {
  if (Object.keys(readCurrent()).length) writeCurrent({});
}

export function restoreDraft(entry) {
  if (!entry) return;
  write([...read().filter((d) => d.id !== entry.id), entry]);
  queuePut(entry.id);
}

/* ── Abgleich mit dem Server (Wave E P01, calc_tool-18) ────────────────────
   `connectDraftServer(api)` gibt dieser Datei den API-Client; ohne ihn (in
   Tests, vor dem Anmelden) bleibt alles im Browser wie bisher. Die
   Warteschlange je Konto: `put` (an den Server zu senden), `del` (dort zu
   löschen) und `seen` (der Stand, den der Server zuletzt hatte — ein
   Entwurf, der dort fehlt, obwohl er schon dort war und hier seither nicht
   geändert wurde, wurde auf einem anderen Gerät gelöscht). */
const SYNC_KEY = 'sm_calc_sync_v1';
let transport = null;
let timer = null;
let flushing = null;

function readSync() {
  const key = scopedKey(SYNC_KEY);
  const empty = { put: {}, del: {}, seen: {} };
  if (!key) return empty;
  try { return { ...empty, ...(JSON.parse(localStorage.getItem(key) || '{}') || {}) }; } catch { return empty; }
}
function writeSync(s) {
  const key = scopedKey(SYNC_KEY);
  if (key) {
    try { localStorage.setItem(key, JSON.stringify(s)); } catch { /* privat oder voll */ }
  }
}
const stamp = (iso) => { const n = new Date(iso).getTime(); return Number.isFinite(n) ? n : 0; };
const ok = (id) => /^[A-Za-z0-9_-]{1,64}$/.test(String(id || ''));
/* A 4xx the same request will get again (not 408/429, not an expired
   session): dropped rather than retried for ever. */
const permanent = (st) => st >= 400 && st < 500 && ![401, 403, 408, 429].includes(st);

function schedule() {
  if (!transport) return;
  clearTimeout(timer);
  timer = setTimeout(() => { flushDrafts(); }, 1200);
}
function queuePut(id) {
  if (!scopedKey(SYNC_KEY) || !ok(id)) return;
  const s = readSync();
  s.put[id] = 1; delete s.del[id];
  writeSync(s); schedule();
}
function queueDel(id) {
  if (!scopedKey(SYNC_KEY) || !ok(id)) return;
  const s = readSync();
  delete s.put[id]; s.del[id] = 1; delete s.seen[id];
  writeSync(s); schedule();
}

/** How many changes are still waiting for the server. */
export function pendingDraftSync() {
  const s = readSync();
  return Object.keys(s.put).length + Object.keys(s.del).length;
}

/** The server's copy, where it is the newer one; `seen` either way. */
function takeServer(list, s, d) {
  const i = list.findIndex((x) => x.id === d.id);
  const mine = i >= 0 ? list[i] : null;
  if (!mine || stamp(d.updatedAt) > stamp(mine.updatedAt)) {
    const { updatedAt, ...rest } = d;
    const entry = { ...rest, updatedAt };
    if (i >= 0) list.splice(i, 1, entry); else list.push(entry);
  }
  s.seen[d.id] = d.updatedAt;
}

/** Send what is waiting. Stops at the first failure that is not the
 *  request's own fault (offline, server down) and tries again later. */
export function flushDrafts() {
  if (!transport || !scopedKey(BASE_KEY)) return Promise.resolve();
  if (typeof navigator !== 'undefined' && navigator.onLine === false) return Promise.resolve();
  if (flushing) return flushing;
  const who = currentScopeUser();
  flushing = (async () => {
    let s = readSync();
    for (const id of Object.keys(s.del)) {
      try {
        await transport.delete(`/api/calc/drafts/${id}`);
      } catch (e) {
        if (!permanent(e?.response?.status)) return;
      }
      if (currentScopeUser() !== who) return;          // signed out meanwhile
      s = readSync(); delete s.del[id]; writeSync(s);
    }
    for (const id of Object.keys(s.put)) {
      const d = getDraft(id);
      if (d) {
        try {
          const { data } = await transport.put(`/api/calc/drafts/${id}`, {
            kind: d.kind === 'folierung' ? 'folierung' : 'estimate',
            title: String(d.title || '').slice(0, 200), entry: d, updated_at: d.updatedAt,
          });
          if (currentScopeUser() !== who) return;
          s = readSync();
          const list = read();
          if (data?.id) takeServer(list, s, data);
          /* Changed again while the request was out: still waiting. */
          const now = getDraft(id);
          if (!now || stamp(now.updatedAt) <= stamp(data?.updatedAt)) delete s.put[id];
          writeSync(s);
          if (data?.id) write(list);
        } catch (e) {
          if (!permanent(e?.response?.status)) return;
          s = readSync(); delete s.put[id]; writeSync(s);
        }
      } else {
        s = readSync(); delete s.put[id]; writeSync(s);
      }
    }
  })().catch(() => {}).finally(() => { flushing = null; });
  return flushing;
}

/** Fetch the server's drafts, merge them with this browser's, and send
 *  what the server does not have yet. Resolves to whether the server
 *  answered. */
export async function syncDrafts() {
  if (!transport || !scopedKey(BASE_KEY)) return false;
  const who = currentScopeUser();
  let data;
  try {
    ({ data } = await transport.get('/api/calc/drafts'));
  } catch {
    return false;
  }
  if (currentScopeUser() !== who) return false;
  const server = (data?.drafts || []).filter((d) => ok(d?.id));
  const s = readSync();
  const list = read();
  const onServer = new Set(server.map((d) => d.id));
  server.forEach((d) => {
    if (s.del[d.id]) return;                       // deleted here, not sent yet
    const mine = list.find((x) => x.id === d.id);
    if (mine && stamp(mine.updatedAt) > stamp(d.updatedAt)) s.put[d.id] = 1;
    else takeServer(list, s, d);
  });
  const kept = list.filter((d) => {
    if (onServer.has(d.id)) return true;
    const seen = s.seen[d.id];
    if (seen && stamp(d.updatedAt) <= stamp(seen) && !s.put[d.id]) {
      delete s.seen[d.id];                         // deleted on another device
      return false;
    }
    s.put[d.id] = 1;                               // never sent, or changed since
    return true;
  });
  writeSync(s);
  write(kept);
  await flushDrafts();
  return true;
}

/** Give the drafts a server to sync with (the app's API client). Sends what
 *  waited offline when the connection comes back. */
export function connectDraftServer(client) {
  if (!client || transport === client) return;
  transport = client;
  try { window.addEventListener('online', () => { flushDrafts(); }); } catch { /* kein window */ }
}
