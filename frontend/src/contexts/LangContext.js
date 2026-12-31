import React, { createContext, useContext, useState, useCallback, useEffect, useRef } from 'react';
import { toast } from 'sonner';
// German and English only (W3 performance): Turkish and Spanish were a
// quarter of the main bundle each and are fetched when chosen. The query is
// read by plugins/lang-split/loader.js at build time.
import baseTranslations from '../translations/index.js?only=de,en';
import { createLangStore, createLangSwitcher } from '../utils/langStore';
import { withChunkReload } from '../utils/lazyPage';
import { setDurationUnits, dateLocale } from '../utils/schedule';
import { setMoneyLocale } from '../utils/money';
import { setErrorLang } from '../api/client';

const LangContext = createContext(null);

const SUPPORTED = ['de', 'en', 'tr', 'es'];

/* Through the same guard as the lazy pages: a tab still holding the old
   index after a deploy asks for a language chunk that no longer exists, and
   reloads once instead of failing. */
const store = createLangStore(baseTranslations, {
  tr: withChunkReload(() => import(/* webpackChunkName: "lang-tr" */ '../translations/index.js?only=tr')),
  es: withChunkReload(() => import(/* webpackChunkName: "lang-es" */ '../translations/index.js?only=es')),
});

function deviceStorage() {
  try { return window.localStorage; } catch { return null; }
}

// The product is de-AT first. Defaulting to English put every Austrian and
// German tradesperson — the whole target audience — into a language they did
// not ask for, on a screen where the language switcher is in a menu.
//
// `sm_lang` means the person picked a language on *this device*, so it wins
// over everything, including their account. Its absence is what lets
// `adoptAccountLang` step in below.
function initialLang() {
  const stored = localStorage.getItem('sm_lang');
  if (SUPPORTED.includes(stored)) return stored;
  const browser = (navigator.languages || [navigator.language || ''])
    .map((l) => String(l).slice(0, 2).toLowerCase())
    .find((l) => SUPPORTED.includes(l));
  return browser || 'de';
}

export function LangProvider({ children }) {
  const [lang, setLangNow] = useState(initialLang);
  /* Bumped whenever a language is shown, so `t` changes identity and the
     screen re-renders even when the language code did not change (a
     dictionary that arrived late, or a retry of the language already set). */
  const [dictVersion, setDictVersion] = useState(0);
  const [firstReady, setFirstReady] = useState(() => store.has(lang));
  // A first-visit language whose fetch failed: fetched again once online.
  const [retryLang, setRetryLang] = useState(null);
  // The language whose fetch just failed, told to the user once.
  const [failedLang, setFailedLang] = useState(null);

  /* A language that is not in the main bundle is fetched before it is
     switched to, so the screen never shows a mix of two languages, and the
     last choice wins (utils/langStore.createLangSwitcher). A failed fetch
     keeps the language on screen and says so; on the very first visit it
     shows English, the language every missing word falls back to anyway,
     and tries again when the browser is back online. */
  const switcher = useRef(null);
  if (!switcher.current) {
    switcher.current = createLangSwitcher(store, {
      initial: lang,
      storage: deviceStorage(),
      show: (l) => {
        setLangNow(l);
        setDictVersion((v) => v + 1);
        setFirstReady(true);
      },
      failed: (l) => setFailedLang({ lang: l, at: Date.now() }),
    });
  }
  const setLang = useCallback((next, opts) => switcher.current.choose(next, opts), []);

  // The first language of this visit, when it is one fetched on demand.
  useEffect(() => {
    if (firstReady) return;
    const first = switcher.current.wanted();
    switcher.current.choose(first).then((res) => {
      if (res === 'failed') setRetryLang(first);
    });
  }, [firstReady]);

  useEffect(() => {
    if (!retryLang || typeof window === 'undefined') return undefined;
    const again = () => {
      switcher.current.choose(retryLang).then((res) => {
        if (res !== 'failed') setRetryLang(null);
      });
    };
    window.addEventListener('online', again);
    return () => window.removeEventListener('online', again);
  }, [retryLang]);

  /* Keep the schedule module's unit words in step with the interface
     language — "8 h 30 min" was hardcoded and read the same in all four.
     Set during render, not in an effect: durationLabel is called by children
     on this same pass, and an effect runs after they have already drawn, so
     the first paint after a language change would carry the old units. */
  const units = store.get(lang) || store.get('en');
  setDurationUnits({ h: units?.unit_h || 'h', min: units?.unit_min || 'min' });

  /* Same arrangement for amounts and dates: every screen formatted them in
     de-AT regardless of the chosen language. Registered during render for
     the same reason as the units above. */
  setMoneyLocale(dateLocale(lang));
  setErrorLang(lang, units);

  /* A choice from the menu. Saved for this device before the fetch (so a
     reload by the chunk guard keeps it) and put back if the fetch fails. */
  const changeLang = useCallback((newLang) => {
    setRetryLang(null);
    setLang(newLang, { save: true });
  }, [setLang]);

  /* The language the account was created in, applied when this device has no
     opinion of its own.

     Onboarding asks for a language on its very first screen and saves it to
     the account — and nothing ever read it back. A tradesperson who chose
     Turkish got Turkish only for as long as that browser kept its
     localStorage: a new phone, a private window or a cleared cache put them
     back into whatever their browser reported, which for the whole target
     audience means German and for everyone else means English. They had
     answered the question and the app forgot.

     It does not overwrite `sm_lang`. Picking a language from the menu is a
     statement about this device and stays one; this only fills the silence. */
  const adoptAccountLang = useCallback((accountLang) => {
    if (!SUPPORTED.includes(accountLang)) return;
    if (localStorage.getItem('sm_lang')) return;
    if (switcher.current.wanted() !== accountLang) setLang(accountLang);
  }, [setLang]);

  const t = useCallback((key, vars = {}) => {
    const str = store.get(lang)?.[key] || store.get('en')?.[key] || key;
    return Object.entries(vars).reduce((acc, [k, v]) => acc.replace(`{${k}}`, v), str);
    // dictVersion: a dictionary that arrived for the current code re-renders.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [lang, dictVersion]);

  /* Told after the render, in the language on screen: the toaster is a
     child of this provider and only listens once it is mounted. */
  const told = useRef(null);
  useEffect(() => {
    if (!failedLang || told.current === failedLang) return;
    told.current = failedLang;
    toast.error(t('w3p_lang_failed'));
  }, [failedLang, t]);

  if (!firstReady) {
    return (
      <div className="min-h-screen bg-cream flex items-center justify-center" aria-busy="true">
        <div className="w-10 h-10 border-2 border-teal/30 border-t-teal rounded-full animate-spin" />
      </div>
    );
  }

  return (
    <LangContext.Provider value={{ lang, changeLang, adoptAccountLang, t }}>
      {children}
    </LangContext.Provider>
  );
}

export function useLang() {
  return useContext(LangContext);
}
