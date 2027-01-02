import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle, ChevronLeft, ChevronRight, ExternalLink, GripVertical, Loader2, Navigation, Phone, X,
} from 'lucide-react';
import api from '../../../api/client';
import useAppointments from '../../../hooks/useAppointments';
import useEscapeKey from '../../../hooks/useEscapeKey';
import useHolidays from '../../../hooks/useHolidays';
import LoadFailed from '../../../components/pro/LoadFailed';
import { routeHref, jobAddress } from '../../../utils/maps';
import { telHref } from '../../../utils/sms';
import {
  KINDS, LANE_KINDS, CHIP_KINDS, buildDays, kindOf, runsIn, hoursOn, findClashes, dayRange, keyOf,
  isMultiDay,
} from '../../../utils/board';
import MiniMonth from './MiniMonth';
import PlanDialog from './PlanDialog';
import './kalender.css';

/**
 * Kalender · 3 Wochen (design 20-kalender, the owner's chosen combination):
 * a month and the filters on the left, on the right this week and the next
 * two with every day, Saturday and Sunday narrow, one lane per Baustelle and
 * one per kind of short appointment.
 *
 * Everything on it is read from the pro's own appointments
 * (`/api/jobs/appointments?span=1`) and jobs (`/api/jobs`). What the design
 * draws and the data does not have is left out rather than imitated:
 *
 *   · Mitarbeiter and crew avatars: the people of an appointment and the
 *     filter by person are in the day and week views;
 *   · Abnahmen as appointments — an Abnahme is recorded when it happened,
 *     it is never planned with a date;
 *   · Betriebsurlaub — nothing stores it. Public holidays are computed on
 *     the server (Austria or Germany, plus the Bundesland when set) and
 *     marked in the day row; a regional day that is not statutory
 *     everywhere says so in its title;
 *   · Auslastung against a team's capacity — replaced by the hours that are
 *     really booked per day, which needs no capacity to be true.
 */

const DAYS = 21;
const TRAY_SHOW = 6;
const LIVE = ['accepted', 'scheduled', 'in_progress'];

const fmtHours = (h) => {
  const r = Math.round(h * 2) / 2;
  return String(r).replace('.', ',');
};
const hm = (d) => `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
const ddmm = (d) => `${String(d.getDate()).padStart(2, '0')}.${String(d.getMonth() + 1).padStart(2, '0')}.`;

export default function ThreeWeekView({
  weekStart, isNow, onShift, onToday, onPickDate, onOpenDay, t, lang = 'de-AT',
}) {
  const { appointments: raw, loading, failed, reload } = useAppointments(weekStart, DAYS, { whole: true });
  const [jobs, setJobs] = useState([]);
  const [kinds, setKinds] = useState(() => new Set(KINDS));
  const [pop, setPop] = useState(null);          // { a, x, y }
  const [drag, setDrag] = useState(null);        // job being dragged
  const [over, setOver] = useState(-1);          // day index under the drag
  const [plan, setPlan] = useState(null);        // { job, day }
  const [trayAll, setTrayAll] = useState(false);
  const wrap = useRef(null);

  const loadJobs = useCallback(() => {
    api.get('/api/jobs', { params: { limit: 200 } })
      .then((r) => setJobs(r.data?.jobs || []))
      .catch(() => setJobs([]));
  }, []);
  useEffect(loadJobs, [loadJobs]);

  const days = useMemo(() => buildDays(weekStart, DAYS), [weekStart]);
  const firstKey = days[0].key;
  const lastKey = days[DAYS - 1].key;
  const holidays = useHolidays(firstKey, lastKey);

  /* Only what touches the window. `span` brings back everything still
     running, which for a long project can start months earlier. */
  const appts = useMemo(() => raw
    .map((a) => ({ ...a, kind: kindOf(a) }))
    .filter((a) => keyOf(a.start) <= lastKey && keyOf(+a.end - 1 > +a.start ? +a.end - 1 : a.start) >= firstKey),
  [raw, firstKey, lastKey]);

  const visible = useMemo(() => appts.filter((a) => kinds.has(a.kind)), [appts, kinds]);

  const clashes = useMemo(() => findClashes(appts), [appts]);
  const clashWith = useMemo(() => {
    const m = new Map();
    clashes.forEach((c) => {
      [[c.a, c.b], [c.b, c.a]].forEach(([x, y]) => {
        if (!m.has(x.id)) m.set(x.id, []);
        m.get(x.id).push({ other: y, days: c.days });
      });
    });
    return m;
  }, [clashes]);

  const lanes = useMemo(() => visible
    .filter((a) => LANE_KINDS.includes(a.kind))
    .sort((x, y) => +x.start - +y.start), [visible]);

  const counts = useMemo(() => {
    const c = { job: 0, proj: 0, war: 0, bes: 0 };
    appts.forEach((a) => { c[a.kind] += 1; });
    return c;
  }, [appts]);

  const chipsBy = useMemo(() => {
    const m = {};
    CHIP_KINDS.forEach((k) => { m[k] = new Map(); });
    visible.filter((a) => CHIP_KINDS.includes(a.kind)).forEach((a) => {
      const k = keyOf(a.start);
      if (!m[a.kind].has(k)) m[a.kind].set(k, []);
      m[a.kind].get(k).push(a);
    });
    return m;
  }, [visible]);

  const booked = useMemo(() => days.map((d) => visible.reduce((s, a) => s + hoursOn(a, d.key), 0)),
    [days, visible]);

  const unplanned = useMemo(() => {
    const open = jobs.filter((j) => !j.scheduled_start && j.status !== 'cancelled');
    const work = open.filter((j) => LIVE.includes(j.status));
    const asks = open.filter((j) => j.status === 'lead');
    const rank = { emergency: 0, urgent: 1 };
    work.sort((a, b) => (rank[a.urgency] ?? 2) - (rank[b.urgency] ?? 2));
    return [...work, ...asks];
  }, [jobs]);

  const closePop = useCallback(() => setPop(null), []);
  useEscapeKey(!!pop, closePop, { lock: false });
  useEffect(() => {
    if (!pop) return undefined;
    const fn = (e) => {
      if (e.target.closest?.('.k3-pop') || e.target.closest?.('[data-k3-open]')) return;
      setPop(null);
    };
    document.addEventListener('mousedown', fn);
    return () => document.removeEventListener('mousedown', fn);
  }, [pop]);

  const openPop = (a, e) => {
    const box = wrap.current?.getBoundingClientRect();
    const r = e.currentTarget.getBoundingClientRect();
    if (!box) return;
    const W = 304;
    let x = r.left - box.left;
    if (x + W > box.width) x = Math.max(0, box.width - W);
    setPop({ a, x, y: r.bottom - box.top + 6 });
  };

  const toggleKind = (k) => setKinds((s) => {
    const n = new Set(s);
    if (n.has(k)) n.delete(k); else n.add(k);
    return n;
  });

  const afterPlan = () => { setPlan(null); reload(); loadJobs(); };

  /* ── grid geometry ─────────────────────────────────────────────── */
  const cols = `var(--klab) ${days.map((d) => (d.we ? 'var(--kwe)' : 'minmax(0,1fr)')).join(' ')}`;
  const col = (i) => i + 2;
  const weeks = [0, 7, 14].map((s) => ({ s, d: days[s] }));
  const chipLanes = CHIP_KINDS.filter((k) => kinds.has(k));

  let row = 3;
  const sitesHead = row; row += 1;
  const laneRows = lanes.map(() => { const r = row; row += 1; return r; });
  if (!lanes.length) row += 1;                 // the empty line
  const apptHead = row; row += 1;
  const chipRows = chipLanes.map(() => { const r = row; row += 1; return r; });
  const bookedRow = row; row += 1;
  const totalRows = row - 1;

  const cells = (r, extra = '') => days.map((d) => (
    <div key={`c${r}-${d.i}`} className={`k3-cell ${d.we ? 'we' : ''} ${d.today ? 'today' : ''} ${d.mo ? 'mo' : ''} ${extra}`}
         style={{ gridRow: r, gridColumn: col(d.i) }} />
  ));

  const kindLabel = (k) => t(`k3_one_${k}`);
  const subOf = (a) => [a.customer_name, a.job_number].filter(Boolean).join(' · ');

  const runLabel = (a, r) => {
    if (!isMultiDay(a)) return hm(a.start);
    const base = r.from === r.to ? t('k3_day_one', { a: r.from }) : t('k3_day_n', { a: r.from, b: r.to });
    return r.more ? `${base} · ${t('k3_until', { d: ddmm(a.end) })}` : base;
  };

  const firstClash = clashes[0];

  return (
    <div className="k3 grid gap-3.5 items-start lg:grid-cols-[220px_minmax(0,1fr)]" data-testid="k3-view">
      {/* ── left: month, filter, not yet planned ─────────────────── */}
      <aside className="k3-side order-2 lg:order-1">
        <MiniMonth anchor={weekStart} rangeStart={weekStart} rangeDays={DAYS} onPick={onPickDate} t={t} lang={lang} />

        <div className="k3-card px-3 pt-2.5 pb-2" data-testid="k3-filter">
          <div className="flex items-baseline justify-between mb-1">
            <span className="k3-h">{t('k3_filter')}</span>
            <span className="text-[11.5px] text-ink-muted">{t('k3_in_range')}</span>
          </div>
          {KINDS.map((k) => (
            <label key={k} className="k3-f">
              <input type="checkbox" checked={kinds.has(k)} onChange={() => toggleKind(k)}
                     data-testid={`k3-filter-${k}`} />
              <span className={`k3-sw ${k}`} aria-hidden="true" />
              {t(`k3_kind_${k}`)}
              <small>{counts[k]}</small>
            </label>
          ))}
        </div>

        <div className="k3-card px-3 pt-2.5 pb-3" data-testid="k3-tray">
          <div className="flex items-center justify-between">
            <span className="font-semibold text-[13.5px]">{t('k3_unplanned')}</span>
            <span className="text-[12px] font-semibold bg-cream-deep rounded-md px-1.5 tabular-nums">{unplanned.length}</span>
          </div>
          {unplanned.length ? (
            <>
              <p className="text-[11.5px] text-ink-muted mt-0.5">{t('k3_unplanned_hint')}</p>
              {(trayAll ? unplanned : unplanned.slice(0, TRAY_SHOW)).map((j) => {
                const k = kindOf(j);
                return (
                  <button key={j.id} type="button" draggable data-testid={`k3-tray-${j.id}`}
                          className={`k3-tray-i ${k}`}
                          onDragStart={(e) => {
                            e.dataTransfer.setData('text/plain', j.id);
                            e.dataTransfer.effectAllowed = 'move';
                            setDrag(j); setPop(null);
                          }}
                          onDragEnd={() => { setDrag(null); setOver(-1); }}
                          onClick={() => setPlan({ job: j, day: days.find((d) => d.today)?.date || days[0].date })}>
                    <b>
                      <GripVertical size={12} className="inline -mt-0.5 mr-0.5 text-ink-faint" aria-hidden="true" />
                      {j.title || j.job_number}
                    </b>
                    <span>
                      {[j.customer_name, j.customer_city, j.status === 'lead' ? t('k3_enquiry') : kindLabel(k)]
                        .filter(Boolean).join(' · ')}
                      {j.urgency === 'emergency' ? ` · ${t('k3_emergency')}` : ''}
                    </span>
                  </button>
                );
              })}
              {unplanned.length > TRAY_SHOW && (
                <button type="button" className="mt-2 text-[12.5px] font-semibold text-teal"
                        onClick={() => setTrayAll((v) => !v)} data-testid="k3-tray-more">
                  {trayAll ? t('k3_less') : t('k3_more', { n: unplanned.length - TRAY_SHOW })}
                </button>
              )}
            </>
          ) : (
            <p className="text-[12.5px] text-ink-muted mt-1.5">{t('k3_unplanned_empty')}</p>
          )}
        </div>
      </aside>

      {/* ── right: the board ─────────────────────────────────────── */}
      <section className="order-1 lg:order-2 min-w-0" ref={wrap} style={{ position: 'relative' }}>
        <div className="k3-card">
          <div className="k3-bar">
            {!isNow && (
              <button type="button" className="k3-btn" onClick={onToday} data-testid="k3-today">{t('k3_today')}</button>
            )}
            <span className="inline-flex">
              <button type="button" className="k3-btn k3-ib" onClick={() => onShift(-1)}
                      aria-label={t('k3_prev')} data-testid="k3-prev"><ChevronLeft size={16} /></button>
              <button type="button" className="k3-btn k3-ib" onClick={() => onShift(1)}
                      aria-label={t('k3_next')} data-testid="k3-next"><ChevronRight size={16} /></button>
            </span>
            <span className="k3-label font-headings" data-testid="k3-label">
              {t('k3_kw', { n: days[0].kw })} – {t('k3_kw', { n: days[DAYS - 1].kw })}
            </span>
            <span className="k3-range tabular-nums">
              {days[0].date.toLocaleDateString(lang, { day: '2-digit', month: '2-digit', year: 'numeric' })}
              {' – '}
              {days[DAYS - 1].date.toLocaleDateString(lang, { day: '2-digit', month: '2-digit', year: 'numeric' })}
            </span>
            {firstClash && (
              <span className="k3-pill" data-testid="k3-clash-pill" title={t('k3_clash_body', {
                a: firstClash.a.title, b: firstClash.b.title, d: dayRange(firstClash.days) })}>
                <AlertTriangle size={14} aria-hidden="true" />
                {t('k3_clash_pill', { d: dayRange(firstClash.days) })}
                {clashes.length > 1 ? ` · +${clashes.length - 1}` : ''}
              </span>
            )}
          </div>

          {failed && <div className="p-3"><LoadFailed onRetry={reload} t={t} /></div>}

          {loading ? (
            <div className="py-16 flex justify-center" role="status" aria-label={t('ui_loading')}>
              <Loader2 className="text-teal animate-spin" />
            </div>
          ) : (
            <div className="k3-scroll">
              <div className="k3-grid" style={{ gridTemplateColumns: cols }} data-testid="k3-grid">
                {/* KW row */}
                <div className="k3-wk k3-wk0" style={{ gridRow: 1, gridColumn: 1 }}>
                  {t('k3_head')}<span className="hidden xl:inline"> · {t('k3_head2')}</span>
                </div>
                {weeks.map((w) => (
                  <div key={w.s} className="k3-wk" style={{ gridRow: 1, gridColumn: `${col(w.s)} / ${col(w.s + 7)}` }}>
                    <b>{t('k3_kw', { n: w.d.kw })}</b>
                    {' · '}{w.d.date.toLocaleDateString(lang, { month: 'short' }).replace('.', '')}
                  </div>
                ))}
                {/* day row */}
                <div className="k3-head0" style={{ gridRow: 2, gridColumn: 1 }} />
                {days.map((d) => {
                  const hol = holidays.get(d.key);
                  const holText = hol ? hol.map((h) => (h.statutory ? h.name : `${h.name} (${t('w3d_hol_not_statutory')})`)).join(' · ') : '';
                  const label = t('k3_open_day', { d: d.date.toLocaleDateString(lang, { weekday: 'long', day: 'numeric', month: 'long' }) });
                  return (
                    <button key={d.key} type="button"
                            className={`k3-dh ${d.we ? 'we' : ''} ${d.today ? 'today' : ''} ${d.mo ? 'mo' : ''} ${hol ? 'hol' : ''}`}
                            style={{ gridRow: 2, gridColumn: col(d.i) }}
                            onClick={() => onOpenDay(d.date)} data-testid={`k3-day-${d.key}`}
                            title={holText || undefined}
                            aria-label={holText ? `${label} · ${holText}` : label}>
                      <span>{d.date.toLocaleDateString(lang, { weekday: d.we ? 'narrow' : 'short' }).replace('.', '')}</span>
                      <b>{d.date.getDate()}</b>
                      {hol && <i data-testid={`k3-holiday-${d.key}`}>{hol[0].name}</i>}
                    </button>
                  );
                })}

                {/* Baustellen */}
                <div className="k3-sec" style={{ gridRow: sitesHead, gridColumn: '1 / -1' }}>
                  {t('k3_sec_sites')} <i>{lanes.length}</i>
                </div>
                {!lanes.length && (
                  <div className="k3-empty" style={{ gridRow: sitesHead + 1, gridColumn: '1 / -1' }}>
                    {t('k3_empty')}
                  </div>
                )}
                {lanes.map((a, li) => {
                  const r = laneRows[li];
                  const runs = runsIn(a, days);
                  const clash = clashWith.get(a.id);
                  const clashDays = new Set((clash || []).flatMap((c) => c.days));
                  return (
                    <React.Fragment key={a.id}>
                      <button type="button" className="k3-lane" style={{ gridRow: r, gridColumn: 1 }}
                              data-k3-open onClick={(e) => openPop(a, e)} data-testid={`k3-lane-${a.id}`}>
                        <b title={a.title}>{a.title || a.job_number}</b>
                        <span>{subOf(a)}</span>
                      </button>
                      {cells(r)}
                      {runs.map((rn, i) => {
                        const nx = runs[i + 1];
                        const hot = days.slice(rn.a, rn.b).some((d) => clashDays.has(d.key));
                        return (
                          <React.Fragment key={rn.a}>
                            <button type="button" data-k3-open
                                    className={`k3-bar-i ${a.kind} ${isMultiDay(a) ? '' : 'one'} ${hot ? 'clash' : ''} ${rn.before ? 'cont-l' : ''} ${rn.more ? 'cont-r' : ''} ${a.urgency === 'emergency' ? 'emg' : ''} ${['completed', 'invoiced'].includes(a.status) ? 'done' : ''}`}
                                    style={{ gridRow: r, gridColumn: `${col(rn.a)} / ${col(rn.b)}` }}
                                    onClick={(e) => openPop(a, e)} data-testid={`k3-bar-${a.id}`}
                                    title={`${a.title} · ${runLabel(a, rn)}`}>
                              <span className="t1">{runLabel(a, rn)}</span>
                            </button>
                            {nx && nx.a > rn.b && (
                              <div className="k3-link" style={{ gridRow: r, gridColumn: `${col(rn.b)} / ${col(nx.a)}` }} />
                            )}
                          </React.Fragment>
                        );
                      })}
                    </React.Fragment>
                  );
                })}

                {/* Termine */}
                {chipLanes.length > 0 && (
                  <div className="k3-sec" style={{ gridRow: apptHead, gridColumn: '1 / -1' }}>
                    {t('k3_sec_appts')}
                  </div>
                )}
                {chipLanes.map((k, ci) => {
                  const r = chipRows[ci];
                  return (
                    <React.Fragment key={k}>
                      <div className="k3-lane" style={{ gridRow: r, gridColumn: 1 }}>
                        <b>{t(`k3_kind_${k}`)}</b>
                        <span>{t(`k3_sub_${k}`)}</span>
                      </div>
                      {cells(r)}
                      {days.map((d) => {
                        const list = chipsBy[k].get(d.key);
                        if (!list) return null;
                        return (
                          <div key={d.key} className="k3-chips" style={{ gridRow: r, gridColumn: col(d.i) }}>
                            {list.map((a) => {
                              const hot = clashWith.has(a.id);
                              const label = `${hm(a.start)} ${a.customer_name || a.title || ''}`;
                              return (
                                <button key={a.id} type="button" data-k3-open
                                        className={`k3-chip ${k} ${hot ? 'clash' : ''} ${d.we ? 'dot' : ''}`}
                                        onClick={(e) => openPop(a, e)} title={`${label} · ${a.title || ''}`}
                                        aria-label={`${kindLabel(k)} ${label}`} data-testid={`k3-chip-${a.id}`}>
                                  {!d.we && <><b>{hm(a.start)}</b><span>{a.customer_name || a.title}</span></>}
                                </button>
                              );
                            })}
                          </div>
                        );
                      })}
                    </React.Fragment>
                  );
                })}

                {/* hours booked per day */}
                <div className="k3-bkl" style={{ gridRow: bookedRow, gridColumn: 1 }}>
                  <b>{t('k3_booked')}</b><span>{t('k3_booked_sub')}</span>
                </div>
                {days.map((d) => {
                  const h = booked[d.i];
                  return (
                    <div key={d.key} className={`k3-bk ${d.we ? 'we' : ''} ${d.mo ? 'mo' : ''} ${h > 9 ? 'over' : ''}`}
                         style={{ gridRow: bookedRow, gridColumn: col(d.i) }} data-testid={`k3-booked-${d.key}`}>
                      {h > 0 && !d.we && <i><em style={{ width: `${Math.min(100, (h / 8) * 100)}%` }} /></i>}
                      {h > 0 && <small>{d.we ? fmtHours(h) : t('k3_hours', { h: fmtHours(h) })}</small>}
                    </div>
                  );
                })}

                {/* drop targets, only while something is being dragged */}
                {drag && days.map((d) => (
                  <div key={`drop${d.key}`} className={`k3-drop ${d.we ? 'we' : ''} ${over === d.i ? 'on' : ''}`}
                       style={{ gridRow: `2 / span ${totalRows - 1}`, gridColumn: col(d.i) }}
                       data-testid={`k3-drop-${d.key}`}
                       onDragOver={(e) => { e.preventDefault(); e.dataTransfer.dropEffect = 'move'; if (over !== d.i) setOver(d.i); }}
                       onDragLeave={() => setOver((o) => (o === d.i ? -1 : o))}
                       onDrop={(e) => {
                         e.preventDefault();
                         const j = drag;
                         setDrag(null); setOver(-1);
                         if (j) setPlan({ job: j, day: d.date });
                       }} />
                ))}
              </div>
            </div>
          )}
        </div>

        {/* every clash, with both names — the pill above only says where */}
        {clashes.length > 0 && (
          <div className="k3-card mt-3 px-4 py-3 flex gap-3 items-start" data-testid="k3-clashes">
            <span className="w-8 h-8 rounded-full grid place-items-center shrink-0" style={{ background: 'var(--bad-bg)', color: 'var(--bad)' }}>
              <AlertTriangle size={16} aria-hidden="true" />
            </span>
            <div className="min-w-0">
              <b className="text-[13.5px]">{t('k3_clash_title')}</b>
              <ul className="m-0 mt-0.5 p-0 list-none text-[13px] leading-[18px]">
                {clashes.map((c) => (
                  <li key={`${c.a.id}-${c.b.id}`}>
                    {t('k3_clash_body', { a: c.a.title, b: c.b.title, d: dayRange(c.days) })}
                    {' '}
                    <Link to={`/projects/${c.b.id}`} className="font-semibold text-teal">{t('k3_open')}</Link>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        )}

        <div className="k3-legend" aria-hidden="true">
          {KINDS.map((k) => <span key={k}><i className={k} />{kindLabel(k)}</span>)}
          <span><i className="wkend" />{t('k3_weekend')}</span>
        </div>

        {pop && <Popover a={pop.a} x={pop.x} y={pop.y} clash={clashWith.get(pop.a.id)} t={t} lang={lang}
                         onClose={closePop} onOpenDay={onOpenDay} />}
      </section>

      {plan && <PlanDialog job={plan.job} day={plan.day} onClose={() => setPlan(null)} onDone={afterPlan} t={t} lang={lang} />}
    </div>
  );
}

function Popover({ a, x, y, clash, t, lang, onClose, onOpenDay }) {
  const multi = isMultiDay(a);
  const when = multi
    ? `${a.start.toLocaleDateString(lang, { weekday: 'short', day: 'numeric', month: 'short' })} – ${a.end.toLocaleDateString(lang, { weekday: 'short', day: 'numeric', month: 'short' })}`
    : a.start.toLocaleDateString(lang, { weekday: 'long', day: 'numeric', month: 'long' });
  const times = `${hm(a.start)}–${hm(a.end)}`;
  const where = jobAddress(a);
  const route = routeHref(a);
  const tel = telHref(a.customer_phone);
  return (
    <div className="k3-pop" style={{ left: x, top: y }} role="dialog" aria-label={a.title} data-testid="k3-pop">
      <div className="flex items-center gap-2 -mt-0.5 mb-1">
        <span className="inline-flex items-center gap-1.5 text-[12px] font-semibold text-ink-muted">
          <i className={`k3-sw ${a.kind}`} aria-hidden="true" />{t(`k3_one_${a.kind}`)}
        </span>
        {a.job_number && <span className="text-[12px] text-ink-muted truncate">{a.job_number}</span>}
        <button type="button" onClick={onClose} aria-label={t('k3_close')}
                className="ml-auto w-7 h-7 grid place-items-center rounded-md hover:bg-cream-soft text-ink-muted"><X size={15} /></button>
      </div>
      <b className="block font-headings text-[16px] leading-[21px] mb-2.5">{a.title}</b>
      <dl>
        <dt>{t('k3_when')}</dt>
        <dd><b className="font-semibold">{when}</b><small>{times}</small></dd>
        {a.customer_name && (<><dt>{t('k3_customer')}</dt>
          <dd>{a.customer_name}{tel && <small><a href={tel} className="text-teal font-semibold inline-flex items-center gap-1"><Phone size={11} />{a.customer_phone}</a></small>}</dd></>)}
        {where && (<><dt>{t('k3_where')}</dt><dd>{where}</dd></>)}
        <dt>{t('k3_status')}</dt>
        <dd>{t(`pm_status_${a.status}`)}{a.urgency === 'emergency' ? ` · ${t('k3_emergency')}` : ''}</dd>
      </dl>
      {clash && clash.map((c) => (
        <p key={c.other.id} className="k3-warn"><AlertTriangle size={14} className="shrink-0" style={{ color: 'var(--bad)' }} aria-hidden="true" />
          {t('k3_clash_pop', { b: c.other.title, d: dayRange(c.days) })}</p>
      ))}
      <div className="flex gap-2 mt-3 flex-wrap">
        <Link to={`/projects/${a.id}`} className="k3-btn !bg-teal !text-paper !border-teal" data-testid="k3-pop-open">
          <ExternalLink size={14} aria-hidden="true" />{t('k3_open')}
        </Link>
        <button type="button" className="k3-btn" onClick={() => { onClose(); onOpenDay(a.start); }}>{t('k3_see_day')}</button>
        {route && (
          <a href={route} target="_blank" rel="noreferrer" className="k3-btn"><Navigation size={14} aria-hidden="true" />{t('k3_route')}</a>
        )}
      </div>
    </div>
  );
}
