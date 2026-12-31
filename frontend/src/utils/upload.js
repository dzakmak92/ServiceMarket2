import api, { formatError } from '../api/client';
import { fmtNum } from './money';

/*
 * Every file goes through one Vercel function, and Vercel refuses a request
 * body over 4.5 MB before our code runs — with a 413 that is not even JSON.
 * The screens used to promise 10–20 MB, so an ordinary phone photo (4–8 MB)
 * failed with an error nobody could act on.
 *
 * Photos are therefore shrunk in the browser first: longest side 2560 px,
 * JPEG, stepping down until the file fits. That is still sharper than any
 * screen or A4 print needs. A PDF cannot be shrunk here, so one over the
 * limit gets a message that says what to do instead.
 *
 * 4 MB, not 4.5: the multipart envelope and form fields ride in the same
 * body, and the server enforces the same figure (storage.UPLOAD_BODY_LIMIT).
 */
export const MAX_UPLOAD_BYTES = 4 * 1024 * 1024;

// Below this a photo is sent as taken: recompressing a small JPEG only
// loses quality.
const COMPRESS_ABOVE_BYTES = 1.5 * 1024 * 1024;
const STEPS = [
  { side: 2560, quality: 0.85 },
  { side: 2048, quality: 0.8 },
  { side: 1600, quality: 0.75 },
  { side: 1280, quality: 0.7 },
];
const COMPRESSIBLE = /^image\/(jpeg|png|webp|heic|heif)$/i;

export class UploadTooLargeError extends Error {
  constructor(file) {
    super('too_large');
    this.name = 'UploadTooLargeError';
    this.isPdf = /pdf$/i.test(file?.type || '') || /\.pdf$/i.test(file?.name || '');
    this.sizeMb = file ? file.size / (1024 * 1024) : null;
  }
}

async function decode(file) {
  // createImageBitmap applies the EXIF orientation, so a portrait phone
  // photo does not arrive on its side.
  if (typeof createImageBitmap === 'function') {
    try {
      return await createImageBitmap(file, { imageOrientation: 'from-image' });
    } catch { /* fall through to <img>, e.g. older Safari */ }
  }
  const url = URL.createObjectURL(file);
  try {
    const img = new Image();
    img.decoding = 'async';
    img.src = url;
    await img.decode();
    return img;
  } finally {
    URL.revokeObjectURL(url);
  }
}

function encode(source, side, quality) {
  const w = source.width;
  const h = source.height;
  const scale = Math.min(1, side / Math.max(w, h));
  const canvas = document.createElement('canvas');
  canvas.width = Math.round(w * scale);
  canvas.height = Math.round(h * scale);
  const ctx = canvas.getContext('2d');
  // JPEG has no alpha: paint white first so a transparent PNG does not turn black.
  ctx.fillStyle = '#fff';
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  ctx.drawImage(source, 0, 0, canvas.width, canvas.height);
  return new Promise((resolve) => canvas.toBlob(resolve, 'image/jpeg', quality));
}

/**
 * The file to send: the original when it is small or not a photo, otherwise
 * a JPEG that fits under MAX_UPLOAD_BYTES. Never throws for a photo it cannot
 * decode — that one goes as it is and the size check decides.
 */
export async function prepareForUpload(file) {
  if (!file || !COMPRESSIBLE.test(file.type || '') || file.size <= COMPRESS_ABOVE_BYTES) return file;
  let source;
  try {
    source = await decode(file);
  } catch {
    return file;
  }
  try {
    for (const { side, quality } of STEPS) {
      const blob = await encode(source, side, quality);
      if (blob && blob.size <= MAX_UPLOAD_BYTES) {
        const name = (file.name || 'photo').replace(/\.[^.]+$/, '') + '.jpg';
        return new File([blob], name, { type: 'image/jpeg', lastModified: Date.now() });
      }
    }
    return file;
  } finally {
    if (source && typeof source.close === 'function') source.close();
  }
}

/**
 * A photo to be looked at, not kept (the AI quote draft): always drawn anew,
 * at most 1568 px, so nothing but the picture leaves the device and four of
 * them fit into one request. Throws for a picture this browser cannot open.
 */
export async function shrinkPhoto(file) {
  const source = await decode(file);
  try {
    let blob = await encode(source, 1568, 0.8);
    if (blob && blob.size > MAX_UPLOAD_BYTES / 4) blob = await encode(source, 1280, 0.6);
    if (!blob) throw new Error('encode');
    return new File([blob], 'photo.jpg', { type: 'image/jpeg' });
  } finally {
    if (typeof source.close === 'function') source.close();
  }
}

/**
 * POST /api/uploads with the photo shrunk first and the size checked before
 * anything is sent. Resolves to the API's response ({ storage_ref, ... }).
 * `onProgress` gets axios' { loaded, total } while it is sent.
 */
export async function uploadFile(file, { kind, jobId, caption, onProgress } = {}) {
  const ready = await prepareForUpload(file);
  if (ready.size > MAX_UPLOAD_BYTES) throw new UploadTooLargeError(file);
  const fd = new FormData();
  fd.append('file', ready);
  if (kind) fd.append('kind', kind);
  if (jobId) fd.append('job_id', jobId);
  if (caption) fd.append('caption', caption);
  try {
    const { data } = await api.post('/api/uploads', fd, {
      headers: { 'Content-Type': 'multipart/form-data' },
      ...(onProgress ? { onUploadProgress: onProgress } : {}),
    });
    return data;
  } catch (err) {
    // The platform's own 413 carries no JSON detail; say what it means.
    if (err?.response?.status === 413) throw new UploadTooLargeError(file);
    throw err;
  }
}

/** A sentence the user can act on, for any error uploadFile throws. */
export function uploadErrorMessage(err, t, fallback) {
  if (err instanceof UploadTooLargeError || err?.name === 'UploadTooLargeError') {
    return (err.isPdf ? t('ops_upload_pdf_too_large') : t('ops_upload_too_large'))
      // In the app's locale: "6,2 MB" in German, not "6.2 MB".
      .replace('{mb}', err.sizeMb == null ? '?' : fmtNum(err.sizeMb, 1));
  }
  if (err?.name === 'NotKeptError') return t('b5wo_not_kept');
  return (err?.response && formatError(err)) || fallback || t('ops_upload_failed');
}
