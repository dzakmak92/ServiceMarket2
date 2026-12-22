import api, { formatError } from '../api/client';

/* Download an API file through the authenticated client and save it under the
   server's filename. A plain <a href> opened a new tab, and when the server
   refused (a DATEV export with no revenue account, say) the pro got a page of
   raw JSON instead of the reason. Resolves to null, or to the error message. */
export async function downloadFile(path, fallbackName) {
  try {
    const r = await api.get(path, { responseType: 'blob' });
    const cd = r.headers?.['content-disposition'] || '';
    const m = /filename="?([^";]+)"?/i.exec(cd);
    const url = window.URL.createObjectURL(r.data);
    const a = document.createElement('a');
    a.href = url;
    a.download = (m && m[1]) || fallbackName;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => window.URL.revokeObjectURL(url), 1000);
    return null;
  } catch (e) {
    // The body of a failed blob request is a Blob too; read the JSON out of it.
    const data = e?.response?.data;
    if (data instanceof Blob) {
      try {
        const parsed = JSON.parse(await data.text());
        return formatError({ response: { data: parsed } });
      } catch { /* fall through */ }
    }
    return formatError(e);
  }
}
