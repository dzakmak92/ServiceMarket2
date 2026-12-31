import React from 'react';
import { showCashNotice } from '../../utils/cashNotice';
import { useProCountry } from './CustomerTaxFields';

/** "ServiceMarket is not a Registrierkasse." Information only: it never
 *  disables or changes anything next to it. */
export default function CashRegisterNotice({ method, t }) {
  const country = useProCountry();
  if (!showCashNotice(country, method)) return null;
  return (
    <p className="text-[12px] leading-[17px] text-ink-soft rounded-[10px] bg-cream-soft px-3 py-2 mt-2"
       role="note" data-testid="cash-register-notice">
      {t('b4t_cash')}
    </p>
  );
}
