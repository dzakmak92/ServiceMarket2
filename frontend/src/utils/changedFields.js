/* The keys of `current` whose value differs from `baseline`, with their new
   values. Values are compared as JSON, so arrays and nulls compare by value.

   Used by settings forms to send only what the user changed, so a form that
   was filled from a failed or stale load can never write its defaults over
   saved data. */
export function changedFields(baseline, current) {
  const out = {};
  Object.keys(current || {}).forEach((k) => {
    if (JSON.stringify(current[k]) !== JSON.stringify((baseline || {})[k])) out[k] = current[k];
  });
  return out;
}
