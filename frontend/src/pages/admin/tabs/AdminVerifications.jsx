import React, { useState, useEffect } from 'react';
import api, { apiBase } from '../../../api/client';
import { useLang } from '../../../contexts/LangContext';
import useEscapeKey from '../../../hooks/useEscapeKey';
import {
  Eye, CheckCircle2, XCircle, Loader2, ExternalLink, FileText,
  Mail, Phone, MapPin, AlertCircle,
} from 'lucide-react';

const DocBlock = ({ label, status, url, onApprove, onReject, busy, t, allowMissing = false, onMissing }) => (
  <div className="rounded-[12px] border border-[color:var(--d-line)] p-4 bg-paper space-y-3">
    <div className="flex items-center justify-between">
      <div className="flex items-center gap-2">
        <FileText size={14} className="text-ink-soft" />
        <p className="text-sm font-semibold text-ink">{label}</p>
      </div>
      <span className={`status-pill ${
        status === 'verified' ? 'status-done'
        : status === 'rejected' ? 'status-cancelled'
        : status === 'missing' ? 'status-pending'
        : 'status-pending'
      }`}>
        {t(`verif_status_${status || 'pending'}`)}
      </span>
    </div>
    {url ? (
      <a
        href={/^https?:/.test(url) ? url : `${apiBase}${url}`}
        target="_blank"
        rel="noopener noreferrer"
        className="inline-flex items-center gap-1.5 text-xs text-teal underline hover:text-teal-deep"
      >
        <ExternalLink size={11} /> {t('verif_open_doc')}
      </a>
    ) : (
      <p className="text-xs text-ink-muted italic">{t('verif_no_doc')}</p>
    )}
    <div className="flex items-center gap-2 flex-wrap">
      <button
        onClick={onApprove}
        disabled={busy || !url}
        className="admin-btn admin-btn-primary admin-btn-sm"
      >
        {busy ? <Loader2 size={12} className="animate-spin" /> : <CheckCircle2 size={12} />}
        {t('verif_btn_approve')}
      </button>
      <button
        onClick={onReject}
        disabled={busy}
        className="admin-btn admin-btn-danger admin-btn-sm"
      >
        <XCircle size={12} /> {t('verif_btn_reject')}
      </button>
      {allowMissing && (
        <button
          onClick={onMissing}
          disabled={busy}
          className="admin-btn admin-btn-ghost admin-btn-sm"
        >
          {t('verif_btn_mark_missing')}
        </button>
      )}
    </div>
  </div>
);

export default function AdminVerifications({ flash, embedded, onCount }) {
  const { t } = useLang();
  const [pros, setPros] = useState([]);
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState(false);
  const [openId, setOpenId] = useState(null);
  useEscapeKey(!!openId, () => setOpenId(null));
  const [busy, setBusy] = useState(null);

  const fetchData = async () => {
    setLoading(true);
    try {
      const { data } = await api.get('/api/admin/verifications');
      setPros(data.pros || []);
      setFailed(false);
      onCount?.((data.pros || []).length);
    } catch {
      setFailed(true);
      onCount?.(0);
    } finally { setLoading(false); }
  };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { fetchData(); }, []);

  const update = async (proId, body) => {
    setBusy(proId);
    try {
      await api.patch(`/api/admin/pros/${proId}/verify`, body);
      flash(t('verif_updated_msg'));
      await fetchData();
    } catch {
      flash(t('error_generic'));
    } finally { setBusy(null); }
  };

  const detail = pros.find((p) => p.id === openId);
  const st = (p, k) => p[`${k}_status`] || (p[`${k}_url`] ? 'pending' : 'missing');

  if (loading) return <div className="loadbox" role="status"><Loader2 size={16} className="animate-spin" /></div>;
  if (failed) return <p className="errbox">{t('rsa_docs_error')}</p>;

  /* One row per business with a document to check, in the waiting card of
     Gewerke & Freigaben (design 24c). "Prüfen" opens the documents. */
  const rows = pros.map((p) => (
    <div key={p.id} className="q-item" data-testid={`verif-row-${p.id}`}>
      <span className="ico-box doc"><FileText size={16} /></span>
      <div className="min-w-0">
        <b className="truncate">{p.business_name || p.user_name}{p.business_name && p.user_name ? ` · ${p.user_name}` : ''}</b>
        <div className="meta">
          {t('rsa_docs_check')}: {t('rsa_doc_licence')} {t(`verif_status_${st(p, 'licence')}`).toLowerCase()}
          {' · '}{t('rsa_doc_insurance')} {t(`verif_status_${st(p, 'insurance')}`).toLowerCase()}
          {' · '}{t('rsa_doc_meister')} {t(`verif_status_${st(p, 'meister')}`).toLowerCase()}
          {p.user_country ? ` · ${p.user_country}` : ''}
        </div>
      </div>
      <div className="qa">
        <button type="button" className="btn secondary" onClick={() => setOpenId(p.id)} data-testid={`verif-view-${p.id}`}>
          <Eye size={14} /> {t('rsa_check')}
        </button>
      </div>
    </div>
  ));

  return (
    <div data-testid="verifications-panel">
      {!embedded && <h2 className="font-headings font-bold text-ink text-xl mb-4">{t('admin_pro_verifications')}</h2>}
      {!embedded && pros.length === 0 && <p className="text-center text-ink-muted py-8">{t('admin_no_pending_v')}</p>}
      {rows}

      {detail && (
        <div
          className="fixed inset-0 bg-black/40 z-50 flex items-center justify-center p-4"
          onClick={() => setOpenId(null)}
          data-testid="verif-modal"
        >
          <div
            className="dlg w-full max-w-2xl max-h-[90vh] overflow-y-auto bg-paper rounded-[16px]"
            role="dialog" aria-modal="true" aria-label={detail.business_name || detail.user_name}
            onClick={(e) => e.stopPropagation()}
          >
            <div className="acard-h">
              <div className="min-w-0">
                <h3>{detail.business_name || t('verif_no_business')}</h3>
                <p className="meta">{detail.user_name}</p>
              </div>
              <button onClick={() => setOpenId(null)} className="btn secondary sm" data-testid="verif-close">
                {t('btn_close')}
              </button>
            </div>

            <div className="p-5 space-y-4">
              {/* Contact info */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-2 text-sm">
                <p className="flex items-center gap-2 text-ink-soft min-w-0 break-all"><Mail size={12} className="shrink-0" /> {detail.user_email}</p>
                <p className="flex items-center gap-2 text-ink-soft"><Phone size={12} /> {detail.user_phone || '—'}</p>
                <p className="flex items-center gap-2 text-ink-soft"><MapPin size={12} /> {detail.user_country || '—'}</p>
                <a
                  href={`/pros/${detail.id}`}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1.5 text-teal text-xs underline"
                >
                  <ExternalLink size={11} /> {t('verif_open_public_profile')}
                </a>
              </div>

              {/* Licence */}
              <DocBlock
                t={t}
                label={t('verif_licence_label')}
                status={st(detail, 'licence')}
                url={detail.licence_url}
                busy={busy === detail.id}
                onApprove={() => update(detail.id, { licence_status: 'verified' })}
                onReject={() => update(detail.id, { licence_status: 'rejected' })}
              />

              {/* Insurance (optional) */}
              <DocBlock
                t={t}
                label={t('verif_insurance_label')}
                status={st(detail, 'insurance')}
                url={detail.insurance_url}
                busy={busy === detail.id}
                onApprove={() => update(detail.id, { insurance_status: 'verified' })}
                onReject={() => update(detail.id, { insurance_status: 'rejected' })}
                allowMissing
                onMissing={() => update(detail.id, { insurance_status: 'missing' })}
              />

              {/* Meisterbrief (optional) */}
              <DocBlock
                t={t}
                label={t('onboarding_meister_label')}
                status={st(detail, 'meister')}
                url={detail.meister_url}
                busy={busy === detail.id}
                onApprove={() => update(detail.id, { meister_status: 'verified' })}
                onReject={() => update(detail.id, { meister_status: 'rejected' })}
              />

              {!detail.licence_url && !detail.insurance_url && !detail.meister_url && (
                <p className="flex items-center gap-2 text-xs text-amber-deep italic">
                  <AlertCircle size={12} /> {t('verif_no_docs_uploaded')}
                </p>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
