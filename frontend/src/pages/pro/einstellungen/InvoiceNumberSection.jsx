import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Loader2 } from 'lucide-react';
import api from '../../../api/client';
import LoadError from '../../../components/LoadError';
import useBusy from '../../../hooks/useBusy';
import useUnsavedGuard from '../../../hooks/useUnsavedGuard';
import { showError } from '../../../utils/showError';
import { SetBox, Field, FormGrid } from './ui';

/* Rechnungsnummern (W3-DATA): the prefix, yearly or running counter and the
   width of NEW invoice numbers. The database still draws the number when an
   invoice is issued (gap-free, unique); issued invoices keep theirs. Every
   change shows the next number from the server's own formatter
   (GET …/invoice-number/preview), and is saved with its own button. */
export default function InvoiceNumberSection({ t }) {
  const [state, setState] = useState(null);
  const [form, setForm] = useState(null);
  const [preview, setPreview] = useState(null);
  const [saving, once] = useBusy();
  const [failed, setFailed] = useState(null);
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');
  const seq = useRef(0);

  const load = useCallback(() => {
    setFailed(null);
    api.get('/api/profile/pro/invoice-number')
      .then(({ data }) => { setState(data); setForm({ prefix: data.prefix, yearly: data.yearly, digits: data.digits }); setPreview(data); })
      .catch(setFailed);
  }, []);
  useEffect(() => { load(); }, [load]);

  useEffect(() => {
    if (!form) return undefined;
    const my = ++seq.current;
    const id = setTimeout(() => {
      api.get('/api/profile/pro/invoice-number/preview', { params: form })
        .then(({ data }) => { if (my === seq.current) setPreview(data); })
        .catch(() => {});
    }, 250);
    return () => clearTimeout(id);
  }, [form]);

  const dirty = !!form && !!state && (form.prefix !== state.saved.prefix || form.yearly !== state.saved.yearly
    || Number(form.digits) !== state.saved.digits);
  useUnsavedGuard(dirty);

  if (!form) {
    return (
      <SetBox title={t('w3d_num_title')} testid="invoice-number-section">
        {failed ? <LoadError compact error={failed} onRetry={load} /> : <div className="h-16" aria-hidden="true" />}
      </SetBox>
    );
  }

  const set = (k, v) => { setMsg(''); setErr(''); setForm((f) => ({ ...f, [k]: v })); };

  const save = () => once(async () => {
    setErr('');
    try {
      const { data } = await api.put('/api/profile/pro/invoice-number', { ...form, digits: Number(form.digits) });
      setState(data);
      setPreview(data);
      setMsg(t('w3d_num_saved', { next: data.next }));
    } catch (e) {
      setErr(showError(e));
    }
  });

  return (
    <SetBox title={t('w3d_num_title')} testid="invoice-number-section">
      <p className="text-[13px] leading-[18px] text-ink-muted -mt-1 mb-3">{t('w3d_num_help')}</p>
      <FormGrid>
        <Field label={t('w3d_num_prefix')} htmlFor="w3d-num-prefix">
          <input id="w3d-num-prefix" value={form.prefix} maxLength={12}
                 onChange={(e) => set('prefix', e.target.value.replace(/\s/g, ''))}
                 className="sm-input font-mono text-sm" placeholder="RG-" data-testid="invoice-number-prefix" />
        </Field>
        <Field label={t('w3d_num_counter')} htmlFor="w3d-num-yearly">
          <select id="w3d-num-yearly" value={form.yearly ? 'y' : 'n'} onChange={(e) => set('yearly', e.target.value === 'y')}
                  className="sm-select" data-testid="invoice-number-yearly">
            <option value="y">{t('w3d_num_yearly')}</option>
            <option value="n">{t('w3d_num_running')}</option>
          </select>
        </Field>
        <Field label={t('w3d_num_digits')} htmlFor="w3d-num-digits">
          <select id="w3d-num-digits" value={form.digits} onChange={(e) => set('digits', Number(e.target.value))}
                  className="sm-select" data-testid="invoice-number-digits">
            {[3, 4, 5, 6, 7, 8].map((d) => <option key={d} value={d}>{d}</option>)}
          </select>
        </Field>
      </FormGrid>
      <div className="mt-3 rounded-xl px-3 py-2 bg-[#fcf6ea] text-[13px] text-ink grid gap-0.5" data-testid="invoice-number-preview">
        {preview?.problem ? (
          <span className="text-red-warn">{preview.problem}</span>
        ) : (
          <span>{t('w3d_num_next')} <b className="font-mono">{preview?.next || '…'}</b>
            {preview?.taken && <span className="text-red-warn"> · {t('w3d_num_taken')}</span>}
          </span>
        )}
        {state?.last_issued && (
          <span className="text-ink-muted">{t('w3d_num_last', { n: state.last_issued.number })}</span>
        )}
        <span className="text-ink-muted">{t('w3d_num_rule')}</span>
      </div>
      {err && <p className="mt-2 text-[13px] text-red-warn" data-testid="invoice-number-error">{err}</p>}
      {msg && <p className="mt-2 text-[13px] text-teal-deep" data-testid="invoice-number-saved">{msg}</p>}
      <div className="mt-3 flex justify-end">
        <button type="button" onClick={save} disabled={!dirty || saving || !!preview?.problem || preview?.taken}
                className="btn-secondary text-sm disabled:opacity-50" data-testid="invoice-number-save">
          {saving && <Loader2 size={14} className="animate-spin" aria-hidden="true" />}
          {t('w3d_num_save')}
        </button>
      </div>
    </SetBox>
  );
}
