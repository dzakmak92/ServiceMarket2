import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { AlertTriangle, ChevronRight, Info, RefreshCw, ShieldCheck, Target } from 'lucide-react';
import api from '../../../api/client';
import { useLang } from '../../../contexts/LangContext';
import { ACard, AdmHead, ATag, FRow, Loading } from '../ui';

/* Outreach-Regeln (design screen 24d): how the Prospector writes to
   businesses. The rules, the order of contacts, the letter and its privacy
   block come from the owner catalogue (/api/owner/catalog → outreach); the
   block list count from /api/prospector/suppressions. Nothing here is
   editable in the API yet, so the design's switches, limits and the
   save/discard buttons are not shown; the block list itself is kept in the
   Prospector. */
export default function AdminOutreach({ go }) {
  const { t } = useLang();
  const [cat, setCat] = useState(null);
  const [failed, setFailed] = useState(false);
  const [blocked, setBlocked] = useState(null);

  const load = () => {
    setFailed(false);
    api.get('/api/owner/catalog').then((r) => setCat(r.data)).catch(() => setFailed(true));
    api.get('/api/prospector/suppressions', { params: { per_page: 1 } })
      .then((r) => setBlocked(Number(r.data.total || 0))).catch(() => setBlocked(null));
  };
  useEffect(load, []);

  const o = cat?.outreach || {};

  return (
    <div className="contents" data-testid="admin-outreach">
      <AdmHead title={t('rsa_nav_outreach')} sub={t('rsa_outreach_sub')}>
        <Link to="/prospector" className="btn secondary" data-testid="admin-outreach-prospector">
          <Target size={16} />{t('rsa_open_prospector')}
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
        <>
          <div className="adm-2 even">
            <div className="acol">
              <ACard title={t('rsa_outreach_steps')} note={t('rsa_outreach_steps_note')} testid="admin-outreach-steps">
                <ol className="steps">
                  {(o.steps || []).map((s) => (
                    <li key={s.n}>
                      <span className="no">{s.n}</span>
                      <div className="min-w-0">
                        <b>{s.channel}</b>
                        <small>{s.when}</small>
                        <small>{s.content}</small>
                      </div>
                    </li>
                  ))}
                </ol>
                {o.rule && <p className="acard-note"><AlertTriangle size={16} /><span>{o.rule}</span></p>}
              </ACard>
              {o.planning_assumption && (
                <ACard title={t('rsa_outreach_plan')}>
                  <p className="acard-empty" style={{ borderTop: 0 }}><Info size={16} />{o.planning_assumption}</p>
                </ACard>
              )}
            </div>

            <div className="acol">
              <ACard title={t('rsa_blocklist_title')} testid="admin-outreach-block">
                <FRow label={t('rsa_blocklist')}
                      hint={blocked === null ? t('rsa_blocklist_hint') : t('rsa_blocklist_n', { n: blocked })}>
                  <Link to="/prospector" className="btn secondary sm" data-testid="admin-outreach-blocklist">
                    <ShieldCheck size={14} />{t('rsa_open')}
                  </Link>
                </FRow>
                <FRow label={t('rsa_objection')} hint={t('rsa_objection_hint')}>
                  <button type="button" className="btn quiet sm" onClick={() => go?.('privacy')} data-testid="admin-outreach-to-privacy">
                    {t('rsa_nav_privacy')}<ChevronRight size={14} />
                  </button>
                </FRow>
                <FRow label={t('rsa_art14')} hint={t('rsa_art14_hint')}>
                  <ATag tone="ok">{t('rsa_in_template')}</ATag>
                </FRow>
              </ACard>
            </div>
          </div>

          {o.letter_template && (
            <details className="acard" data-testid="admin-outreach-letter">
              <summary className="acard-h">
                <h3>{t('rsa_letter')}</h3>
                <span className="meta flex items-center gap-1">{t('rsa_letter_note')}<ChevronRight size={14} className="chev" /></span>
              </summary>
              <pre className="pre">{o.letter_template}</pre>
            </details>
          )}
          {o.privacy_block && (
            <details className="acard" data-testid="admin-outreach-privacy-block">
              <summary className="acard-h">
                <h3>{t('rsa_privacy_block')}</h3>
                <span className="meta flex items-center gap-1">{t('rsa_privacy_block_note')}<ChevronRight size={14} className="chev" /></span>
              </summary>
              <pre className="pre">{o.privacy_block}</pre>
            </details>
          )}
        </>
      )}
    </div>
  );
}
