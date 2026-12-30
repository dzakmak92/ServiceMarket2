import React, { useEffect, useState } from 'react';
import { CheckCircle2 } from 'lucide-react';
import api from '../../../api/client';
import { useLang } from '../../../contexts/LangContext';
import { flagLabels, dateDe } from '../../../utils/speedToLead';
import { ACard, ATag, Loading } from '../ui';

/**
 * Website-Rechner ohne Freigabe (migration 100): widgets that are switched
 * on although the business has not confirmed its address, its Gewerbeschein
 * is not verified or its prices are not confirmed. They were switched on
 * before the check existed, or the licence was rejected later; nothing
 * switches them off by itself. GET /api/admin/widget-flags (admins only).
 */
export default function AdminWidgetFlags() {
  const { t } = useLang();
  const [rows, setRows] = useState(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    api.get('/api/admin/widget-flags')
      .then((r) => setRows(r.data.flags || []))
      .catch(() => setFailed(true));
  }, []);

  return (
    <ACard title={t('w2l_adm_title')} note={rows ? t('w2l_adm_note', { n: rows.length }) : ''} testid="admin-widget-flags">
      <p className="meta mb-2">{t('w2l_adm_sub')}</p>
      {failed ? <p className="errbox">{t('rsa_load_error')}</p> : !rows ? <Loading /> : rows.length === 0 ? (
        <div className="acard-empty" data-testid="admin-widget-flags-empty">
          <CheckCircle2 className="ico" size={22} />
          <div><b>{t('w2l_adm_none')}</b></div>
        </div>
      ) : (
        <ul>
          {rows.map((r) => (
            <li key={r.pro_id} className="trow" data-testid={`admin-widget-flag-${r.pro_id}`}>
              <div className="fl">
                <b className="truncate">{r.business_name || r.user_name}</b>
                <small className="truncate">{r.business_name ? `${r.user_name} · ` : ''}{r.email}</small>
                <small className="flex items-center gap-1.5 flex-wrap mt-1">
                  <span>{t(`w1c_mode_${r.mode}`)}</span>
                  {flagLabels(r.missing).map((k) => <ATag key={k} tone="warn">{t(k)}</ATag>)}
                  {r.widget_updated_at && <span>· {t('w2l_adm_changed', { date: dateDe(r.widget_updated_at) })}</span>}
                </small>
              </div>
            </li>
          ))}
        </ul>
      )}
    </ACard>
  );
}
