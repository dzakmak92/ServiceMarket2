import React, { useEffect, useState } from 'react';
import { toast } from 'sonner';
import {
  X, Phone, Mail, Globe, MapPin, Star, ExternalLink, RefreshCw, Ban, ShieldCheck, Send, Check, UserRound,
  StickyNote, PhoneCall, FileText, Users, AtSign, Trash2, LocateFixed, LayoutTemplate, Upload,
} from 'lucide-react';
import api, { formatError } from '../../api/client';
import { STATUS, WEB, WEB_PARTS, WebBadge, FitPill, fitParts, fmtDate, fmtDateTime, isoDay, mapsUrl } from './lib';

const KINDS = [
  ['note', 'Note', StickyNote, null], ['call', 'Call', PhoneCall, 'phone'], ['letter', 'Letter', FileText, 'letter'],
  ['email', 'E-mail', AtSign, 'email'], ['meeting', 'Meeting', Users, null],
];
const OUTCOMES = {
  call: ['reached – interested', 'reached – call back', 'reached – not interested', 'no answer', 'voicemail', 'wrong number'],
  letter: ['sent'], email: ['sent', 'replied', 'bounced'], meeting: ['held', 'scheduled', 'cancelled'], note: [],
};
const ACT_ICON = { note: StickyNote, call: PhoneCall, letter: FileText, email: AtSign, meeting: Users, status: Check, consent: ShieldCheck, objection: Ban };

const Section = ({ title, children, right }) => (
  <section className="px-4 py-3 border-t border-sm-border">
    <div className="flex items-center justify-between mb-2">
      <h3 className="text-[10px] font-bold uppercase tracking-wider text-ink-muted">{title}</h3>{right}
    </div>
    {children}
  </section>
);

const Bar = ({ value, max, color = '#2d6a7f' }) => (
  <div className="h-1.5 rounded-full bg-cream-deep overflow-hidden">
    <div className="h-full rounded-full" style={{ width: `${Math.round((value / max) * 100)}%`, background: color }} />
  </div>
);

export default function ProspectDrawer({ id, onClose, onChanged, onLocate, catLabel }) {
  const [d, setD] = useState(null);
  const [busy, setBusy] = useState(false);
  const [notes, setNotes] = useState('');
  const [act, setAct] = useState({ kind: 'note', outcome: '', body: '', next_follow_up: '' });

  const take = (data) => { setD(data); setNotes(data.prospect.notes || ''); };
  useEffect(() => {
    setD(null);
    let live = true;
    api.get(`/api/prospector/${id}`).then(({ data }) => { if (live) take(data); })
      .catch((e) => { toast.error(formatError(e)); onClose(); });
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  const patch = async (body, okMsg) => {
    setBusy(true);
    try {
      const { data } = await api.patch(`/api/prospector/${id}`, body);
      take(data); onChanged(); if (okMsg) toast.success(okMsg);
    } catch (e) { toast.error(formatError(e)); } finally { setBusy(false); }
  };
  const post = async (path, body, okMsg) => {
    setBusy(true);
    try {
      const { data } = await api.post(`/api/prospector/${id}/${path}`, body || {});
      take(data); onChanged(); if (okMsg) toast.success(okMsg);
      return true;
    } catch (e) { toast.error(formatError(e)); return false; } finally { setBusy(false); }
  };
  // Demo drafts are admin-only: fetch the HTML with the admin's token and
  // open it as a local blob. The tab is opened inside the click so pop-up
  // blockers let it through, then pointed at the page once it has loaded.
  const openDemo = async (demo) => {
    const tab = window.open('', '_blank');
    try {
      const res = await api.get(`/api/prospector/${id}/demos/${demo.id}`, { responseType: 'blob' });
      const url = URL.createObjectURL(new Blob([res.data], { type: 'text/html' }));
      if (tab) tab.location.href = url; else window.location.assign(url);
      setTimeout(() => URL.revokeObjectURL(url), 60000);
    } catch (e) {
      if (tab) tab.close();
      toast.error(formatError(e));
    }
  };
  const deleteDemo = async (demo) => {
    if (!window.confirm(`Delete "${demo.title}"? This cannot be undone.`)) return;
    setBusy(true);
    try {
      const { data } = await api.delete(`/api/prospector/${id}/demos/${demo.id}`);
      take(data); onChanged(); toast.success('Demo deleted');
    } catch (e) { toast.error(formatError(e)); } finally { setBusy(false); }
  };
  const uploadDemo = async (e) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    if (file.size > 4_000_000) { toast.error('File is larger than 4 MB.'); return; }
    const html = await file.text();
    const base = file.name.replace(/\.html?$/i, '');
    const kind = /vorher|nachher|compare|vergleich/i.test(base) ? 'compare' : 'site';
    const title = kind === 'compare' ? 'Vorher / Nachher – heutige Website vs. Entwurf' : `Demo-Website ${p.name}`;
    await post('demos', { kind, title, html }, 'Demo uploaded');
  };
  const logActivity = async () => {
    if (!act.body.trim() && !act.outcome) { toast.error('Add a note or pick an outcome.'); return; }
    const ok = await post('activities', { ...act, outcome: act.outcome || null, next_follow_up: act.next_follow_up || null }, 'Logged');
    if (ok) setAct({ kind: act.kind, outcome: '', body: '', next_follow_up: '' });
  };

  if (!d) {
    return (
      <aside className="fixed inset-y-0 right-0 w-full sm:w-[460px] bg-paper shadow-2xl z-[1100] flex items-center justify-center border-l border-sm-border">
        <div className="w-8 h-8 border-2 border-teal/30 border-t-teal rounded-full animate-spin" />
      </aside>
    );
  }
  const p = d.prospect;
  const ch = d.channels;
  const checks = p.web_checks || {};
  const parts = checks.parts || {};
  const rated = ['bad', 'lacking', 'good'].includes(p.web_label);
  const flags = [
    [checks.parked, 'Placeholder / parked page'], [rated && !checks.https, 'No HTTPS'], [rated && !checks.viewport, 'Not mobile-ready'],
    [checks.table_layout || checks.frames || checks.font_tags, '2000s-era markup'], [checks.flash, 'Uses Flash'],
    [checks.tls_invalid, 'Invalid certificate'], [checks.copyright_year && checks.copyright_year < new Date().getFullYear() - 3, `Copyright ${checks.copyright_year}`],
    [rated && !checks.impressum, 'No imprint found'], [rated && !checks.datenschutz, 'No privacy page found'],
    [rated && !checks.form && !checks.booking, 'No enquiry form or booking'], [checks.blocked, 'Site blocked the check'],
    [checks.error, `Did not load (${checks.error})`], [checks.http_status >= 400, `HTTP ${checks.http_status}`],
    [checks.social_only, 'Only a social / directory page'],
  ].filter(([on]) => on).map(([, l]) => l);
  const pluses = [
    [checks.booking, 'Online booking / quote tool'], [checks.messenger, 'Chat or WhatsApp'], [checks.analytics, 'Analytics installed'],
    [checks.reviews_widget, 'Reviews widget'], [checks.builder, `Built with ${checks.builder}`], [checks.js_shell, 'JavaScript app'],
  ].filter(([on]) => on).map(([, l]) => l);

  return (
    <aside className="fixed inset-y-0 right-0 w-full sm:w-[460px] bg-paper shadow-2xl z-[1100] flex flex-col border-l border-sm-border" data-testid="prospect-drawer">
      <header className="px-4 pt-3 pb-3 bg-cream-soft">
        <div className="flex items-start gap-2">
          <div className="flex-1 min-w-0">
            <div className="text-[11px] text-ink-muted font-semibold">{d.category.label} · {p.country}{p.region ? ` · ${p.region}` : ''}</div>
            <h2 className="font-headings font-bold text-ink text-lg leading-tight break-words">{p.name}</h2>
            <div className="flex flex-wrap items-center gap-1.5 mt-1.5">
              <FitPill fit={p.fit} /><WebBadge label={p.web_label} score={p.web_score} />
              {p.legal_form && <span className="text-[11px] text-ink-soft bg-paper border border-sm-border rounded-full px-2 py-0.5">{p.legal_form}</span>}
              {p.sole_proprietor && <span className="text-[11px] text-amber-text bg-amber-tint/60 rounded-full px-2 py-0.5 inline-flex items-center gap-1" title="A sole proprietor's business data is personal data under GDPR"><UserRound size={11} />personal data</span>}
              {p.rating && <span className="text-[11px] text-ink-soft inline-flex items-center gap-0.5"><Star size={11} className="text-amber-deep" fill="currentColor" />{p.rating.toFixed(1)} ({p.review_count})</span>}
            </div>
          </div>
          <button onClick={onClose} className="w-8 h-8 rounded-full hover:bg-cream-deep flex items-center justify-center text-ink-soft" aria-label="Close" data-testid="drawer-close"><X size={18} /></button>
        </div>
        {p.do_not_contact && (
          <div className="mt-2 rounded-[10px] bg-red-warn text-paper text-[12px] font-semibold px-3 py-2 flex items-center gap-2"><Ban size={14} />Objected – do not contact through any channel.</div>
        )}
      </header>

      <div className="flex-1 overflow-y-auto">
        <section className="px-4 py-3 space-y-1.5 text-[13px]">
          {(p.street || p.city) && (
            <div className="flex items-start gap-2 text-ink"><MapPin size={14} className="mt-0.5 text-ink-muted shrink-0" />
              <span className="flex-1">{[p.street, [p.postal_code, p.city].filter(Boolean).join(' ')].filter(Boolean).join(', ')}</span>
              {p.lat && <button onClick={() => onLocate(p)} className="text-teal" title="Show on the map"><LocateFixed size={14} /></button>}
              <a href={mapsUrl(p)} target="_blank" rel="noreferrer" className="text-teal" title="Open in Google Maps"><ExternalLink size={14} /></a>
            </div>
          )}
          <div className="flex items-center gap-2"><Phone size={14} className="text-ink-muted shrink-0" />
            {p.phone ? <a className="text-teal font-medium" href={`tel:${p.phone.replace(/\s/g, '')}`}>{p.phone}</a> : <span className="text-ink-muted">no phone listed</span>}
          </div>
          <div className="flex items-center gap-2"><Mail size={14} className="text-ink-muted shrink-0" />
            {p.email ? <span className="text-ink break-all">{p.email}</span> : <span className="text-ink-muted">no e-mail published</span>}
            {(p.emails || []).length > 1 && <span className="text-[11px] text-ink-muted" title={p.emails.join(', ')}>+{p.emails.length - 1}</span>}
          </div>
          <div className="flex items-center gap-2"><Globe size={14} className="text-ink-muted shrink-0" />
            {p.website ? <a className="text-teal font-medium truncate" href={p.website} target="_blank" rel="noreferrer">{p.domain || p.website}</a> : <span className="text-ink-muted">no website</span>}
          </div>
        </section>

        {(
          <Section title="Demo website" right={
            <label className={`text-[11px] font-semibold text-teal inline-flex items-center gap-1 cursor-pointer ${busy ? 'opacity-50 pointer-events-none' : ''}`} title="Upload a single-file demo page (.html) – private, admin only">
              <Upload size={12} />Upload .html
              <input type="file" accept=".html,.htm,text/html" className="hidden" onChange={uploadDemo} data-testid="upload-demo" />
            </label>
          }>
            {(d.demos || []).length === 0 && <div className="text-[12px] text-ink-muted">No demo yet. Upload one to open it from here (private, kept 60 days).</div>}
            <div className="space-y-1.5" data-testid="prospect-demos">
              {d.demos.map((m) => (
                <div key={m.id} className="flex items-center gap-2 rounded-[10px] bg-cream-soft border border-sm-border px-3 py-2">
                  <LayoutTemplate size={15} className="text-teal shrink-0" />
                  <button onClick={() => openDemo(m)} className="flex-1 min-w-0 text-left" data-testid="open-demo">
                    <div className="text-[13px] font-semibold text-teal truncate">{m.title}</div>
                    <div className="text-[11px] text-ink-muted">Built {fmtDate(m.created_at)} · delete by {fmtDate(m.delete_after)}</div>
                  </button>
                  <button onClick={() => openDemo(m)} className="text-teal" title="Open in a new tab"><ExternalLink size={14} /></button>
                  <button onClick={() => deleteDemo(m)} disabled={busy} className="text-ink-muted hover:text-red-warn" title="Delete this demo"><Trash2 size={14} /></button>
                </div>
              ))}
            </div>
          </Section>
        )}

        <Section title="What you may do today">
          <div className="space-y-1.5">
            {[['letter', 'Letter', FileText], ['phone', 'Phone call', PhoneCall], ['email', 'E-mail', AtSign]].map(([k, l, Icon]) => {
              const c = ch[k];
              const tone = !c.allowed ? 'bg-red-warn/10 text-red-warn' : c.caution ? 'bg-amber-tint/60 text-amber-text' : 'bg-green-pos/10 text-green-text';
              return (
                <div key={k} className="flex items-start gap-2 text-[12px]">
                  <span className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 font-semibold shrink-0 w-[104px] ${tone}`}>
                    <Icon size={12} />{l}
                  </span>
                  <span className="text-ink-soft"><b className="text-ink">{!c.allowed ? 'Not allowed.' : c.caution ? 'With care.' : 'Allowed.'}</b> {c.why}</span>
                </div>
              );
            })}
          </div>
          <div className="grid grid-cols-2 gap-1.5 mt-2.5 text-[12px]">
            <label className="flex items-center gap-1.5 text-ink cursor-pointer"><input type="checkbox" className="accent-[#2d6a7f]" disabled={busy || p.do_not_contact} checked={!!p.consent_phone_at} onChange={(e) => patch({ consent_phone: e.target.checked })} />Consent to calls{p.consent_phone_at ? ` · ${fmtDate(p.consent_phone_at)}` : ''}</label>
            <label className="flex items-center gap-1.5 text-ink cursor-pointer"><input type="checkbox" className="accent-[#2d6a7f]" disabled={busy || p.do_not_contact} checked={!!p.consent_email_at} onChange={(e) => patch({ consent_email: e.target.checked })} />Consent to e-mail{p.consent_email_at ? ` · ${fmtDate(p.consent_email_at)}` : ''}</label>
            <label className="flex items-center gap-1.5 text-ink cursor-pointer col-span-2" title="GDPR Art. 14: tell them where you got their data, at the latest with the first contact"><input type="checkbox" className="accent-[#2d6a7f]" disabled={busy} checked={!!p.art14_notified_at} onChange={(e) => patch({ art14_notified: e.target.checked })} />Data-source notice given (Art. 14 GDPR){p.art14_notified_at ? ` · ${fmtDate(p.art14_notified_at)}` : ''}</label>
          </div>
        </Section>

        <Section title="Pipeline">
          <div className="grid grid-cols-2 gap-2 text-[12px] text-ink-soft">
            <label>Stage
              <select value={p.status} disabled={busy} onChange={(e) => patch({ status: e.target.value })} data-testid="drawer-status"
                className="mt-0.5 w-full h-9 px-2 rounded-md border border-sm-border bg-paper text-ink text-[13px]">
                {Object.entries(STATUS).map(([k, s]) => <option key={k} value={k}>{s.label}</option>)}
              </select>
            </label>
            <label>Next follow-up
              <div className="flex gap-1 mt-0.5">
                <input type="date" value={p.next_follow_up || ''} disabled={busy}
                  onChange={(e) => patch(e.target.value ? { next_follow_up: e.target.value } : { clear_follow_up: true })}
                  className="flex-1 min-w-0 h-9 px-2 rounded-md border border-sm-border bg-paper text-ink text-[13px]" />
              </div>
            </label>
          </div>
          <div className="flex items-center gap-1.5 mt-2 text-[12px] text-ink-soft">
            Priority
            {[1, 2, 3].map((n) => (
              <button key={n} onClick={() => patch({ priority: p.priority === n ? 0 : n })} aria-label={`Priority ${n}`}
                className={p.priority >= n ? 'text-amber-deep' : 'text-ink-muted/30 hover:text-amber'}><Star size={17} fill="currentColor" /></button>
            ))}
            <span className="flex-1" />
            {[['+1 d', 1], ['+3 d', 3], ['+1 wk', 7], ['+2 wk', 14]].map(([l, n]) => (
              <button key={l} onClick={() => patch({ next_follow_up: isoDay(n) })} className="px-2 py-0.5 rounded-full border border-sm-border text-[11px] text-ink hover:border-ink-muted">{l}</button>
            ))}
          </div>
          <textarea value={notes} onChange={(e) => setNotes(e.target.value)} onBlur={() => { if (notes !== (p.notes || '')) patch({ notes }, 'Notes saved'); }}
            placeholder="Notes – who decides, what they use today, what to pitch…" rows={3} data-testid="drawer-notes"
            className="mt-2 w-full rounded-md border border-sm-border px-2.5 py-2 text-[13px] text-ink placeholder:text-ink-muted focus:outline-none focus:border-teal" />
        </Section>

        <Section title="Log a contact">
          <div className="flex flex-wrap gap-1">
            {KINDS.map(([k, l, Icon, gate]) => {
              const blocked = gate && !ch[gate].allowed;
              return (
                <button key={k} disabled={blocked} title={blocked ? ch[gate].why : ''} onClick={() => setAct({ ...act, kind: k, outcome: '' })}
                  className={`inline-flex items-center gap-1 px-2.5 h-8 rounded-full text-[12px] font-semibold border ${act.kind === k ? 'bg-ink text-paper border-ink' : 'bg-paper text-ink border-sm-border'} disabled:opacity-35 disabled:cursor-not-allowed`}>
                  <Icon size={13} />{l}
                </button>
              );
            })}
          </div>
          {OUTCOMES[act.kind].length > 0 && (
            <select value={act.outcome} onChange={(e) => setAct({ ...act, outcome: e.target.value })}
              className="mt-2 w-full h-9 px-2 rounded-md border border-sm-border bg-paper text-ink text-[13px]">
              <option value="">Outcome…</option>
              {OUTCOMES[act.kind].map((o) => <option key={o} value={o}>{o}</option>)}
            </select>
          )}
          <textarea value={act.body} onChange={(e) => setAct({ ...act, body: e.target.value })} rows={2} placeholder="What happened?" data-testid="activity-body"
            className="mt-2 w-full rounded-md border border-sm-border px-2.5 py-2 text-[13px] text-ink placeholder:text-ink-muted focus:outline-none focus:border-teal" />
          <div className="flex items-center gap-2 mt-1.5">
            <label className="text-[12px] text-ink-soft flex items-center gap-1.5 flex-1">Follow up
              <input type="date" value={act.next_follow_up} onChange={(e) => setAct({ ...act, next_follow_up: e.target.value })}
                className="h-8 px-2 rounded-md border border-sm-border bg-paper text-ink text-[12px]" />
            </label>
            <button onClick={logActivity} disabled={busy} data-testid="activity-save"
              className="h-8 px-3.5 rounded-full bg-teal text-paper text-[12px] font-semibold inline-flex items-center gap-1.5 disabled:opacity-50"><Send size={13} />Log</button>
          </div>
          <ol className="mt-3 space-y-2">
            {d.activities.length === 0 && <li className="text-[12px] text-ink-muted">No contact logged yet.</li>}
            {d.activities.map((a) => {
              const Icon = ACT_ICON[a.kind] || StickyNote;
              return (
                <li key={a.id} className="flex gap-2 text-[12px] group">
                  <span className="w-6 h-6 rounded-full bg-cream-deep text-ink-soft flex items-center justify-center shrink-0"><Icon size={12} /></span>
                  <div className="flex-1 min-w-0">
                    <div className="text-ink"><b className="capitalize">{a.kind}</b>{a.outcome ? ` · ${STATUS[a.outcome]?.label || a.outcome}` : ''}</div>
                    {a.body && <div className="text-ink-soft whitespace-pre-wrap break-words">{a.body}</div>}
                    <div className="text-ink-muted text-[11px]">{fmtDateTime(a.created_at)}</div>
                  </div>
                  {['note', 'call', 'letter', 'email', 'meeting'].includes(a.kind) && (
                    <button onClick={async () => { const { data } = await api.delete(`/api/prospector/${id}/activities/${a.id}`); take(data); }}
                      className="opacity-0 group-hover:opacity-100 text-ink-muted hover:text-red-warn self-start" aria-label="Delete entry"><Trash2 size={12} /></button>
                  )}
                </li>
              );
            })}
          </ol>
        </Section>

        <Section title="Website check" right={p.website && (
          <button onClick={() => post('rescore', null, 'Website re-checked')} disabled={busy}
            className="text-[11px] font-semibold text-teal inline-flex items-center gap-1 disabled:opacity-50"><RefreshCw size={11} className={busy ? 'animate-spin' : ''} />check again</button>
        )}>
          <div className="text-[12px] text-ink-soft mb-2">{WEB[p.web_label]?.hint}{p.web_checked_at ? ` · checked ${fmtDate(p.web_checked_at)}` : ''}</div>
          {rated && Object.keys(parts).length > 0 && (
            <div className="space-y-1.5">
              {WEB_PARTS.map(([k, l, max]) => (
                <div key={k} className="grid grid-cols-[130px_1fr_34px] items-center gap-2 text-[12px]">
                  <span className="text-ink-soft">{l}</span><Bar value={parts[k] || 0} max={max} color={WEB[p.web_label].color} />
                  <span className="text-right tabular-nums text-ink-muted">{parts[k] || 0}/{max}</span>
                </div>
              ))}
            </div>
          )}
          {(flags.length > 0 || pluses.length > 0) && (
            <div className="flex flex-wrap gap-1 mt-2.5">
              {flags.map((f) => <span key={f} className="text-[11px] rounded-full px-2 py-0.5 bg-red-warn/10 text-red-warn font-medium">{f}</span>)}
              {pluses.map((f) => <span key={f} className="text-[11px] rounded-full px-2 py-0.5 bg-cream-deep text-ink-soft font-medium">{f}</span>)}
            </div>
          )}
        </Section>

        <Section title={`Fit ${p.fit} / 100`}>
          <div className="space-y-1.5">
            {fitParts(p).map(([l, v, max, why]) => (
              <div key={l} className="grid grid-cols-[90px_1fr_110px] items-center gap-2 text-[12px]">
                <span className="text-ink-soft">{l}</span><Bar value={v} max={max} />
                <span className="text-right text-ink-muted truncate">{why}</span>
              </div>
            ))}
          </div>
        </Section>

        <Section title="Where this data comes from">
          <div className="text-[12px] text-ink-soft space-y-0.5">
            <div>Source: <b className="text-ink">{{ google_maps: 'Google Maps (public listing)', osm: 'OpenStreetMap', manual: 'Added by hand' }[p.source]}</b></div>
            {p.source_query && <div>Search: {p.source_query}</div>}
            <div>Collected: {fmtDate(p.collected_at)}</div>
            {(p.category_keys || []).length > 1 && <div>Also found as: {p.category_keys.filter((k) => k !== p.category_key).map(catLabel).join(', ')}</div>}
          </div>
          {!p.do_not_contact ? (
            <button disabled={busy} data-testid="drawer-dnc"
              onClick={() => { if (window.confirm(`Record an objection for ${p.name}? It will be blocked on every channel and stay blocked if the data is imported again.`)) patch({ do_not_contact: true }, 'Objection recorded'); }}
              className="mt-3 w-full h-9 rounded-full border border-red-warn/40 text-red-warn text-[12px] font-semibold inline-flex items-center justify-center gap-1.5 hover:bg-red-warn/5"><Ban size={13} />They objected – never contact again</button>
          ) : (
            <button disabled={busy} onClick={() => { if (window.confirm('Lift the block? Only do this if the objection was recorded by mistake.')) patch({ do_not_contact: false }, 'Block lifted'); }}
              className="mt-3 w-full h-9 rounded-full border border-sm-border text-ink-soft text-[12px] font-semibold">Recorded by mistake – lift the block</button>
          )}
        </Section>
      </div>
    </aside>
  );
}
