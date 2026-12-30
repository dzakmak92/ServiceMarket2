// The `job_status` vocabulary, in the order a job moves through it.
//
// One copy, because there used to be several and they disagreed. The projects
// list was fixed to the real enum in an earlier pass; the detail page's status
// dropdown was not, and still offered active/on_hold/done/archived — names
// from the old pm_projects table that are not members of the enum at all. It
// also PATCHed them onto /api/jobs/{id}, where JobPatch has no `status` field,
// so Pydantic dropped them before the repository saw them. Two bugs stacked:
// even a correct value would have gone nowhere, and no value offered was
// correct. The result was a job that could never leave `accepted`.

import {
  Sparkles, FileText, CheckCircle, Calendar as CalendarIcon, Clock,
  Receipt, Archive, Pause,
} from 'lucide-react';

export const STATUS_META = {
  lead:        { i: Sparkles,     cls: 'text-ink-muted bg-cream-deep',   dot: 'bg-ink-muted', key: 'pm_status_lead' },
  quoted:      { i: FileText,     cls: 'text-teal bg-teal/10',           dot: 'bg-teal',      key: 'pm_status_quoted' },
  accepted:    { i: CheckCircle,  cls: 'text-teal bg-teal/10',           dot: 'bg-teal',      key: 'pm_status_accepted' },
  scheduled:   { i: CalendarIcon, cls: 'text-amber-deep bg-amber/10',    dot: 'bg-amber',     key: 'pm_status_scheduled' },
  in_progress: { i: Clock,        cls: 'text-amber-deep bg-amber/10',    dot: 'bg-amber',     key: 'pm_status_in_progress' },
  completed:   { i: CheckCircle,  cls: 'text-green-text bg-green-pos/10', dot: 'bg-green-pos', key: 'pm_status_completed' },
  invoiced:    { i: Receipt,      cls: 'text-green-text bg-green-pos/10', dot: 'bg-green-pos', key: 'pm_status_invoiced' },
  closed:      { i: Archive,      cls: 'text-ink-muted bg-cream-deep',   dot: 'bg-ink-muted', key: 'pm_status_closed' },
  cancelled:   { i: Pause,        cls: 'text-ink-muted bg-cream-deep',   dot: 'bg-ink-muted', key: 'pm_status_cancelled' },
};

export const STATUS_ORDER = Object.keys(STATUS_META);

// Which of them count as work still in hand, for the default filter and the
// pipeline tile.
export const OPEN = ['lead', 'quoted', 'accepted', 'scheduled', 'in_progress'];
export const EARNED = ['completed', 'invoiced', 'closed'];

// The label, translated. t() returns the key it was given when a translation
// is missing, and a key is truthy, so `t(k) || fallback` never fires — hence
// the explicit comparison.
//
// `job` (optional) says WHY a job is cancelled, when it says so: its offer
// was lost or ran out (quote_outcome, migration 099), it was declined in
// the inbox, or filed as spam. The job's status stays 'cancelled'; only the
// word changes.
export const cancelReason = (job) => {
  if (!job) return null;
  if (job.spam_at || job.lead_spam_at) return 'spam';
  if (job.quote_outcome === 'lost' || job.quote_outcome === 'expired') return job.quote_outcome;
  if (job.declined_at || job.lead_declined_at) return 'declined';
  return null;
};
const REASON_KEY = {
  lost: 'w2c_status_lost', expired: 'w2c_status_expired',
  declined: 'w2c_status_declined', spam: 'w2c_status_spam',
};

export const statusLabel = (status, t, job) => {
  const reason = status === 'cancelled' ? cancelReason(job) : null;
  const key = (reason && REASON_KEY[reason]) || STATUS_META[status]?.key;
  if (!key) return status;
  const label = t(key);
  return label === key ? status : label;
};
