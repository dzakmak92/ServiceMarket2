import React, { useCallback, useEffect, useRef, useState } from 'react';
import { toast } from 'sonner';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from 'recharts';
import { CalendarClock, Trash2, Play, AlertTriangle, Phone } from 'lucide-react';
import api from '../../api/client';
import { useLang } from '../../contexts/LangContext';
import LoadError from '../../components/LoadError';
import useBusy from '../../hooks/useBusy';
import { showError } from '../../utils/showError';
import { fmtNum } from '../../utils/money';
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
  const { t } = useLang();
  const [cols, setCols] = useState({});
  const [failed, setFailed] = useState(null);
  const [again, setAgain] = useState(0);
  useEffect(() => {
    let live = true;
    Promise.all(PIPELINE.map((s) => api.get('/api/prospector/list', { params: { status: s, sort: 'activity', per_page: 40 } })
      .then(({ data }) => [s, data]))).then((all) => { if (live) { setCols(Object.fromEntries(all)); setFailed(null); } })
      .catch((e) => { if (live) setFailed(e); });
    return () => { live = false; };
  }, [version, again]);
  const by = stats?.by_status || {};
  const funnel = ['new', ...PIPELINE, 'not_interested'].map((k) => ({ name: t(`rsp_st_${k}`), n: by[k] || 0, fill: STATUS[k].color }));
  const days = {};
  (stats?.activity || []).forEach((a) => { days[a.day] = days[a.day] || { day: `${a.day.slice(8, 10)}.${a.day.slice(5, 7)}.` }; days[a.day][a.kind] = a.n; });
  const worked = PIPELINE.reduce((s, k) => s + (by[k] || 0), 0);

  return (
    <div className="space-y-4" data-testid="pipeline-tab">
      {failed && <LoadError error={failed} compact onRetry={() => setAgain((n) => n + 1)} />}
      <div className="grid gap-3 grid-cols-2 md:grid-cols-3 xl:grid-cols-6">
        {PIPELINE.map((s) => (
          <div key={s} className="bg-paper rounded-xl border border-[#e6d6b8] flex flex-col min-h-[180px] max-h-[440px]">
            <div className="px-3 py-2 border-b border-[#e6d6b8] bg-[#f7ead2] rounded-t-xl flex items-center justify-between">
              <span className="text-[12px] font-bold text-ink inline-flex items-center gap-1.5"><span className="w-2 h-2 rounded-full" style={{ background: STATUS[s].color }} />{t(`rsp_st_${s}`)}</span>
              <span className="text-[12px] tabular-nums text-ink-soft">{fmt(cols[s]?.total ?? by[s] ?? 0)}</span>
            </div>
            <div className="p-1.5 space-y-1.5 overflow-y-auto">
              {(cols[s]?.rows || []).map((r) => (
                <button key={r.id} onClick={() => onPick(r.id)} className="w-full text-left rounded-[10px] border border-sm-border px-2 py-1.5 hover:border-teal bg-cream-soft/50">
                  <div className="text-[12px] font-semibold text-ink truncate">{r.name}</div>
                  <div className="text-[12px] lg:text-[11px] text-ink-muted truncate">{catLabel(r.category_key)} · {r.city || r.country}</div>
                  {r.next_follow_up && <div className={`text-[12px] lg:text-[11px] inline-flex items-center gap-1 ${r.next_follow_up <= isoDay() ? 'text-red-warn font-semibold' : 'text-ink-soft'}`}><CalendarClock size={11} />{fmtDate(r.next_follow_up)}</div>}
                </button>
              ))}
              {cols[s] && cols[s].rows.length === 0 && <div className="text-[12px] lg:text-[11px] text-ink-muted px-1.5 py-3">{t('rtab_nobody')}</div>}
            </div>
          </div>
        ))}
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card title={t('rtab_funnel')} right={<span className="text-[12px] text-ink-soft">{t('rtab_funnel_sub', { n: fmt(worked), p: pct(by.customer || 0, worked) })}</span>}>
          <div className="h-56">
            <ResponsiveContainer>
              <BarChart data={funnel} layout="vertical" margin={{ left: 10, right: 30 }}>
                <CartesianGrid horizontal={false} stroke="#f0e3c8" />
                <XAxis type="number" scale="sqrt" tick={{ fontSize: 12, fill: '#4d6477' }} allowDecimals={false} />
                <YAxis type="category" dataKey="name" width={104} tick={{ fontSize: 12, fill: '#1a3a52' }} />
                <Tooltip cursor={{ fill: '#fef7ea' }} formatter={(v) => [fmt(v), t('rtab_businesses')]} />
                <Bar dataKey="n" radius={[0, 4, 4, 0]} label={{ position: 'right', fontSize: 12, fill: '#4a5a6c', formatter: (v) => fmt(v) }} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
        <Card title={t('rtab_logged30')}>
          <div className="h-56">
            {Object.keys(days).length === 0 ? <div className="h-full flex items-center justify-center text-[13px] text-ink-muted">{t('rtab_logged_none')}</div> : (
              <ResponsiveContainer>
                <BarChart data={Object.values(days)}>
                  <CartesianGrid vertical={false} stroke="#f0e3c8" />
                  <XAxis dataKey="day" tick={{ fontSize: 12, fill: '#4d6477' }} /><YAxis allowDecimals={false} tick={{ fontSize: 12, fill: '#4d6477' }} />
                  <Tooltip cursor={{ fill: '#fef7ea' }} />
                  <Bar dataKey="call" name={t('rtab_k_call')} stackId="a" fill="#2d6a7f" /><Bar dataKey="letter" name={t('rtab_k_letter')} stackId="a" fill="#e8941a" />
                  <Bar dataKey="email" name={t('rtab_k_email')} stackId="a" fill="#5b8fb0" /><Bar dataKey="meeting" name={t('rtab_k_meeting')} stackId="a" fill="#3b6f32" />
                  <Bar dataKey="note" name={t('rtab_k_note')} stackId="a" fill="#94a3b8" />
                </BarChart>
              </ResponsiveContainer>
            )}
          </div>
        </Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card title={t('rtab_by_trade')}>
          <table className="w-full text-[12px]">
            <thead><tr className="text-left text-[12px] lg:text-[10px] uppercase tracking-wider text-ink-muted"><th className="py-1">{t('rtab_trade')}</th><th className="text-right">{t('rtab_businesses')}</th><th className="text-right">{t('rtab_weak_web')}</th><th className="text-right">{t('rtab_in_work')}</th><th className="text-right">{t('rtab_won')}</th></tr></thead>
            <tbody>{(stats?.by_category || []).map((c) => (
              <tr key={c.key} className="border-t border-sm-border"><td className="py-1 text-ink">{catLabel(c.key)}</td>
                <td className="text-right tabular-nums">{fmt(c.n)}</td><td className="text-right tabular-nums text-ink-soft">{pct(c.weak_web, c.n)}</td>
                <td className="text-right tabular-nums">{fmt(c.worked)}</td><td className="text-right tabular-nums">{fmt(c.customers)}</td></tr>
            ))}</tbody>
          </table>
        </Card>
        <Card title={t('rtab_by_region')}>
          <table className="w-full text-[12px]">
            <thead><tr className="text-left text-[12px] lg:text-[10px] uppercase tracking-wider text-ink-muted"><th className="py-1">{t('rtab_region')}</th><th className="text-right">{t('rtab_businesses')}</th><th className="text-right">{t('rtab_weak_web')}</th><th className="text-right">{t('rtab_in_work')}</th></tr></thead>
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
  const { t } = useLang();
  const [rows, setRows] = useState(null);
  const [failed, setFailed] = useState(null);
  const load = useCallback(() => {
    api.get('/api/prospector/followups').then(({ data }) => { setRows(data.rows); setFailed(null); }).catch(setFailed);
  }, []);
  useEffect(load, [load, version]);
  const today = isoDay();
  const groups = [
    [t('rtab_overdue'), (r) => r.next_follow_up < today, 'text-red-warn'], [t('rtab_today'), (r) => r.next_follow_up === today, 'text-amber-text'],
    [t('rtab_next14'), (r) => r.next_follow_up > today, 'text-ink'],
  ];
  if (failed && !rows) return <LoadError error={failed} onRetry={load} />;
  if (!rows) return <div className="text-[13px] text-ink-muted p-6">{t('rsp_loading')}</div>;
  if (rows.length === 0) {
    return <Card><div className="py-10 text-center text-[13px] text-ink-muted">{t('rtab_fu_none')}</div></Card>;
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
                    <span className="block text-[12px] lg:text-[11px] text-ink-muted truncate">{catLabel(r.category_key)} · {r.city || r.country}{r.notes ? ` · ${r.notes}` : ''}</span>
                  </span>
                  {r.phone && <span className="hidden sm:inline-flex items-center gap-1 text-[12px] text-ink-soft"><Phone size={12} />{r.phone}</span>}
                  <span className="text-[12px] lg:text-[11px] font-semibold" style={{ color: STATUS[r.status]?.color }}>{t(`rsp_st_${r.status}`)}</span>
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
  const { t } = useLang();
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
      } catch (e) { fails += 1; if (fails === 3) showError(e, t('rtab_chk_failed')); }
      setState({ done, left, running: true });
    }
    setState({ done, left, running: false });
    onChanged();
  };
  if (!pending && !state) return null;
  return (
    <div className="mt-3 rounded-[10px] bg-cream-soft border border-sm-border px-3 py-2 flex flex-wrap items-center gap-2 text-[12px]">
      <span className="text-ink flex-1 min-w-[180px]">
        {state ? t('rtab_chk_state', { n: fmt(state.done), left: fmt(state.left) }) : t('rtab_chk_pending', { n: fmt(pending) })}
        {!state && pending > 2000 ? ` ${t('rtab_chk_many')}` : ''}
      </span>
      {state?.running
        ? <button onClick={() => { stop.current = true; }} className="h-11 lg:h-8 px-3 rounded-full border border-sm-border bg-paper font-semibold text-ink">{t('rtab_stop')}</button>
        : <button onClick={run} disabled={!pending} data-testid="check-websites" className="h-11 lg:h-8 px-3 rounded-full bg-teal text-paper font-semibold disabled:opacity-40">{t('rtab_chk_run')}</button>}
    </div>
  );
}

export function SourcingTab({ meta, catLabel, stats, onChanged, params }) {
  const { t } = useLang();
  const [failed, setFailed] = useState(null);
  const [data, setData] = useState(null);
  const [country, setCountry] = useState('');
  const [capped, setCapped] = useState(false);
  const [form, setForm] = useState({ category_key: 'maler', area: '', country: 'AT' });
  const [running, once] = useBusy();
  const load = useCallback(() => {
    api.get('/api/prospector/runs', { params: { ...(country ? { country } : {}), ...(capped ? { capped: true } : {}), per_page: 60 } })
      .then(({ data: d }) => { setData(d); setFailed(null); }).catch(setFailed);
  }, [country, capped]);
  useEffect(load, [load]);
  const run = () => once(async () => {
    if (!form.area.trim()) { toast.error(t('rtab_need_area')); return; }
    try {
      const { data: r } = await api.post('/api/prospector/source', form);
      toast.success(t(r.capped ? 'rtab_found_cut' : 'rtab_found', { n: fmt(r.found), m: fmt(r.new) }));
      load(); onChanged();
    } catch (e) { showError(e); }
  });
  const s = data?.summary;
  const web = stats?.by_web || {};
  const checked = WEB_ORDER.filter((k) => k !== 'pending').reduce((a, k) => a + (web[k] || 0), 0);
  return (
    <div className="space-y-4" data-testid="sourcing-tab">
      {failed && <LoadError error={failed} compact onRetry={load} />}
      <div className="grid gap-3 grid-cols-2 lg:grid-cols-5">
        {[[t('rtab_s_runs'), fmt(s?.queries)], [t('rtab_s_areas'), fmt(s?.areas)], [t('rtab_s_results'), fmt(s?.results)],
          [t('rtab_s_cost'), s ? `$ ${fmtNum(s.cost_micro / 1e6, 2)}` : '–'], [t('rtab_s_last'), s?.last_run ? fmtDateTime(s.last_run) : '–']].map(([l, v]) => (
          <div key={l} className="bg-paper rounded-xl border border-[#e6d6b8] px-[18px] py-2.5">
            <div className="text-[12px] text-ink-muted font-semibold">{l}</div><div className="font-headings font-bold text-ink text-[19px] leading-6 tabular-nums">{v}</div>
          </div>
        ))}
      </div>

      <div className="grid gap-4 lg:grid-cols-[1fr_1.2fr]">
        <Card title={t('rtab_search_title')}>
          <p className="text-[12px] text-ink-soft mb-2.5">{t('rtab_search_hint')}</p>
          {!meta?.sourcing_enabled && (
            <div className="mb-2.5 rounded-[10px] bg-amber-tint/60 text-amber-text text-[12px] px-3 py-2 flex gap-2"><AlertTriangle size={14} className="shrink-0 mt-0.5" />
              <span>{t('rtab_no_token', { v: 'TREG_TOKEN' })}</span></div>
          )}
          <div className="grid grid-cols-2 gap-2 text-[12px] text-ink-soft">
            <label className="col-span-2">{t('rtab_trade')}
              <select value={form.category_key} onChange={(e) => setForm({ ...form, category_key: e.target.value })}
                className="mt-0.5 w-full h-11 lg:h-9 px-2 rounded-md border border-sm-border bg-paper text-ink text-[13px]">
                {(meta?.categories || []).filter((c) => c.wave !== 9).map((c) => <option key={c.key} value={c.key}>{c.label}</option>)}
              </select>
            </label>
            <label>{t('rtab_town')}
              <input value={form.area} onChange={(e) => setForm({ ...form, area: e.target.value })} placeholder={t('rtab_town_ph')}
                className="mt-0.5 w-full h-11 lg:h-9 px-2 rounded-md border border-sm-border text-ink text-[13px]" />
            </label>
            <label>{t('rtab_country')}
              <select value={form.country} onChange={(e) => setForm({ ...form, country: e.target.value })}
                className="mt-0.5 w-full h-11 lg:h-9 px-2 rounded-md border border-sm-border bg-paper text-ink text-[13px]"><option value="AT">{t('rsp_country_at')}</option><option value="DE">{t('rsp_country_de')}</option></select>
            </label>
          </div>
          <button onClick={run} disabled={running || !meta?.sourcing_enabled} data-testid="source-run"
            className="mt-3 h-11 lg:h-9 px-4 rounded-full bg-teal text-paper text-[13px] font-semibold inline-flex items-center gap-1.5 disabled:opacity-40"><Play size={13} />{running ? t('rtab_searching') : t('rtab_search')}</button>
        </Card>

        <Card title={t('rtab_checks')}>
          <p className="text-[12px] text-ink-soft mb-2">{t('rtab_checks_n', { n: fmt(checked), m: fmt(stats?.total) })}</p>
          <div className="flex h-3 rounded-full overflow-hidden bg-cream-deep">
            {WEB_ORDER.map((k) => (web[k] ? <div key={k} title={`${t(`rsp_web_${k}`)}: ${fmt(web[k])}`} style={{ width: `${(web[k] / (stats?.total || 1)) * 100}%`, background: WEB[k].color }} /> : null))}
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-x-3 gap-y-1 mt-3 text-[12px]">
            {WEB_ORDER.map((k) => (
              <div key={k} className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full" style={{ background: WEB[k].color }} />
                <span className="text-ink">{t(`rsp_web_${k}`)}</span><span className="text-ink-muted tabular-nums ml-auto">{fmt(web[k] || 0)}</span></div>
            ))}
          </div>
          <WebsiteChecker params={params} pending={web.pending || 0} onChanged={onChanged} />
          <p className="text-[12px] lg:text-[11px] text-ink-muted mt-3">{t('rtab_checks_hint')}</p>
        </Card>
      </div>

      <Card title={t('rtab_coverage')}>
        <div className="overflow-x-auto"><table className="w-full text-[12px]">
          <thead><tr className="text-left text-[12px] lg:text-[10px] uppercase tracking-wider text-ink-muted"><th className="py-1">{t('rtab_trade')}</th><th>{t('rtab_country')}</th><th className="text-right">{t('rtab_searches')}</th><th className="text-right">{t('rtab_listings')}</th><th className="text-right">{t('rtab_new')}</th><th className="text-right" title={t('rtab_cut_hint')}>{t('rtab_cut')}</th></tr></thead>
          <tbody>{(data?.by_category || []).map((c) => (
            <tr key={c.key + c.country} className="border-t border-sm-border"><td className="py-1 text-ink">{catLabel(c.key)}</td><td className="text-ink-soft">{c.country}</td>
              <td className="text-right tabular-nums">{fmt(c.queries)}</td><td className="text-right tabular-nums">{fmt(c.results)}</td><td className="text-right tabular-nums">{fmt(c.new)}</td>
              <td className={`text-right tabular-nums ${c.capped ? 'text-amber-text font-semibold' : 'text-ink-muted'}`}>{fmt(c.capped)}</td></tr>
          ))}</tbody>
        </table></div>
      </Card>

      <Card title={t('rtab_searches')} right={
        <div className="flex items-center gap-2 text-[12px] text-ink-soft">
          <select value={country} onChange={(e) => setCountry(e.target.value)} className="h-11 lg:h-8 rounded-full border border-sm-border bg-paper px-2 text-ink"><option value="">AT + DE</option><option value="AT">{t('rsp_country_at')}</option><option value="DE">{t('rsp_country_de')}</option></select>
          <label className="inline-flex items-center gap-1 cursor-pointer min-h-[44px] lg:min-h-0"><input type="checkbox" checked={capped} onChange={() => setCapped(!capped)} className="accent-[#2d6a7f] w-5 h-5 lg:w-auto lg:h-auto" />{t('rtab_cut_only')}</label>
        </div>}>
        <div className="overflow-x-auto"><table className="w-full text-[12px]">
          <thead><tr className="text-left text-[12px] lg:text-[10px] uppercase tracking-wider text-ink-muted"><th className="py-1">{t('rtab_when')}</th><th>{t('rtab_term')}</th><th>{t('rtab_area')}</th><th className="text-right">{t('rtab_listings')}</th><th className="text-right">{t('rtab_new')}</th></tr></thead>
          <tbody>{(data?.rows || []).map((r) => (
            <tr key={r.id} className="border-t border-sm-border"><td className="py-1 text-ink-soft whitespace-nowrap">{fmtDateTime(r.created_at)}</td><td className="text-ink">{r.term}</td><td className="text-ink-soft">{r.area}</td>
              <td className="text-right tabular-nums">{r.result_count}{r.capped ? <span className="text-amber-text font-semibold" title={t('rtab_cut')}> +</span> : ''}</td><td className="text-right tabular-nums">{r.new_count}</td></tr>
          ))}</tbody>
        </table></div>
      </Card>
    </div>
  );
}

/* ── Compliance ───────────────────────────────────────────────────────── */
const RULES = [
  ['letter', 'ok', 'ok'], ['call', 'prior', 'presumed'], ['mail', 'prior', 'express'], ['form', 'prior', 'express'],
];
const RULE_TONE = { ok: 'text-green-text', presumed: 'text-amber-text' };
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
  const [failed, setFailed] = useState(null);
  const [busy, once] = useBusy();
  const [q, setQ] = useState('');
  const [page, setPage] = useState(1);
  const [form, setForm] = useState({ kind: 'domain', value: '', reason: '', country: 'AT' });
  // The block list grows with every objection: searched and paged on the
  // server instead of the first 500 rows only.
  const load = useCallback(() => api.get('/api/prospector/suppressions', { params: { q: q.trim() || undefined, page, per_page: BLOCK_PAGE } })
    .then(({ data }) => { setRows(data.rows); setTotal(data.total); setFailed(null); }).catch(setFailed), [q, page]);
  useEffect(() => { const h = setTimeout(load, 250); return () => clearTimeout(h); }, [load]);
  const pages = Math.max(1, Math.ceil(total / BLOCK_PAGE));
  const add = () => once(async () => {
    if (form.value.trim().length < 3) { toast.error(t('rtab_block_short')); return; }
    try {
      const { data } = await api.post('/api/prospector/suppressions', form);
      // The stored value is shown back (a phone as +43…): an entry that
      // matches nobody is usually a typo or a number we do not have.
      if (!data.prospects_matched) toast.warning(t('pr_block_no_match', { value: data.value }), { duration: 12000 });
      else toast.success(t('pr_block_added', { value: data.value, n: data.prospects_matched, blocked: data.prospects_blocked }));
      setForm({ ...form, value: '', reason: '' }); load(); onChanged();
    } catch (e) { showError(e); }
  });
  const remove = (r) => once(async () => {
    if (!window.confirm(r.hashed ? t('pr_block_hashed_delete_confirm') : t('rtab_unblock', { v: r.value }))) return;
    try { await api.delete(`/api/prospector/suppressions/${r.id}`); await load(); onChanged(); } catch (e) { showError(e); }
  });
  return (
    <div className="space-y-4" data-testid="compliance-tab">
      {failed && <LoadError error={failed} compact onRetry={load} />}
      <div className="grid gap-3 grid-cols-2 lg:grid-cols-4">
        {[[t('rtab_c_consent'), fmt(stats?.consented)], [t('rtab_c_sole'), fmt(stats?.sole)], [t('rtab_c_block'), fmt(total)], [t('rtab_c_due'), fmt(stats?.follow_due)]].map(([l, v]) => (
          <div key={l} className="bg-paper rounded-xl border border-[#e6d6b8] px-[18px] py-2.5"><div className="text-[12px] text-ink-muted font-semibold">{l}</div><div className="font-headings font-bold text-ink text-[19px] leading-6 tabular-nums">{v}</div></div>
        ))}
      </div>
      <OutreachStatus />
      <Card title={t('rtab_rules')}>
        <div className="overflow-x-auto"><table className="w-full text-[12px]">
          <thead><tr className="text-left text-[12px] lg:text-[10px] uppercase tracking-wider text-ink-muted"><th className="py-1">{t('rtab_channel')}</th><th>{t('rsp_country_at')}</th><th>{t('rsp_country_de')}</th><th>{t('rtab_note')}</th></tr></thead>
          <tbody>{RULES.map(([c, at, de]) => (
            <tr key={c} className="border-t border-sm-border align-top"><td className="py-1.5 font-semibold text-ink whitespace-nowrap pr-3">{t(`rtab_r_${c}`)}</td>
              <td className={`pr-3 whitespace-nowrap font-medium ${RULE_TONE[at] || 'text-red-warn'}`}>{t(`rtab_${at}`)}</td>
              <td className={`pr-3 whitespace-nowrap font-medium ${RULE_TONE[de] || 'text-red-warn'}`}>{t(`rtab_${de}`)}</td>
              <td className="text-ink-soft min-w-[200px]">{t(`rtab_r_${c}_n`)}</td></tr>
          ))}</tbody>
        </table></div>
        <ul className="mt-3 text-[12px] text-ink-soft list-disc pl-4 space-y-1">
          {[1, 2, 3, 4].map((n) => <li key={n}>{t(`rtab_li_${n}`)}</li>)}
        </ul>
      </Card>
      <Card title={t('rtab_block')}>
        <div className="flex flex-wrap gap-2 items-end text-[12px] text-ink-soft">
          <label>{t('rtab_type')}<select value={form.kind} onChange={(e) => setForm({ ...form, kind: e.target.value })} className="mt-0.5 block h-11 lg:h-9 px-2 rounded-md border border-sm-border bg-paper text-ink text-[13px]">
            <option value="domain">{t('rtab_t_domain')}</option><option value="email">{t('rtab_t_email')}</option><option value="phone">{t('rtab_t_phone')}</option></select></label>
          {form.kind === 'phone' && (
            <label title={t('pr_block_country_hint')}>{t('pr_block_country')}<select value={form.country} onChange={(e) => setForm({ ...form, country: e.target.value })} data-testid="supp-country"
              className="mt-0.5 block h-11 lg:h-9 px-2 rounded-md border border-sm-border bg-paper text-ink text-[13px]">
              <option value="AT">AT +43</option><option value="DE">DE +49</option></select></label>
          )}
          <label className="flex-1 min-w-[160px]">{t('rtab_value')}<input value={form.value} onChange={(e) => setForm({ ...form, value: e.target.value })} placeholder={form.kind === 'phone' ? '01 555 0009' : form.kind === 'email' ? 'office@example.at' : 'example.at'} data-testid="supp-value"
            className="mt-0.5 block w-full h-11 lg:h-9 px-2 rounded-md border border-sm-border text-ink text-[13px]" /></label>
          <label className="flex-1 min-w-[160px]">{t('rtab_reason')}<input value={form.reason} onChange={(e) => setForm({ ...form, reason: e.target.value })} placeholder={t('rtab_reason_ph')}
            className="mt-0.5 block w-full h-11 lg:h-9 px-2 rounded-md border border-sm-border text-ink text-[13px]" /></label>
          <button onClick={add} disabled={busy} data-testid="supp-add" className="h-11 lg:h-9 px-4 rounded-full bg-ink text-paper text-[13px] font-semibold">{t('rtab_block_do')}</button>
        </div>
        <div className="mt-3 flex flex-wrap items-center gap-2 text-[12px]">
          <input value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} placeholder={t('pr_block_search')} data-testid="supp-search"
            className="flex-1 min-w-[180px] h-11 lg:h-9 px-2 rounded-md border border-sm-border text-ink text-[13px]" />
          <span className="text-ink-muted tabular-nums">{t('pr_block_count').replace('{n}', fmt(total))}</span>
          {pages > 1 && (
            <span className="inline-flex items-center gap-1">
              <button disabled={page <= 1} onClick={() => setPage(page - 1)} className="h-11 lg:h-8 px-2.5 rounded-full border border-sm-border disabled:opacity-40">‹</button>
              <span className="tabular-nums text-ink-soft">{page} / {pages}</span>
              <button disabled={page >= pages} onClick={() => setPage(page + 1)} className="h-11 lg:h-8 px-2.5 rounded-full border border-sm-border disabled:opacity-40">›</button>
            </span>
          )}
        </div>
        <div className="mt-2 divide-y divide-sm-border" data-testid="supp-rows">
          {rows.length === 0 && <div className="text-[12px] text-ink-muted py-2">{q.trim() ? t('pr_block_none_found') : t('rtab_block_none')}</div>}
          {rows.map((r) => (
            <div key={r.id} className="py-1.5 flex items-center gap-3 text-[12px]">
              <span className="w-16 text-ink-muted uppercase text-[12px] lg:text-[11px] font-bold">{t(`rtab_t_${r.kind}`)}</span>
              <span className="text-ink font-medium break-all flex-1">{r.hashed ? <span className="text-ink-muted" title={r.value}>{t('pr_block_hashed')}</span> : r.value}</span>
              <span className="text-ink-soft hidden sm:block truncate max-w-[40%]">{r.reason}</span>
              <span className="text-ink-muted">{fmtDate(r.created_at)}</span>
              <button disabled={busy} onClick={() => remove(r)} className="tap-44 text-ink-muted hover:text-red-warn" aria-label={t('rsp_entry_delete')}><Trash2 size={13} /></button>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}
