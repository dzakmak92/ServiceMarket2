import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import WeatherCard from '../../components/pro/WeatherCard';
import JobSheet from '../../components/pro/JobSheet';
import LoadFailed from '../../components/pro/LoadFailed';
import useWeather from '../../hooks/useWeather';
import useAppointments from '../../hooks/useAppointments';
import useHolidays from '../../hooks/useHolidays';
import { lanesOf } from '../../utils/board';
import useAssignments from '../../hooks/useAssignments';
import DayCrew, { CrewNames } from '../../components/staff/DayCrew';
import { crewOf, matchesPerson } from '../../utils/staff';
import useJobAction from '../../hooks/useJobAction';
import {
  MIN, bookableRuns, dayKey, durationLabel, hhmm, toMs,
} from '../../utils/schedule';
import { isProject, cardClass, PROJECT_KEY } from '../../utils/apptStyle';
import { Car, Loader2, MapPin, User } from 'lucide-react';

/* The same window the day view draws, so a block in the same place means the
   same time in both. Imported by value rather than shared with the day view
   on purpose: these are the two numbers most likely to want to differ later
   (a week overview can afford to compress where a day cannot). */
const DAY_FROM = 8;
const DAY_TO = 20;
const SPAN = DAY_TO - DAY_FROM;

/* 300 px of column for twelve hours is 25 px an hour: a half-hour job is a
   readable mark and a full day is not taller than the phone. The blocks carry
   an hour and nothing else at this width — the list underneath is where the
   detail lives. */
const GRID_H = 300;

/* The column header: weekday, date, and the day's high. Three lines at 9,
   11 and 8 px do not fit in 38 px once line-height is counted, and the
   temperature was landing on top of the 08:00 grid line. Measured, not
   guessed — the test asserts the header never overlaps the grid. */
const HEAD_H = 48;

const startOfDay = (d) => { const x = new Date(d); x.setHours(0, 0, 0, 0); return x; };
const sameDay = (a, b) => dayKey(a) === dayKey(b);

/** Where in the column an instant falls, 0–1. Clamped, because an appointment
 *  that starts at 07:00 still has to be drawn somewhere. */
const frac = (v) => {
  const d = new Date(toMs(v));
  const h = d.getHours() + d.getMinutes() / 60;
  return Math.min(1, Math.max(0, (h - DAY_FROM) / SPAN));
};

export default function WeekScheduleView({
  weekStart, selectedDate, onSelectDate, onOpenDay, person = '', t, lang = 'de-AT',
}) {
  /* Shared, so the last request always wins and a superseded one can never
     paint another week's jobs under this week's header. */
  const { appointments: all, loading, failed, reload: load } = useAppointments(weekStart, 7);
  /* Who is on them (migration 113), and only one person's when chosen. This
     view shows and never books, so leaving the others out is safe. */
  const { assignments, failed: crewFailed, reload: reloadCrew } = useAssignments({ start: dayKey(weekStart), days: 7 });
  const appts = useMemo(() => all.filter((a) => matchesPerson(a, assignments, person, dayKey(a.start))),
    [all, assignments, person]);
  /* Public holidays of the week (W3-DATA): a dot in the column head, the
     names next to the selected day. */
  const lastKey = useMemo(() => {
    const x = new Date(weekStart); x.setDate(x.getDate() + 6); return dayKey(x);
  }, [weekStart]);
  const holidays = useHolidays(dayKey(weekStart), lastKey);
  const holidayNames = (d) => (holidays.get(dayKey(d)) || [])
    .map((h) => (h.statutory ? h.name : `${h.name} (${t('w3d_hol_not_statutory')})`)).join(', ');
  /* Controlled by the page when it owns the date, so the column highlight,
     the list underneath and the URL always name the same day. */
  const [ownSelected, setOwnSelected] = useState(() => startOfDay(new Date()));
  const selected = selectedDate ? startOfDay(selectedDate) : ownSelected;
  const setSelected = (d) => (onSelectDate ? onSelectDate(d) : setOwnSelected(d));
  const [openJob, setOpenJob] = useState(null);
  const { weather, status: wxStatus } = useWeather(7);
  /* Same handler the day view uses. Without it the sheet's Start /
     Finish button was inert here. */
  const runAction = useJobAction({ t, onChanged: () => load() });

  const days = useMemo(() => Array.from({ length: 7 }, (_, i) => {
    const d = new Date(weekStart); d.setDate(weekStart.getDate() + i); d.setHours(0, 0, 0, 0);
    return d;
  }), [weekStart]);

  /* Keep the selection inside the week being looked at. Paging to next week
     and still showing last Tuesday's jobs underneath the grid would be a
     quiet lie about which day the list belongs to. */
  useEffect(() => {
    if (onSelectDate) return;              // the page owns it; see the month view
    if (!days.some((d) => sameDay(d, selected))) {
      const today = startOfDay(new Date());
      setOwnSelected(days.some((d) => sameDay(d, today)) ? today : days[0]);
    }
  }, [days, selected, onSelectDate]);

  const byDay = useMemo(() => {
    const m = new Map(days.map((d) => [dayKey(d), []]));
    appts.forEach((a) => { const k = dayKey(a.start); if (m.has(k)) m.get(k).push(a); });
    m.forEach((list) => list.sort((x, y) => toMs(x.start) - toMs(y.start)));
    return m;
  }, [appts, days]);

  const minutesOn = (d) => (byDay.get(dayKey(d)) || [])
    .reduce((sum, a) => sum + (toMs(a.end) - toMs(a.start)) / MIN, 0);

  const totalMinutes = days.reduce((s, d) => s + minutesOn(d), 0);
  const freeDays = days.filter((d) => (byDay.get(dayKey(d)) || []).length === 0).length;

  /* Memoised because `|| []` mints a fresh array whenever the day is empty,
     which would make the runs below recompute on every render. */
  const selectedAppts = useMemo(
    () => byDay.get(dayKey(selected)) || [], [byDay, selected]);
  const selectedRuns = useMemo(() => {
    const from = new Date(selected); from.setHours(DAY_FROM, 0, 0, 0);
    const to = new Date(selected); to.setHours(DAY_TO, 0, 0, 0);
    return bookableRuns(selectedAppts, from, to);
  }, [selectedAppts, selected]);

  const now = new Date();

  if (loading) {
    return (
      <div className="py-14 flex justify-center" data-testid="week-loading"
           role="status" aria-live="polite" aria-label={t('ui_loading')}>
        <Loader2 className="text-teal animate-spin" />
      </div>
    );
  }

  return (
    <div data-testid="week-view">
      {(failed || crewFailed) && <LoadFailed onRetry={() => { load(); reloadCrew(); }} t={t} />}
      {/* Today by default, with the next seven days a tap away. The card's
          day is deliberately independent of the day selected in the grid
          below: "will it rain on Thursday" is a question you ask while
          looking at Monday's work, and forcing the two to move together
          would mean losing your place in the week to find out. */}
      {/* The same card as the day view, showing the day that is selected in
          the grid. Not the seven-day picker it used to be: with the calendar
          already choosing a day, a second selector inside the card is a
          second answer to the same question, and the two can disagree in
          front of the pro. */}
      <WeatherCard weather={weather} status={wxStatus} t={t} lang={lang}
                   hours date={selected} />

      {/* Wraps rather than squeezing: three tiles across 390 px is fine at
          normal text and impossible at 200%, where each one needs more than
          a third of the screen. min-w is in rem so the threshold grows with
          the text that causes it. */}
      <div className="flex flex-wrap gap-1.5 mb-3">
        {[[t('week_appointments'), new Set(appts.map((a) => a.id)).size, ''],
          [t('week_booked'), durationLabel(totalMinutes * MIN), 'text-teal'],
          [t('week_free_days'), freeDays, 'text-amber-text']].map(([label, value, tone]) => (
          <div key={label}
               className="flex-1 min-w-[7rem] rounded-[11px] border border-sm-border
                          bg-paper px-2.5 py-2">
            <p className="font-bold text-[0.75rem] uppercase tracking-wide text-ink-muted">{label}</p>
            <p className={`font-extrabold text-[0.9375rem] mt-px ${tone || 'text-ink'}`}>{value}</p>
          </div>
        ))}
      </div>

      {/* ── the grid ── */}
      <div className="flex rounded-[12px] border border-sm-border bg-paper p-2 pb-1.5"
           data-testid="week-grid">
        <div className="w-[24px] flex-none relative" style={{ height: HEAD_H + GRID_H }}>
          {Array.from({ length: SPAN / 2 + 1 }, (_, i) => DAY_FROM + i * 2).map((h) => (
            <span key={h} className="absolute right-[3px] font-bold text-[0.75rem] text-ink-faint"
                  style={{ top: HEAD_H + ((h - DAY_FROM) / SPAN) * GRID_H, transform: 'translateY(-50%)' }}>
              {String(h).padStart(2, '0')}
            </span>
          ))}
        </div>

        <div className="flex-1 flex gap-[3px]">
          {days.map((d) => {
            const list = byDay.get(dayKey(d)) || [];
            const lanes = lanesOf(list);
            const isToday = sameDay(d, now);
            const isSel = sameDay(d, selected);
            const wxDay = weather?.days?.find((w) => w.date === dayKey(d));
            return (
              <button
                key={dayKey(d)}
                type="button"
                onClick={() => setSelected(d)}
                onDoubleClick={() => onOpenDay?.(d)}
                className="flex-1 relative text-left"
                style={{ height: HEAD_H + GRID_H }}
                data-testid={`week-col-${dayKey(d)}`}
                aria-pressed={isSel}
                title={holidayNames(d) || undefined}
              >
                {holidays.has(dayKey(d)) && (
                  <span className="absolute top-[2px] right-[2px] w-[5px] h-[5px] rounded-full bg-amber-text z-[1]"
                        aria-hidden="true" data-testid={`week-holiday-${dayKey(d)}`} />
                )}
                {/* Absolute, because a button centres its own content vertically
                    and `display: block` on the button does not stop it — the
                    weekday label was landing halfway down the column. */}
                <span className={`absolute left-0 right-0 top-0 text-center font-bold text-[0.75rem]
                  h-[48px] leading-[15px] ${isToday ? 'text-teal' : 'text-ink-muted'}`}>
                  {d.toLocaleDateString(lang, { weekday: 'short' })}
                  <b className={`block font-extrabold text-[0.75rem] ${isToday ? 'text-teal' : 'text-ink'}`}>
                    {d.getDate()}
                  </b>
                  {wxDay && <b className="block text-[0.75rem] font-bold text-sky-deep">
                    {Math.round(wxDay.high)}°
                  </b>}
                </span>

                <span
                  className={`absolute left-0 right-0 rounded-[4px] overflow-hidden block
                    ${isSel ? 'ring-[1.5px] ring-teal' : ''}
                    ${isToday ? 'bg-teal/10' : 'bg-cream-soft'}`}
                  style={{ top: HEAD_H, height: GRID_H }}
                >
                  {Array.from({ length: SPAN / 2 - 1 }, (_, i) => DAY_FROM + (i + 1) * 2).map((h) => (
                    <span key={h} className="absolute left-0 right-0 h-px bg-black/[0.05]"
                          style={{ top: ((h - DAY_FROM) / SPAN) * GRID_H }} />
                  ))}

                  {list.map((a) => {
                    const top = frac(a.start) * GRID_H;
                    const h = Math.max(4, (frac(a.end) - frac(a.start)) * GRID_H - 1.5);
                    const { lane, lanes: of } = lanes.get(a.id);
                    return (
                      <span
                        key={a.id}
                        /* Hollow for a project stage, solid for a job. Fill
                           rather than hue: red already means Notdienst here,
                           and a third colour on the same channel would make one
                           bar say two things. The ring is inset so the block
                           stays exactly as wide as its slot. */
                        className={`absolute rounded-[3px] overflow-hidden
                                    font-extrabold text-[0.75rem] pl-[2px] pt-px
                          ${isProject(a)
                            /* The hour label is darkened, not hidden. The first
                               version made it `text-transparent` so it would not
                               clash with the hollow bar — which is invisible text
                               that is still text: it stays in the accessibility
                               tree and the contrast sweep counted it as a
                               failure, correctly. teal-deep on the cell is
                               8,1:1. */
                            ? `bg-transparent ring-[1.5px] ring-inset ${
                                a.urgency === 'emergency'
                                  ? 'ring-red-warn text-red-warn' : 'ring-teal text-teal-deep'}`
                            : `text-paper ${a.urgency === 'emergency' ? 'bg-red-warn' : 'bg-teal'}`}`}
                        data-project={isProject(a) ? '1' : undefined}
                        style={{ top, height: h, left: `calc(${(lane / of) * 100}% + 1px)`, width: `calc(${100 / of}% - 2px)` }}
                        data-testid={`week-block-${a.id}`}
                        data-start={new Date(a.start).toISOString()}
                        data-end={new Date(a.end).toISOString()}
                      >
                        {h > 16 && of < 3 ? hhmm(a.start).slice(0, 2) : ''}
                      </span>
                    );
                  })}

                  {isToday && now.getHours() >= DAY_FROM && now.getHours() < DAY_TO && (
                    <span className="absolute left-0 right-0 h-[1.5px] bg-red-warn z-[3]"
                          style={{ top: frac(now) * GRID_H }} data-testid="week-now" />
                  )}
                </span>
              </button>
            );
          })}
        </div>
      </div>

      {/* ── the selected day, spelled out ──
          The grid says shape; forty-six pixels of column cannot say whose
          bathroom it is. Anything the blocks cannot carry goes here. */}
      <div className="flex items-baseline gap-2 mt-3.5 mb-1.5">
        <p className="font-headings font-bold text-[0.78125rem] text-ink" data-testid="week-sel-title">
          {selected.toLocaleDateString(lang, { weekday: 'long', day: 'numeric', month: 'short' })}
        </p>
        {holidays.has(dayKey(selected)) && (
          <span className="font-bold text-[0.75rem] text-amber-text" data-testid="week-sel-holiday">
            · {holidayNames(selected)}
          </span>
        )}
        {selectedAppts.length > 0 && (
          <span className="font-bold text-[0.75rem] text-ink-muted">
            · {durationLabel(minutesOn(selected) * MIN)}
          </span>
        )}
        <button type="button" onClick={() => onOpenDay?.(selected)}
                className="ml-auto font-bold text-[0.75rem] text-teal min-h-[44px] px-2
                        flex items-center"
                data-testid="week-open-day">
          {t('week_open_day')}
        </button>
      </div>

      {selectedAppts.length === 0 ? (
        <div className="rounded-[11px] border-[1.5px] border-dashed border-sm-border
                        bg-cream-soft py-3 text-center font-bold text-[0.75rem] text-ink-muted"
             data-testid="week-sel-empty">
          {t(person ? 'b5st_day_none' : 'week_day_free')}
        </div>
      ) : selectedAppts.map((a, i) => (
        <React.Fragment key={a.id}>
          {/* The bookable window between two jobs, with the drive that comes
              out of it — the same arithmetic the day view books against, so
              the two screens can never offer different free time. */}
          {i > 0 && selectedRuns
            .filter((r) => toMs(r.start) >= toMs(selectedAppts[i - 1].end)
                        && toMs(r.end) <= toMs(a.start))
            .map((r) => (
              <div key={+r.start} className="flex items-center gap-2 ml-[53px] mb-1.5">
                <span className="flex items-center gap-1 font-bold text-[0.75rem] text-ink-faint">
                  <Car size={10} /> {durationLabel(15 * MIN)}
                </span>
                <span className="flex-1 border-t-[1.5px] border-dashed border-teal-tint" />
                <span className="font-bold text-[0.75rem] text-ink-faint" data-testid="week-gap">
                  {durationLabel(toMs(r.end) - toMs(r.start))} {t('day_free')}
                </span>
              </div>
            ))}
          <button
            type="button"
            onClick={() => setOpenJob(a)}
            className={`w-full text-left flex gap-2.5 rounded-[11px] border px-2.5 py-2 mb-1.5
              ${a.urgency === 'emergency'
                ? 'border-red-warn/35 bg-red-warn/[0.04]' : cardClass(a)}`}
            data-testid={`week-sel-${a.id}`}
          >
            <span className="w-[44px] flex-none">
              <b className="block font-extrabold text-[0.75rem] text-teal">{hhmm(a.start)}</b>
              <i className="block not-italic font-bold text-[0.75rem] text-ink-faint mt-px">
                {durationLabel(toMs(a.end) - toMs(a.start))}
              </i>
            </span>
            <span className="flex-1 min-w-0">
              <b className="block font-extrabold text-[0.75rem] text-ink truncate">
                {a.title}
                {/* The word, because fill alone would leave the difference on
                    a purely visual channel — WCAG 1.4.1. */}
                {isProject(a) && (
                  <i className="not-italic ml-1.5 align-middle font-extrabold text-[0.75rem]
                                uppercase tracking-wide text-teal-deep bg-teal-tint
                                rounded px-1.5 py-px">{t(PROJECT_KEY)}</i>
                )}
              </b>
              <span className="flex items-center gap-1 font-bold text-[0.75rem] text-ink-muted mt-0.5">
                {a.customer_name && <><User size={10} /> {a.customer_name}</>}
                {(a.site_city || a.customer_city) && (
                  <><MapPin size={10} className="ml-1" /> {a.site_city || a.customer_city}</>
                )}
              </span>
              <CrewNames crew={crewOf(assignments, a.id, dayKey(selected))} className="mt-1" />
            </span>
          </button>
        </React.Fragment>
      ))}
      <DayCrew assignments={assignments} day={dayKey(selected)} person={person} t={t} />
      {openJob && (
        <JobSheet
          appt={openJob}
          onClose={() => setOpenJob(null)}
          onPrimary={(a, act) => { setOpenJob(null); runAction(a, act); }}
          t={t}
        />
      )}
    </div>
  );
}
