import React from 'react';
import api from '../../api/client';
import { uploadFile } from '../../utils/upload';
import PhotoGallery from './PhotoGallery';
import { isPhoto, phaseForStatus, uploadKind } from './photoLogic';

/** The gallery of one job in the business's app: PhotoGallery on the job's
    documents (/api/jobs/{id}/documents, /api/uploads). */
export default function JobPhotos({ jobId, status, t, onChange }) {
  const base = `/api/jobs/${jobId}/documents`;
  return (
    <PhotoGallery
      key={jobId} t={t} defaultPhase={phaseForStatus(status)} onChange={onChange}
      load={async () => ((await api.get(base)).data?.documents || []).filter(isPhoto)}
      upload={(file, { phase, onProgress }) => uploadFile(file, { kind: uploadKind(phase), jobId, onProgress })}
      update={async (p, patch) => (await api.patch(`/api/jobs/${jobId}/documents/${p.id}`, patch)).data}
      remove={(p) => api.delete(`/api/jobs/${jobId}/documents/${p.id}`)}
    />
  );
}
