import React, { useState } from 'react';
import { Check, Copy, MessageCircle } from 'lucide-react';
import { waLink } from '../../utils/phone';

/** "Kopieren" and "WhatsApp" for a prepared message. The business sends it
    itself from its own phone. `onCopy` / `onWhatsapp` are told afterwards
    (to log it); copying that the browser refuses is said, not logged. */
export default function MessageShare({ text, phone, country, t, onCopy, onWhatsapp, disabled }) {
  const [state, setState] = useState('');
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setState('copied');
      setTimeout(() => setState((s) => (s === 'copied' ? '' : s)), 2000);
    } catch {
      setState('failed');
      return;
    }
    onCopy?.();
  };
  const cls = 'btn-secondary h-11 px-4 text-[14px] inline-flex items-center justify-center gap-1.5';
  const off = disabled || !String(text || '').trim();
  return (
    <div className="grid gap-1.5">
      <div className="flex flex-wrap gap-2">
        <button type="button" className={cls} onClick={copy} disabled={off} data-testid="share-copy">
          {state === 'copied' ? <Check size={15} aria-hidden="true" /> : <Copy size={15} aria-hidden="true" />}
          {t(state === 'copied' ? 'b5jo_copied' : 'b5jo_copy')}
        </button>
        {off ? <button type="button" className={cls} disabled><MessageCircle size={15} aria-hidden="true" />WhatsApp</button> : (
          <a className={cls} href={waLink(phone, country, text)} target="_blank" rel="noopener noreferrer"
             onClick={() => onWhatsapp?.()} data-testid="share-whatsapp">
            <MessageCircle size={15} aria-hidden="true" />WhatsApp
          </a>
        )}
      </div>
      {!phone && <p className="text-[12.5px] text-ink-muted">{t('b5jo_wa_pick')}</p>}
      {state === 'failed' && <p role="alert" className="text-[12.5px] text-red-text">{t('b5jo_copy_failed')}</p>}
    </div>
  );
}
