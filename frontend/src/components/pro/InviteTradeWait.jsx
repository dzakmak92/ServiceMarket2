import React, { useEffect, useState } from 'react';
import { Clock } from 'lucide-react';
import api from '../../api/client';

/* The trade that came with an invite (migration 102) waits for the admin's
   confirmation; until then the business has no catalogue and no calculator
   for it. Shown where that is felt: the empty Kalkulation screen. Renders
   nothing for every other business, and nothing when the request is not
   open. */
export default function InviteTradeWait({ t }) {
  const [pending, setPending] = useState(null);
  useEffect(() => {
    let live = true;
    api.get('/api/profile/trades')
      .then(({ data }) => { if (live) setPending(data?.pending?.source === 'invite' ? data.pending : null); })
      .catch(() => { if (live) setPending(null); });
    return () => { live = false; };
  }, []);
  if (!pending) return null;
  const added = (pending.requested_trades || []).filter((k) => !(pending.current_trades || []).includes(k));
  return (
    <div className="mt-3 rounded-[12px] px-3 py-2.5 text-left text-[13px] text-ink flex items-start gap-2"
         style={{ border: '1px solid #f0d9a8', background: '#fdf8ef' }} role="status" data-testid="invite-trade-wait">
      <Clock size={15} className="shrink-0 mt-0.5 text-[#8a5a10]" aria-hidden="true" />
      <span><b>{t('w2h_wait_title')}</b><br />
        {t('w2h_wait_text', { trades: added.map((k) => t(`trade_${k}`)).join(', ') })}</span>
    </div>
  );
}
