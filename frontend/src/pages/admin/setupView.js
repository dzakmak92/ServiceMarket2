/* Admin → Einrichtung: the small rules of the screen, free of React so node
   can test them (setupView.test.mjs). The data comes from
   GET /api/admin/setup (backend/services/setup_check.py, cron_runs.py):
   which settings are set, never a value. */

const FAULTS = ['missing', 'half', 'different'];

/** Something is wrong (an open owner decision is not). */
export function isFault(item) {
  return FAULTS.includes(item?.state);
}

/** The translation key of an item ('i'), a group ('g') or its fix line ('f').
 *  The KI-Entwurf's words are with its other texts (b5ai_). */
export function wordKey(kind, key) {
  return `${String(key).startsWith('ai_quote') ? 'b5ai_setup' : 'b4s'}_${kind}_${key}`;
}

/** The tag tone of a setting: red only for a required one that is wrong. */
export function settingTone(item) {
  if (item?.state === 'ok') return 'ok';
  if (!isFault(item)) return 'muted';
  return item.level === 'required' ? 'bad' : 'warn';
}

/** Whether a group shows its "how to fix it" line. */
export function needsFix(group) {
  return (group?.items || []).some((i) => isFault(i) || i.state === 'open');
}

/** Groups with a missing required setting first, otherwise in the server's order. */
export function sortGroups(groups) {
  const rank = (g) => ((g.items || []).some((i) => isFault(i) && i.level === 'required') ? 0 : 1);
  return (groups || []).map((g, i) => [rank(g), i, g]).sort((a, b) => a[0] - b[0] || a[1] - b[1]).map((x) => x[2]);
}

const JOB_TONE = { ok: 'ok', failed: 'warn', late: 'bad', never: 'bad', waiting: 'muted', unscheduled: 'muted' };
export function jobTone(state) {
  return JOB_TONE[state] || 'neutral';
}

/** What the admin still has to look at, for the menu badge. A failed load is
 *  0: the badge never invents a number, the screen itself shows the error. */
export function setupCount(data) {
  return Number(data?.missing_required || 0) + Number(data?.jobs?.problems || 0);
}

/** The sentence for a finished test mail: [translation key, values]. */
export function mailResult(r) {
  const key = { sent: 'b4s_mail_sent', refused: 'b4s_mail_refused', unclear: 'b4s_mail_unclear', off: 'b4s_mail_off' }[r?.status];
  return [key || 'b4s_mail_unclear', { a: r?.to || '', d: r?.detail || '–' }];
}

/** The sentence for a finished storage test: [translation key, values]. */
export function storageResult(r) {
  if (r?.ok) return ['b4s_sto_ok', {}];
  const step = ['config', 'write', 'read', 'compare', 'delete'].includes(r?.step) ? r.step : 'write';
  return [`b4s_sto_${step}`, { d: r?.detail || '–' }];
}
