/**
 * Angefangene Kalkulationen ("Entwürfe"), für alle Gewerke.
 *
 * Eine Kalkulation wird nach jeder Änderung hier gesichert, ohne Nachfrage.
 * Die Angebotsseite zeigt sie im Tab "Entwürfe"; "Weiter" öffnet sie wieder
 * (`/estimate/{trade}?draft={id}`). Wird daraus ein Angebot, verschwindet sie.
 * Unberührt nach 30 Tagen fällt sie heraus.
 *
 * Heute im Browser (localStorage). Das ist die einzige Stelle, die das weiß:
 * für den Abgleich zwischen Geräten werden nur diese Funktionen auf eine
 * Server-Route umgestellt.
 *
 * Eintrag: { id, kind: 'folierung' | 'estimate', trade, title, sub, step,
 *            steps, net, updatedAt, payload }
 */
import { scopedKey, onAccountChange } from './userScope';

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
}

export function removeDraft(id) {
  write(read().filter((d) => d.id !== id));
  // A pointer to a draft that is gone points at nothing.
  const cur = readCurrent();
  const left = Object.fromEntries(Object.entries(cur).filter(([, v]) => v !== id));
  if (Object.keys(left).length !== Object.keys(cur).length) writeCurrent(left);
}

/* Die laufende Kalkulation je Gewerk (ph-08). Neuladen, Zurück oder ein
   Abstecher woandershin ließen den Rechner leer, obwohl der Entwurf hier
   lag — er kam nur über Angebote › Entwürfe zurück. Jetzt merkt sich jedes
   Gewerk, welcher Entwurf gerade offen ist, und /estimate/{trade} öffnet ihn
   wieder, bis daraus ein Angebot wird oder er verworfen wird. Je Konto, wie
   die Entwürfe selbst. */
const CURRENT_KEY = 'sm_est_current_v1';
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
/** The draft id currently open for this trade, if it still exists. */
export function currentDraftId(trade) {
  const id = readCurrent()[trade];
  return id && getDraft(id) ? id : null;
}
export function setCurrentDraft(trade, id) {
  const cur = readCurrent();
  if (cur[trade] !== id) writeCurrent({ ...cur, [trade]: id });
}
export function clearCurrentDraft(trade) {
  const cur = readCurrent();
  if (trade in cur) {
    const { [trade]: _gone, ...rest } = cur;
    writeCurrent(rest);
  }
}

export function restoreDraft(entry) { if (entry) write([...read().filter((d) => d.id !== entry.id), entry]); }
