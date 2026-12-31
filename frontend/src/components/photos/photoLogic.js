/* The photo gallery's logic, without React or app imports, so it runs under
   node in photoLogic.test.mjs.

   A photo belongs to one phase of the work: before, during or after. The API
   stores the phase as the document kind; "during" is the plain 'photo'. */

export const PHASES = ['photo_before', 'photo', 'photo_after'];
export const PHASE_LABEL = {
  photo_before: 'b5jo_before', photo: 'b5jo_during', photo_after: 'b5jo_after',
};

/** The upload kind of POST /api/uploads for a phase. */
export const uploadKind = (phase) => (phase === 'photo' ? 'job_photo' : phase);

export const isPhoto = (d) => PHASES.includes(d?.kind);

const time = (p) => +new Date(p.taken_at || p.created_at || 0) || 0;

/** [{ phase, photos }] in the order of the work, oldest photo first. */
export function byPhase(photos) {
  return PHASES.map((phase) => ({
    phase, photos: (photos || []).filter((p) => p.kind === phase).sort((a, b) => time(a) - time(b)),
  }));
}

/** The phase a new photo most likely belongs to, from the job's status. */
export function phaseForStatus(status) {
  if (status === 'in_progress') return 'photo';
  if (['completed', 'invoiced', 'closed'].includes(status)) return 'photo_after';
  return 'photo_before';
}

/** The photo before (-1) or after (+1) `id` across all phases, or null. */
export function neighbour(photos, id, step) {
  const list = byPhase(photos).flatMap((g) => g.photos);
  const i = list.findIndex((p) => p.id === id);
  return i < 0 ? null : list[i + step] || null;
}

/* ── the upload queue: one entry per chosen file ─────────────────────
   status: waiting → sending → (gone) or failed; a failed one waits again
   after "Erneut versuchen". One file is sent at a time: a phone would
   otherwise shrink ten large photos at once. */

let seq = 0;

/** Entries for the chosen files; anything that is not an image is refused
    (the camera roll also holds videos). */
export function enqueue(queue, files, phase) {
  const list = [...(files || [])];
  const ok = list.filter((f) => /^image\//i.test(f.type || '') || /\.(jpe?g|png|webp|heic|heif)$/i.test(f.name || ''));
  const added = ok.map((file) => {
    seq += 1;
    return { key: `u${seq}`, file, phase, status: 'waiting', progress: 0, error: '' };
  });
  return { queue: [...queue, ...added], refused: list.length - ok.length };
}

/** The entry to send now, or null while one is being sent or none waits. */
export function nextUp(queue) {
  if (queue.some((u) => u.status === 'sending')) return null;
  return queue.find((u) => u.status === 'waiting') || null;
}

export const patchUp = (queue, key, patch) => queue.map((u) => (u.key === key ? { ...u, ...patch } : u));
export const dropUp = (queue, key) => queue.filter((u) => u.key !== key);

/** "Erneut versuchen" for one failed file. */
export const retryUp = (queue, key) => queue.map((u) => (
  u.key === key && u.status === 'failed' ? { ...u, status: 'waiting', progress: 0, error: '' } : u));

/** Percent sent, 0 to 100, from an upload progress event. */
export function percent(e) {
  const total = Number(e?.total) || 0;
  if (!total) return 0;
  return Math.max(0, Math.min(100, Math.round((Number(e.loaded) || 0) / total * 100)));
}
