import React, { useCallback, useEffect, useRef, useState } from 'react';
import { toast } from 'sonner';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from 'recharts';
import { CalendarClock, Trash2, Play, AlertTriangle, Phone } from 'lucide-react';
import api, { formatError } from '../../api/client';
import { useLang } from '../../contexts/LangContext';
import { STATUS, PIPELINE, WEB, WEB_ORDER, FitPill, fmt, fmtDate, fmtDateTime, pct, isoDay } from './lib';

/* Boxes and figures in the desk design's look (prospector.css tokens). */
const Card = ({ title, children, right, className = '' }) => (
  <div className={`bg-paper rounded-[16px] border border-[#e6d6b8] ${className}`}>
    {title && <div className="flex items-center justify-between gap-2 px-4 pt-3.5 pb-2"><h3 className="text-ink text-[14px] font-semibold">{title}</h3>{right}</div>}
    <div className="px-4 pb-4">{children}</div>
  </div>
);

/* ── Pipeline ─────────────────────────────────────────────────────────── */
export function PipelineTab({ stats, catLabel, onPick, version }) {
  const [cols, setCols] = useState({});
  useEffect(() => {
    let live = true;
    Promise.all(PIPELINE.map((s) => api.get('/api/prospector/list', { params: { status: s, sort: 'activity', per_page: 40 } })
      .then(({ data }) => [s, data]))).then((all) => { if (live) setCols(Object.fromEntries(all)); })
      .catch((e) => toast.error(formatError(e)));
    return () => { live = false; };
  }, [version]);
  const by = stats?.by_status || {};
  const funnel = ['new', ...PIPELINE, 'not_interested'].map((k) => ({ name: STATUS[k].label, n: by[k] || 0, fill: STATUS[k].color }));
  const days = {};
  (stats?.activity || []).forEach((a) => { days[a.day] = days[a.day] || { day: a.day.slice(5) }; days[a.day][a.kind] = a.n; });
  const worked = PIPELINE.reduce((s, k) => s + (by[k] || 0), 0);

  return (
    <div className="space-y-4" data-testid="pipeline-tab">
      <div className="grid gap-3 grid-cols-2 md:grid-cols-3 xl:grid-cols-6">
        {PIPELINE.map((s) => (
          <div key={s} className="bg-paper rounded-xl border border-[#e6d6b8] flex flex-col min-h-[180px] max-h-[440px]">
            <div className="px-3 py-2 border-b border-[#e6d6b8] bg-[#f7ead2] rounded-t-xl flex items-center justify-between">
              <span className="text-[12px] font-bold text-ink inline-flex items-center gap-1.5"><span className="w-2 h-2 rounded-full" style={{ background: STATUS[s].color }} />{STATUS[s].label}</span>
              <span className="text-[12px] tabular-nums text-ink-soft">{fmt(cols[s]?.total ?? by[s] ?? 0)}</span>
            </div>
            <div className="p-1.5 space-y-1.5 overflow-y-auto">
              {(cols[s]?.rows || []).map((r) => (
                <button key={r.id} onClick={() => onPick(r.id)} className="w-full text-left rounded-[10px] border border-sm-border px-2 py-1.5 hover:border-teal bg-cream-soft/50">
                  <div className="text-[12px] font-semibold text-ink truncate">{r.name}</div>
                  <div className="text-[11px] text-ink-muted truncate">{catLabel(r.category_key)} · {r.city || r.country}</div>
                  {r.next_follow_up && <div className={`text-[11px] inline-flex items-center gap-1 ${r.next_follow_up <= isoDay() ? 'text-red-warn font-semibold' : 'text-ink-soft'}`}><CalendarClock size={11} />{fmtDate(r.next_follow_up)}</div>}
                </button>
              ))}
              {cols[s] && cols[s].rows.length === 0 && <div className="text-[11px] text-ink-muted px-1.5 py-3">Nobody here yet.</div>}
            </div>
          </div>
        ))}
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Funnel" right={<span className="text-[12px] text-ink-soft">{fmt(worked)} in work · {pct(by.customer || 0, worked)} won</span>}>
          <div className="h-56">
            <ResponsiveContainer>
              <BarChart data={funnel} layout="vertical" margin={{ left: 10, right: 30 }}>
                <CartesianGrid horizontal={false} stroke="#f0e3c8" />
                <XAxis type="number" scale="sqrt" tick={{ fontSize: 11, fill: '#4d6477' }} allowDecimals={false} />
                <YAxis type="category" dataKey="name" width={96} tick={{ fontSize: 11, fill: '#1a3a52' }} />
                <Tooltip cursor={{ fill: '#fef7ea' }} formatter={(v) => [fmt(v), 'Businesses']} />
                <Bar dataKey="n" radius={[0, 4, 4, 0]} label={{ position: 'right', fontSize: 11, fill: '#4a5a6c', formatter: (v) => fmt(v) }} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
        <Card title="Contacts logged, last 30 days">
          <div className="h-56">
            {Object.keys(days).length === 0 ? <div className="h-full flex items-center justify-center text-[13px] text-ink-muted">Nothing logged yet. Open a business and log your first call or letter.</div> : (
              <ResponsiveContainer>
                <BarChart data={Object.values(days)}>
                  <CartesianGrid vertical={false} stroke="#f0e3c8" />
                  <XAxis dataKey="day" tick={{ fontSize: 11, fill: '#4d6477' }} /><YAxis allowDecimals={false} tick={{ fontSize: 11, fill: '#4d6477' }} />
                  <Tooltip cursor={{ fill: '#fef7ea' }} />
                  <Bar dataKey="call" name="Calls" stackId="a" fill="#2d6a7f" /><Bar dataKey="letter" name="Letters" stackId="a" fill="#e8941a" />
                  <Bar dataKey="email" name="E-mails" stackId="a" fill="#5b8fb0" /><Bar dataKey="meeting" name="Meetings" stackId="a" fill="#3b6f32" />
                  <Bar dataKey="note" name="Notes" stackId="a" fill="#94a3b8" />
                </BarChart>
              </ResponsiveContainer>
            )}
          </div>
        </Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="By trade (current filters)">
          <table className="w-full text-[12px]">
            <thead><tr className="text-left text-[10px] uppercase tracking-wider text-ink-muted"><th className="py-1">Trade</th><th className="text-right">Businesses</th><th className="text-right">Weak web</th><th className="text-right">In work</th><th className="text-right">Won</th></tr></thead>
            <tbody>{(stats?.by_category || []).map((c) => (
              <tr key={c.key} className="border-t border-sm-border"><td className="py-1 text-ink">{catLabel(c.key)}</td>
                <td className="text-right tabular-nums">{fmt(c.n)}</td><td className="text-right tabular-nums text-ink-soft">{pct(c.weak_web, c.n)}</td>
                <td className="text-right tabular-nums">{fmt(c.worked)}</td><td className="text-right tabular-nums">{fmt(c.customers)}</td></tr>
            ))}</tbody>
          </table>
        </Card>
        <Card title="By region (current filters)">
          <table className="w-full text-[12px]">
            <thead><tr className="text-left text-[10px] uppercase tracking-wider text-ink-muted"><th className="py-1">Region</th><th className="text-right">Businesses</th><th className="text-right">Weak web</th><th className="text-right">In work</th></tr></thead>
            <tbody>{(stats?.by_region || []).map((c) => (
              <tr key={c.country + c.region} className="border-t border-sm-border"><td className="py-1 text-ink">{c.region} <span className="text-ink-muted">{c.country}</span></td>
                <td className="text-right tabular-nums">{fmt(c.n)}</td><td className="text-right tabular-nums text-ink-soft">{pct(c.weak_web, c.n)}</td>
                <td className="text-right tabular-nums">{fmt(c.worked)}</td></tr>
            ))}</tbody>
          </table>
        </Card>
      </div>
    </div>
  );
}

/* ── Follow-ups ───────────────────────────────────────────────────────── */
export function FollowUpsTab({ catLabel, onPick, version }) {
  const [rows, setRows] = useState(null);
  useEffect(() => {
    api.get('/api/prospector/followups').then(({ data }) => setRows(data.rows)).catch((e) => toast.error(formatError(e)));
  }, [version]);
  const today = isoDay();
  const groups = [
    ['Overdue', (r) => r.next_follow_up < today, 'text-red-warn'], ['Today', (r) => r.next_follow_up === today, 'text-amber-text'],
    ['Next 14 days', (r) => r.next_follow_up > today, 'text-ink'],
  ];
  if (!rows) return <div className="text-[13px] text-ink-muted p-6">Loading…</div>;
  if (rows.length === 0) {
    return <Card><div className="py-10 text-center text-[13px] text-ink-muted">No follow-ups scheduled. Set a date on any business and it shows up here when it is due.</div></Card>;
  }
  return (
    <div className="space-y-4" data-testid="followups-tab">
      {groups.map(([title, test, tone]) => {
        const g = rows.filter(test);
        if (!g.length) return null;
        return (
          <Card key={title} title={<span className={tone}>{title} · {g.length}</span>}>
            <div className="divide-y divide-sm-border">
              {g.map((r) => (
                <button key={r.id} onClick={() => onPick(r.id)} className="w-full text-left py-2 flex items-center gap-3 hover:bg-cream-soft rounded-md px-1">
                  <span className="text-[12px] tabular-nums text-ink-soft w-[74px] shrink-0">{fmtDate(r.next_follow_up)}</span>
                  <FitPill fit={r.fit} />
                  <span className="flex-1 min-w-0">
                    <span className="block text-[13px] font-semibold text-ink truncate">{r.name}</span>
                    <span className="block text-[11px] text-ink-muted truncate">{catLabel(r.category_key)} · {r.city || r.country}{r.notes ? ` · ${r.notes}` : ''}</span>
                  </span>
                  {r.phone && <span className="hidden sm:inline-flex items-center gap-1 text-[12px] text-ink-soft"><Phone size={12} />{r.phone}</span>}
                  <span className="text-[11px] font-semibold" style={{ color: STATUS[r.status]?.color }}>{STATUS[r.status]?.label}</span>
                </button>
              ))}
            </div>
          </Card>
        );
      })}
    </div>
  );
}

/* ── Sourcing ─────────────────────────────────────────────────────────── */
/* Runs the website check from the browser, a small batch at a time, for
   whatever the filters currently select. Stops when the tab is left. */
function WebsiteChecker({ params, pending, onChanged }) {
  const [state, setState] = useState(null);
  const stop = useRef(false);
  useEffect(() => () => { stop.current = true; }, []);
  const run = async () => {
    stop.current = false;
    let done = 0; let left = pending; let fails = 0;
    setState({ done, left, running: true });
    while (!stop.current && left > 0 && fails < 3) {
      try {
        // eslint-disable-next-line no-await-in-loop
        const { data } = await api.post('/api/prospector/check-websites', null, { params: { ...params, limit: 20 } });
        done += data.checked; left = data.remaining; fails = 0;
        if (!data.checked) break;
      } catch (e) { fails += 1; }
      setState({ done, left, running: true });
    }
    setState({ done, left, running: false });
    onChanged();
  };
  if (!pending && !state) return null;
  return (
    <div className="mt-3 rounded-[10px] bg-cream-soft border border-sm-border px-3 py-2 flex flex-wrap items-center gap-2 text-[12px]">
      <span className="text-ink flex-1 min-w-[180px]">
        {state ? `${fmt(state.done)} checked · ${fmt(state.left)} still unchecked in this filter` : `${fmt(pending)} websites in this filter are not checked yet.`}
        {!state && pending > 2000 ? ' Narrow the filter first – about 60 sites a minute.' : ''}
      </span>
      {state?.running
        ? <button onClick={() => { stop.current = true; }} className="h-8 px-3 rounded-full border border-sm-border bg-paper font-semibold text-ink">Stop</button>
        : <button onClick={run} disabled={!pending} data-testid="check-websites" className="h-8 px-3 rounded-full bg-teal text-paper font-semibold disabled:opacity-40">Check them now</button>}
    </div>
  );
}

export function SourcingTab({ meta, catLabel, stats, onChanged, params }) {
  const [data, setData] = useState(null);
  const [country, setCountry] = useState('');
  const [capped, setCapped] = useState(false);
  const [form, setForm] = useState({ category_key: 'maler', area: '', country: 'AT' });
  const [running, setRunning] = useState(false);
  const load = useCallback(() => {
    api.get('/api/prospector/runs', { params: { ...(country ? { country } : {}), ...(capped ? { capped: true } : {}), per_page: 60 } })
      .then(({ data: d }) => setData(d)).catch((e) => toast.error(formatError(e)));
  }, [country, capped]);
  useEffect(load, [load]);
  const run = async () => {
    if (!form.area.trim()) { toast.error('Enter a town or district.'); return; }
    setRunning(true);
    try {
      const { data: r } = await api.post('/api/prospector/source', form);
      toast.success(`${r.found} found, ${r.new} new${r.capped ? ' – list was cut off, try a smaller area' : ''}`);
      load(); onChanged();
    } catch (e) { toast.error(formatError(e)); } finally { setRunning(false); }
  };
  const s = data?.summary;
  const web = stats?.by_web || {};
  const checked = WEB_ORDER.filter((k) => k !== 'pending').reduce((a, k) => a + (web[k] || 0), 0);
  return (
    <div className="space-y-4" data-testid="sourcing-tab">
      <div className="grid gap-3 grid-cols-2 lg:grid-cols-5">
        {[['Searches run', fmt(s?.queries)], ['Areas covered', fmt(s?.areas)], ['Listings returned', fmt(s?.results)],
          ['Cost so far', s ? `$ ${(s.cost_micro / 1e6).toFixed(2)}` : '–'], ['Last search', s?.last_run ? fmtDateTime(s.last_run) : '–']].map(([l, v]) => (
          <div key={l} className="bg-paper rounded-xl border border-[#e6d6b8] px-[18px] py-2.5">
            <div className="text-[12px] text-ink-muted font-semibold">{l}</div><div className="font-headings font-bold text-ink text-[19px] leading-6 tabular-nums">{v}</div>
          </div>
        ))}
      </div>

      <div className="grid gap-4 lg:grid-cols-[1fr_1.2fr]">
        <Card title="Search an area now">
          <p className="text-[12px] text-ink-soft mb-2.5">One Google Maps search for one trade in one place, up to 100 listings, about $0.0003. Businesses already in the list are not duplicated.</p>
          {!meta?.sourcing_enabled && (
            <div className="mb-2.5 rounded-[10px] bg-amber-tint/60 text-amber-text text-[12px] px-3 py-2 flex gap-2"><AlertTriangle size={14} className="shrink-0 mt-0.5" />
              <span>Not connected yet: add the environment variable <b>TREG_TOKEN</b> (your treg API token) to the Vercel project and redeploy.</span></div>
          )}
          <div className="grid grid-cols-2 gap-2 text-[12px] text-ink-soft">
            <label className="col-span-2">Trade
              <select value={form.category_key} onChange={(e) => setForm({ ...form, category_key: e.target.value })}
                className="mt-0.5 w-full h-9 px-2 rounded-md border border-sm-border bg-paper text-ink text-[13px]">
                {(meta?.categories || []).filter((c) => c.wave !== 9).map((c) => <option key={c.key} value={c.key}>{c.label}</option>)}
              </select>
            </label>
            <label>Town / district
              <input value={form.area} onChange={(e) => setForm({ ...form, area: e.target.value })} placeholder="e.g. Wels, Oberösterreich"
                className="mt-0.5 w-full h-9 px-2 rounded-md border border-sm-border text-ink text-[13px]" />
            </label>
            <label>Country
              <select value={form.country} onChange={(e) => setForm({ ...form, country: e.target.value })}
                className="mt-0.5 w-full h-9 px-2 rounded-md border border-sm-border bg-paper text-ink text-[13px]"><option value="AT">Austria</option><option value="DE">Germany</option></select>
            </label>
          </div>
          <button onClick={run} disabled={running || !meta?.sourcing_enabled} data-testid="source-run"
            className="mt-3 h-9 px-4 rounded-full bg-teal text-paper text-[13px] font-semibold inline-flex items-center gap-1.5 disabled:opacity-40"><Play size={13} />{running ? 'Searching…' : 'Search'}</button>
        </Card>

        <Card title="Website checks">
          <p className="text-[12px] text-ink-soft mb-2">{fmt(checked)} of {fmt(stats?.total)} businesses in the current filter have been checked.</p>
          <div className="flex h-3 rounded-full overflow-hidden bg-cream-deep">
            {WEB_ORDER.map((k) => (web[k] ? <div key={k} title={`${WEB[k].label}: ${fmt(web[k])}`} style={{ width: `${(web[k] / (stats?.total || 1)) * 100}%`, background: WEB[k].color }} /> : null))}
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-x-3 gap-y-1 mt-3 text-[12px]">
            {WEB_ORDER.map((k) => (
              <div key={k} className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full" style={{ background: WEB[k].color }} />
                <span className="text-ink">{WEB[k].label}</span><span className="text-ink-muted tabular-nums ml-auto">{fmt(web[k] || 0)}</span></div>
            ))}
          </div>
          <WebsiteChecker params={params} pending={web.pending || 0} onChanged={onChanged} />
          <p className="text-[11px] text-ink-muted mt-3">The rating reads each site's markup: mobile layout, HTTPS, age, contact options, legal pages. It cannot see taste – open the site before you quote the score to anyone.</p>
        </Card>
      </div>

      <Card title="Coverage by trade">
        <div className="overflow-x-auto"><table className="w-full text-[12px]">
          <thead><tr className="text-left text-[10px] uppercase tracking-wider text-ink-muted"><th className="py-1">Trade</th><th>Country</th><th className="text-right">Searches</th><th className="text-right">Listings</th><th className="text-right">New</th><th className="text-right" title="Searches that hit the 100-listing limit: the area holds more than was returned">Cut off</th></tr></thead>
          <tbody>{(data?.by_category || []).map((c) => (
            <tr key={c.key + c.country} className="border-t border-sm-border"><td className="py-1 text-ink">{catLabel(c.key)}</td><td className="text-ink-soft">{c.country}</td>
              <td className="text-right tabular-nums">{fmt(c.queries)}</td><td className="text-right tabular-nums">{fmt(c.results)}</td><td className="text-right tabular-nums">{fmt(c.new)}</td>
              <td className={`text-right tabular-nums ${c.capped ? 'text-amber-text font-semibold' : 'text-ink-muted'}`}>{fmt(c.capped)}</td></tr>
          ))}</tbody>
        </table></div>
      </Card>

      <Card title="Searches" right={
        <div className="flex items-center gap-2 text-[12px] text-ink-soft">
          <select value={country} onChange={(e) => setCountry(e.target.value)} className="h-8 rounded-full border border-sm-border bg-paper px-2 text-ink"><option value="">AT + DE</option><option value="AT">Austria</option><option value="DE">Germany</option></select>
          <label className="inline-flex items-center gap-1 cursor-pointer"><input type="checkbox" checked={capped} onChange={() => setCapped(!capped)} className="accent-[#2d6a7f]" />cut off only</label>
        </div>}>
        <div className="overflow-x-auto"><table className="w-full text-[12px]">
          <thead><tr className="text-left text-[10px] uppercase tracking-wider text-ink-muted"><th className="py-1">When</th><th>Search</th><th>Area</th><th className="text-right">Listings</th><th className="text-right">New</th></tr></thead>
          <tbody>{(data?.rows || []).map((r) => (
            <tr key={r.id} className="border-t border-sm-border"><td className="py-1 text-ink-soft whitespace-nowrap">{fmtDateTime(r.created_at)}</td><td className="text-ink">{r.term}</td><td className="text-ink-soft">{r.area}</td>
              <td className="text-right tabular-nums">{r.result_count}{r.capped ? <span className="text-amber-text font-semibold" title="Hit the limit"> +</span> : ''}</td><td className="text-right tabular-nums">{r.new_count}</td></tr>
          ))}</tbody>
        </table></div>
      </Card>
    </div>
  );
}

/* ── Compliance ───────────────────────────────────────────────────────── */
const RULES = [
  ['Letter', 'Allowed', 'Allowed', 'Until the business objects. Name your data source in the letter and offer a way to object.'],
  ['Phone call', 'Prior consent needed', 'Presumed consent enough', 'Austria: § 174 TKG 2021, fines up to € 50,000. Germany: § 7 UWG – you need a concrete, business-specific reason.'],
  ['E-mail, SMS, messenger', 'Prior consent needed', 'Express consent needed', 'Applies to businesses too. A contact form on their site counts as electronic mail.'],
  ['Their website contact form', 'Prior consent needed', 'Express consent needed', 'Same rule as e-mail.'],
];
const BLOCK_PAGE = 100;

/* The owner's open decisions that are environment variables (migration
   105): the campaign sender, the objection grace period, and the retention
   of prospects without an answer with its dry-run count. All off when
   unset; nothing here changes them. */
function OutreachStatus() {
  const { t } = useLang();
  const [s, setS] = useState(null);
  const load = useCallback(() => {
    setS(null);
    api.get('/api/outreach/status').then(({ data }) => setS(data)).catch(() => setS(false));
  }, []);
  useEffect(load, [load]);
  if (s === null) return null;
  if (s === false) {
    return (
      <Card title={t('w2o_status_title')}>
        <div className="text-[12.5px] text-ink-soft" role="alert" data-testid="outreach-status-error">
          {t('w2o_load_failed')}{' '}
          <button type="button" className="underline" onClick={load}>{t('w2o_reload')}</button>
        </div>
      </Card>
    );
  }
  const ret = s.retention || {};
  const items = ret.items || [];
  return (
    <Card title={t('w2o_status_title')}>
      <ul className="text-[12.5px] text-ink-soft space-y-1" data-testid="outreach-status">
        <li>{s.campaign_sender ? t('w2o_sender_on', { a: s.campaign_sender }) : t({ same_domain: 'w2o_sender_same_domain', invalid: 'w2o_sender_invalid' }[s.campaign_sender_problem] || 'w2o_sender_off')}</li>
        <li>{s.objection_grace_days ? t('w2o_grace_on', { n: s.objection_grace_days }) : t('w2o_grace_off')}</li>
        <li data-testid="outreach-retention">{ret.enabled ? t('w2o_ret_on', { n: ret.days, due: fmt(ret.due) }) : t('w2o_ret_off')}</li>
      </ul>
      {ret.enabled && items.length > 0 && (
        <details className="mt-2 text-[12.5px] text-ink-soft" data-testid="outreach-retention-list">
          <summary className="cursor-pointer">{t('w2o_ret_list')}</summary>
          <ul className="mt-1 space-y-0.5">
            {items.map((x) => (
              <li key={x.id}>{x.name} · {x.ref_code || '–'} · {t('w2o_ret_last', { date: fmtDate(x.last_activity_at || x.created_at) })}</li>
            ))}
          </ul>
          {ret.due > items.length && <p className="mt-1">{t('w2o_ret_more', { n: fmt(ret.due - items.length) })}</p>}
        </details>
      )}
    </Card>
  );
}

export function ComplianceTab({ stats, onChanged }) {
  const { t } = useLang();
  const [rows, setRows] = useState([]);
  const [total, setTotal] = useState(0);
  const [q, setQ] = useState('');
  const [page, setPage] = useState(1);
  const [form, setForm] = useState({ kind: 'domain', value: '', reason: '', country: 'AT' });
  // The block list grows with every objection: searched and paged on the
  // server instead of the first 500 rows only.
  const load = useCallback(() => api.get('/api/prospector/suppressions', { params: { q: q.trim() || undefined, page, per_page: BLOCK_PAGE } })
    .then(({ data }) => { setRows(data.rows); setTotal(data.total); }).catch((e) => toast.error(formatError(e))), [q, page]);
  useEffect(() => { const h = setTimeout(load, 250); return () => clearTimeout(h); }, [load]);
  const pages = Math.max(1, Math.ceil(total / BLOCK_PAGE));
  const add = async () => {
    if (form.value.trim().length < 3) return;
    try {
      const { data } = await api.post('/api/prospector/suppressions', form);
      // The stored value is shown back (a phone as +43…): an entry that
      // matches nobody is usually a typo or a number we do not have.
      if (!data.prospects_matched) toast.warning(t('pr_block_no_match', { value: data.value }), { duration: 12000 });
      else toast.success(t('pr_block_added', { value: data.value, n: data.prospects_matched, blocked: data.prospects_blocked }));
      setForm({ ...form, value: '', reason: '' }); load(); onChanged();
    } catch (e) { toast.error(formatError(e)); }
  };
  return (
    <div className="space-y-4" data-testid="compliance-tab">
      <div className="grid gap-3 grid-cols-2 lg:grid-cols-4">
        {[['Consent on record', fmt(stats?.consented)], ['Sole proprietors (personal data)', fmt(stats?.sole)], ['Block-list entries', fmt(total)], ['Follow-ups due', fmt(stats?.follow_due)]].map(([l, v]) => (
          <div key={l} className="bg-paper rounded-xl border border-[#e6d6b8] px-[18px] py-2.5"><div className="text-[12px] text-ink-muted font-semibold">{l}</div><div className="font-headings font-bold text-ink text-[19px] leading-6 tabular-nums">{v}</div></div>
        ))}
      </div>
      <OutreachStatus />
      <Card title="What is allowed without asking first">
        <div className="overflow-x-auto"><table className="w-full text-[12px]">
          <thead><tr className="text-left text-[10px] uppercase tracking-wider text-ink-muted"><th className="py-1">Channel</th><th>Austria</th><th>Germany</th><th>Note</th></tr></thead>
          <tbody>{RULES.map(([c, at, de, n]) => (
            <tr key={c} className="border-t border-sm-border align-top"><td className="py-1.5 font-semibold text-ink whitespace-nowrap pr-3">{c}</td>
              <td className={`pr-3 whitespace-nowrap font-medium ${at === 'Allowed' ? 'text-green-text' : 'text-red-warn'}`}>{at}</td>
              <td className={`pr-3 whitespace-nowrap font-medium ${de === 'Allowed' ? 'text-green-text' : de.startsWith('Presumed') ? 'text-amber-text' : 'text-red-warn'}`}>{de}</td>
              <td className="text-ink-soft">{n}</td></tr>
          ))}</tbody>
        </table></div>
        <ul className="mt-3 text-[12px] text-ink-soft list-disc pl-4 space-y-1">
          <li>The log refuses to record an e-mail or call to a business that may not be e-mailed or called. Record consent on the business first.</li>
          <li>Sole proprietors are people: GDPR applies in full. Tell them where the data came from with the first contact (Art. 14) and honour objections at once (Art. 21).</li>
          <li>An objection puts the place, domain, phone and e-mail on the block list, so a later re-import arrives blocked. Exports never contain blocked entries.</li>
          <li>This is a working summary, not legal advice. Have a lawyer look at your first letter template.</li>
        </ul>
      </Card>
      <Card title="Block list">
        <div className="flex flex-wrap gap-2 items-end text-[12px] text-ink-soft">
          <label>Type<select value={form.kind} onChange={(e) => setForm({ ...form, kind: e.target.value })} className="mt-0.5 block h-9 px-2 rounded-md border border-sm-border bg-paper text-ink text-[13px]">
            <option value="domain">Domain</option><option value="email">E-mail</option><option value="phone">Phone</option></select></label>
          {form.kind === 'phone' && (
            <label title={t('pr_block_country_hint')}>{t('pr_block_country')}<select value={form.country} onChange={(e) => setForm({ ...form, country: e.target.value })} data-testid="supp-country"
              className="mt-0.5 block h-9 px-2 rounded-md border border-sm-border bg-paper text-ink text-[13px]">
              <option value="AT">AT +43</option><option value="DE">DE +49</option></select></label>
          )}
          <label className="flex-1 min-w-[160px]">Value<input value={form.value} onChange={(e) => setForm({ ...form, value: e.target.value })} placeholder={form.kind === 'phone' ? '01 555 0009' : form.kind === 'email' ? 'office@example.at' : 'example.at'} data-testid="supp-value"
            className="mt-0.5 block w-full h-9 px-2 rounded-md border border-sm-border text-ink text-[13px]" /></label>
          <label className="flex-1 min-w-[160px]">Reason<input value={form.reason} onChange={(e) => setForm({ ...form, reason: e.target.value })} placeholder="objected by letter, 12.01."
            className="mt-0.5 block w-full h-9 px-2 rounded-md border border-sm-border text-ink text-[13px]" /></label>
          <button onClick={add} data-testid="supp-add" className="h-9 px-4 rounded-full bg-ink text-paper text-[13px] font-semibold">Block</button>
        </div>
        <div className="mt-3 flex flex-wrap items-center gap-2 text-[12px]">
          <input value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} placeholder={t('pr_block_search')} data-testid="supp-search"
            className="flex-1 min-w-[180px] h-9 px-2 rounded-md border border-sm-border text-ink text-[13px]" />
          <span className="text-ink-muted tabular-nums">{t('pr_block_count').replace('{n}', fmt(total))}</span>
          {pages > 1 && (
            <span className="inline-flex items-center gap-1">
              <button disabled={page <= 1} onClick={() => setPage(page - 1)} className="h-8 px-2.5 rounded-full border border-sm-border disabled:opacity-40">‹</button>
              <span className="tabular-nums text-ink-soft">{page} / {pages}</span>
              <button disabled={page >= pages} onClick={() => setPage(page + 1)} className="h-8 px-2.5 rounded-full border border-sm-border disabled:opacity-40">›</button>
            </span>
          )}
        </div>
        <div className="mt-2 divide-y divide-sm-border" data-testid="supp-rows">
          {rows.length === 0 && <div className="text-[12px] text-ink-muted py-2">{q.trim() ? t('pr_block_none_found') : 'Nobody has objected yet.'}</div>}
          {rows.map((r) => (
            <div key={r.id} className="py-1.5 flex items-center gap-3 text-[12px]">
              <span className="w-16 text-ink-muted uppercase text-[10px] font-bold">{r.kind.replace('_', ' ')}</span>
              <span className="text-ink font-medium break-all flex-1">{r.hashed ? <span className="text-ink-muted" title={r.value}>{t('pr_block_hashed')}</span> : r.value}</span>
              <span className="text-ink-soft hidden sm:block truncate max-w-[40%]">{r.reason}</span>
              <span className="text-ink-muted">{fmtDate(r.created_at)}</span>
              <button onClick={async () => { if (r.hashed && !window.confirm(t('pr_block_hashed_delete_confirm'))) return; await api.delete(`/api/prospector/suppressions/${r.id}`); load(); }} className="text-ink-muted hover:text-red-warn" aria-label="Remove"><Trash2 size={13} /></button>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}
