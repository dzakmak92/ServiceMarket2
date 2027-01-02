import React, { useState, useEffect, useCallback } from 'react';
import { Bug, CheckCircle2, BellOff, Bell, RotateCcw, Trash2 } from 'lucide-react';
import { useLang } from '../../../contexts/LangContext';
import api, { formatError } from '../../../api/client';
import AdminPagination from '../../../components/admin/AdminPagination';
import { ACard, AdmHead, ATag, Loading, Seg } from '../ui';
import { actionsFor, stateTone, fmtSeen, fmtCount, listParams, bulkDeleteBody } from '../errorsView';

/* Admin → Fehler (W2-ERRORS): errors from the app and the server, grouped
   by fingerprint (backend/services/error_log.py). Counts, last seen,
   release, a few frames; "Erledigt", "Stumm schalten" and "Löschen" (one
   group, or every group in the current view). A resolved group that
   happens again comes back as open and is in the next digest mail.
   Nothing here names a user: only their role was recorded. */

const ACTION_META = {
  resolve: { icon: CheckCircle2, label: 'w2e_resolve' },
  reopen: { icon: RotateCcw, label: 'w2e_reopen' },
  mute: { icon: BellOff, label: 'w2e_mute' },
  unmute: { icon: Bell, label: 'w2e_unmute' },
};

function ErrorRow({ item, onAction, onDelete, busy }) {
  const { t } = useLang();
  const frames = Array.isArray(item.frames) ? item.frames : [];
  return (
    <li className="py-3 px-3 lg:px-4 border-b border-[color:var(--d-line)] last:border-b-0" data-testid={`error-row-${item.id}`}>
      <div className="flex items-start gap-3 flex-wrap">
        <div className="min-w-0 basis-full lg:basis-0 grow">
          <div className="flex items-center gap-2 flex-wrap">
            <b className="font-semibold text-[14px] break-all">{item.exc_type}</b>
            <span className="meta break-all">{item.route}</span>
            <ATag tone={stateTone(item.state)}>{t(`w2e_state_${item.state}`)}</ATag>
            <ATag tone="neutral">{t(item.source === 'frontend' ? 'w2e_src_frontend' : 'w2e_src_backend')}</ATag>
            {item.reopened_at && item.state === 'open' && <ATag tone="warn">{t('w2e_reopened')}</ATag>}
          </div>
          <p className="meta mt-1">
            {t('w2e_times', { n: fmtCount(item.count) })}
            {' · '}{t('w2e_last_seen', { when: fmtSeen(item.last_seen) })}
            {' · '}{t('w2e_first_seen', { when: fmtSeen(item.first_seen) })}
            {' · '}{t('w2e_release', { v: item.release || '—' })}
            {item.last_role ? <>{' · '}{t('w2e_role', { r: item.last_role })}</> : null}
            {item.last_status ? <>{' · '}{t('w2e_status', { s: item.last_status })}</> : null}
          </p>
          {item.message && (
            <p className="text-[13px] text-[color:var(--d-ink)] mt-1 break-words line-clamp-3">{item.message}</p>
          )}
          {(frames.length > 0 || item.top_frame) && (
            <details className="mt-1">
              <summary className="meta cursor-pointer">{t('w2e_frames')}</summary>
              <pre className="text-[12px] whitespace-pre-wrap break-all bg-cream-soft p-2 rounded mt-1"
                   data-testid={`error-frames-${item.id}`}>
                {(frames.length ? frames : [item.top_frame]).join('\n')}
              </pre>
            </details>
          )}
        </div>
        <div className="flex gap-2 flex-wrap">
          {actionsFor(item).map((a) => {
            const meta = ACTION_META[a];
            const Icon = meta.icon;
            return (
              <button key={a} type="button" className="btn secondary sm" disabled={busy}
                      onClick={() => onAction(item, a)} data-testid={`error-${a}-${item.id}`}>
                <Icon size={14} />{t(meta.label)}
              </button>
            );
          })}
          <button type="button" className="btn secondary sm" disabled={busy}
                  onClick={() => onDelete(item)} data-testid={`error-delete-${item.id}`}>
            <Trash2 size={14} />{t('w2e_delete')}
          </button>
        </div>
      </div>
    </li>
  );
}

export default function AdminErrors({ flash }) {
  const { t } = useLang();
  const [state, setState] = useState('open');
  const [source, setSource] = useState('all');
  const [page, setPage] = useState(1);
  const [perPage, setPerPage] = useState(25);
  const [data, setData] = useState({ items: [], total: 0, counts: {}, ready: true });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const load = useCallback(() => {
    setLoading(true);
    setError('');
    api.get('/api/admin/errors', { params: listParams({ state, source, page, perPage }) })
      .then((r) => setData({ items: r.data.items || [], total: r.data.total || 0,
                             counts: r.data.counts || {}, ready: r.data.ready !== false }))
      .catch((e) => { setData({ items: [], total: 0, counts: {}, ready: true }); setError(formatError(e)); })
      .finally(() => setLoading(false));
  }, [state, source, page, perPage]);

  useEffect(() => { load(); }, [load]);

  const act = async (item, action) => {
    setBusy(true);
    try {
      await api.patch(`/api/admin/errors/${item.id}`, { action });
      flash?.(t(`w2e_done_${action}`));
      load();
    } catch (e) {
      flash?.(formatError(e));
    } finally {
      setBusy(false);
    }
  };

  const remove = async (item) => {
    if (!window.confirm(t('w2e_confirm_delete'))) return;
    setBusy(true);
    try {
      await api.delete(`/api/admin/errors/${item.id}`);
      flash?.(t('w2e_done_delete'));
      load();
    } catch (e) {
      flash?.(formatError(e));
    } finally {
      setBusy(false);
    }
  };

  const removeView = async () => {
    if (!window.confirm(t('w2e_confirm_delete_view', { n: data.total }))) return;
    setBusy(true);
    try {
      const r = await api.post('/api/admin/errors/delete', bulkDeleteBody({ state, source }));
      flash?.(t('w2e_done_delete_view', { n: r.data?.deleted ?? 0 }));
      setPage(1);
      load();
    } catch (e) {
      flash?.(formatError(e));
    } finally {
      setBusy(false);
    }
  };

  const c = data.counts || {};
  return (
    <>
      <AdmHead title={t('w2e_nav')} sub={t('w2e_sub')} testid="errors-head" />
      <ACard testid="errors-panel">
        <div className="acard-tb">
          <Seg label={t('w2e_filter_state')} value={state} testid="errors-filter-state"
               onChange={(v) => { setState(v); setPage(1); }}
               options={['open', 'muted', 'resolved', 'all'].map((k) => ({
                 value: k, label: t(`w2e_state_${k}`), count: c[k], testid: `errors-state-${k}` }))} />
          <Seg label={t('w2e_filter_source')} value={source} testid="errors-filter-source"
               onChange={(v) => { setSource(v); setPage(1); }}
               options={['all', 'backend', 'frontend'].map((k) => ({
                 value: k, label: t(`w2e_src_${k}`), testid: `errors-source-${k}` }))} />
          <span className="meta total" data-testid="errors-total">{t('w2e_n_groups', { n: data.total })}</span>
          {data.total > 0 && (
            <button type="button" className="btn secondary sm" disabled={busy}
                    onClick={removeView} data-testid="errors-delete-view">
              <Trash2 size={14} />{t('w2e_delete_view')}
            </button>
          )}
        </div>

        {loading ? (
          <Loading />
        ) : error ? (
          <div className="errbox" data-testid="errors-error">
            <p className="font-semibold">{t('adm_err_load')}</p>
            <p className="meta mt-1">{error}</p>
          </div>
        ) : !data.ready ? (
          <div className="acard-empty big" data-testid="errors-not-ready">
            <Bug size={30} className="ico" />
            <div><b>{t('w2e_not_ready')}</b></div>
          </div>
        ) : data.items.length === 0 ? (
          <div className="acard-empty big" data-testid="errors-empty">
            <Bug size={30} className="ico" />
            <div><b>{t('w2e_empty')}</b></div>
          </div>
        ) : (
          <>
            <ul>
              {data.items.map((i) => <ErrorRow key={i.id} item={i} onAction={act} onDelete={remove} busy={busy} />)}
            </ul>
            <AdminPagination page={page} perPage={perPage} total={data.total}
                             onPageChange={setPage} onPerPageChange={setPerPage} />
          </>
        )}
      </ACard>
    </>
  );
}
