import React, { useCallback, useEffect, useState } from 'react';
import { toast } from 'sonner';
import api from '../../../api/client';
import { buildCostText, errText } from './lib';
import { Modal } from './parts';

/* Vorschauen bauen (migration 105): queue a preview build for every
   recipient of this campaign without a live preview. The demo_build_queue
   job starts them within the monthly build budget and the concurrency
   limit (Prospector settings); what does not fit waits. Before queueing,
   the owner sees how many, and what it may cost from the figures the
   server has (the budget per build, the average of finished builds, what
   is left of the month) – never a price of its own. Queued builds can be
   cancelled; a build that started runs on. */
export default function BuildQueueDialog({ cid, onClose, onChanged }) {
  const [b, setB] = useState(null);
  const [failed, setFailed] = useState(null);
  const [busy, setBusy] = useState(false);
  const url = `/api/outreach/campaigns/${cid}/builds`;
  const load = useCallback(() => {
    setFailed(null);
    api.get(url).then(({ data }) => setB(data)).catch((e) => setFailed(errText(e)));
  }, [url]);
  useEffect(load, [load]);
  const queue = async () => {
    setBusy(true);
    try {
      const { data } = await api.post(url, { expected: b.candidates });
      setB(data);
      toast.success(`${data.added} Vorschau${data.added === 1 ? '' : 'en'} in der Warteschlange`);
      onChanged?.();
    } catch (e) {
      toast.error(errText(e));
      load();
    } finally { setBusy(false); }
  };
  const cancel = async () => {
    if (!window.confirm('Wartende Vorschau-Builds abbrechen? Builds, die schon laufen, laufen weiter.')) return;
    setBusy(true);
    try {
      const { data } = await api.delete(url);
      setB(data);
      toast.success(`${data.cancelled} abgebrochen`);
      onChanged?.();
    } catch (e) { toast.error(errText(e)); } finally { setBusy(false); }
  };
  const q = b?.queue || {};
  return (
    <Modal title="Vorschauen bauen" sub="Für alle Empfänger ohne aktuelle Vorschau-Seite, nacheinander im Hintergrund."
      onClose={onClose} testid="build-queue"
      foot={<>
        <button type="button" className="btn secondary" onClick={onClose}>Schließen</button>
        {q.queued > 0 && <button type="button" className="btn secondary" onClick={cancel} disabled={busy} data-testid="build-queue-cancel">
          Wartende abbrechen ({q.queued})</button>}
        <button type="button" className="btn primary" onClick={queue} disabled={busy || !b || !b.candidates || !b.builder}
          data-testid="build-queue-go">{b?.candidates ? `${b.candidates} in die Warteschlange` : 'Nichts zu bauen'}</button>
      </>}>
      {failed && !b ? (
        <div className="okform" role="alert" data-testid="build-queue-error">
          <p>Die Übersicht konnte nicht geladen werden: {failed}</p>
          <button type="button" className="btn secondary" onClick={load}>Erneut laden</button>
        </div>
      ) : !b ? <p className="meta">Lädt …</p> : (
        <div className="okform">
          <p data-testid="build-queue-cost">{buildCostText(b.cost)}</p>
          {!b.builder && <p className="cap">Der Website-Builder ist auf diesem Server nicht eingerichtet: Builds warten, bis er es ist.</p>}
          <p className="cap">Grenzen: höchstens {b.limits.max_concurrent} gleichzeitig (jetzt {b.limits.running}), Monatsbudget {b.limits.monthly_usd} USD.
            {' '}Der Hintergrund-Lauf startet alle zehn Minuten, was in diese Grenzen passt; der Rest wartet –
            ist das Monatsbudget aufgebraucht, starten wartende Builds im nächsten Monat und gehen auf dessen Budget.
            Wird ein Empfänger entfernt, die Kampagne abgeschlossen oder der Entwurf gelöscht, fallen seine wartenden Builds weg.</p>
          {(q.queued > 0 || q.started > 0 || q.done > 0 || q.failed > 0) && (
            <p className="cap" data-testid="build-queue-state">Warteschlange dieser Kampagne: {q.queued} wartend · {q.started} laufend · {q.done} fertig
              {q.failed ? ` · ${q.failed} fehlgeschlagen` : ''}{q.skipped ? ` · ${q.skipped} übersprungen` : ''}{q.cancelled ? ` · ${q.cancelled} abgebrochen` : ''}</p>
          )}
          {b.waiting_reason && <p className="cap" role="status">{b.waiting_reason}</p>}
        </div>
      )}
    </Modal>
  );
}
