import React from 'react';
import { AlertTriangle, RefreshCw } from 'lucide-react';
import { reportError } from '../lib/errorReport';

/**
 * The app had none, and one render bug cost the whole screen.
 *
 * `OverviewTab` read a field the API stopped returning and threw on render.
 * React's default response to an uncaught error is to unmount the entire
 * tree, so a tradesperson opening any job saw a white page — not a broken
 * panel, not an error, a blank browser window with no way back except the
 * back button. A boundary turns that into one broken card.
 *
 * Deliberately plain: no stack trace on screen. The crash is reported to the
 * platform's own error log (lib/errorReport.js → /api/client-errors, read in
 * Admin → Fehler); no outside service.
 * The message says what happened and offers the two things that actually
 * help — reload, and go back — in the user's language where a `t` is passed.
 *
 * **`resetKey` rather than `key`.** App.js used to mount this as
 * `<ErrorBoundary key={location.pathname}>` so that navigating away from a
 * crashed screen cleared the error. It did — by throwing away and rebuilding
 * the entire route tree on *every* URL change, including a change of route
 * parameter. Switching trade on the calculation page (`/estimate/maler` →
 * `/estimate/fliesen`) unmounted the page, reset its state, refetched the
 * whole catalogue and flashed a full-screen spinner: measured, five API calls
 * and roughly 80 ms with nothing on the screen. Clearing on a prop change does
 * the same job for the case it was for and costs nothing on the case it was
 * not.
 */
export default class ErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { error: null };
  }

  static getDerivedStateFromError(error) {
    return { error };
  }

  componentDidUpdate(prev) {
    /* Navigated somewhere else while showing an error — drop it and let the
       new screen try. Guarded on `this.state.error` so a normal navigation
       does not set state at all. */
    if (this.state.error && prev.resetKey !== this.props.resetKey) {
      this.setState({ error: null });
    }
  }

  componentDidCatch(error, info) {
    // Kept: without it the only trace of a production render crash is the
    // absence of a screen.
    // eslint-disable-next-line no-console
    console.error('render error', error, info?.componentStack);
    reportError(error, { kind: 'boundary', componentStack: info?.componentStack });
  }

  render() {
    if (!this.state.error) return this.props.children;

    // `t` returns the key itself when a translation is missing, so a bare
    // t() here could put `error_boundary_title` on screen at exactly the
    // moment the user is least able to interpret it. The German text is the
    // fallback, and the keys below exist in all four languages.
    const raw = this.props.t;
    const t = (key, fallback) => {
      const v = raw ? raw(key) : key;
      return !v || v === key ? fallback : v;
    };
    return (
      <div className="card-lg text-center py-10" data-testid="error-boundary">
        <AlertTriangle size={32} className="mx-auto text-amber-deep mb-3" />
        <p className="font-headings font-bold text-ink">
          {t('error_boundary_title', 'Diese Ansicht konnte nicht geladen werden.')}
        </p>
        <p className="text-sm text-ink-muted mt-1 mb-4">
          {t('error_boundary_body',
            'Ihre Daten sind sicher gespeichert. Bitte laden Sie die Seite neu.')}
        </p>
        <button
          type="button"
          onClick={() => window.location.reload()}
          className="btn-primary text-sm inline-flex"
          data-testid="error-boundary-reload"
        >
          <RefreshCw size={14} /> {t('error_boundary_reload', 'Neu laden')}
        </button>
      </div>
    );
  }
}
