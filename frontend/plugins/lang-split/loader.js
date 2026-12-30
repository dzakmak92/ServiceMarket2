/* Webpack pre-loader: one language bundle out of src/translations/index.js.

   The translations file holds all four languages in one object
   (`const t = { en: {...}, de: {...}, tr: {...}, es: {...} }`), about
   1.1 MB of source, and was the largest single part of the main bundle.
   Imported as `index.js?only=de,en` this loader keeps only the named
   languages, so LangContext ships German (default) and English (fallback)
   in the main bundle and fetches Turkish and Spanish on demand from
   `index.js?only=tr` and `?only=es`, each its own chunk.

   The file itself stays one file, edited as before: every package adds its
   own block at the end of each language object. Without `?only=` the
   source passes through untouched, so node tests and any other import see
   the whole file. A file whose shape this loader does not recognise (see
   splitLanguages) fails the build rather than shipping a language short. */
const parser = require('@babel/parser');

const LANG_RE = /^[a-z]{2}$/;

/* The file must be exactly `const <name> = { <lang>: { ... }, ... };`
   followed by `export default <name>;`, nothing else. Anything more (an
   import, a helper constant the strings use, a `t.de.x = ...` patch after
   the object) would be dropped from the cut-out languages without a word,
   so it fails the build instead. */
function splitLanguages(source, keep) {
  const ast = parser.parse(source, { sourceType: 'module', plugins: ['jsx'] });
  const body = ast.program.body;
  const [decl, exp] = body;
  const d = decl && decl.type === 'VariableDeclaration' && decl.declarations.length === 1
    ? decl.declarations[0] : null;
  if (!d || d.id.type !== 'Identifier' || !d.init || d.init.type !== 'ObjectExpression') {
    throw new Error('lang-split: no `const t = { ... }` object at the top of the translations file');
  }
  const varName = d.id.name;
  if (body.length !== 2 || !exp || exp.type !== 'ExportDefaultDeclaration'
      || exp.declaration.type !== 'Identifier' || exp.declaration.name !== varName) {
    throw new Error(`lang-split: the translations file must hold only \`const ${varName} = {...}\` `
      + `and \`export default ${varName};\`; anything else would be lost from the language chunks`);
  }
  const props = d.init.properties;
  const found = new Set();
  const kept = [];
  for (const p of props) {
    const name = p.type === 'ObjectProperty' && (p.key.type === 'Identifier' ? p.key.name
      : p.key.type === 'StringLiteral' ? p.key.value : null);
    if (!name || p.value.type !== 'ObjectExpression') {
      throw new Error('lang-split: unexpected entry in the translations object');
    }
    found.add(name);
    if (keep.includes(name)) kept.push(source.slice(p.start, p.end));
  }
  const missing = keep.filter((l) => !found.has(l));
  if (missing.length) throw new Error(`lang-split: language(s) not in the file: ${missing.join(', ')}`);
  return `const t = {\n${kept.map((k) => `  ${k},`).join('\n')}\n};\n\nexport default t;\n`;
}

function langSplitLoader(source) {
  const q = new URLSearchParams((this.resourceQuery || '').replace(/^\?/, ''));
  const only = q.get('only');
  if (!only) return source;
  const keep = only.split(',').map((s) => s.trim()).filter(Boolean);
  if (!keep.length || !keep.every((l) => LANG_RE.test(l))) {
    throw new Error(`lang-split: bad ?only=${only}`);
  }
  return splitLanguages(source, keep);
}

module.exports = langSplitLoader;
module.exports.splitLanguages = splitLanguages;
