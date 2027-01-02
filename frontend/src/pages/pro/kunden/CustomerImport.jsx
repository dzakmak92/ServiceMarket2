import React, { useCallback, useEffect, useRef, useState } from 'react';
import { AlertCircle, CheckCircle2, FileUp, Loader2 } from 'lucide-react';
import api, { formatError } from '../../../api/client';
import { showError } from '../../../utils/showError';
import { Btn, LINE } from '../arbeit/ui';
import { Dialog } from './ui';
import {
  FIELD_ORDER, REASON_KEY, attentionRows, fileProblem, hasName, rowActionsFor, setColumn, weakMatchNote, willWrite,
} from './importLogic';

/* Kunden importieren (W3-DATA). Three steps in one dialog:
     1. pick a CSV file (the browser refuses one over 2 MB before upload);
     2. the server reads it and suggests which column is which; the pro
        changes the mapping, chooses what happens to customers that already
        exist (skip or fill in their empty fields), and sees the dry run:
        how many are new, duplicates, refused, with the reasons per row;
     3. "Importieren" sends the same file with the mapping, and everything
        is written in one transaction.
   Nothing is kept on the server between the steps. */

const SAMPLE_SHOWN = 5;

export default function CustomerImport({ t, onClose, onDone }) {
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState(null);
  const [mapping, setMapping] = useState([]);
  const [onDup, setOnDup] = useState('skip');
  const [choices, setChoices] = useState({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [result, setResult] = useState(null);
  const seq = useRef(0);
  const writing = useRef(false);

  const form = useCallback((map, dup, actions) => {
    const fd = new FormData();
    fd.append('file', file);
    if (map) fd.append('mapping', JSON.stringify(map));
    fd.append('on_duplicate', dup);
    if (actions && Object.keys(actions).length) fd.append('row_actions', JSON.stringify(actions));
    return fd;
  }, [file]);

  const runPreview = useCallback(async (map, dup, ch) => {
    if (!file) return;
    const my = ++seq.current;
    setBusy(true);
    setError('');
    try {
      const actions = rowActionsFor(ch);
      const { data } = await api.post('/api/customers/import/preview', form(map, dup, actions));
      if (my !== seq.current) return;
      setPreview(data);
      setMapping(data.mapping);
    } catch (e) {
      if (my === seq.current) setError(formatError(e));
    } finally {
      if (my === seq.current) setBusy(false);
    }
  }, [file, form]);

  // A new file: read it with the server's own suggestion.
  useEffect(() => {
    if (file) runPreview(null, onDup, {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [file]);

  const pick = (e) => {
    const f = e.target.files?.[0];
    e.target.value = '';
    const problem = fileProblem(f);
    if (problem) { setError(t(problem)); return; }
    setPreview(null);
    setChoices({});
    setResult(null);
    setFile(f);
  };

  const changeColumn = (i, field) => {
    const next = setColumn(mapping, i, field);
    setMapping(next);
    if (hasName(next)) runPreview(next, onDup, choices);
  };

  const changeDup = (v) => {
    setOnDup(v);
    setChoices({});
    runPreview(mapping, v, {});
  };

  const changeRow = (row, v) => {
    const next = { ...choices, [row]: v };
    setChoices(next);
    runPreview(mapping, onDup, next);
  };

  const doImport = async () => {
    if (writing.current) return;          // a second tap must not import twice
    writing.current = true;
    setBusy(true);
    setError('');
    try {
      const actions = rowActionsFor(choices);
      const { data } = await api.post('/api/customers/import', form(mapping, onDup, actions));
      setResult(data);
      if (onDone) onDone(data);
    } catch (e) {
      setError(showError(e));
    } finally {
      writing.current = false;
      setBusy(false);
    }
  };

  const s = preview?.summary;
  const rows = attentionRows(preview?.rows, choices);
  const sep = preview ? t(`w3d_imp_sep_${preview.separator}`) : '';

  return (
    <Dialog title={t('w3d_imp_title')} sub={t('w3d_imp_sub')} onClose={onClose} testid="customer-import" t={t} wide dirty={!!file && !result}>
      {(close) => (<>
      {result ? (
        <div className="grid gap-3" data-testid="customer-import-done">
          <p className="flex items-start gap-2 text-[14px] text-ink">
            <CheckCircle2 size={18} className="text-teal shrink-0 mt-0.5" aria-hidden="true" />
            <span>{t('w3d_imp_done', { c: result.created, m: result.merged, s: result.skipped + (result.unchanged || 0), i: result.invalid })}</span>
          </p>
          <div className="flex justify-end"><Btn type="button" primary onClick={onClose}>{t('w3d_close')}</Btn></div>
        </div>
      ) : (
        <div className="grid gap-4">
          <div className="grid gap-1.5">
            <label className="btn-ghost text-sm cursor-pointer w-fit" data-testid="customer-import-pick">
              <FileUp size={16} aria-hidden="true" />
              {file ? t('w3d_imp_other_file') : t('w3d_imp_choose')}
              <input type="file" accept=".csv,text/csv,text/plain" className="hidden" onChange={pick}
                     data-testid="customer-import-file" />
            </label>
            <p className="text-[12.5px] leading-[17px] text-ink-muted">
              {file ? `${file.name} · ${t('w3d_imp_read', { enc: preview?.encoding || '…', sep })}` : t('w3d_imp_help')}
            </p>
          </div>

          {error && (
            <div className="flex items-start gap-2 text-[13px] text-red-warn" data-testid="customer-import-error">
              <AlertCircle size={16} className="mt-0.5 shrink-0" aria-hidden="true" /><span>{error}</span>
            </div>
          )}

          {preview && (
            <>
              <div className="overflow-x-auto rounded-xl" style={{ border: `1px solid ${LINE}` }}>
                <table className="min-w-full text-[12.5px]" data-testid="customer-import-mapping">
                  <thead>
                    <tr className="text-left text-ink-muted">
                      {preview.headers.map((h, i) => (
                        <th key={`h${i}`} className="px-2 py-1.5 font-semibold align-bottom min-w-[130px]">
                          <span className="block truncate mb-1" title={h}>{h || t('w3d_imp_no_header')}</span>
                          <select value={mapping[i] || ''} onChange={(e) => changeColumn(i, e.target.value)}
                                  aria-label={t('w3d_imp_map_label', { h: h || i + 1 })}
                                  className="sm-select h-11 text-[12.5px] w-full" data-testid={`customer-import-map-${i}`}>
                            <option value="">{t('w3d_imp_ignore')}</option>
                            {FIELD_ORDER.map((f) => <option key={f} value={f}>{t(`w3d_imp_f_${f}`)}</option>)}
                          </select>
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {preview.sample.slice(0, SAMPLE_SHOWN).map((r, ri) => (
                      <tr key={`r${ri}`} style={{ borderTop: `1px solid ${LINE}` }}>
                        {preview.headers.map((_, i) => (
                          <td key={`c${i}`} className={`px-2 py-1 truncate max-w-[180px] ${mapping[i] ? 'text-ink' : 'text-ink-muted line-through'}`}>
                            {r[i] || ''}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {!hasName(mapping) && <p className="text-[13px] text-red-warn">{t('w3d_imp_need_name')}</p>}

              <fieldset className="grid gap-1.5" data-testid="customer-import-dup">
                <legend className="text-[12.5px] font-semibold text-ink-muted mb-1">{t('w3d_imp_dup_title')}</legend>
                {['skip', 'merge'].map((v) => (
                  <label key={v} className="flex items-start gap-2 max-lg:py-2 text-[13px] text-ink">
                    <input type="radio" name="w3d-dup" value={v} checked={onDup === v} onChange={() => changeDup(v)}
                           className="mt-0.5" data-testid={`customer-import-dup-${v}`} />
                    <span>{t(`w3d_imp_dup_${v}`)}</span>
                  </label>
                ))}
              </fieldset>

              {s && (
                <div className="rounded-xl p-3 text-[13px] text-ink grid gap-1 bg-[#fcf6ea]" data-testid="customer-import-summary">
                  <b>{t('w3d_imp_summary', { n: s.rows })}</b>
                  <span>{t('w3d_imp_sum_line', { c: s.create, m: s.merge, s: s.skip, i: s.invalid })}</span>
                  {(s.duplicates > 0 || s.file_duplicates > 0) && (
                    <span className="text-ink-muted">{t('w3d_imp_sum_dups', { d: s.duplicates, f: s.file_duplicates })}</span>
                  )}
                  {s.needs_choice > 0 && (
                    <span className="text-amber-text">{t('w3d_imp_sum_choice', { n: s.needs_choice })}</span>
                  )}
                </div>
              )}

              {rows.length > 0 && (
                <div className="grid gap-1.5 max-h-[260px] overflow-y-auto pr-1" data-testid="customer-import-rows">
                  {rows.map((r) => (
                    <div key={r.row} className="rounded-lg px-3 py-2 text-[12.5px] grid gap-0.5" style={{ border: `1px solid ${LINE}` }}>
                      <div className="grid gap-1.5">
                        <span className="font-semibold text-ink break-words">
                          {t('w3d_imp_row', { n: r.row })} · {r.record?.name || '–'}
                        </span>
                        {r.action !== 'invalid' && (
                          <select value={choices[r.row] || r.action} onChange={(e) => changeRow(r.row, e.target.value)}
                                  aria-label={t('w3d_imp_dup_title')}
                                  className="sm-select h-11 text-[13px]" data-testid={`customer-import-row-${r.row}`}>
                            {r.match && <option value="merge">{t('w3d_imp_act_merge')}</option>}
                            <option value="skip">{t('w3d_imp_act_skip')}</option>
                            <option value="create">{t('w3d_imp_act_create')}</option>
                          </select>
                        )}
                      </div>
                      {r.action === 'invalid' && <span className="text-red-warn">{r.errors.join(' · ')}</span>}
                      {r.match && (
                        <span className="text-ink-muted">
                          {t('w3d_imp_matches', {
                            name: r.match.company_name || r.match.name,
                            why: r.reasons.map((k) => t(REASON_KEY[k])).join(', '),
                          })}
                          {r.conflicts?.length > 0 && ` · ${t('w3d_imp_conflicts', { f: r.conflicts.map((f) => t(`w3d_imp_f_${f}`)).join(', ') })}`}
                        </span>
                      )}
                      {(() => {
                        const note = weakMatchNote(r);
                        if (!note || choices[r.row]) return null;
                        return (
                          <span className="text-amber-text" data-testid={`customer-import-weak-${r.row}`}>
                            {t(note.key, {
                              file: r.record?.name || '–',
                              name: note.name,
                              f: note.fields.map((f) => t(`w3d_imp_f_${f}`)).join(', '),
                            })}
                          </span>
                        );
                      })()}
                      {r.file_duplicate_of && <span className="text-ink-muted">{t('w3d_imp_file_dup', { n: r.file_duplicate_of })}</span>}
                      {r.warnings?.length > 0 && <span className="text-amber-text">{r.warnings.join(' · ')}</span>}
                    </div>
                  ))}
                </div>
              )}
            </>
          )}

          <div className="flex items-center justify-end gap-2 flex-wrap">
            <Btn type="button" onClick={close}>{t('cancel') || 'Abbrechen'}</Btn>
            <Btn type="button" primary onClick={doImport} data-testid="customer-import-go"
                 disabled={busy || !preview || !hasName(mapping) || willWrite(s) === 0}
                 className="disabled:opacity-50">
              {busy && <Loader2 size={16} className="animate-spin" aria-hidden="true" />}
              {t('w3d_imp_go', { n: willWrite(s) })}
            </Btn>
          </div>
        </div>
      )}
      </>)}
    </Dialog>
  );
}
