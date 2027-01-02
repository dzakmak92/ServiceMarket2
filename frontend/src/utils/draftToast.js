import { toast } from 'sonner';

/* Einmal je Entwurf und Verlassen: "gespeichert unter Angebote › Entwürfe". */
const shown = new Set();
export function notifyDraftSaved(id, navigate, t) {
  if (!id || shown.has(id)) return;
  shown.add(id);
  setTimeout(() => shown.delete(id), 4000);
  toast.success(t('cd_saved'), {
    description: t('cd_saved_sub'),
    action: navigate ? { label: t('cd_view'), onClick: () => navigate('/quotes?tab=drafts') } : undefined,
    duration: 5000,
  });
}
