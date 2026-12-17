# Design system for trade websites

Hand-written rules, grounded in the reference data (numbers below are from the first batches;
the current figures are in `findings-overview.md` and the trade files). Revise this file when a
new batch or the visual review (Pass B) changes the picture, and note the reason in the changelog
at the bottom.

## Contents
1. What the data says about the market's look
1b. What the best sites look like (rendered review)
1c. Top-100 review: what separates the best from the merely good
1d. Trades 11–30: playbooks by trade group
2. Three style directions
3. Tokens
4. Typography
5. Colour
6. Layout and components
7. Motion system
8. Images and media
9. Anti-patterns
10. Changelog

## 1. What the data says about the market's look

Good trade sites in AT/DE look alike, which is the opening for an eye-catcher:

- **Fonts:** Roboto and Open Sans are the main font on about four in ten good sites; Inter,
  Montserrat and Poppins follow. Typography is the cheapest way to look different.
- **Colour:** blue is the primary family on almost 40% (Reinigung over 50%), green leads only in
  Garten (~48%), red is strong in Elektro, Boden and Fliesen, yellow/amber in Sanitär and Heizung.
- **Shape:** 3–8 px corners dominate (~58%); shadows (~80%) and gradients (~65%) are everywhere.
- **Motion:** ~72% animate, but almost always the same Elementor/animate.css zoom-in and fade-in on
  every block; ~45% still run a slider and ~33% parallax. Only ~41% respect `prefers-reduced-motion`.
- **Builders:** WordPress on ~46% (Elementor ~19%, Hello Elementor the most common theme, then
  Divi, Astra, Enfold, Avada), so median sites carry 8 scripts, 4 stylesheets and ~124 KB of HTML,
  and answer in ~2.4 s.
- **Conversion basics** are common but not universal: tap-to-call ~74%, homepage form ~48%,
  WhatsApp ~16%, online booking ~5%.
- **What travels with success:** reviews shown on the page (×2.3 among top performers), FAQ with
  schema, WhatsApp, concrete numbers (projects, clients, years), video, social links, opening
  hours, the town in the H1, fixed or transparent prices ("Festpreis" ×1.6).

So: keep the conversion basics everyone has, add the success markers most sites lack, and be
visibly different in type, colour and motion quality, not in quantity of effects.

## 1b. What the best sites look like (rendered review)

Pass B rendered the ~30 strongest sites per trade (well-reviewed businesses with the most modern
markup) in a browser and put their heroes on contact sheets. The hand-picked exemplars with reasons
are at the end of each trade file. What the most striking ones share:

- **The hero formula.** Eyebrow line in small caps ("ELEKTRO-MEISTERBETRIEB IN KETSCH") → big H1
  with trade + town, where the town or one key word is set off by the accent colour, a marker
  highlight, an underline or italics → one or two sentences → a filled primary CTA plus a phone or
  WhatsApp button → a **trust row** (Google ★ rating with count, "Meisterbetrieb der HWK", Innung,
  years) → often a **stats strip** of 3–4 big numbers at the bottom edge of the hero.
- **Something real or useful beside the H1:** the owner or team as a photo (cut-out or in a card with
  name and role), a **lead quiz** card ("Angebot in 60 Sekunden", "Schritt 1 von 4: Worum geht es?",
  icon tiles, then contact details) or a **price card** ("ab 120 €", "Festpreis in 1 Minute"). Quizzes
  appear in every trade among the best sites; calculators carry lift in Elektro (×1.9), Sanitär and Heizung.
- **Dark premium heroes** (charcoal or navy with gold, yellow or orange accents, serif or condensed
  caps display type) are over-represented among the most striking sites; warm light editorial
  layouts are the other strong family. Plain white-with-blue-button heroes rarely stand out.
- **Short, confident claims beat sentences:** "Mehr als Fliesen.", "Wir können Glas.", "Neue Fuge statt
  neues Bad.", "Ein Anruf. Alles erledigt.", "Rundum Garten.", "Eine Firma. Ein Festpreis."
- **One signature idea per site** makes it memorable. Examples:
  - a Winter/Sommer toggle with a 21° dial (Klima);
  - a squeegee wipe reveal (Glas, Reinigung);
  - the illuminated product as the hero image (Werbetechnik);
  - a mascot (Sanitär).
- **Supporting bands:** a top info bar ("HEUTE: Schnelle Terminvergabe", "Notdienst 24/7", "Heute
  geöffnet bis 18 Uhr") and a ticker or marquee of services and USPs under the hero.
- **Display fonts on standout sites:** Bricolage Grotesque, Archivo, Barlow Condensed, Oswald,
  Bebas Neue, Cal Sans, Geist, Space Grotesk, Sora, Plus Jakarta Sans, Manrope; serifs Fraunces,
  Cormorant Garamond, Playfair Display, Instrument Serif.
- **The most common first-impression failure is not design:**
  - a consent banner appeared on 45% of even these best sites;
  - about one in eight heroes was fully covered by a cookie wall;
  - a few showed a bot challenge ("Confirm you are human") instead of the site.

  A site that needs no banner (`legal-at-de.md` §3) wins this moment for free. Median LCP of these
  sites was 2.6 s, so under 2 s is a visible edge.

## 1c. Top-100 review: what separates the best from the merely good

Pass B was widened to the ~100 strongest sites per trade: 931 rendered sites in the first 10 trades,
each reviewed by eye on desktop and mobile. The per-trade notes, hero formulas and anti-patterns are
in each trade file under "What the rendered review taught". What holds across trades:

- **Speed is the cheapest edge.** Even among the best sites, median LCP was 3.2 s and only 32% reached
  2.5 s or less (Hausmeister was fastest at 2.2 s; Sanitär and Heizung slowest at about 4 s). A 1.5 s
  site beats most of the reference set before anyone reads a word.
- **The consent moment is still lost.** A banner appeared on 44% of sites, and about 1 in 10 heroes was
  fully covered by a cookie wall. The phone was visible without scrolling on mobile on only 65%.
- **The familiar "premium" look is saturated.** In Elektro, about 1 in 3 heroes are dark navy with yellow
  or orange; in Maler, dark with gold and a serif. These are safe, not memorable. What made sites stick was a
  **trade-native signature graphic**:
  - Elektro: a circuit schematic as a divider, or a line-art cutaway of a house with service hotspots;
  - PV and Heizung: energy-flow lines;
  - Boden: heating-loop lines drawn over the photo;
  - Fliesen: a tile-joint grid background, or an animated spirit level;
  - Werbetechnik: an LED-matrix ticker.

  Pick one per site and build the motion around it.
- **Route intents in the hero.** The strongest sites split the first CTA by job instead of offering one
  generic "Kontakt":
  - emergency vs planned project (Sanitär, Elektro);
  - private vs landlord or contract (Hausmeister, Garten);
  - care vs design project (Garten).
  
  Use 2–4 intent cards or chips right under the H1.
- **Put money in the hero.** Price anchors ("ab 35 €/m²", "ab 249 € Servicetag", "ab 10 € / Meter"),
  named packages, subsidy percentages ("bis 70 % Förderung") and monthly framing for heat pumps and PV.
  Price certainty sells finishing trades. Subsidies sell Heizung and Sanitär.
- **Show the result.** Vorher/Nachher sliders or split images are the strongest single proof in Maler,
  Reinigung (facades, stone), Boden, Garten and Entrümpelung. A free test patch and "up to 70 % cheaper
  than repainting" work for facade cleaning.
- **Low-friction first steps:**
  - "Fotos per WhatsApp senden" for a quote;
  - a 3–8 step quiz or configurator (most common in Heizung, Maler, Fliesen);
  - a 2-field callback card;
  - a live opening-status chip ("öffnet morgen um 9 Uhr").
- **A sticky bottom action bar on mobile** (Anrufen · WhatsApp · Anfrage) was on most of the strongest
  sites. Floating chat bubbles over the mobile hero were the most common way to spoil it.
- **Trade-specific proof:**
  - white overalls and paint-brand partners (Maler);
  - VDE, Installateurverzeichnis and Konzession (Elektro);
  - Kammersieger, Mosaiklegermeister and Schlüter (Fliesen);
  - the firm's own machines, lorries and van fleet (Garten, Heizung);
  - "one fixed contact, no subcontractors, photo record" (Reinigung, Hausmeister).
- **Seasonal hooks, done right:** a dated offer bar ("Radikalschnitt bis 28.2.", "Heizungscheck vor dem
  Winter") converts. A Christmas greeting that replaces or covers the hero is an anti-pattern seen in 4 trades.
- **What the competing agencies do** (the web agencies in the Werbetechnik data, see its trade file):
  - "Mehr Anfragen. Für Tischler."-style headlines and area exclusivity;
  - case cards with request counts;
  - visible prices (about 990 € fixed price, about 95 €/month);
  - free website checks;
  - "Seite und Domain gehören Ihnen".

  Match or beat these in the outreach letter.

## 1d. Trades 11–30: playbooks by trade group

The same top-100 browser review covered trades 11–30: 1,817 rendered sites, plus the 931 from §1c.
That makes 2,748 rendered sites across 30 trades. Overall median LCP was 3.7 s, and only 23% reached
2.5 s or less. The slowest trades were Zimmerer (5.5 s), Sonnenschutz, Metallbau and Fenster (4.7–4.8 s).
The phone was visible on mobile on only 54% of sites, and on 25–40% in Zweirad, PV, Metallbau,
Klima and Zaun. Large parts of these categories are off-trade: dealers, shops, hotels, municipal sites.
The trade files flag which exemplars to trust.

- **Vehicle trades** (`kfz`, `lack`, `aufbereitung`, `folierung`, `zweirad`). The buyer wants to know
  *when, how much, and whether there will be hassle*.
  - Kfz: lead with the date or deadline ("Wann ist Ihr Pickerl fällig?" / §57a, HU), a fixed price
    up front, "Termin in 48 h" and "alle Marken ohne Garantieverlust".
  - Lack: the insurance promise is the headline, not the paint finish (Direktabrechnung, Leihwagen,
    Selbstbehalt). Use "Schaden melden" with a damage-type photo selector.
  - Aufbereitung: packages, subscriptions and vouchers, with a booking flow in the first screen.
  - Folierung: needs a different hero per sub-type (wrap = style, with film-brand certificates and a
    configurator; tint = price, duration and "StVZO-konform"; signs = project grid).
  - Zweirad: split the first CTA into repair vs buy, and sell the Winterservice.
  - WhatsApp "send a photo of the car" is the natural first step everywhere. Avoid AI supercar
    renders and dealer or finance carousels.
- **Emergency** (`schluessel`). Every H1 says "Schlüsseldienst [Stadt] 24h", so sites win on
  **transparency**:
  - a price card with its conditions and night or weekend surcharge ladder;
  - "Preis vor Abfahrt, schriftlich";
  - a real owner and street address, GISA/WKO and the Gütesiegel;
  - card payment and an ID check before opening;
  - a "Was passiert nach dem Anruf?" steps card.

  The "Abzocke" pattern is the anti-model: "ab 55 €*" with an asterisk, "kostenfrei mit Versicherung*",
  anonymous stock photos, and one operator behind many brand domains. Never build anything that
  resembles it.
- **Moving and clearance** (`umzug`, `entruempelung`). Price certainty sells:
  - a written Fixpreis with "keine Nachforderung";
  - prices by flat size or per hour ("2 Mann + LKW ab 60 €/Std.");
  - a live Richtpreis calculator (object, m², how full → price range and hours);
  - a 1-minute first step (size tiles, two postcodes, photos).

  Entrümpelung buyers are often in an emotional moment (estate, care home), so discretion, one named
  person and crediting valuables against the price matter more than speed. Proof is the firm's own
  branded lorries, the named insurer and the parking-ban permit already arranged.
- **Building envelope and outdoor** (`fenster`, `sonnenschutz`, `dach`, `zimmerer`, `spengler`, `zaun`,
  `pflaster`, `metallbau`, `trockenbau`). These are the slowest, least converting sets, so there is the
  most headroom.
  - Repair specialists have the sharpest heroes ("Fenster reparieren statt tauschen.").
  - Proven first steps: a free measuring appointment (Zaun, Fenster), a remote estimate from photos
    (Sonnenschutz) and a price per metre or m² "inkl. Montage".
  - Hardly anyone in Pflaster or Metallbau shows a €/m² anchor, calculator or quiz. That gap is the
    opportunity.
  - Subsidies (Hitzeschutz-Förderung, Sanierungsbonus) and "plan now, install in spring" are rare
    but strong in winter.
  - Trade-native graphics stand out: a window-profile cutaway on a blueprint grid, a drawing-sheet
    page with a title-block contact card, a pencil sketch that turns into the finished building.
  - Avoid stock spark photos and white-cube house renders.
  - Roofing trust has to be checkable: the Meister's name, GISA number, own vans and crew, and a street
    address. "Dachhai" tells to avoid looking like:
    - a lead broker posing as a local roofer (a "Tippgeber" in the Impressum, "Partner werden", dozens
      of district pages);
    - helmet stock photos;
    - a mobile number only;
    - "24 h Sturmservice" as the main claim.
  - A roofing Spengler must say Bau, Dach or Blech in the H1 and title, because about 1 in 4 "Spengler"
    sites are car body shops.
- **Energy** (`pv`, `klima`, plus `heizung` in §1c). These are 15–40 k€ purchases where buyers compare
  three quotes, so:
  - route by intent and object in the hero ("Was planen Sie?", Privat/Gewerbe);
  - show a price anchor and savings range ("ab 14.000 € schlüsselfertig");
  - offer a 60-second quote or callback;
  - use PV-specific proof (own crew, Netzanmeldung inklusive, plants installed, manufacturer partner).

  Notstrom/Blackout and "heizen + kühlen" in winter are the fresh angles. Avoid polar bears.
- **Tischler** must prove "built in our own workshop" against kitchen studios and retail: the owner
  at the bench, a first-person voice and the workshop's town in the H1. Prices, quizzes and WhatsApp
  are almost unused there, so they are an opening.

## 2. Three style directions

Pick one per site. Each is a complete look, so do not mix directions within one site.

| | A. Meisterhaft (editorial craft) | B. Technik klar (precise, modern) | C. Service nah (friendly local) |
|---|---|---|---|
| Best for | Maler, Boden, Fliesen, Garten (design projects), premium Sanitär/Bad | Elektrik, Heizung/Wärmepumpe/PV, Sanitär, Werbetechnik | Reinigung, Hausmeister, Garten (Pflege), Hausbetreuung |
| Feeling | Quality, materials, craftsmanship, calm | Competence, precision, energy, future | Reliable, approachable, quick, uncomplicated |
| Background | Warm off-white (stone, sand, paper) with dark ink sections | Clean white and cool grey with deep graphite/navy blocks | Bright white with soft tinted sections |
| Type | Serif or high-contrast display for headings + neutral sans for text | Geometric or grotesk sans throughout, tabular numbers | Rounded/friendly sans throughout |
| Shape | 0–4 px corners, thin rules, large images, asymmetric grid | 6–12 px corners, visible grid lines, icon tiles | 16–28 px corners, pill buttons, chips |
| Signature motion | Image reveal (clip-path wipe), headline lines rising | Counters, line-drawing icons, scroll progress, glow on primary CTA | Gentle pop-in of cards, review marquee, wiggle-free bounce on CTA |
| Signature element | Before/after slider, project stories | Service configurator or "Förder-Check" mini quiz | Sticky action bar with WhatsApp, service-area checker |

## 3. Tokens

Every site defines its look in CSS custom properties, so a style direction is a token set:

```css
:root {
  /* colour (see section 5) */
  --brand: #1f4d3a;        --brand-ink: #ffffff;  /* primary + text on it */
  --accent: #e8a33d;       --accent-ink: #1b1b1b; /* one signal colour for CTAs/highlights */
  --surface: #faf8f4;      --surface-2: #f0ebe3;  /* page + alternate sections */
  --ink: #1b1d1f;          --muted: #5d6166;      --line: #e3ddd3;
  /* type */
  --font-display: "Fraunces", Georgia, serif;
  --font-body: "Inter", system-ui, sans-serif;
  --step--1: clamp(.83rem, .8rem + .15vw, .9rem);
  --step-0: clamp(1rem, .96rem + .2vw, 1.125rem);
  --step-1: clamp(1.25rem, 1.15rem + .5vw, 1.5rem);
  --step-2: clamp(1.56rem, 1.35rem + 1vw, 2.1rem);
  --step-3: clamp(1.95rem, 1.6rem + 1.8vw, 3rem);
  --step-4: clamp(2.44rem, 1.9rem + 2.8vw, 4.2rem);
  /* space (4 px base) */
  --space-1: .25rem; --space-2: .5rem; --space-3: .75rem; --space-4: 1rem; --space-6: 1.5rem;
  --space-8: 2rem; --space-12: 3rem; --space-16: 4rem; --space-24: 6rem;
  /* shape */
  --radius: 4px; --radius-lg: 8px; --shadow-1: 0 1px 2px rgb(0 0 0 / .06), 0 4px 12px rgb(0 0 0 / .06);
  --shadow-2: 0 10px 30px rgb(0 0 0 / .12);
  /* motion (see section 7) */
  --ease-out: cubic-bezier(.2, .7, .2, 1); --ease-in-out: cubic-bezier(.65, 0, .35, 1);
  --dur-1: 160ms; --dur-2: 320ms; --dur-3: 600ms; --dur-4: 900ms;
}
```

Radius per direction: A `2–4px`, B `8–12px`, C `18–28px` (buttons pill).

**B+ Kraftvoll variant** (Notdienst, Elektro, Entrümpelung, Werbetechnik): direction B with condensed
uppercase display type (Barlow Condensed, Oswald, Bebas Neue, Archivo Black), a dark or full-bleed
brand-colour hero, and a marker highlight behind one or two words. It is loud by design, so keep
everything else (motion, extra colours) calm.

## 4. Typography

- At most two families, self-hosted as `woff2` (variable fonts preferred), `font-display: swap`,
  the hero weight preloaded. All suggestions below are open-licence fonts.
- Pairings:
  - A: **Fraunces** or **Instrument Serif** (headings) + **Inter** / **Inter Tight** (text).
  - B: **Space Grotesk**, **Sora** or **Manrope** (headings) + **Inter** (text); tabular figures for numbers.
  - C: **Plus Jakarta Sans** or **DM Sans** throughout; **Nunito Sans** as a softer alternative.
  - Werbetechnik may go louder: **Archivo** with Archivo Black or **Bricolage Grotesque** headings.
- Avoid Roboto and Open Sans as the display face: they are fine, but they are what everyone has.
- Text 16–18 px, line height 1.55–1.7, measure 60–75 characters. Headings tight (1.05–1.2),
  slightly negative tracking on large display sizes, no all-caps paragraphs.

## 5. Colour

- Start from the business's own colours (logo, vehicles, work clothes) if there are any; buyers
  want to recognise themselves. Otherwise start from the trade's dominant family in the trade file
  and choose a **deeper, more refined shade** than the default (forest instead of lime, ink navy
  instead of Bootstrap blue, oxblood instead of signal red), plus **one** contrasting accent
  for calls to action.
- Default WordPress, Bootstrap, Elementor and Wix palette colours (the analysis filters them out)
  signal "template". Never use them as the brand colour.
- Contrast: body text ≥ 4.5:1, large text and UI ≥ 3:1; check the accent on both surfaces.
- One dark section per page (testimonials or the final CTA) gives rhythm; full dark mode sites are
  rare in this market (~2%) and should stay the exception.

## 6. Layout and components

Homepage order (the default; adjust it with the trade file's typical order and lift):

1. **Header**: logo, 4–6 menu items, phone number as a button (desktop); on mobile a menu button
   plus a sticky bottom action bar (Anrufen · WhatsApp · Anfrage) that appears after the hero.
2. **Hero**: eyebrow; H1 = trade + town + benefit (3–10 words) with one highlighted word;
   one-sentence subline; primary CTA (Anfrage or Angebot) + secondary (Anrufen/WhatsApp); a
   **trust row** under the CTAs: "★ 4,8 · 63 Google-Bewertungen · Meisterbetrieb · seit 1998". Beside
   it, one of: owner/team photo card, **lead quiz** card, or **price card**. Optional stats strip.
   Real photo or high-quality image; no slider. Optional top info bar above the header and a
   USP ticker below the hero.
3. **Leistungen**: 4–6 cards (icon or image, title, one sentence, link to detail page).
4. **Warum wir / Vorteile**: 3–4 points with concrete facts and numbers (count-up).
5. **Ablauf**: 3 steps from enquiry to finished job (reduces uncertainty, ~10% of top sites).
6. **Referenzen**: project gallery, before/after where the trade is visual (Maler, Boden, Fliesen,
   Garten, Reinigung, Bad).
7. **Bewertungen**: 3–6 real review quotes with name initial, date and a link to the Google profile;
   the aggregate rating as large text. This is the strongest success marker in the data.
8. **Einsatzgebiet**: list of towns/districts served, static map image.
9. **FAQ**: 5–8 real questions (prices, duration, Förderung, guarantees), with FAQPage schema.
10. **Kontakt**: short form (name, phone or e-mail, request, optional photo upload; median good
    sites ask for 5 fields: ask for fewer), phone, WhatsApp, opening hours, address.
11. **Footer**: NAP (name, address, phone), hours, service links, Impressum, Datenschutz.

**Lead quiz** (signature conversion element): 2–4 steps, the first a grid of 4–8 icon tiles ("Was
soll gemacht werden?"), then size or timing ("Fläche in m²", "Wann?"), then PLZ, then contact
(name, phone or e-mail, optional photo). Show a progress bar, allow going back, keep answers in the
URL hash or memory (no storage needed), submit once at the end, and offer "Lieber direkt anrufen /
per WhatsApp" on every step. Without JavaScript it falls back to the plain contact form.

Grid: 12 columns on desktop, max content width ~1200 px, section padding `--space-16`/`--space-24`.
Mobile first: every section must read well at 360–390 px; tap targets ≥ 44 px.

## 7. Motion system

Motion should make the site feel crafted and guide the eye to the next action, not entertain.
The market's version (everything zooms or fades in, sliders, parallax) is the thing to beat.

Rules:

- Animate only `transform` and `opacity` (and `clip-path` for reveals). No scroll event listeners:
  use IntersectionObserver or CSS scroll-driven animations (`animation-timeline: view()`) behind
  `@supports`.
- Content is visible without JavaScript. Add a `js` class to `<html>` first and hide elements for
  reveal only under `.js`.
- Reveal each element once, never on content that is already in view at load (except the hero intro).
- Durations: micro 160 ms, UI 320 ms, reveals 600 ms, hero intro ≤ 900 ms total. Stagger
  60–90 ms, at most 6 items. Easing `--ease-out` for entrances.
- Distance: 16–24 px translate, scale 0.98→1. No rotation, no flips, no bounce on text.
- `@media (prefers-reduced-motion: reduce)`: no transforms, no auto-moving elements, at most a
  150 ms opacity fade. Fewer than half of good sites do this today; it is a quality gate for us.
- JavaScript for motion ≤ ~10 KB. Use a library (GSAP) only when an effect truly needs timelines;
  only ~4% of good sites do, and they rarely need it.

Pattern library (copy-ready behaviour, adapt the style):

| Pattern | Where | How |
|---|---|---|
| Hero intro | Hero | H1 lines rise from a mask (`translateY(100%)`→0) with a 80 ms stagger, then subline, then CTAs; image scales 1.06→1 over 1.2 s |
| Section reveal | Cards, lists | Opacity 0→1 + `translateY(20px)`→0, 600 ms, staggered, IntersectionObserver at 15% |
| Image reveal (A) | Project images | `clip-path: inset(0 100% 0 0)`→`inset(0)` 900 ms `--ease-in-out` |
| Count-up (B) | Numbers row | Count to the value over 1.2 s when visible; final value in the HTML for no-JS and screen readers |
| Before/after | Referenzen | Draggable divider (pointer events + keyboard arrows), labels "Vorher"/"Nachher" |
| Review marquee (C) | Bewertungen | Slow CSS marquee of review snippets, pauses on hover and focus, static grid under reduced motion |
| Sticky action bar | Mobile | Slides up after the hero leaves the viewport; hides while the footer contact is visible |
| CTA emphasis | Primary button | Subtle shine sweep once on load or a 2 px lift + shadow on hover; never a pulsing loop |
| Card hover | Services, projects | Lift 4 px + `--shadow-2`; image inside zooms 1.04 in its frame; arrow nudges 4 px |
| Scroll progress (B) | Long service pages | 2 px bar at the top, `animation-timeline: scroll()` |

## 8. Images and media

- Real work beats stock. For demos use clearly generic images (see `legal-at-de.md` §5) and plan
  the swap to the client's own photos at handover.
- **People and animals (house rule, set by the owner of this playbook).**
  - No generated or drawn images of people or animals: no portraits, team scenes, mascots or pets.
  - If a person is needed to show the work, generate or draw only parts without a head or face: a gloved
    hand holding a tool, arms at work, a boot on a ladder.
  - The only other exception is freely licensed real photos, and the client's own photos given with
    permission at handover.
  - This applies to AI images, illustrations, icons and placeholder panels alike.
- AVIF/WebP with `srcset`; set `width`/`height`; hero ≤ ~150 KB on mobile; lazy-load below the fold.
- Video (a success marker, ~×1.5): a short muted loop (≤ 10 s, ≤ 2 MB, poster image) of the work
  in progress, or a 60–90 s owner introduction, loaded on click via `youtube-nocookie.com` or
  self-hosted. Never autoplay with sound; pause off-screen; poster only under reduced motion.
- Icons: one consistent set (e.g. Lucide or Phosphor), inline SVG, stroke width matching the type.

## 9. Anti-patterns

- Sliders or carousels in the hero (hidden messages, slower pages, lower interaction).
- Animating every block; pulsing buttons; parallax on text; scroll hijacking.
- Google Fonts, Maps, YouTube or review widgets loaded from third parties before consent.
- Stock photos of people in hard hats smiling at the camera; fake reviews or invented numbers.
- More than one primary CTA style; buttons that say only "Mehr erfahren".
- Text in images; light grey text on white; full-width text lines on desktop.
- The company name as the H1; "Willkommen auf unserer Homepage"; typewriter H1s that a screenshot or a
  fast reader catches half-written; preloaders.
- AI-generated or AI-looking hero scenes and owner portraits. Several were even labelled as AI, and they
  undermine the "real Meister" proof the trade sells on.
- Shared agency templates. Identical H1s and sliders turned up on several sites in Sanitär and Garten.
- Christmas or recruiting overlays covering the hero; chat or discount pop-ups on mobile.
- Video or slider heroes that push LCP to 5–20 s, and layout shift (CLS up to 2.5 was seen).

## 10. Changelog

- Batch 1 (16k sites): first version. Directions, tokens, motion system and components derived
  from the cross-trade aggregates.
- Batch 5 (all 78,190 sites) + Pass B (304 rendered sites): added the rendered review (§1b), the
  hero formula, lead quiz, price card, top bar and ticker, the B+ Kraftvoll variant, and the
  consent-banner finding. Aggregate numbers held steady between batch 1 and batch 5.
- Batch 9 (top-100 rendered review, 931 sites in the first 10 trades): added §1c (speed and consent
  as the cheapest edge, the saturated dark-navy look, trade-native signature graphics, intent routing,
  money in the hero, before/after, the sticky mobile bar, trade-specific proof, seasonal hooks,
  competitor pricing). Anti-patterns extended. Added 78 exemplars plus per-trade review notes
  (`data/visual-review.json`, rendered into each trade file).
- Batch 11 (top-100 rendered review for trades 11–30, 1,817 sites; 2,748 rendered in total): added
  §1d with group playbooks (vehicle, emergency, moving and clearance, envelope and outdoor, energy,
  Tischler), the Schlüsseldienst "Abzocke" anti-model, and per-trade exemplars and notes for all 30 trades.
