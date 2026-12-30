/* The interface languages held in memory, and the ones fetched on demand.

   `base` is what the main bundle carries (German and English: the default
   and the fallback every `t()` falls back to). `loaders` fetch the others,
   each from its own chunk (contexts/LangContext.js, and the build step in
   plugins/lang-split/loader.js). A language is fetched once; a failed fetch
   is forgotten, so the next attempt tries again.

   Plain JS so langStore.test.mjs can run it under node. */
export function createLangStore(base, loaders = {}) {
  const dicts = { ...base };
  const pending = {};
  return {
    has: (lang) => Boolean(dicts[lang]),
    get: (lang) => dicts[lang],
    canLoad: (lang) => Boolean(dicts[lang] || loaders[lang]),
    load(lang) {
      if (dicts[lang]) return Promise.resolve(dicts[lang]);
      if (!loaders[lang]) return Promise.resolve(null);
      if (!pending[lang]) {
        pending[lang] = Promise.resolve()
          .then(() => loaders[lang]())
          .then((mod) => {
            const all = (mod && mod.default) || mod || {};
            if (!all[lang]) throw new Error(`language ${lang} missing from its chunk`);
            dicts[lang] = all[lang];
            return dicts[lang];
          })
          .finally(() => { delete pending[lang]; });
      }
      return pending[lang];
    },
  };
}
