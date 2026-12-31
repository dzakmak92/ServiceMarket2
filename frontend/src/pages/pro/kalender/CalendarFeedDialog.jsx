import React, { useEffect, useState } from 'react';
import { AlertCircle, Copy, Loader2 } from 'lucide-react';
import api, { formatError } from '../../../api/client';
import { Dialog } from '../kunden/ui';
import { clearHolidayCache } from '../../../hooks/useHolidays';

/* Kalender-Abo und Feiertage (W3-DATA).

   The feed is a secret address that a phone or Outlook calendar subscribes
   to: the business's appointments and Wartung visits, read-only. The server
   keeps only a hash of the address, so it is shown once, right after it is
   made; a lost address is replaced by making a new one, which ends the old
   one at once. Names and addresses of customers go into the feed only when
   switched on (off by default), holidays only when switched on.

   The Bundesland adds its own public holidays to the calendar. */
export default function CalendarFeedDialog({ t, onClose }) {
  const [s, setS] = useState(null);
  const [url, setUrl] = useState(null);
  const [busy, setBusy] = useState('');
  const [err, setErr] = useState('');
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    api.get('/api/calendar/settings').then(({ data }) => setS(data)).catch((e) => setErr(formatError(e)));
  }, []);

  const put = async (patch, key) => {
    setBusy(key);
    setErr('');
    try {
      const { data } = await api.put('/api/calendar/settings', patch);
      setS(data);
      if ('holiday_region' in patch) clearHolidayCache();
    } catch (e) {
      setErr(formatError(e));
    } finally {
      setBusy('');
    }
  };

  const make = async () => {
    if (s?.feed?.active && !window.confirm(t('w3d_cal_regen_ask'))) return;
    setBusy('make');
    setErr('');
    setCopied(false);
    try {
      const { data } = await api.post('/api/calendar/feed');
      setUrl(data);
      setS((x) => ({ ...x, feed: data.feed }));
    } catch (e) {
      setErr(formatError(e));
    } finally {
      setBusy('');
    }
  };

  const revoke = async () => {
    if (!window.confirm(t('w3d_cal_revoke_ask'))) return;
    setBusy('revoke');
    setErr('');
    try {
      const { data } = await api.delete('/api/calendar/feed');
      setUrl(null);
      setS((x) => ({ ...x, feed: data.feed }));
    } catch (e) {
      setErr(formatError(e));
    } finally {
      setBusy('');
    }
  };

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(url.url);
      setCopied(true);
    } catch { setCopied(false); }
  };

  const feed = s?.feed;
  const when = (v) => (v ? new Date(v).toLocaleString() : '');

  return (
    <Dialog title={t('w3d_cal_title')} sub={t('w3d_cal_sub')} onClose={onClose} testid="calendar-feed" t={t} wide>
      {!s && !err && <div className="h-24 grid place-items-center"><Loader2 className="animate-spin text-ink-muted" size={20} /></div>}
      {err && (
        <div className="mb-3 flex items-start gap-2 text-[13px] text-red-warn" data-testid="calendar-feed-error">
          <AlertCircle size={16} className="mt-0.5 shrink-0" aria-hidden="true" /><span>{err}</span>
        </div>
      )}
      {s && (
        <div className="grid gap-5">
          <section className="grid gap-2">
            <h3 className="font-headings font-bold text-[15px] text-ink">{t('w3d_cal_feed_h')}</h3>
            <p className="text-[13px] text-ink-muted" data-testid="calendar-feed-state">
              {feed?.active
                ? t('w3d_cal_active', { d: when(feed.rotated_at || feed.created_at) })
                  + (feed.last_fetched_at ? ` · ${t('w3d_cal_last_fetch', { d: when(feed.last_fetched_at) })}` : '')
                : t('w3d_cal_inactive')}
            </p>
            {url && (
              <div className="grid gap-1.5 rounded-xl p-3 bg-[#fcf6ea]" data-testid="calendar-feed-url">
                <span className="text-[12.5px] text-ink">{t('w3d_cal_once')}</span>
                <div className="flex items-center gap-2">
                  <input readOnly value={url.url} className="sm-input font-mono text-[12px] flex-1 min-w-0"
                         onFocus={(e) => e.target.select()} aria-label={t('w3d_cal_url')} />
                  <button type="button" className="btn-ghost text-sm" onClick={copy} data-testid="calendar-feed-copy">
                    <Copy size={15} aria-hidden="true" />{copied ? t('w3d_cal_copied') : t('w3d_cal_copy')}
                  </button>
                </div>
                <a href={url.webcal} className="text-[12.5px] text-teal-deep underline w-fit">{t('w3d_cal_open_app')}</a>
              </div>
            )}
            <div className="flex gap-2 flex-wrap">
              <button type="button" className="btn-secondary text-sm" onClick={make} disabled={!!busy}
                      data-testid="calendar-feed-make">
                {busy === 'make' && <Loader2 size={14} className="animate-spin" aria-hidden="true" />}
                {feed?.active ? t('w3d_cal_regen') : t('w3d_cal_make')}
              </button>
              {feed?.active && (
                <button type="button" className="btn-ghost text-sm text-red-warn" onClick={revoke} disabled={!!busy}
                        data-testid="calendar-feed-revoke">
                  {t('w3d_cal_revoke')}
                </button>
              )}
            </div>
            <label className="flex items-start gap-2 text-[13px] text-ink mt-1">
              <input type="checkbox" checked={!!feed?.include_details} disabled={!!busy}
                     onChange={(e) => put({ include_details: e.target.checked }, 'details')}
                     className="mt-0.5" data-testid="calendar-feed-details" />
              <span>{t('w3d_cal_details')}<br /><span className="text-ink-muted">{t('w3d_cal_details_help')}</span></span>
            </label>
            <label className="flex items-start gap-2 text-[13px] text-ink">
              <input type="checkbox" checked={!!feed?.include_holidays} disabled={!!busy}
                     onChange={(e) => put({ include_holidays: e.target.checked }, 'holidays')}
                     className="mt-0.5" data-testid="calendar-feed-holidays" />
              <span>{t('w3d_cal_holidays')}</span>
            </label>
          </section>

          <section className="grid gap-2">
            <h3 className="font-headings font-bold text-[15px] text-ink">{t('w3d_hol_h')}</h3>
            <p className="text-[13px] text-ink-muted">{t(s.country === 'DE' ? 'w3d_hol_help_de' : 'w3d_hol_help_at')}</p>
            <select value={s.holiday_region || ''} disabled={!!busy}
                    onChange={(e) => put({ holiday_region: e.target.value || null }, 'region')}
                    className="sm-select max-w-[320px]" aria-label={t('w3d_hol_region')}
                    data-testid="calendar-holiday-region">
              <option value="">{t('w3d_hol_national')}</option>
              {s.regions.map((r) => <option key={r.key} value={r.key}>{r.name}</option>)}
            </select>
          </section>
        </div>
      )}
    </Dialog>
  );
}
