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
  'boden', 'fenster', 'dach', 'heizung', 'trockenbau', 'maurer', 'abriss', 'tischler', 'umzug',
  'geruest', 'solar', 'gutachter', 'folierung'];

/* The trades a pro can say they offer (onboarding and settings), in the order
   the estimator offers them, with the value `pro_profiles.service_categories`
   has always held. `n` is the number of calculator templates; Sonstiges has
   none, because the catalogue has nothing to price it with. */
export const PRO_TRADES = [
  { cat: 'painting', key: 'maler', n: 33 },
  { cat: 'tiling', key: 'fliesen', n: 17 },
  { cat: 'electrical', key: 'elektrik', n: 40 },
  { cat: 'plumbing', key: 'sanitaer', n: 45 },
  { cat: 'gardening', key: 'garten', n: 46 },
  { cat: 'home_cleaning', key: 'reinigung', n: 19 },
  { cat: 'handyman', key: 'montage', n: 34 },
  { cat: 'flooring', key: 'boden', n: 18 },
  { cat: 'windows', key: 'fenster', n: 22 },
  { cat: 'roofing', key: 'dach', n: 23 },
  { cat: 'hvac', key: 'heizung', n: 27 },
  /* On the picker since catalogue Wave D (newbuild). */
  { cat: 'drywall', key: 'trockenbau', n: 14 },
  { cat: 'masonry', key: 'maurer', n: 23 },
  { cat: 'demolition', key: 'abriss', n: 12 },
  { cat: 'carpentry', key: 'tischler', n: 12 },
  { cat: 'moving', key: 'umzug', n: 11 },
  /* On the picker since catalogue Wave E. */
  { cat: 'scaffolding', key: 'geruest', n: 8 },
  { cat: 'solar', key: 'solar', n: 8 },
  { cat: 'surveying', key: 'gutachter', n: 9 },
  { cat: 'other', key: 'sonstiges', n: 0 },
];

const ALIAS = {
  painting: 'maler', tiling: 'fliesen', flooring: 'boden', electrical: 'elektrik',
  plumbing: 'sanitaer', hvac: 'heizung', gardening: 'garten', home_cleaning: 'reinigung',
  windows: 'fenster', roofing: 'dach',
  drywall: 'trockenbau', masonry: 'maurer', demolition: 'abriss', carpentry: 'tischler',
  moving: 'umzug', scaffolding: 'geruest', solar: 'solar', surveying: 'gutachter',
  cleaning: 'reinigung', handyman: 'montage', locksmith: 'montage', appliance_repair: 'montage',
};

/* Checked in order; the first match wins. Words in German and English, as
   titles come from the catalogue in either. */
const WORDS = [
  ['folierung', /folier|foliert|wrap|vinyl/],
  ['heizung', /heizung|heizkörper|radiator|wärmepumpe|heat pump|kaminofen|fußbodenheiz|solartherm/],
  /* Before Dach: "PV-Anlage Schrägdach" is not roofing. */
  ['solar', /photovoltaik|\bpv\b|pv-|stromspeicher|batteriespeicher|solar/],
  /* Before Boden and Maler: "Estrich entfernen" is demolition, "Wand mauern"
     and "Vorsatzschale" are not painting. */
  ['abriss', /abriss|abbruch|demolition|entkern|ausbrechen/],
  ['trockenbau', /trockenbau|rigips|gipskarton|drywall|vorsatzschale|abgehängt|ständerwand/],
  ['umzug', /umzug|entrümpel|moving|removal|clearance/],
  ['fliesen', /fliese|tile|tiling|terrass|fuge/],
  ['boden', /boden|floor|laminat|parkett|teppich|carpet|estrich/],
  ['fenster', /fenster|window|roll(l)?aden|markise|glas/],
  ['dach', /dach|roof|ziegel|rinne|gutter|kaminkehr/],
  ['elektrik', /elektr|steckdos|licht|lamp|socket|electr|wiring|kabel|sicherung/],
  ['sanitaer', /sanit|bad(?!e)|wc|toilet|dusch|shower|wasser|plumb|heiz|boiler|\btap\b|leak/],
  ['garten', /garten|garden|hecke|hedge|rasen|lawn|baum|tree|pflanz/],
  ['maurer', /maurer|mauern|mauerwerk|durchbruch|masonry|brick/],
  ['tischler', /tischler|joiner|carpent|einbauschrank/],
  ['reinigung', /reinig|clean|putz/],
  ['maler', /mal(er|en)|streich|paint|wall|wand|tapet|wallpaper|lack|coat|spachtel|decke|ceiling/],
  ['montage', /montag|kitchen|küche|möbel|furniture|assembl|fit |fitted|install|tür|door|regal|shelf/],
  /* Last, so "Fassade streichen mit Gerüst" stays a painting job. */
  ['geruest', /gerüst|geruest|scaffold/],
  ['gutachter', /gutacht|sachverständig|energieberat|sanierungsfahrplan|asbest|survey/],
];

export function tradeOf(category, title) {
  const c = (category || '').toLowerCase().trim();
  if (MARKS.includes(c)) return c;
  if (ALIAS[c]) return ALIAS[c];
  const tt = ` ${(title || '').toLowerCase()} `;
  for (const [k, re] of WORDS) if (re.test(tt)) return k;
  return null;
}

/** A stored category ("painting") in the language of the screen; words of the
 *  pro's own stay as they are. */
export const tradeName = (category, t) => {
  const c = (category || '').toLowerCase().trim();
  const key = ALIAS[c] || PRO_TRADES.find((x) => x.cat === c)?.key;
  return key ? t(`trade_${key}`) : category;
};

export default tradeOf;
