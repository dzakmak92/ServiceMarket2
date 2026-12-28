/**
 * Wo die Preiseinstellungen und gespeicherten Kalkulationen liegen.
 *
 * Heute: localStorage. Das ist bewusst die einzige Stelle, die das weiß.
 * Wenn das Backend kommt (siehe memory/FOLIERUNG.md: `folierung_settings`,
 * `folierung_calcs`, `GET /api/public/folie/{slug}`), werden nur diese vier
 * Funktionen auf `api` umgestellt; Wizard, Preisseite und öffentliche Seite
 * bleiben, wie sie sind.
 *
 * Freischaltung: serverseitig über pro_profiles.enabled_trades (Migration
 * 020), vom Admin gesetzt. Die frühere E-Mail-Liste hier im Code lag im
 * öffentlichen Bundle und wurde nirgends mehr gelesen; sie ist entfernt.
 */
import { DEFAULT_SETTINGS } from './pricing';
import { scopedKey } from '../utils/userScope';

/* Je Konto (`<name>:<user id>`, siehe utils/userScope): die Preisliste,
   die laufende und die gespeicherten Kalkulationen eines Betriebs gingen
   sonst an das nächste Konto im selben Browser. */
const SETTINGS_KEY = 'folierung_settings_v1';
const CALCS_KEY = 'folierung_calcs_v1';

function read(base, fallback) {
  const key = scopedKey(base);
  if (!key) return fallback;
  try {
    const raw = localStorage.getItem(key);
    return raw ? JSON.parse(raw) : fallback;
  } catch { return fallback; }
}
function write(base, value) {
  const key = scopedKey(base);
  if (!key) return;
  try { localStorage.setItem(key, JSON.stringify(value)); } catch { /* privat / voll: dann eben nicht */ }
}
function remove(base) {
  const key = scopedKey(base);
  if (!key) return;
  try { localStorage.removeItem(key); } catch { /* privat */ }
}

/** Einstellungen, vollständig: gespeicherte Werte über den Vorgaben, verschachtelt gemischt. */
export function loadSettings() {
  const saved = read(SETTINGS_KEY, null);
  if (!saved) return structuredClone(DEFAULT_SETTINGS);
  const out = { ...DEFAULT_SETTINGS, ...saved };
  // Bis Nov. 2026 hieß es auf der Preisseite "alle Beträge brutto". Wer damals
  // gespeichert hat, hat brutto eingetragen; das bleibt so, bis er umstellt.
  if (!saved.priceBasis) out.priceBasis = 'gross';
  for (const k of ['decors', 'primers', 'consumables', 'travel', 'extras', 'conditions', 'nesting']) {
    out[k] = { ...DEFAULT_SETTINGS[k], ...(saved[k] || {}) };
    if (k === 'decors' || k === 'primers') {
      for (const id of Object.keys(DEFAULT_SETTINGS[k])) out[k][id] = { ...DEFAULT_SETTINGS[k][id], ...(saved[k]?.[id] || {}) };
    }
  }
  return out;
}

export function saveSettings(settings) { write(SETTINGS_KEY, settings); return settings; }

/** Nur den USt.-Stand aus dem Profil festhalten, damit die Kundenseite ihn kennt. */
export function rememberVat(vat) {
  const saved = read(SETTINGS_KEY, null);
  if (saved && JSON.stringify(saved.vat) === JSON.stringify(vat)) return;
  write(SETTINGS_KEY, { ...(saved || { priceBasis: 'net' }), vat });
}

/* Die laufende Kalkulation, damit ein Wechsel über die Navigationsleiste sie
   nicht verliert. Wird gelöscht, sobald ein Angebot daraus wurde oder der
   Betrieb sie verwirft. */
const DRAFT_KEY = 'folierung_draft_v1';
export function loadDraft() { return read(DRAFT_KEY, null); }
export function saveDraft(input) { write(DRAFT_KEY, { input, at: new Date().toISOString() }); }
export function clearDraft() { remove(DRAFT_KEY); }
export function resetSettings() { remove(SETTINGS_KEY); return structuredClone(DEFAULT_SETTINGS); }

/** Gespeicherte Kalkulationen des Betriebs, neueste zuerst. */
export function loadCalcs() { return read(CALCS_KEY, []); }
export function saveCalc(entry) {
  const list = [{ id: `c_${Date.now()}`, at: new Date().toISOString(), ...entry }, ...loadCalcs()].slice(0, 50);
  write(CALCS_KEY, list);
  return list;
}
export function deleteCalc(id) {
  const list = loadCalcs().filter((c) => c.id !== id);
  write(CALCS_KEY, list);
  return list;
}
