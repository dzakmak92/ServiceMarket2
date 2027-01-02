import React, { useEffect, useMemo, useRef, useState } from 'react';
import { toast } from 'sonner';
import { AlertCircle, FileUp, Loader2 } from 'lucide-react';
import api, { formatError, isOffline } from '../../../api/client';
import { fmtDate, fmtEur, fmtNum } from '../../../utils/money';
import { SUNK } from '../arbeit/ui';
import { ENCODINGS } from '../../../datanorm/encoding.js';
import { inspect, readDatanorm, readText } from '../../../datanorm/read.js';
import {
  CSV_FIELDS, CSV_REQUIRED, csvToRows, guessDecimal, guessMapping, guessSeparator, parseCsv,
} from '../../../datanorm/csv.js';
import { fingerprint, sendImport } from '../../../datanorm/batches.js';

/* One import, in three steps: choose the files; read them here in the browser
   and show what is in them; send the articles in pieces. A stopped or broken
   import goes on when the same files are chosen again. */

const ENC_LABEL = { cp850: 'DOS 850', cp437: 'DOS 437', 'iso-8859-1': 'ISO-8859-1 / Windows', 'utf-8': 'UTF-8' };
const KNOWN = new Set(['bad_line', 'no_number', 'no_text', 'bad_price', 'price_zero', 'price_marker', 'price_no_marker',
  'discount_unclear', 'flag_x', 'bad_flag', 'record_z', 'record_j', 'record_c', 'record_g', 'record_k', 'record_e',
  'no_header', 'b_deleted', 'price_deleted', 'text_cut', 'twice', 'refused']);
const FILE_ERRORS = new Set(['version3', 'version', 'currency', 'not_datanorm', 'archive', 'too_big', 'csv_alone', 'no_file']);

/** What was left out, by reason, most frequent first. */
export function Reasons({ t, report }) {
  return (
    <ul className="grid gap-1 mt-1.5" data-testid="cat-reasons">
      {Object.entries(report || {}).sort((a, b) => b[1] - a[1]).map(([k, n]) => (
        <li key={k} className="grid grid-cols-[56px_minmax(0,1fr)] gap-2">
          <b className="text-right tabular-nums text-ink">{fmtNum(n)}</b>
          <span>{KNOWN.has(k) ? t(`b5da_r_${k}`) : k}</span>
        </li>
      ))}
    </ul>
  );
}

function Bar({ value, label, testid }) {
  return (
    <div className="mt-3" data-testid={testid}>
      <div className="h-2.5 rounded-full overflow-hidden" style={{ background: SUNK }} role="progressbar"
           aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(value * 100)} aria-label={label}>
        <i className="block h-full bg-teal transition-[width] duration-200" style={{ width: `${Math.round(value * 100)}%` }} />
      </div>
      <p className="text-[12.5px] text-ink-muted mt-1.5" aria-live="polite">{label}</p>
    </div>
  );
}

export default function ImportPanel({ c, t, limits, others, onDone, onClose }) {
  const [files, setFiles] = useState([]);
  const [kind, setKind] = useState('');
  const [enc, setEnc] = useState('cp850');
  const [csv, setCsv] = useState(null);               // {rows, sep, map, decimal, header}
  const [mode, setMode] = useState(c.running?.mode || 'replace');
  const [data, setData] = useState(null);
  const [step, setStep] = useState('choose');         // choose | reading | ready | sending
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState('');
  const [clash, setClash] = useState(false);
  const signal = useRef({});
  const run = useRef(0);
  useEffect(() => () => { signal.current.stop = true; run.current += 1; }, []);

  /* Closing the tab stops the sending; the browser asks first. */
  useEffect(() => {
    if (step !== 'sending') return undefined;
    const ask = (e) => { e.preventDefault(); e.returnValue = ''; };
    window.addEventListener('beforeunload', ask);
    return () => window.removeEventListener('beforeunload', ask);
  }, [step]);

  const say = (e) => {
    if (FILE_ERRORS.has(e?.code)) return t(`b5da_err_${e.code}`, { f: e.data?.file || '', c: e.data?.currency || '' });
    const code = e?.response?.data?.code;
    if (code === 'too_many_articles') return t('b5da_err_too_many', { n: fmtNum(limits.articles) });
    if (code === 'empty') return t('b5da_err_empty');
    return e?.response || isOffline(e) ? formatError(e) : t('b5da_err_read');
  };

  const readCsv = async (f, encoding, keep) => {
    const text = await readText(f, encoding);
    const sep = keep?.sep || guessSeparator(text);
    const rows = parseCsv(text, sep);
    const map = keep?.sep && keep.map ? keep.map : guessMapping(rows[0] || []);
    setCsv({ rows, sep, map, header: keep ? keep.header : true, decimal: keep?.decimal || guessDecimal(rows.slice(1), map, sep) });
  };

  const read = async (list, what, encoding, keep) => {
    const my = run.current + 1; run.current = my;
    setError(''); setClash(false); setData(null); setProgress(0); setStep('reading');
    try {
      if (what === 'csv') await readCsv(list[0], encoding, keep);
      else {
        const d = await readDatanorm(list, encoding, (p) => { if (run.current === my) setProgress(p); });
        if (run.current === my) setData(d);
      }
      if (run.current === my) setStep('ready');
    } catch (e) {
      if (run.current === my) { setError(say(e)); setStep('choose'); }
    }
  };

  const choose = async (e) => {
    const list = [...(e.target.files || [])];
    e.target.value = '';
    if (!list.length) return;
    setFiles(list); setCsv(null); setKind(''); setError('');
    try {
      const { kind: k, encoding } = await inspect(list);
      setKind(k); setEnc(encoding);
      await read(list, k, encoding);
    } catch (err) { setError(say(err)); setStep('choose'); }
  };

  const setCsvField = (patch) => setCsv((v) => ({ ...v, ...patch }));
  const csvReady = csv && CSV_REQUIRED.every((f) => csv.map[f] !== undefined);
  const fromCsv = useMemo(
    () => (csvReady ? csvToRows(csv.rows, csv.map, { header: csv.header, decimal: csv.decimal, fileName: files[0]?.name }) : null),
    [csv, csvReady, files]);
  const result = kind === 'csv' ? fromCsv : data;
  const count = result ? result.articles.filter((a) => a.op !== 'd').length : 0;
  const deletions = result ? result.articles.length - count : 0;
  const skipped = result ? Object.values(result.report).reduce((a, b) => a + b, 0) : 0;
  const tooMany = result && mode === 'replace' && others + count > limits.articles;
  const nothing = result && (mode === 'replace' ? !result.articles.some((a) => a.op === 'u' || a.n) : !result.articles.length && !result.discounts.length && !result.renames.length);
  const replaceMostlyPrices = result && mode === 'replace' && count > 0 && result.articles.filter((a) => a.op === 'p').length > count / 2;

  const send = async (restart) => {
    signal.current = {}; setError(''); setClash(false); setStep('sending'); setProgress(0);
    try {
      const print = await fingerprint(files, { mode, enc, csv: csv && { sep: csv.sep, map: csv.map, header: csv.header, decimal: csv.decimal } });
      const done = await sendImport(api, c.id, result, {
        mode, files, print, restart, signal: signal.current, onProgress: (a, b) => setProgress(b ? a / b : 1),
      });
      if (!done) { onClose(); return; }
      toast.success(t('b5da_done', { s: c.supplier, a: fmtNum(done.added), c: fmtNum(done.changed), r: fmtNum(done.removed) }));
      onDone();
    } catch (e) {
      if (e?.response?.data?.code === 'import_running') setClash(true);
      else setError(`${say(e)}${e?.response && e.response.status < 500 ? '' : ` ${t('b5da_go_on')}`}`);
      setStep('ready');
    }
  };

  const small = 'input min-w-0 !h-10 !px-2.5 text-[13px]';
  return (
    <div className="mt-4 pt-4 grid grid-cols-[minmax(0,1fr)] gap-3" style={{ borderTop: '1px solid #e6d6b8' }} data-testid="cat-import">
      {c.running && step === 'choose' && !files.length && (
        <p className="text-[13px] leading-[18px] text-[#7a4a10]">{t('b5da_resume_hint')}{' '}
          <b>{c.running.files.map((f) => f.name).join(', ')}</b></p>
      )}
      {step !== 'sending' && (
        <label className={`grid place-items-center gap-1 text-center rounded-[14px] border-[1.5px] border-dashed border-teal/40 bg-teal/[.04] px-4 py-5 cursor-pointer
                             focus-within:ring-2 focus-within:ring-teal ${step === 'reading' ? 'pointer-events-none opacity-60' : ''}`}>
          <FileUp size={22} className="text-teal" aria-hidden="true" />
          <span className="text-[14px] font-semibold text-ink">{files.length ? files.map((f) => f.name).slice(0, 4).join(', ') + (files.length > 4 ? ` +${files.length - 4}` : '') : t('b5da_choose')}</span>
          <span className="text-[12.5px] leading-[17px] text-ink-muted">{files.length ? t('b5da_choose_other') : t('b5da_choose_hint')}</span>
          <input type="file" multiple className="sr-only" onChange={choose} data-testid="cat-files" />
        </label>
      )}
      {error && (
        <p role="alert" className="flex items-start gap-2 text-[13px] leading-[18px] text-red-warn" data-testid="cat-import-error">
          <AlertCircle size={15} className="mt-0.5 shrink-0" />{error}
        </p>
      )}
      {step === 'reading' && <Bar value={progress} label={t('b5da_reading', { p: Math.round(progress * 100) })} testid="cat-reading" />}

      {step === 'ready' && kind && (
        <>
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="grid gap-1 min-w-0 text-[12.5px] font-semibold text-ink-muted">
              {t('b5da_encoding')}
              <select className={small} value={enc} data-testid="cat-encoding"
                      onChange={(e) => { setEnc(e.target.value); read(files, kind, e.target.value, csv); }}>
                {ENCODINGS.map((x) => <option key={x} value={x}>{ENC_LABEL[x]}</option>)}
              </select>
            </label>
            {csv && (
              <label className="grid gap-1 min-w-0 text-[12.5px] font-semibold text-ink-muted">
                {t('b5da_csv_sep')}
                <select className={small} value={csv.sep} data-testid="cat-csv-sep"
                        onChange={(e) => read(files, 'csv', enc, { sep: e.target.value, header: csv.header, map: null })}>
                  <option value=";">{t('b5da_sep_semi')}</option><option value=",">{t('b5da_sep_comma')}</option>
                  <option value={'\t'}>{t('b5da_sep_tab')}</option><option value="|">|</option>
                </select>
              </label>
            )}
          </div>
          {csv && (
            <fieldset className="min-w-0 grid gap-2.5 rounded-[12px] border border-sm-border p-3" data-testid="cat-csv">
              <legend className="px-1 text-[12.5px] font-semibold text-ink-muted">{t('b5da_csv_columns')}</legend>
              <div className="grid gap-2.5 grid-cols-1 min-[420px]:grid-cols-2 sm:grid-cols-3">
                {CSV_FIELDS.map((f) => (
                  <label key={f} className="grid gap-1 text-[12px] font-semibold text-ink-muted min-w-0">
                    <span>{t(`b5da_f_${f}`)}{CSV_REQUIRED.includes(f) ? ' *' : ''}</span>
                    <select className={small} value={csv.map[f] ?? ''} data-testid={`cat-csv-${f}`}
                            onChange={(e) => setCsvField({ map: { ...csv.map, [f]: e.target.value === '' ? undefined : Number(e.target.value) } })}>
                      <option value="">{t('b5da_csv_none')}</option>
                      {(csv.rows[0] || []).map((h, i) => (
                        <option key={i} value={i}>{csv.header && h.trim() ? h : t('b5da_csv_col', { n: i + 1 })}</option>
                      ))}
                    </select>
                  </label>
                ))}
                <label className="grid gap-1 text-[12px] font-semibold text-ink-muted">
                  {t('b5da_csv_decimal')}
                  <select className={small} value={csv.decimal} onChange={(e) => setCsvField({ decimal: e.target.value })} data-testid="cat-csv-decimal">
                    <option value=",">1.234,56</option><option value=".">1,234.56</option>
                  </select>
                </label>
              </div>
              <label className="flex items-center gap-2 text-[13px] text-ink min-h-[36px]">
                <input type="checkbox" className="w-4 h-4" checked={csv.header} onChange={(e) => setCsvField({ header: e.target.checked })} />
                {t('b5da_csv_header')}
              </label>
              {!csvReady && <p className="text-[12.5px] text-red-warn">{t('b5da_csv_need')}</p>}
            </fieldset>
          )}
          {result && (
            <div className="rounded-[12px] px-3.5 py-3 text-[13px] leading-[19px]" style={{ background: SUNK }} data-testid="cat-preview">
              <p className="font-semibold text-ink">
                {t('b5da_found', { n: fmtNum(count) })}
                {result.discounts.length > 0 && ` · ${t('b5da_found_groups', { n: fmtNum(result.discounts.length) })}`}
                {deletions > 0 && ` · ${t('b5da_found_deleted', { n: fmtNum(deletions) })}`}
              </p>
              <p className="text-ink-muted">
                {[result.version && `DATANORM ${result.version}`, result.kind === 'csv' && 'CSV',
                  result.date && t('b5da_price_date', { d: fmtDate(result.date) })].filter(Boolean).join(' · ')}
              </p>
              <ul className="mt-2 flex flex-col gap-1 text-ink" data-testid="cat-samples">
                {result.articles.filter((a) => a.n).slice(0, 3).map((a) => (
                  <li key={a.no} className="flex items-baseline gap-2">
                    {/* The price is what is checked here: only the name may be cut. */}
                    <span className="min-w-0 flex-1 truncate"><span className="text-ink-muted tabular-nums">{a.no}</span> {a.n}</span>
                    {(a.np ?? a.lp) !== undefined && (
                      <span className="shrink-0 text-right tabular-nums" data-testid="cat-sample-price">
                        <b className="font-semibold">{fmtEur(a.np ?? a.lp)}</b>
                        {`${a.pu > 1 ? ` / ${fmtNum(a.pu)}` : ''} ${t(a.np !== undefined ? 'b5da_net' : 'b5da_list')}`}
                      </span>
                    )}
                  </li>
                ))}
              </ul>
              {skipped > 0 && (
                <details className="mt-2 text-ink-muted" data-testid="cat-skipped">
                  <summary className="cursor-pointer font-semibold min-h-[28px] text-ink">{t('b5da_notes_n', { n: fmtNum(skipped) })}</summary>
                  <Reasons t={t} report={result.report} />
                  {result.problems.length > 0 && (
                    <div className="mt-2 max-h-[180px] overflow-auto rounded-lg bg-paper p-2 text-[12px] font-mono">
                      {result.problems.map((p, i) => <p key={i} className="whitespace-nowrap">{p.file}:{p.line} {p.text}</p>)}
                    </div>
                  )}
                </details>
              )}
            </div>
          )}
          {result && c.article_count > 0 && (
            <div className="grid gap-2" role="radiogroup" aria-label={t('b5da_mode')}>
              {['replace', 'update'].map((m) => (
                <label key={m} className={`flex items-start gap-2.5 rounded-[12px] border px-3 py-2.5 cursor-pointer ${mode === m ? 'border-teal bg-teal/[.05]' : 'border-sm-border'}`}>
                  <input type="radio" name={`mode-${c.id}`} className="mt-1" checked={mode === m} onChange={() => setMode(m)} data-testid={`cat-mode-${m}`} />
                  <span className="min-w-0">
                    <b className="block text-[13.5px] text-ink">{t(`b5da_mode_${m}`)}</b>
                    <small className="block text-[12.5px] leading-[17px] text-ink-muted">{t(`b5da_mode_${m}_hint`)}</small>
                  </span>
                </label>
              ))}
            </div>
          )}
          {replaceMostlyPrices && c.article_count > 0 && <p className="text-[13px] leading-[18px] text-amber-text">{t('b5da_prices_only')}</p>}
          {tooMany && <p role="alert" className="text-[13px] text-red-warn">{t('b5da_err_too_many', { n: fmtNum(limits.articles) })}</p>}
          {nothing && <p role="alert" className="text-[13px] text-red-warn">{t('b5da_nothing')}</p>}
          {clash && (
            <div role="alert" className="rounded-[12px] bg-[#fbebcb] text-[#7a4a10] px-3 py-2.5 text-[13px] leading-[18px]" data-testid="cat-clash">
              <p>{t('b5da_clash')}</p>
              <button type="button" className="underline font-semibold min-h-[36px]" onClick={() => send(true)} data-testid="cat-restart">{t('b5da_restart')}</button>
            </div>
          )}
          <div className="flex flex-wrap gap-2">
            <button type="button" className="btn-primary" disabled={!result || tooMany || nothing || (!result.articles.length && !result.discounts.length)}
                    onClick={() => send(false)} data-testid="cat-send">
              <FileUp size={16} />{t(c.running ? 'b5da_send_or_resume' : 'b5da_send')}
            </button>
            <button type="button" className="btn-ghost" onClick={onClose}>{t('cancel')}</button>
          </div>
        </>
      )}
      {step === 'sending' && (
        <>
          <Bar value={progress} label={t('b5da_sending', { p: Math.round(progress * 100) })} testid="cat-sending" />
          <p className="flex items-center gap-2 text-[12.5px] text-ink-muted"><Loader2 size={14} className="animate-spin" />{t('b5da_sending_hint')}</p>
          <div><button type="button" className="btn-ghost" onClick={() => { signal.current.stop = true; }} data-testid="cat-stop">{t('b5da_stop')}</button></div>
        </>
      )}
      {step === 'choose' && !files.length && (
        <div><button type="button" className="btn-ghost" onClick={onClose}>{t('cancel')}</button></div>
      )}
    </div>
  );
}
