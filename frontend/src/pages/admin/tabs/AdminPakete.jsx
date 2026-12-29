import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { BookOpen, Info, RefreshCw } from 'lucide-react';
import api from '../../../api/client';
import { useLang } from '../../../contexts/LangContext';
import { ACard, AdmHead, ATag, FRow, Loading } from '../ui';
import { catalogGroup, planGroups, planPrice } from '../sections';

/* Pakete & Preise (design screen 24b), read from the owner catalogue
   (/api/owner/catalog, the same data Mein Katalog edits). Prices are changed
   in Mein Katalog, so this section only shows them and links there.

   Left out on purpose: businesses per package, the monthly sum and "who has
   which package". No billing rail exists, so there is nothing to count; the
   design's figures would be invented. Trial length, reminders and public
   prices are not settings the API has either. */
export default function AdminPakete() {
  const { t } = useLang();
  const [cat, setCat] = useState(null);
  const [failed, setFailed] = useState(false);

  const load = () => {
    setFailed(false);
    api.get('/api/owner/catalog').then((r) => setCat(r.data)).catch(() => setFailed(true));
  };
  useEffect(load, []);

  const explorer = (catalogGroup(cat, 'software')?.items || []).find((i) => i.key === 'explorer');
  const extras = catalogGroup(cat, 'zusatz')?.items || [];

  return (
    <div className="contents" data-testid="admin-pakete">
      <AdmHead title={t('rsa_nav_pakete')} sub={t('rsa_pakete_sub')}>
        <Link to="/owner/katalog" className="btn primary" data-testid="admin-pakete-edit">
          <BookOpen size={16} />{t('rsa_edit_in_catalog')}
        </Link>
      </AdmHead>

      {failed ? (
        <ACard>
          <div className="errbox">
            {t('rsa_load_error')}{' '}
            <button type="button" className="btn quiet sm" onClick={load}><RefreshCw size={13} />{t('adm_retry')}</button>
          </div>
        </ACard>
      ) : !cat ? <ACard><Loading /></ACard> : (
        <div className="adm-2">
          <div className="acol">
            {planGroups(cat).map((g) => (
              <ACard key={g.key} title={g.name} testid={`admin-plan-group-${g.key}`}>
                <div className="plrows">
                  {(g.items || []).map((i) => (
                    <div key={i.key} className="plr" data-testid={`admin-plan-${i.key}`}>
                      <div className="fl">
                        <b>{i.name}</b>
                        <small>{[i.price === 0 ? null : i.unit, i.term].filter(Boolean).join(' · ')}</small>
                      </div>
                      <span>{i.recommended ? <span className="pc">{t('rsa_recommended')}</span> : null}</span>
                      <span className={`pp ${i.price === 0 ? 'free' : ''}`}>
                        {planPrice(i) || '—'}
                      </span>
                    </div>
                  ))}
                </div>
                {g.note && <p className="acard-empty"><Info size={16} />{g.note}</p>}
              </ACard>
            ))}
          </div>

          <div className="acol">
            <ACard title={t('rsa_trial_billing')} testid="admin-plan-terms">
              {explorer && (
                <FRow label={explorer.name} hint={explorer.term}>
                  <span className="fc-t">{explorer.unit}</span>
                </FRow>
              )}
              <FRow label={t('rsa_prices')} hint={cat.status}>
                <ATag tone="warn">{t('rsa_proposal')}</ATag>
              </FRow>
              <FRow label={t('rsa_billing')} hint={t('rsa_billing_hint')}>
                <span className="fc-t">{t('rsa_not_connected')}</span>
              </FRow>
            </ACard>

            {extras.length > 0 && (
              <ACard title={t('rsa_extras')} note={t('rsa_extras_note')} testid="admin-plan-extras">
                <ul className="plsum">
                  {extras.map((i) => (
                    <li key={i.key}>
                      <span className="pn"><b>{i.name}</b><small>{i.unit}</small></span>
                      <span className="pp">{planPrice(i) || '—'}</span>
                    </li>
                  ))}
                </ul>
              </ACard>
            )}
            <p className="meta">{t('rsa_plans_counts_later')}</p>
          </div>
        </div>
      )}
    </div>
  );
}
