import React, { useCallback, useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import {
  Camera, ChevronLeft, ChevronRight, CloudOff, Eye, Images, Loader2, RotateCcw, Trash2, X,
} from 'lucide-react';
import StoredImage from '../StoredImage';
import useSheetModal from '../../hooks/useSheetModal';
import { formatError } from '../../api/client';
import { uploadErrorMessage } from '../../utils/upload';
import {
  PHASES, PHASE_LABEL, byPhase, neighbour, enqueue, nextUp, patchUp, dropUp, retryUp, percent,
} from './photoLogic';

const LINE = '#e6d6b8';

/**
 * Photos of one job, before, during and after the work.
 *
 * Knows nothing about jobs or routes; the caller hands it the functions:
 *
 *   load()                          → Promise of the photos
 *   upload(file, { phase, onProgress }) → Promise; one call per file
 *   update(photo, patch)            → Promise of the changed photo; without
 *                                     it caption, phase and the customer
 *                                     switch are read only
 *   remove(photo)                   → Promise; without it nothing is deleted
 *
 * A photo is { id, kind: 'photo_before'|'photo'|'photo_after', caption,
 * customer_visible, created_at } with `storage_ref` (signed here) or a ready
 * `url`. `showVisible={false}` hides everything about the customer's page.
 * `defaultPhase` is where new photos go first; `onChange(photos)` reports
 * every change of the list.
 *
 * For a phone on a construction site (components/staff/MyPhotos): `big` makes
 * the controls larger; a photo with `waiting: true` is on the phone but not
 * sent yet and is marked with `waitingLabel`; a changed `version` loads the
 * list again.
 */
export default function PhotoGallery({
  t, load, upload, update, remove, defaultPhase = 'photo_before', showVisible = true, onChange,
  big = false, waitingLabel = '', version = 0,
}) {
  const [photos, setPhotos] = useState(null);
  const [failed, setFailed] = useState(false);
  const [phase, setPhase] = useState(defaultPhase);
  const [queue, setQueue] = useState([]);
  const [refused, setRefused] = useState(0);
  const [openId, setOpenId] = useState(null);
  const alive = useRef(true);
  /* The latest functions, so inline arrows from the caller do not reload. */
  const fns = useRef({});
  fns.current = { load, upload, onChange };

  useEffect(() => { alive.current = true; return () => { alive.current = false; }; }, []);

  const reload = useCallback(async () => {
    setFailed(false);
    try {
      const list = await fns.current.load();
      if (alive.current) setPhotos(list || []);
    } catch {
      if (alive.current) setFailed(true);
    }
  }, []);
  useEffect(() => { reload(); }, [reload, version]);
  useEffect(() => { if (photos) fns.current.onChange?.(photos); }, [photos]);

  /* Sends the queue one file after the other. */
  const next = nextUp(queue);
  const nextKey = next?.key;
  useEffect(() => {
    if (!nextKey) return;
    const u = queue.find((x) => x.key === nextKey);
    setQueue((q) => patchUp(q, nextKey, { status: 'sending' }));
    Promise.resolve()
      .then(() => fns.current.upload(u.file, {
        phase: u.phase,
        onProgress: (e) => { if (alive.current) setQueue((q) => patchUp(q, nextKey, { progress: percent(e) })); },
      }))
      .then(async () => {
        if (!alive.current) return;
        setQueue((q) => dropUp(q, nextKey));
        await reload();
      })
      .catch((e) => {
        if (alive.current) setQueue((q) => patchUp(q, nextKey, { status: 'failed', error: uploadErrorMessage(e, t) }));
      });
    // The queue entry is read once, when it becomes the next one.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [nextKey]);

  const pick = (e) => {
    const r = enqueue(queue, e.target.files, phase);
    e.target.value = '';           // the same photo can be chosen again
    setRefused(r.refused);
    setQueue(r.queue);
  };

  const changed = (p) => setPhotos((l) => (l || []).map((x) => (x.id === p.id ? { ...x, ...p } : x)));
  const gone = (id) => { setPhotos((l) => (l || []).filter((x) => x.id !== id)); setOpenId(null); };

  const groups = byPhase(photos);
  const open = (photos || []).find((p) => p.id === openId) || null;
  const pickCls = `${big ? 'min-h-[60px] text-[16px]' : 'h-11 text-[14px]'} px-2 rounded-[10px] font-semibold inline-flex items-center justify-center gap-2 cursor-pointer focus-within:ring-2 focus-within:ring-teal`;

  return (
    <div className="grid gap-4 min-w-0" data-testid="photo-gallery">
      {upload && (
        <div className="grid gap-2.5">
          <PhaseChips value={phase} onChange={setPhase} t={t} label={t('b5jo_new_as')} testid="photo-phase" big={big} />
          <div className="grid grid-cols-2 gap-2">
            <label className={`${pickCls} bg-teal text-paper`}>
              <Camera size={17} aria-hidden="true" />{t('b5jo_take')}
              <input type="file" accept="image/*" capture="environment" className="sr-only" onChange={pick} data-testid="photo-take" />
            </label>
            <label className={`${pickCls} bg-paper text-ink`} style={{ border: '1px solid #9c8866' }}>
              <Images size={17} aria-hidden="true" />{t('b5jo_choose')}
              <input type="file" accept="image/*" multiple className="sr-only" onChange={pick} data-testid="photo-choose" />
            </label>
          </div>
          {refused > 0 && <p role="alert" className="text-[12.5px] text-red-text">{t('b5jo_not_photo', { n: refused })}</p>}
        </div>
      )}

      {queue.length > 0 && (
        <ul className="grid gap-1.5" data-testid="photo-queue" aria-live="polite">
          {queue.map((u) => (
            <li key={u.key} className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-2 rounded-[10px] px-3 py-2 text-[13px]"
                style={{ border: `1px solid ${LINE}` }} data-testid={`photo-up-${u.status}`}>
              <span className="min-w-0">
                <span className="block truncate text-ink">{u.file.name || t('b5jo_photo')} · {t(PHASE_LABEL[u.phase])}</span>
                {u.status === 'failed'
                  ? <span role="alert" className="block text-red-text">{u.error}</span>
                  : (
                    <span className="block mt-1 h-1.5 rounded-full bg-[#f2ebdd] overflow-hidden" role="progressbar"
                          aria-valuenow={u.progress} aria-valuemin={0} aria-valuemax={100} aria-label={u.file.name}>
                      <i className="block h-full bg-teal transition-[width]" style={{ width: `${u.progress}%` }} />
                    </span>
                  )}
              </span>
              {u.status === 'failed' ? (
                <span className="flex gap-1">
                  <button type="button" onClick={() => setQueue((q) => retryUp(q, u.key))} data-testid="photo-retry"
                          className="h-9 px-2.5 rounded-lg text-teal font-semibold inline-flex items-center gap-1">
                    <RotateCcw size={14} aria-hidden="true" />{t('ui_retry')}
                  </button>
                  <button type="button" onClick={() => setQueue((q) => dropUp(q, u.key))} aria-label={t('b5jo_discard')}
                          className="w-9 h-9 grid place-items-center text-ink-muted"><X size={15} /></button>
                </span>
              ) : (
                <span className="text-ink-muted tabular-nums">
                  {u.status === 'waiting' ? t('b5jo_waiting') : u.progress ? `${u.progress} %` : <Loader2 size={15} className="animate-spin" />}
                </span>
              )}
            </li>
          ))}
        </ul>
      )}

      {failed && (
        <p role="alert" className="text-[13.5px] text-red-text" data-testid="photo-load-error">
          {t('b5jo_load_failed')}{' '}
          <button type="button" onClick={reload} className="font-semibold underline underline-offset-2">{t('ui_retry')}</button>
        </p>
      )}
      {!photos && !failed && (
        <div className="flex justify-center py-6" data-testid="photo-loading"><Loader2 size={22} className="text-teal animate-spin" /></div>
      )}
      {photos && groups.every((g) => !g.photos.length) && !failed && (
        <p className="text-[13.5px] text-ink-muted" data-testid="photo-empty">{t('b5jo_empty')}</p>
      )}
      {groups.filter((g) => g.photos.length).map((g) => (
        <section key={g.phase} data-testid={`photo-group-${g.phase}`}>
          <h4 className="text-[13.5px] font-semibold text-ink mb-1.5">
            {t(PHASE_LABEL[g.phase])} <span className="font-normal text-ink-muted tabular-nums">{g.photos.length}</span>
          </h4>
          <ul className="grid grid-cols-3 sm:grid-cols-4 gap-2">
            {g.photos.map((p) => (
              <li key={p.id} className="min-w-0">
                <button type="button" onClick={() => setOpenId(p.id)} data-testid="photo-open"
                        aria-label={p.caption || t(PHASE_LABEL[p.kind])}
                        className="relative block w-full aspect-square rounded-[10px] overflow-hidden bg-[#f2ebdd]">
                  <Pic p={p} className="w-full h-full object-cover" />
                  {showVisible && p.customer_visible && (
                    <span className="absolute right-1 bottom-1 w-6 h-6 rounded-md grid place-items-center bg-paper/90 text-teal-deep"
                          title={t('b5jo_visible')} data-testid="photo-visible-mark"><Eye size={14} aria-hidden="true" /></span>
                  )}
                </button>
                {p.waiting && (
                  <span className="flex items-center gap-1 mt-0.5 text-[12px] font-semibold text-amber-text" data-testid="photo-waiting">
                    <CloudOff size={12} className="flex-none" aria-hidden="true" />{waitingLabel}
                  </span>
                )}
                {p.caption && <span className="block mt-0.5 text-[12px] text-ink-muted truncate">{p.caption}</span>}
              </li>
            ))}
          </ul>
        </section>
      ))}

      {open && (
        <LargePhoto key={open.id} p={open} t={t} showVisible={showVisible} update={update} remove={remove}
                    prev={neighbour(photos, open.id, -1)} next={neighbour(photos, open.id, 1)}
                    onGo={(x) => setOpenId(x.id)} onChanged={changed} onGone={() => gone(open.id)}
                    onClose={() => setOpenId(null)} />
      )}
    </div>
  );
}

function Pic({ p, className }) {
  if (p.url) return <img src={p.url} alt={p.caption || ''} className={className} loading="lazy" />;
  return <StoredImage storageRef={p.storage_ref} alt={p.caption || ''} className={className}
                      fallbackClassName={`${className} grid place-items-center`} />;
}

function PhaseChips({ value, onChange, t, label, testid, disabled, big }) {
  return (
    <div className="flex flex-wrap items-center gap-x-2 gap-y-1.5">
      <span className="text-[13px] text-ink-muted">{label}</span>
      <span className={`flex gap-1.5 ${big ? 'w-full' : ''}`} role="group" aria-label={label}>
        {PHASES.map((k) => (
          <button key={k} type="button" aria-pressed={value === k} disabled={disabled} onClick={() => onChange(k)}
                  data-testid={`${testid}-${k}`}
                  className={`${big ? 'flex-1 min-h-[52px] px-1.5 text-[14px] leading-tight' : 'h-9 px-3 text-[13px]'} rounded-[8px] font-semibold ${value === k ? 'bg-[#d9e7eb] text-teal-deep' : 'bg-paper text-ink-soft'}`}
                  style={{ border: `1px solid ${value === k ? '#9fc0cb' : LINE}` }}>
            {t(PHASE_LABEL[k])}
          </button>
        ))}
      </span>
    </div>
  );
}

/** One photo large, with its caption, phase, the customer switch and delete. */
function LargePhoto({ p, t, showVisible, update, remove, prev, next, onGo, onChanged, onGone, onClose }) {
  const { panel, dialogProps } = useSheetModal(true, onClose, { label: p.caption || t(PHASE_LABEL[p.kind]) });
  const [caption, setCaption] = useState(p.caption || '');
  const [busy, setBusy] = useState(false);
  const [asking, setAsking] = useState(false);
  const [error, setError] = useState('');

  const save = async (patch) => {
    if (busy) return;
    setBusy(true); setError('');
    onChanged({ ...p, ...patch });      // shown at once, taken back on failure
    try {
      const row = await update(p, patch);
      onChanged({ ...p, ...patch, ...(row || {}) });
    } catch (e) {
      onChanged(p);
      setError(formatError(e) || t('b5jo_save_failed'));
    } finally { setBusy(false); }
  };
  const del = async () => {
    setBusy(true); setError('');
    try {
      await remove(p);
      onGone();
    } catch (e) {
      setError(formatError(e) || t('b5jo_delete_failed'));
      setBusy(false); setAsking(false);
    }
  };
  const captionChanged = caption.trim() !== (p.caption || '');
  const nav = 'absolute top-1/2 -translate-y-1/2 w-11 h-11 rounded-full grid place-items-center bg-[rgba(0,0,0,.5)] text-paper disabled:opacity-30';

  return createPortal(
    <div className="fixed inset-0 z-[90] grid place-items-center bg-[rgba(16,34,48,.82)] sm:p-4" {...dialogProps}
         onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }} data-testid="photo-large">
      <div ref={panel} className="w-full max-w-[820px] max-h-[100dvh] overflow-y-auto bg-paper sm:rounded-[14px]">
        <div className="relative bg-[#102230]">
          {p.url
            ? <img src={p.url} alt={p.caption || ''} className="w-full max-h-[62vh] object-contain" />
            : <StoredImage storageRef={p.storage_ref} alt={p.caption || ''} className="w-full max-h-[62vh] object-contain"
                           fallbackClassName="w-full h-[40vh] grid place-items-center" />}
          <button type="button" onClick={onClose} aria-label={t('ui_close')} data-testid="photo-close"
                  className="absolute right-2 top-2 w-11 h-11 rounded-full grid place-items-center bg-[rgba(0,0,0,.5)] text-paper"><X size={20} /></button>
          <button type="button" className={`${nav} left-2`} disabled={!prev} onClick={() => onGo(prev)} aria-label={t('b5jo_prev')}><ChevronLeft size={22} /></button>
          <button type="button" className={`${nav} right-2`} disabled={!next} onClick={() => onGo(next)} aria-label={t('b5jo_next')}><ChevronRight size={22} /></button>
        </div>
        <div className="grid gap-3 p-4">
          {update ? (
            <>
              <form className="flex items-end gap-2" onSubmit={(e) => { e.preventDefault(); if (captionChanged) save({ caption: caption.trim() || null }); }}>
                <label className="grid gap-1 min-w-0 flex-1 text-[13px] font-semibold text-ink-muted">
                  {t('b5jo_caption')}
                  <input className="input text-[15px] font-normal" value={caption} maxLength={300} onChange={(e) => setCaption(e.target.value)} data-testid="photo-caption" />
                </label>
                <button type="submit" className="btn-secondary h-11 px-4 text-[14px]" disabled={busy || !captionChanged} data-testid="photo-caption-save">{t('b5jo_save')}</button>
              </form>
              <PhaseChips value={p.kind} onChange={(k) => { if (k !== p.kind) save({ kind: k }); }} t={t} label={t('b5jo_phase')} testid="photo-move" disabled={busy} />
              {showVisible && (
                <label className="flex items-start gap-3 min-h-[44px] cursor-pointer">
                  <input type="checkbox" className="h-5 w-5 mt-0.5 shrink-0" checked={!!p.customer_visible} disabled={busy}
                         onChange={(e) => save({ customer_visible: e.target.checked })} data-testid="photo-visible" />
                  <span>
                    <span className="block text-[14px] font-semibold text-ink">{t('b5jo_visible')}</span>
                    <span className="block text-[12.5px] text-ink-muted">{t('b5jo_visible_hint')}</span>
                  </span>
                </label>
              )}
            </>
          ) : p.caption && <p className="text-[14px] text-ink">{p.caption}</p>}
          {error && <p role="alert" className="text-[13px] text-red-text" data-testid="photo-error">{error}</p>}
          {remove && (asking ? (
            <div className="flex flex-wrap items-center gap-2" role="alertdialog" aria-label={t('b5jo_delete_ask')}>
              <span className="text-[14px] text-ink mr-auto">{t('b5jo_delete_ask')}</span>
              <button type="button" className="btn-secondary h-11 px-4 text-[14px]" onClick={() => setAsking(false)} disabled={busy}>{t('cancel')}</button>
              <button type="button" onClick={del} disabled={busy} data-testid="photo-delete-confirm"
                      className="h-11 px-4 rounded-[10px] bg-[#ab3c4a] text-paper text-[14px] font-semibold inline-flex items-center gap-2">
                {busy && <Loader2 size={15} className="animate-spin" />}{t('b5jo_delete_yes')}
              </button>
            </div>
          ) : (
            <button type="button" onClick={() => setAsking(true)} data-testid="photo-delete"
                    className="justify-self-start min-h-[44px] text-[13.5px] font-semibold text-red-text inline-flex items-center gap-1.5">
              <Trash2 size={15} aria-hidden="true" />{t('b5jo_delete')}
            </button>
          ))}
        </div>
      </div>
    </div>,
    document.body);
}
