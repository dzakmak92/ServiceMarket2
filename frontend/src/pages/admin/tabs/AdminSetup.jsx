import React, { useState, useEffect, useCallback } from 'react';
import { Mail, HardDrive, RefreshCw, Wrench, CheckCircle2, AlertTriangle } from 'lucide-react';
import { useLang } from '../../../contexts/LangContext';
import api, { formatError } from '../../../api/client';
import { ACard, AdmHead, ATag, FRow, Loading } from '../ui';
import { fmtSeen } from '../errorsView';
import {
  settingTone, needsFix, sortGroups, jobTone, isFault, mailResult, storageResult, wordKey,
} from '../setupView';

/* Admin → Einrichtung (B4-SETUP): which settings the server is missing and
   what does not work without them, whether the nightly jobs run, and two
   checks started by hand. The server only says whether a variable is set;
   no value ever reaches this page. */

function Setting({ item, go }) {
  const { t } = useLang();
  /* A line may break after an underscore, not in the middle of a word. */
  const name = (v) => v.name.split('_').map((p, i) => <React.Fragment key={p + i}>{i > 0 && <>_<wbr /></>}{p}</React.Fragment>);
  const label = item.vars.length ? item.vars.map((v, i) => (
    <React.Fragment key={v.name}>{i > 0 && ` ${item.either ? t('b4s_or') : '+'} `}{name(v)}</React.Fragment>
  )) : t('b4s_mfa_label');
  const absent = item.state === 'half' ? item.vars.filter((v) => !v.set).map((v) => v.name).join(', ') : '';
  return (
    <FRow label={label} testid={`setup-item-${item.key}`}
          hint={item.state === 'ok' ? null : <>{t(wordKey('i', item.key))}{absent && ` ${absent}: ${t('b4s_s_missing')}.`}</>}>
      {item.key === 'mfa_self' && item.state !== 'ok' && (
        <button type="button" className="btn secondary sm" onClick={() => go('security')}>{t('b4s_mfa_go')}</button>
      )}
      {item.state !== 'ok' && <span className="meta">{t(`b4s_l_${item.level}`)}</span>}
      <ATag tone={settingTone(item)} testid={`setup-state-${item.key}`}>{t(`b4s_s_${item.state}`)}</ATag>
    </FRow>
  );
}

function JobRow({ job }) {
  const { t } = useLang();
  const when = fmtSeen(job.last_ok_at);
  return (
    <FRow label={t(`b4s_job_${job.job}`)} testid={`setup-job-${job.job}`}
          hint={(
            <>
              {when ? t('b4s_job_last_ok', { when }) : t('b4s_job_no_ok')}
              {job.last_ok === false && job.last_error && (
                <span className="block break-words">{t('b4s_job_error', { when: fmtSeen(job.last_run_at), e: job.last_error })}</span>
              )}
              {job.refused_at && (
                <span className="block">{t('b4s_job_refused', { when: fmtSeen(job.refused_at) })} {t(`b4s_ref_${job.refused_reason}`)}</span>
              )}
            </>
          )}>
      <ATag tone={jobTone(job.state)}>{t(`b4s_js_${job.state}`)}</ATag>
    </FRow>
  );
}

/* One check: the button, what it does, and its result, which stays on the
   page until the next run (a toast would be gone before it is read). */
function Check({ icon: Icon, label, hint, path, toResult, testid }) {
  const { t } = useLang();
  const [busy, setBusy] = useState(false);
  const [res, setRes] = useState(null);
  const run = async () => {
    setBusy(true);
    setRes(null);
    try {
      const { data } = await api.post(path);
      const [key, values] = toResult(data);
      setRes({ ok: data.ok, text: t(key, values), left: data.cleaned === false });
    } catch (e) {
      setRes({ ok: false, text: formatError(e) });
    } finally {
      setBusy(false);
    }
  };
  return (
    <>
      <FRow label={label} hint={hint}>
        <button type="button" className="btn secondary sm" onClick={run} disabled={busy} data-testid={testid}>
          <Icon size={14} />{busy ? t('b4s_check_running') : t('b4s_check_start')}
        </button>
      </FRow>
      {res && (
        <p className={`acard-note ${res.ok ? 'info' : ''}`} role="status" data-testid={`${testid}-result`}>
          {res.ok ? <CheckCircle2 size={16} /> : <AlertTriangle size={16} />}
          <span><b>{t(res.ok ? 'b4s_check_ok' : 'b4s_check_bad')}</b> {res.text}{res.left && ` ${t('b4s_sto_left')}`}</span>
        </p>
      )}
    </>
  );
}

export default function AdminSetup({ go }) {
  const { t } = useLang();
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  const load = useCallback(() => {
    setLoading(true);
    setError('');
    api.get('/api/admin/setup')
      .then((r) => setData(r.data))
      .catch((e) => { setData(null); setError(formatError(e)); })
      .finally(() => setLoading(false));
  }, []);
  useEffect(() => { load(); }, [load]);

  const jobs = data?.jobs;
  return (
    <>
      <AdmHead title={t('b4s_nav')} sub={t('b4s_sub')} testid="setup-head">
        <button type="button" className="btn secondary sm" onClick={load} disabled={loading} data-testid="setup-reload">
          <RefreshCw size={14} />{t('b4s_reload')}
        </button>
      </AdmHead>
      {loading && !data ? <Loading /> : error || !data ? (
        <ACard>
          <div className="errbox" data-testid="setup-error">
            <p className="font-semibold">{t('adm_err_load')}</p>
            <p className="meta mt-1">{error}</p>
          </div>
        </ACard>
      ) : (
        <>
          <div className={`adm-todo ${data.missing_required ? 'bad' : ''}`} data-testid="setup-summary"
               style={data.missing_required ? undefined : { background: 'var(--d-ok-bg)', borderColor: 'var(--d-line)' }}>
            {data.missing_required ? <AlertTriangle size={16} /> : <CheckCircle2 size={16} />}
            <span className="grow">
              <b>{data.missing_required ? t('b4s_sum_missing', { n: data.missing_required }) : t('b4s_sum_ok')}</b>
              {' · '}{t('b4s_sum_rest', { r: data.missing_recommended, o: data.open_owner })}
            </span>
          </div>

          <ACard title={t('b4s_checks_title')} note={t('b4s_checks_note')} testid="setup-checks">
            <Check icon={Mail} label={t('b4s_mail_label')} hint={t('b4s_mail_hint')} testid="setup-test-mail"
                   path="/api/admin/setup/test-mail" toResult={mailResult} />
            <Check icon={HardDrive} label={t('b4s_sto_label')} hint={t('b4s_sto_hint')} testid="setup-test-storage"
                   path="/api/admin/setup/test-storage" toResult={storageResult} />
          </ACard>

          {sortGroups(data.groups).map((g) => (
            <ACard key={g.key} title={t(wordKey('g', g.key))} testid={`setup-group-${g.key}`}>
              {g.items.map((i) => <Setting key={i.key} item={i} go={go} />)}
              {needsFix(g) && (
                <p className={`acard-note ${g.items.some(isFault) ? '' : 'info'}`}>
                  <Wrench size={16} /><span>{t(wordKey('f', g.key))}</span>
                </p>
              )}
            </ACard>
          ))}

          <ACard title={t('b4s_jobs_title')} testid="setup-jobs"
                 note={jobs?.ready ? t('b4s_jobs_note', { h: jobs.max_age_hours }) : null}>
            {!jobs?.ready ? (
              <p className="acard-note" data-testid="setup-jobs-not-ready">
                <AlertTriangle size={16} /><span>{t('b4s_jobs_not_ready')}</span>
              </p>
            ) : (
              <>
                {jobs.problems > 0 && (
                  <p className="acard-note" data-testid="setup-jobs-warning">
                    <AlertTriangle size={16} /><span><b>{t('b4s_jobs_problem', { n: jobs.problems })}</b> {t('b4s_jobs_problem_fix')}</span>
                  </p>
                )}
                {jobs.items.map((j) => <JobRow key={j.job} job={j} />)}
              </>
            )}
          </ACard>
        </>
      )}
    </>
  );
}
