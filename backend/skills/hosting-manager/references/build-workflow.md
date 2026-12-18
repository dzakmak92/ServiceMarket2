# Build workflow: from prospect to live site

Hand-written. The end-to-end process for turning a Prospector entry with no website, or a bad or
lacking one, into a demo that wins the job, and then into a hosted site we look after.

## Contents
1. Choose prospects
2. Collect facts and the audit card
3. Plan the page from the trade playbook
4. Write the content
5. Build
6. Quality gate
7. Preview and outreach
8. Handover and hosting
9. Site registry

## 1. Choose prospects

Start from the Prospector (`/admin/prospector`, table `prospects`). The strongest pitch is a business
that wins offline but loses online, so rank by:

- `web_label` in `none`, `bad`, `lacking` (and `unreachable` with `dead` domains: they lost their site);
- many good reviews (`review_count` ≥ 20, `rating` ≥ 4.5): "63 Bewertungen mit 4,8 Sternen, aber
  auf dem Handy ist Ihre Seite kaum bedienbar" is a sentence a business owner reacts to;
- one of the ten trades with a playbook under `trades/`;
- a postal address (outreach is by letter, see `legal-at-de.md` §6).

## 2. Collect facts and the audit card

From the prospect row: name, trade (`category_key`), address, city, phone, e-mail, rating,
review_count, opening hours if known, website and `web_checks` (what the scorer found).

Write a short **audit card** with three to five concrete deficits of the current site compared with
the trade's playbook, each one phrased as a customer would experience it: no tap-to-call on mobile,
no HTTPS, nothing about the service area, no reviews shown even though there are 60 on Google,
Google Fonts loaded from Google (a DSGVO risk), no mobile layout. For `none` the card is about
what customers search for and cannot find. Facts only: never exaggerate a deficit.

## 3. Plan the page from the trade playbook

Read `trades/<trade>.md` and `design-system.md`, then decide:

- the homepage section order: take the playbook's typical order and keep the sections that at
  least roughly a quarter of good sites use, plus every section with a clear lift for top performers;
- the menu (usually Leistungen, Über uns, Referenzen, Kontakt; add Karriere or Notdienst where the
  playbook shows they are common in that trade);
- the primary call to action (the playbook's "primary action" line; usually Anfrage/Angebot plus
  a phone button);
- the style direction (one of the three in `design-system.md`) and a palette derived from the
  business's existing colours if they have a logo or vehicle livery, otherwise from the trade's
  colour families.

## 4. Write the content

- German, `Sie` unless the playbook shows that `du` is common in the trade; Austrian usage for AT
  (Installateur, Jänner, Rauchfangkehrer, Hausbetreuung), German usage for DE.
- H1 formula from the hero examples: trade + town + one benefit. 3–10 words.
- Four to six service cards with one sentence each, then one detail page per main service if the
  site will be sold (long-tail local search).
- Trust only from facts: real review count and rating with a link to the Google profile, founding
  year, Meisterbetrieb, Innung, guarantees they actually give. Unknowns become `[[BITTE ERGÄNZEN]]`.
- Images: licensed stock or our own illustrations or clearly generic AI images; never the
  prospect's or anyone else's photos without permission (see `legal-at-de.md` §5).

## 5. Build

Default stack: a static site. Plain HTML, CSS and a few hundred lines of vanilla JS, or Astro when
there are several pages. No WordPress for new builds unless the client must edit it themselves
daily: static sites are faster, cannot be hacked through plugins, cost almost nothing to host,
and pass the quality gate by default.

- Fonts self-hosted (`woff2`, `font-display: swap`, at most two families, preload the hero weight).
- Images in AVIF/WebP with `srcset`, `width`/`height` set, `loading="lazy"` below the fold,
  hero image preloaded and under ~150 KB on mobile.
- Motion per `design-system.md`: CSS and IntersectionObserver first; a library only when an
  effect really needs it; everything off under `prefers-reduced-motion`.
- Contact form posts to our endpoint (or a DPA-covered processor) with spam protection that needs
  no third-party cookies (honeypot plus time check).
- `LocalBusiness` (or a more specific type such as `Electrician`, `Plumber`, `HousePainter`,
  `HVACBusiness`) JSON-LD with name, address, phone, opening hours, area served, and `sameAs` the
  Google profile; FAQ schema if there is a FAQ.

## 6. Quality gate

A site goes to a prospect only when all of these hold:

- Lighthouse on mobile: Performance ≥ 90, Accessibility ≥ 95, Best Practices ≥ 95, SEO ≥ 95.
- LCP < 2.5 s and CLS < 0.1 on a throttled 4G profile; total page weight under ~1.5 MB.
- No request to a third-party host before consent (check the network tab or a Playwright run).
- Tap-to-call visible without scrolling on a phone; the primary CTA is visible in the hero.
- Valid HTML; one H1; headings in order; every image has `alt`; every field has a label;
  contrast passes; keyboard focus is visible.
- Animations are smooth (no layout thrash: animate `transform` and `opacity` only) and stop
  under `prefers-reduced-motion`.
- Screenshots at 390×844 and 1440×900 reviewed by eye for the hero, one middle section and the footer.
- The legal checklist in `legal-at-de.md` passes; demo badge and `noindex` are present on demos.

## 7. Preview and outreach

- Deploy the demo to an unguessable preview address with `noindex`.
- Outreach by letter: the audit card, two screenshots (phone and desktop) and a QR code to the
  demo. No cold e-mail; no cold calls in Austria (see `legal-at-de.md` §6).
- Log it in the Prospector: status `contacted`, a note with the demo URL and the date, and a
  follow-up date. Delete the demo after 60 days without a yes.

## 8. Handover and hosting

When a client says yes:

- Replace placeholders and sample images with their real content and photos (they give permission).
- Domain: keep it where it is if possible and change only the web records (A/AAAA/CNAME).
  **Copy the MX, SPF, DKIM and DMARC records first.** Moving a domain without them breaks the
  client's e-mail, the most common and most damaging handover mistake.
- 301 redirects from every old URL that has traffic or backlinks to its new counterpart.
- Update the website link in their Google Business Profile, register the site in Google Search
  Console, and submit the sitemap.
- Hosting choice: Cloudflare Pages or Netlify for static sites (commercial use allowed on their
  free tiers); Vercel only on a paid team (the Hobby plan is limited to non-commercial personal
  use); an EU host (Hetzner, netcup, World4You, IONOS) when the client wants EU-only processing.
  Record the choice in the site's privacy policy.
- Operations: uptime monitor, monthly link and form check, yearly review of texts, legal pages and
  prices, and a backup of the source in our repository.

## 9. Site registry

Keep one record per site we build (in the Prospector notes now; a `sites` table once there are
more than a handful): prospect id, slug, status (`demo`, `sold`, `live`, `declined`, `deleted`),
preview URL, domain, host, DNS owner, created, delivered and deleted dates. Something that is not in
the registry is not hosted by us.
