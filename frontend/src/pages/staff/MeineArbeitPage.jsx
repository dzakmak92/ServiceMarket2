import React from 'react';
import { Link, useOutletContext } from 'react-router-dom';
import { ChevronRight, Clock, Navigation, Phone } from 'lucide-react';
import { useAuth } from '../../contexts/AuthContext';
import { useLang } from '../../contexts/LangContext';
import Stale from '../../components/staff/Stale';
import { jobAddress, routeHref } from '../../utils/maps';
import { moneyLocale } from '../../utils/money';
import { telHref } from '../../utils/sms';
import { areaOf, clockOf, dayOf, OFFICE, parseDay, placeOf } from '../../utils/staff';

const longDay = (day) => parseDay(day).toLocaleDateString(moneyLocale(), { weekday: 'long', day: 'numeric', month: 'long' });

/**
 * /meine-arbeit: "Heute" of an employee. The own appointments by day and the
 * jobs without a date, each with its address, the way there and a call. The
 * clock is below, in components/staff/MyWorkShell. Everything comes from
 * /api/my-work, which knows no prices.
 */
export default function MeineArbeitPage() {
  const { t } = useLang();
  const { user } = useAuth();
  const { plan } = useOutletContext();
  const { data } = plan;

  const days = [];
  (data?.appointments || []).forEach((a) => {
    const last = days[days.length - 1];
    if (last?.day === a.day) last.items.push(a); else days.push({ day: a.day, items: [a] });
  });
  if (data && days[0]?.day !== data.today) days.unshift({ day: data.today, items: [] });

  return (
    <div className="page-container max-w-2xl py-5" data-testid="my-work">
      <div className="flex items-center justify-between gap-3">
        <h1 className="font-headings font-bold text-ink text-[26px] leading-8">{t('b5st_my_work')}</h1>
        {/* A worker has the tab for it at the bottom, on a desk the sidebar. */}
        {areaOf(user) === OFFICE && (
          <Link to="/meine-arbeit/zeiten" className="lg:hidden min-h-[48px] inline-flex items-center gap-1.5 text-[15px] font-semibold text-teal" data-testid="my-to-times">
            <Clock size={17} aria-hidden="true" />{t('b5wo_times')}
          </Link>
        )}
      </div>
      <Stale res={plan} t={t} never={t('b5wo_plan_never')} testid="my-work" />
      {data && (
        <>
          {days.map(({ day, items }) => (
            <section key={day} className="mt-5" data-testid={`my-day-${day}`}>
              <h2 className="text-[17px] font-bold text-ink mb-2">
                {day === data.today && `${t('b5st_today')}, `}{longDay(day)}
              </h2>
              {items.length === 0 && (
                <p className="rounded-[14px] border border-sm-border bg-paper px-4 py-4 text-[15px] text-ink-soft" data-testid="my-today-empty">
                  {t('b5st_today_none')}
                </p>
              )}
              <ul className="m-0 p-0 list-none grid gap-3">
                {items.map((a) => <JobCard key={a.assignment_id} a={a} t={t} />)}
              </ul>
            </section>
          ))}
          {data.jobs.length > 0 && (
            <section className="mt-6" data-testid="my-open-jobs">
              <h2 className="text-[17px] font-bold text-ink mb-2">{t('b5st_no_date')}</h2>
              <ul className="m-0 p-0 list-none grid gap-3">{data.jobs.map((a) => <JobCard key={a.id} a={a} t={t} undated />)}</ul>
            </section>
          )}
        </>
      )}
    </div>
  );
}

function when(a, t) {
  if (!a.starts_at) return t('b5st_all_day');
  const s = new Date(a.starts_at);
  const e = a.ends_at ? new Date(a.ends_at) : null;
  if (e && dayOf(s) !== dayOf(e)) {
    const d = (x) => x.toLocaleDateString(moneyLocale(), { day: 'numeric', month: 'short' });
    return `${d(s)} – ${d(e)}`;
  }
  return `${clockOf(s)}${e ? ` – ${clockOf(e)}` : ''}`;
}

function JobCard({ a, t, undated }) {
  const address = jobAddress(placeOf(a));
  const route = routeHref(placeOf(a));
  const act = 'flex-1 min-h-[56px] inline-flex items-center justify-center gap-2 text-[16px] font-bold text-teal';
  return (
    <li className="rounded-[16px] border-2 border-sm-border bg-paper overflow-hidden" data-testid={`my-card-${a.id}`}>
      <Link to={`/meine-arbeit/${a.id}`} className="flex items-center gap-3 px-4 py-3.5 min-h-[72px]" data-testid={`my-job-${a.id}`}>
        <span className="min-w-0 flex-1">
          {!undated && <span className="block text-[16px] font-bold text-teal tabular-nums">{when(a, t)}</span>}
          <span className="block text-[18px] leading-6 font-bold text-ink break-words">{a.title}</span>
          {a.task_title && <span className="block text-[15px] text-ink break-words">{a.task_title}</span>}
          {a.customer_name && <span className="block text-[15px] text-ink-soft break-words">{a.customer_name}</span>}
          {address && <span className="block text-[15px] text-ink-soft break-words">{address}</span>}
        </span>
        <ChevronRight size={24} className="text-ink-soft flex-none" aria-hidden="true" />
      </Link>
      {(route || a.customer_phone) && (
        <div className="flex border-t-2 border-sm-border divide-x-2 divide-sm-border">
          {route && (
            <a href={route} target="_blank" rel="noreferrer" className={act} data-testid={`my-route-${a.id}`}
               aria-label={`${t('day_route')}: ${address}`}>
              <Navigation size={19} aria-hidden="true" />{t('day_route')}</a>
          )}
          {a.customer_phone && (
            <a href={`tel:${telHref(a.customer_phone)}`} className={act} data-testid={`my-call-${a.id}`}
               aria-label={`${t('day_call')}: ${a.customer_name || a.title}`}>
              <Phone size={19} aria-hidden="true" />{t('day_call')}</a>
          )}
        </div>
      )}
    </li>
  );
}
