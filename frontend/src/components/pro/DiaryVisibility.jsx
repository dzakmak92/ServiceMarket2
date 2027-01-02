import React, { useState } from 'react';
import { Eye, EyeOff, Loader2 } from 'lucide-react';
import api, { formatError } from '../../api/client';

/**
 * Whether the customer sees a diary entry on their page (/p/:token).
 *
 * Every entry used to be published there, the pro's private notes and the
 * sub-contractors' included, and neither screen said so. An entry is now
 * internal unless the pro publishes it (migration 077), and each one says
 * which it is. Clicking the label switches it.
 */
export function DiaryVisibilityToggle({ jobId, entry, t, onChanged }) {
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');
  const visible = !!entry.customer_visible;

  const toggle = async () => {
    setBusy(true);
    setErr('');
    try {
      const { data } = await api.patch(`/api/jobs/${jobId}/diary/${entry.id}`,
        { customer_visible: !visible });
      onChanged?.(data);
    } catch (e) {
      setErr(formatError(e));
    } finally { setBusy(false); }
  };

  return (
    <span className="inline-flex items-center gap-1.5">
      <button
        type="button"
        onClick={toggle}
        disabled={busy}
        aria-pressed={visible}
        title={visible ? t('diary_vis_hide_hint') : t('diary_vis_show_hint')}
        data-testid={`diary-visibility-${entry.id}`}
        className={`tap-44 inline-flex items-center gap-1 rounded-full px-2 py-[2px] text-[12px] font-bold
                    border disabled:opacity-60
                    ${visible
                      ? 'bg-teal/10 text-teal-deep border-teal/30'
                      : 'bg-cream-soft text-ink-muted border-sm-border'}`}
      >
        {busy ? <Loader2 size={10} className="animate-spin" />
          : visible ? <Eye size={10} /> : <EyeOff size={10} />}
        {visible ? t('diary_vis_customer') : t('diary_vis_internal')}
      </button>
      {err && <span className="text-[12px] text-red-text" role="alert">{err}</span>}
    </span>
  );
}

/** The choice in the form for a new entry. Unticked by default. */
export function DiaryVisibilityCheckbox({ checked, onChange, t, testid = 'diary-visible-check' }) {
  return (
    <label className="flex items-start gap-2 text-[12px] text-ink-soft cursor-pointer select-none">
      <input
        type="checkbox"
        checked={checked}
        onChange={(e) => onChange(e.target.checked)}
        className="mt-[2px]"
        data-testid={testid}
      />
      <span>
        <b className="text-ink">{t('diary_vis_check')}</b>
        <span className="block text-ink-muted">
          {checked ? t('diary_vis_check_on') : t('diary_vis_check_off')}
        </span>
      </span>
    </label>
  );
}
