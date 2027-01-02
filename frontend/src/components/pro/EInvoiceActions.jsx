import React, { useEffect, useState } from 'react';
import { FileCode, Loader2, ShieldCheck } from 'lucide-react';
import api from '../../api/client';
import useBusy from '../../hooks/useBusy';
import { showError } from '../../utils/showError';
import { downloadFile } from '../../utils/downloadFile';

/* E-invoice downloads and the archive fingerprint for one issued invoice.

   Austrian invoices list ebInterface first (what the federal e-Rechnung
   portal takes), German ones XRechnung. The note says plainly that the XML is
   structurally checked, not certified, and the server refuses with the list
   of missing fields rather than producing a document a validator rejects. */
const FORMATS = {
  xrechnung: 'einv_xml_xrechnung',
  cii: 'einv_xml_cii',
  ebinterface: 'einv_xml_ebinterface',
};

export default function EInvoiceActions({ invoice, t, stacked = false }) {
  const [busy, setBusy] = useState('');
  const [, once] = useBusy();
  const [archive, setArchive] = useState(null);

  useEffect(() => {
    let live = true;
    const load = () => api.get(`/api/invoices/${invoice.id}`)
      .then((r) => { if (live) setArchive(r.data?.archive || null); return r.data?.archive; })
      .catch(() => null);
    // An invoice issued before archiving existed is archived by the PDF
    // request the preview makes at the same moment; look once more after it.
    let timer;
    load().then((a) => { if (!a && live) timer = setTimeout(load, 2500); });
    return () => { live = false; clearTimeout(timer); };
  }, [invoice.id]);

  const order = (invoice.invoice_country || 'AT').toUpperCase() === 'AT'
    ? ['ebinterface', 'xrechnung', 'cii'] : ['xrechnung', 'cii', 'ebinterface'];

  const get = (fmt) => once(async () => {
    setBusy(fmt);
    const err = await downloadFile(`/api/invoices/${invoice.id}/einvoice/${fmt}.xml`,
      `${invoice.invoice_number}_${fmt}.xml`);
    setBusy('');
    if (err) showError(err);
  });

  return (
    <div className={stacked ? 'px-[18px] pb-4 text-xs' : 'px-5 py-2 border-b border-sm-border text-xs'} data-testid="einvoice-actions">
      {/* stacked: one button per line, for a narrow side column. */}
      <div className={stacked ? 'flex flex-col items-stretch gap-1.5' : 'flex flex-wrap items-center gap-1.5'}>
        <span className={stacked ? 'text-ink-muted' : 'text-ink-muted mr-1'}>{t('einv_xml_btn')}:</span>
        {order.map((fmt) => (
          <button
            key={fmt}
            type="button"
            className={`btn-ghost text-xs inline-flex items-center gap-1${stacked ? ' justify-start' : ''}`}
            onClick={() => get(fmt)}
            disabled={!!busy}
            data-testid={`einvoice-${fmt}`}
          >
            {busy === fmt ? <Loader2 size={12} className="animate-spin" /> : <FileCode size={12} />}
            {t(FORMATS[fmt])}
          </button>
        ))}
      </div>
      <p className="text-xs text-ink-muted mt-1">{t('einv_xml_note')}</p>
      {archive?.sha256 && (
        <p className="text-xs text-ink-muted mt-0.5 inline-flex items-center gap-1" data-testid="einvoice-archive"
           title={archive.sha256}>
          <ShieldCheck size={11} /> {t('einv_archived').replace('{hash}', `${archive.sha256.slice(0, 16)}…`)}
        </p>
      )}
    </div>
  );
}
