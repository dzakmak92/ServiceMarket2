import React, { useRef, useState } from 'react';
import { AlertCircle, FileText, Loader2, Upload } from 'lucide-react';
import api from '../../../api/client';
import { uploadFile, uploadErrorMessage } from '../../../utils/upload';
import { showError } from '../../../utils/showError';
import { Tag } from '../arbeit/ui';
import { SetBox, LINE } from './ui';

/* Gewerbeschein, Meisterbrief, Versicherung. Optional at onboarding — and
   impossible to upload there, since uploads need the profile onboarding
   creates — so this card is the one place they can be added or replaced.
   (Moved here from ProSettingsPage unchanged in behaviour.) */
const DOC_KINDS = [
  { kind: 'licence', label: 'onboarding_licence_label' },
  { kind: 'meister', label: 'onboarding_meister_label' },
  { kind: 'insurance', label: 'onboarding_insurance_label' },
];
const DOC_TONE = { verified: 'ok', pending: 'warn', rejected: 'bad', missing: 'muted' };

export default function DocumentsCard({ t, proProfile, onUpdated }) {
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const inputs = useRef({});

  const upload = async (kind, file) => {
    if (!file) return;
    if (file.type !== 'application/pdf' && !file.type.startsWith('image/')) {
      setError(t('onboarding_doc_type_error')); return;
    }
    setBusy(kind); setError('');
    try {
      const data = await uploadFile(file, { kind: 'document' });
      const r = await api.put(`/api/profile/pro/documents/${kind}`, { storage_ref: data.storage_ref });
      onUpdated(r.data);
    } catch (e) {
      setError(showError(e.response?.status === 503 ? t('settings_docs_unavailable') : uploadErrorMessage(e, t)));
    } finally {
      setBusy('');
      if (inputs.current[kind]) inputs.current[kind].value = '';
    }
  };

  if (!proProfile) return null;
  return (
    <SetBox title={t('settings_docs_title')} testid="settings-documents-card">
      <p className="text-[13px] leading-[18px] text-ink-muted -mt-1 mb-2">{t('settings_docs_hint')}</p>
      <ul>
        {DOC_KINDS.map(({ kind, label }) => {
          const status = proProfile[`${kind}_status`] || (proProfile[`${kind}_file_id`] ? 'pending' : 'missing');
          const has = !!proProfile[`${kind}_file_id`];
          return (
            <li key={kind} className="flex items-center gap-3 py-2.5 border-b last:border-b-0" style={{ borderColor: LINE }}
                data-testid={`settings-doc-${kind}`}>
              <span className="w-8 h-8 rounded-[8px] grid place-items-center shrink-0 bg-[#f7ead2] text-ink-muted" aria-hidden="true">
                <FileText size={16} />
              </span>
              <div className="flex-1 min-w-0">
                <p className="text-[14px] font-medium text-ink truncate">{t(label)}</p>
                <Tag tone={DOC_TONE[status] || 'muted'} className="sm:hidden mt-0.5">{t(`doc_status_${status}`)}</Tag>
              </div>
              <Tag tone={DOC_TONE[status] || 'muted'} className="hidden sm:inline-flex">{t(`doc_status_${status}`)}</Tag>
              <label className={`btn-ghost text-xs shrink-0 cursor-pointer ${busy ? 'opacity-60 pointer-events-none' : ''}`}>
                {busy === kind ? <Loader2 size={14} className="animate-spin" /> : <Upload size={14} aria-hidden="true" />}
                {t(has ? 'doc_replace' : 'doc_upload')}
                <input
                  type="file" accept="application/pdf,image/*" className="sr-only"
                  ref={(el) => { inputs.current[kind] = el; }}
                  onChange={(e) => upload(kind, e.target.files?.[0])}
                  data-testid={`settings-doc-${kind}-input`}
                />
              </label>
            </li>
          );
        })}
      </ul>
      {error && (
        <p className="mt-3 flex items-start gap-1.5 text-xs text-red-warn" role="alert">
          <AlertCircle size={14} className="shrink-0 mt-0.5" /> {error}
        </p>
      )}
    </SetBox>
  );
}
