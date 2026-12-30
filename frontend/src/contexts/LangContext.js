import React, { createContext, useContext, useState, useCallback, useEffect, useRef } from 'react';
// German and English only (W3 performance): Turkish and Spanish were a
// quarter of the main bundle each and are fetched when chosen. The query is
// read by plugins/lang-split/loader.js at build time.
import baseTranslations from '../translations/index.js?only=de,en';
import { createLangStore } from '../utils/langStore';
import { setDurationUnits, dateLocale } from '../utils/schedule';
import { setMoneyLocale } from '../utils/money';
import { setErrorLang } from '../api/client';

const LangContext = createContext(null);

const SUPPORTED = ['de', 'en', 'tr', 'es'];

const store = createLangStore(baseTranslations, {
  tr: () => import(/* webpackChunkName: "lang-tr" */ '../translations/index.js?only=tr'),
  es: () => import(/* webpackChunkName: "lang-es" */ '../translations/index.js?only=es'),
});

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
  /* A language that is not in the main bundle is fetched before it is
     switched to, so the screen never shows a mix of two languages. The last
     request wins when two follow each other quickly. A failed fetch (offline)
     switches anyway: `t` then falls back to English, as for a missing key. */
  const wanted = useRef(lang);
  const setLang = useCallback((next) => {
    wanted.current = next;
    if (store.has(next)) { setLangNow(next); return; }
    store.load(next).catch(() => null).then(() => {
      if (wanted.current === next) setLangNow(next);
    });
  }, []);
  // The first language of this visit, when it is one fetched on demand.
  const [firstReady, setFirstReady] = useState(() => store.has(lang));
  useEffect(() => {
    if (firstReady) return undefined;
    let live = true;
    store.load(lang).catch(() => null).then(() => { if (live) setFirstReady(true); });
    return () => { live = false; };
  }, [firstReady, lang]);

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

  const changeLang = useCallback((newLang) => {
    setLang(newLang);
    localStorage.setItem('sm_lang', newLang);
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
    if (wanted.current !== accountLang) setLang(accountLang);
  }, [setLang]);

  const t = useCallback((key, vars = {}) => {
    const str = store.get(lang)?.[key] || store.get('en')?.[key] || key;
    return Object.entries(vars).reduce((acc, [k, v]) => acc.replace(`{${k}}`, v), str);
  }, [lang]);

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
