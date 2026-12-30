/* The draft of the Anfragen-Rechner settings page (AnfragenRechnerPage.jsx).
   Pure functions, tested in rechnerDraft.test.mjs. */

/* `savedOf` is what is stored and what the form starts with. A visitor
   contact never saved yet starts EMPTY: the profile's e-mail and phone are
   only offered next to the fields ("Vorschlag übernehmen"), so saving any
   other setting can never publish them by accident. */
export const savedOf = (d) => ({
  headline: d.headline || '',
  privacy_url: d.privacy_url || '',
  accent: d.accent || '',
  allJobs: !(d.job_keys && d.job_keys.length),
  job_keys: d.job_keys || [],
  contact_email: d.contact_email || '',
  contact_phone: d.contact_phone || '',
});
export const draftOf = (d) => savedOf(d);

export const sameJobs = (a, b) => a.allJobs === b.allJobs
  && (a.allJobs || (a.job_keys.length === b.job_keys.length && a.job_keys.every((k) => b.job_keys.includes(k))));
export const sameDraft = (a, b) => a.headline === b.headline && a.privacy_url === b.privacy_url
  && a.accent === b.accent
  && a.contact_email.trim() === b.contact_email.trim() && a.contact_phone.trim() === b.contact_phone.trim()
  && sameJobs(a, b);

/* The job_keys part of a save: only a changed selection is sent. A stored
   Leistung the Betrieb may no longer offer (its trades changed, or the list
   is hidden in contact mode) must not make every other save fail. */
export const jobKeysPatch = (draft, saved) => (saved && sameJobs(draft, saved)
  ? {}
  : { job_keys: draft.allJobs ? [] : draft.job_keys });
