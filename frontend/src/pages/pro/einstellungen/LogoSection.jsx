import React, { useEffect, useState } from 'react';
import { Image as ImageIcon, Loader2, Trash2, Upload } from 'lucide-react';
import api from '../../../api/client';
import { SetBox, LINE } from './ui';

/* The logo, and only the logo. This section used to sell "White-Label" with
   a choice of three invoice templates, read from /api/invoices/templates/list
   — never mounted, so the grid was always empty — and the invoice and quote
   PDFs use neither a template nor the logo. The logo is used by the Job File
   export, so that is what the copy says until the invoice PDF carries it.
   (Moved here from ProSettingsPage, where it was WhiteLabelSection.) */
export default function LogoSection({ t, proProfile, reload, initials }) {
  const [logoUrl, setLogoUrl] = useState(proProfile?.logo_url || null);
  const [uploading, setUploading] = useState(false);

  useEffect(() => { setLogoUrl(proProfile?.logo_url || null); }, [proProfile?.logo_url]);

  const onLogoUpload = async (e) => {
    const f = e.target.files?.[0];
    if (!f) return;
    if (f.size > 1024 * 1024) { window.alert(t('settings_logo_too_large')); return; }
    setUploading(true);
    try {
      const fd = new FormData();
      fd.append('file', f);
      const { data } = await api.post('/api/profile/pro/logo', fd, { headers: { 'Content-Type': 'multipart/form-data' } });
      setLogoUrl(data.logo_url);
      if (reload) reload();
    } catch (err) {
      window.alert(err?.response?.data?.detail || t('err_upload_failed'));
    } finally {
      setUploading(false);
      e.target.value = '';
    }
  };

  const removeLogo = async () => {
    if (!window.confirm(t('settings_logo_remove_confirm'))) return;
    try {
      await api.delete('/api/profile/pro/logo');
      setLogoUrl(null);
      if (reload) reload();
    } catch (err) {
      window.alert(err?.response?.data?.detail || t('err_generic'));
    }
  };

  return (
    <SetBox title={t('ops_logo_title')} testid="white-label-section">
      <p className="text-[13px] leading-[18px] text-ink-muted -mt-1 mb-3" data-testid="logo-usage-note">{t('ops_logo_help')}</p>
      <div className="flex items-center gap-3 flex-wrap">
        <div className="w-16 h-16 rounded-xl bg-paper flex items-center justify-center overflow-hidden shrink-0"
             style={{ border: `1px solid ${logoUrl ? LINE : '#9c8866'}` }} data-testid="logo-preview">
          {logoUrl ? (
            <img src={logoUrl} alt="logo" className="max-w-full max-h-full object-contain" />
          ) : initials ? (
            <span className="font-headings font-bold text-[18px] text-ink" aria-hidden="true">{initials}</span>
          ) : (
            <ImageIcon size={24} className="text-ink-muted" />
          )}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <label className="btn-ghost text-xs cursor-pointer">
            {uploading ? <Loader2 size={14} className="animate-spin" /> : <Upload size={14} aria-hidden="true" />}
            {logoUrl ? t('settings_logo_replace') : t('settings_logo_upload')}
            <input type="file" accept="image/png,image/jpeg,image/webp" onChange={onLogoUpload} disabled={uploading} className="hidden" data-testid="logo-input" />
          </label>
          {logoUrl && (
            <button type="button" onClick={removeLogo} className="btn-ghost text-xs !text-red-warn" data-testid="logo-remove">
              <Trash2 size={14} /> {t('settings_logo_remove')}
            </button>
          )}
        </div>
        <p className="text-[12px] leading-4 text-ink-muted basis-full">{t('settings_logo_help')}</p>
      </div>
    </SetBox>
  );
}
