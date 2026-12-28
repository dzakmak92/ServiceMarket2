import React from 'react';

/**
 * One mark per trade, drawn rather than imported.
 *
 * The estimator's tiles carry a lucide icon each, which is fine at 64 px behind
 * a heading and wrong at 19 px inside a 30 px tile: a paintbrush and a wrench
 * are the same grey smudge at that size. These are drawn on a 32 px box at
 * stroke 2 and checked at 19 px, which is the only size the onboarding row
 * ever renders them at.
 *
 * `reinigung` is soap bubbles rather than the spray bottle the first draft
 * used — a bottle at 19 px reads as a bottle of something, and the trade two
 * rows away is Sanitär.
 */
const PATHS = {
  maler: (
    <>
      <rect x="3" y="5" width="17" height="8" rx="2.5" />
      <path d="M20 9h4a2 2 0 0 1 2 2v3a2 2 0 0 1-2 2h-8v4" />
      <rect x="13" y="20" width="6" height="9" rx="2" />
    </>
  ),
  fliesen: (
    <>
      <rect x="4" y="4" width="10" height="10" rx="1" />
      <rect x="18" y="4" width="10" height="10" rx="1" />
      <rect x="4" y="18" width="10" height="10" rx="1" />
      <rect x="18" y="18" width="10" height="10" rx="1" />
    </>
  ),
  elektrik: <path d="M18 3 7 18h7l-2 11 11-15h-7z" />,
  sanitaer: <path d="M16 3s9 9.5 9 15a9 9 0 0 1-18 0c0-5.5 9-15 9-15z" />,
  /* Two leaves off a stem. The first draft hung both leaves from the same
     point at the bottom, which made a 24 × 15 shape where the other six
     average 23.9 tall — 63 % of the height, and next to them it read as a
     smaller icon rather than a different one. Staggering the leaves up the
     stem gives 24 × 25, within 5 % of the rest. */
  garten: (
    <>
      <path d="M16 17c0-7 5-12 12-13 0 7-5 12-12 13z" />
      <path d="M16 26c0-7-5-12-12-13 0 7 5 12 12 13z" />
      <path d="M16 29V14" />
    </>
  ),
  reinigung: (
    <>
      <circle cx="11" cy="20" r="8" />
      <circle cx="23" cy="12" r="5" />
      <circle cx="25" cy="24" r="3.5" />
      <path d="M8 18a3 3 0 0 1 3-3" />
    </>
  ),
  /* Eine stehende Folienrolle, von der seitlich eine Bahn abgerollt ist, mit
     umgeschlagener Ecke: so sieht Folie in der Werkstatt aus. Liegend mit
     hängender Bahn las sie sich als Küchenrolle. */
  folierung: (
    <>
      <ellipse cx="9" cy="6.5" rx="4" ry="2" />
      <path d="M5 6.5v19a4 2 0 0 0 8 0v-19" />
      <path d="M13 8.5h14v13l-4.5 4.5H13" />
      <path d="M22.5 26v-4.5H27" />
    </>
  ),
  montage: (
    <path d="M22 4a7 7 0 0 0-8.6 9.3L4 22.7 9.3 28l9.4-9.4A7 7 0 0 0 28 10l-4 4-4-4 4-4a7 7 0
             0 0-2-2z" />
  ),
  /* Planks laid in a staggered bond: the joints, not the boards, are what
     reads as a floor at 19 px. */
  boden: (
    <>
      <rect x="4" y="7" width="24" height="18" rx="2" />
      <path d="M4 13h24M4 19h24M13 7v6M21 13v6M10 19v6" />
    </>
  ),
  fenster: (
    <>
      <rect x="6" y="4" width="20" height="24" rx="1.5" />
      <path d="M16 4v24M6 15h20" />
    </>
  ),
  dach: (
    <>
      <path d="M3 17 16 6l13 11" />
      <path d="M7 14v13h18V14" />
      <path d="M21 9V5h3v6.5" />
    </>
  ),
  heizung: (
    <>
      <rect x="4" y="7" width="24" height="17" rx="2.5" />
      <path d="M10 7v17M16 7v17M22 7v17M8 24v3M24 24v3" />
    </>
  ),
  /* The five trades on the picker since catalogue Wave D, drawn the same way
     (32 px box, stroke 2, checked at 19 px). */
  /* A plasterboard on its stud, with the screw heads that tell it from a
     window or a radiator. */
  trockenbau: (
    <>
      <rect x="5" y="4" width="22" height="24" rx="1.5" />
      <path d="M16 4v24" />
      <circle cx="10.5" cy="9" r="1" />
      <circle cx="10.5" cy="23" r="1" />
      <circle cx="21.5" cy="9" r="1" />
      <circle cx="21.5" cy="23" r="1" />
    </>
  ),
  /* Bricks in a running bond, each its own block — the gaps, not lines
     across one board, are what tells it from the Boden planks. */
  maurer: (
    <>
      <rect x="3" y="6" width="12" height="6" rx="1" />
      <rect x="17" y="6" width="12" height="6" rx="1" />
      <rect x="3" y="14" width="5" height="6" rx="1" />
      <rect x="10" y="14" width="12" height="6" rx="1" />
      <rect x="24" y="14" width="5" height="6" rx="1" />
      <rect x="3" y="22" width="12" height="6" rx="1" />
      <rect x="17" y="22" width="12" height="6" rx="1" />
    </>
  ),
  /* A sledgehammer. */
  abriss: (
    <>
      <path d="M17 4l11 11-4.5 4.5-11-11z" />
      <path d="M15.2 12.8 4 24l4 4 11.2-11.2" />
    </>
  ),
  /* The end grain of a log: rings read as wood at any size. */
  tischler: (
    <>
      <circle cx="16" cy="16" r="12" />
      <circle cx="16" cy="16" r="7" />
      <circle cx="16" cy="16" r="2.5" />
    </>
  ),
  /* A taped moving box. */
  umzug: (
    <>
      <path d="M4 10 16 4l12 6v13l-12 6-12-6z" />
      <path d="M4 10l12 6 12-6M16 16v13" />
      <path d="M10 7l12 6" />
    </>
  ),
  /* The three trades on the picker since catalogue Wave E, drawn the same
     way. A scaffold bay: two standards, three decks and the diagonal brace
     that tells it from the Heizung radiator's upright fins. */
  geruest: (
    <>
      <path d="M7 4v24M25 4v24" />
      <path d="M7 9h18M7 18.5h18M4 28h24" />
      <path d="M7 18.5 25 9" />
    </>
  ),
  /* A tilted PV module on its stand: the grid reads as cells at 19 px. */
  solar: (
    <>
      <path d="M9 6h19l-5 15H4z" />
      <path d="M6.5 13.5h19M15.5 6l-5 15M22 6l-5 15" />
      <path d="M14 21v6M9 27h10" />
    </>
  ),
  /* A magnifying glass with a tick: the survey that checks. */
  gutachter: (
    <>
      <circle cx="13.5" cy="13.5" r="9" />
      <path d="M20 20l8 8" />
      <path d="M9.5 13.5l3 3 5-5.5" />
    </>
  ),
  /* Work without a calculator: three dots, the shape every phone uses for
     "more". */
  sonstiges: (
    <>
      <circle cx="8" cy="16" r="2.5" />
      <circle cx="16" cy="16" r="2.5" />
      <circle cx="24" cy="16" r="2.5" />
    </>
  ),
};

export default function TradeMark({ trade, size = 19, className = '' }) {
  const d = PATHS[trade];
  if (!d) return null;
  return (
    <svg viewBox="0 0 32 32" width={size} height={size} aria-hidden="true"
         className={className} fill="none" stroke="currentColor" strokeWidth="2"
         strokeLinecap="round" strokeLinejoin="round">
      {d}
    </svg>
  );
}
