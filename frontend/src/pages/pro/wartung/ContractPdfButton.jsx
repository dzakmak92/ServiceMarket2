import React, { useState } from 'react';
import { FileText, Loader2 } from 'lucide-react';
import { openContractPdf } from '../../../utils/openPdf';

/* The Vertragsübersicht button (W3-DATA). The PDF is fetched with the
   session and opened in a new tab; when that fails the tab closes again,
   so the reason is shown next to the button instead of nothing at all. */
export default function ContractPdfButton({ id, t, label, className, style, iconSize = 17, testid = 'contract-overview-pdf' }) {
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  const open = async () => {
    setBusy(true);
    setFailed(false);
    try {
      await openContractPdf(id);
    } catch (e) {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  };
  return (
    <span className="inline-flex items-center gap-2 flex-wrap">
      <button type="button" onClick={open} disabled={busy} className={className} style={style} data-testid={testid}>
        {busy
          ? <Loader2 size={iconSize} className="animate-spin" aria-hidden="true" />
          : <FileText size={iconSize} aria-hidden="true" />}
        {label}
      </button>
      {failed && (
        <span role="alert" className="text-[12.5px] font-normal text-red-warn" data-testid={`${testid}-error`}>
          {t('w3d_contract_pdf_error')}
        </span>
      )}
    </span>
  );
}
