/**
 * Which trade mark to draw for a job or a quote.
 *
 * `jobs.category` holds two vocabularies: the estimator writes its own keys
 * ("maler", "fliesen", "montage" …) and the marketplace writes English ones
 * ("painting", "tiling" …). Older jobs have no category at all, so the title
 * is the last resort — "Interior walls, two coats" is a painting job whatever
 * the column says.
 */
const MARKS = ['maler', 'fliesen', 'elektrik', 'sanitaer', 'garten', 'reinigung', 'montage',
  'boden', 'fenster', 'dach', 'heizung', 'folierung'];

/* The trades a pro can say they offer (onboarding and settings), in the order
   the estimator offers them, with the value `pro_profiles.service_categories`
   has always held. `n` is the number of calculator templates; Sonstiges has
   none, because the catalogue has nothing to price it with. */
export const PRO_TRADES = [
  { cat: 'painting', key: 'maler', n: 19 },
  { cat: 'tiling', key: 'fliesen', n: 13 },
  { cat: 'electrical', key: 'elektrik', n: 17 },
  { cat: 'plumbing', key: 'sanitaer', n: 20 },
  { cat: 'gardening', key: 'garten', n: 20 },
  { cat: 'home_cleaning', key: 'reinigung', n: 9 },
  { cat: 'handyman', key: 'montage', n: 11 },
  { cat: 'flooring', key: 'boden', n: 7 },
  { cat: 'windows', key: 'fenster', n: 4 },
  { cat: 'roofing', key: 'dach', n: 4 },
  { cat: 'hvac', key: 'heizung', n: 4 },
  { cat: 'other', key: 'sonstiges', n: 0 },
];

const ALIAS = {
  painting: 'maler', tiling: 'fliesen', flooring: 'boden', electrical: 'elektrik',
  plumbing: 'sanitaer', hvac: 'heizung', gardening: 'garten', home_cleaning: 'reinigung',
  windows: 'fenster', roofing: 'dach',
  cleaning: 'reinigung', handyman: 'montage', carpentry: 'montage', moving: 'montage',
  locksmith: 'montage', appliance_repair: 'montage',
};

/* Checked in order; the first match wins. Words in German and English, as
   titles come from the catalogue in either. */
const WORDS = [
  ['folierung', /folier|foliert|wrap|vinyl/],
  ['heizung', /heizung|heizkörper|radiator|wärmepumpe|heat pump|kaminofen|fußbodenheiz/],
  ['fliesen', /fliese|tile|tiling|terrass|fuge/],
  ['boden', /boden|floor|laminat|parkett|teppich|carpet|estrich/],
  ['fenster', /fenster|window|roll(l)?aden|markise|glas/],
  ['dach', /dach|roof|ziegel|rinne|gutter|kaminkehr/],
  ['elektrik', /elektr|steckdos|licht|lamp|socket|electr|wiring|kabel|sicherung/],
  ['sanitaer', /sanit|bad(?!e)|wc|toilet|dusch|shower|wasser|plumb|heiz|boiler|\btap\b|leak/],
  ['garten', /garten|garden|hecke|hedge|rasen|lawn|baum|tree|pflanz/],
  ['reinigung', /reinig|clean|putz/],
  ['maler', /mal(er|en)|streich|paint|wall|wand|tapet|wallpaper|lack|coat|spachtel|decke|ceiling/],
  ['montage', /montag|kitchen|küche|möbel|furniture|assembl|fit |fitted|install|tür|door|regal|shelf/],
];

export function tradeOf(category, title) {
  const c = (category || '').toLowerCase().trim();
  if (MARKS.includes(c)) return c;
  if (ALIAS[c]) return ALIAS[c];
  const tt = ` ${(title || '').toLowerCase()} `;
  for (const [k, re] of WORDS) if (re.test(tt)) return k;
  return null;
}

export default tradeOf;
