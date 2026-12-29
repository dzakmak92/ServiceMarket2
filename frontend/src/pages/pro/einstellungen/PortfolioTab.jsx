import React, { useRef, useState } from 'react';
import { AlertCircle, Loader2, Plus, Trash2 } from 'lucide-react';
import api, { apiBase } from '../../../api/client';
import { isPremiumTier } from '../../../utils/tier';

/* Not reachable today: there is no 'portfolio' section, because it posted
   photos to /api/profile/pro/portfolio, which the API does not mount. Kept
   for when there is a public profile to show the photos on.
   (Moved here from ProSettingsPage unchanged.) */
export default function PortfolioTab({ proProfile, onChange, t }) {
  const photos = proProfile?.portfolio_photos || [];
  const fileInputRef = useRef(null);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState('');
  const isPro = isPremiumTier(proProfile?.plan_tier);
  const MAX = isPro ? 30 : 10;

  const onPick = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    if (photos.length >= MAX) {
      setError(`Max ${MAX} photos`);
      return;
    }
    setUploading(true);
    setError('');
    try {
      const form = new FormData();
      form.append('file', file);
      await api.post('/api/profile/pro/portfolio', form, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      const { data: pp } = await api.get('/api/profile/pro');
      onChange(pp);
    } catch (err) {
      setError(err.response?.data?.detail || t('err_upload_failed'));
    } finally {
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = '';
    }
  };

  const onDelete = async (idx) => {
    if (!window.confirm(t('btn_delete') + '?')) return;
    try {
      await api.delete(`/api/profile/pro/portfolio/${idx}`);
      const { data: pp } = await api.get('/api/profile/pro');
      onChange(pp);
    } catch {
      /* noop */
    }
  };

  return (
    <div className="card-lg">
      <div className="flex items-center justify-between mb-4">
        <h2 className="font-headings font-bold text-ink text-lg">{t('portfolio')}</h2>
        <span className="text-xs text-ink-muted" data-testid="portfolio-count">
          {t('settings_portfolio_count').replace('{n}', photos.length)}
        </span>
      </div>

      {error && (
        <div className="flex items-center gap-2 text-red-warn bg-red-50 rounded-[14px] p-3 mb-4 text-sm">
          <AlertCircle size={14} /> {error}
        </div>
      )}

      <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-3">
        {photos.map((p, i) => {
          const isFull = (p.url || '').startsWith('http') || (p.url || '').startsWith('data:');
          const src = isFull ? p.url : `${apiBase}${p.url}`;
          return (
            <div key={p.file_id || i} className="relative group rounded-[14px] overflow-hidden border border-sm-border aspect-square bg-cream-soft">
              <img
                src={src}
                alt={p.caption || `Portfolio ${i + 1}`}
                className="w-full h-full object-cover"
                data-testid={`portfolio-photo-${i}`}
              />
              <button
                onClick={() => onDelete(i)}
                className="absolute top-1.5 right-1.5 bg-red-warn text-paper rounded-full p-1.5 opacity-0 group-hover:opacity-100 transition-opacity"
                data-testid={`portfolio-delete-${i}`}
                aria-label="delete"
              >
                <Trash2 size={12} />
              </button>
            </div>
          );
        })}

        {photos.length < MAX && (
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            disabled={uploading}
            className="aspect-square rounded-[14px] border-2 border-dashed border-sm-border flex flex-col items-center justify-center gap-2 hover:border-teal hover:bg-teal/5 transition-colors disabled:opacity-50"
            data-testid="portfolio-add-btn"
          >
            {uploading ? (
              <>
                <Loader2 size={20} className="text-teal animate-spin" />
                <span className="text-xs text-ink-muted">{t('settings_portfolio_uploading')}</span>
              </>
            ) : (
              <>
                <Plus size={20} className="text-teal" />
                <span className="text-xs text-ink font-medium">{t('settings_portfolio_add')}</span>
                <span className="text-[10px] text-ink-muted">{t('settings_portfolio_max').replace('{n}', MAX)}</span>
              </>
            )}
          </button>
        )}

        <input
          ref={fileInputRef}
          type="file"
          accept="image/jpeg,image/png,image/webp"
          className="hidden"
          onChange={onPick}
          data-testid="portfolio-file-input"
        />
      </div>
    </div>
  );
}

