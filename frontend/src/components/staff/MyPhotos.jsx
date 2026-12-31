import React, { useCallback, useEffect, useRef, useState } from 'react';
import api from '../../api/client';
import PhotoGallery from '../photos/PhotoGallery';
import { phaseForStatus } from '../photos/photoLogic';

/**
 * The photos of an assigned job, with the shared gallery. New ones are kept on
 * the phone first (offline/queue.js) and are in the list, marked, until they
 * have been sent. Without a connection only those can be seen: the pictures
 * themselves are not kept on the phone.
 */
export default function MyPhotos({ job, entries, actions, t }) {
  const waiting = entries.filter((e) => e.meta?.op === 'photo' && e.meta.jobId === job.id && e.file);
  const ref = useRef(waiting);
  ref.current = waiting;
  const urls = useRef(new Map());
  const [away, setAway] = useState(false);
  useEffect(() => {
    const m = urls.current;
    return () => { m.forEach((u) => URL.revokeObjectURL(u)); m.clear(); };
  }, []);

  const load = useCallback(async () => {
    let list = [];
    try {
      list = (await api.get(`/api/my-work/jobs/${job.id}/photos`, { timeout: 20000 })).data.photos;
      setAway(false);
    } catch (e) {
      if (e?.response) throw e;
      setAway(true);
    }
    const have = new Set(list.map((p) => p.id));
    return [...list, ...ref.current.filter((e) => !have.has(e.body.client_id)).map((e) => {
      if (!urls.current.has(e.seq)) urls.current.set(e.seq, URL.createObjectURL(e.file));
      return { id: e.body.client_id, kind: e.meta.phase, url: urls.current.get(e.seq), caption: null,
               taken_at: e.meta.at, created_at: e.queued_at, waiting: true };
    })];
  }, [job.id]);

  return (
    <>
      {away && <p className="text-[14px] text-ink-soft mb-3" role="status" data-testid="my-photos-away">{t('b5wo_photos_offline')}</p>}
      <PhotoGallery t={t} load={load} big showVisible={false} defaultPhase={phaseForStatus(job.status)}
                    upload={(file, opts) => actions.photo(job, file, opts)}
                    waitingLabel={t('b5wo_waits')} version={waiting.map((e) => e.seq).join()} />
    </>
  );
}
