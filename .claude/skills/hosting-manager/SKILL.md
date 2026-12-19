---
name: hosting-manager
description: Plan, build, audit, host and look after websites for trade and service businesses in Austria and Germany (Elektriker, Installateur/Sanitär, Heizung/Wärmepumpe, Maler, Garten- und Landschaftsbau, Reinigung, Hausmeister/Hausbetreuung, Werbetechnik, Bodenleger, Fliesenleger and similar Handwerk), using playbooks learned from ~78,000 good reference websites. Use this skill whenever the user wants a website, landing page, demo or mock-up site, redesign, website audit or pitch for a Handwerk or local service business, wants to turn a ServiceMarket Prospector lead with no, bad or lacking website into a better site, asks what good trade websites have in common (structure, colours, fonts, animations, trust signals, CTAs), or asks about hosting, domains, handover or maintenance of client sites, even if they do not name this skill.
---

# Hosting manager

Turns a prospect from the ServiceMarket Prospector into a website that is better than the best sites
in its trade, eye-catching (design and motion) and correct (fast, accessible, legal), and then hosts
and maintains it. The playbooks come from analysing every good website (web score 80 or more) in the
ten largest trades of the AT/DE prospect base, so decisions can rest on what good sites in the same
trade actually do rather than on taste alone.

## Files

| File | What it holds | When to read it |
|---|---|---|
| `references/trades/<trade>.md` | Generated data playbook per trade: homepage section order, menu, hero H1 patterns, CTAs, contact paths, trust signals, colours, fonts, motion, tech and legal markers, success markers, reference sites | Always, for the prospect's trade |
| `references/findings-overview.md` | Generated cross-trade comparison and progress | To compare trades or for a trade without its own file |
| `references/design-system.md` | Hand-written rules: three style directions, tokens, type, layout, motion system, components | Before designing or building anything |
| `references/build-workflow.md` | Prospect → audit card → plan → content → build → quality gate → preview → handover → hosting → registry | For any build, demo or handover |
| `references/motion-storyboards.md` | Hand-written method: trade → jobs → per-job 3D scripts in one continuous, scroll-driven world; example storyboards | Before building any 3D or scroll-animated hero |
| `references/legal-at-de.md` | Impressum, DSGVO, fonts, consent and embeds, accessibility, demo-site rules, outreach rules | Before anything goes to a prospect or goes live |
| `references/data/findings.json` | All aggregates as data, plus reference examples and hero lines per trade | For scripts, or numbers not in the markdown |
| `references/data/exemplars.json`, `references/data/visual-review.json` | Hand-curated from the rendered review: exemplar URLs with reasons, and per-trade patterns, hero formulas and anti-patterns (rendered into the trade files) | Edit by hand after each visual review, then rerun `refagg.py` |

Trade keys (30), in groups that share a playbook:

- Building services: `elektrik`, `sanitaer`, `heizung`, `klima`, `pv`
- Finishing trades: `maler`, `boden`, `fliesen`, `trockenbau`, `tischler`, `fenster`, `sonnenschutz`
- Building shell: `dach`, `zimmerer`, `spengler`, `metallbau`, `zaun`, `pflaster`
- Outdoor and facility services: `garten`, `reinigung`, `hausmeister`, `entruempelung`, `umzug`
- Emergency: `schluessel`. Speed and trust beat design: phone first, a fixed price for opening a door, a call-out radius.
- Vehicle trades: `kfz`, `lack`, `aufbereitung`, `folierung`, `zweirad`. These buyers are car owners
  and fleets, so they use before/after galleries, price packages and online booking.
- Signs and advertising: `werbetechnik`

For another trade, use the closest one and the overview, and say so.

## Current findings

Refreshed automatically after every analysis batch. Details are in the trade files.

<!-- findings:start -->
_Batch 11, 2026-12-16 21:11 UTC: 88,749 of 88,749 reference sites processed, 71,219 analysed, 18,624 top performers._

- Phone: 73.8% have a tap-to-call link; homepage form 47.4%; WhatsApp 15.1%; online booking 4.8%.
- Hero: 18.5% name the town in the H1, 43.2% the trade; primary CTA: Kontakt 36.8%, Anfrage 20.7%, Anrufen 15.0%, Angebot anfordern 13.9%.
- Motion: 68.9% use entrance/scroll animation, 45.6% a slider, only 40.2% respect prefers-reduced-motion.
- Legal: 19.8% still load Google Fonts from Google; consent tool on 37.0%.
- Strongest success markers: Bewertungs-Widget / -Siegel: 30.9% der Top-Betriebe vs. 12.4% der übrigen (×2.49); FAQ-Schema: 9.4% der Top-Betriebe vs. 5.7% der übrigen (×1.65); WhatsApp-Link: 20.0% der Top-Betriebe vs. 13.4% der übrigen (×1.49); Rechner / Konfigurator: 7.7% der Top-Betriebe vs. 5.3% der übrigen (×1.45)
<!-- findings:end -->

## Workflow for a prospect site

1. **Facts and audit card.** Load the prospect (name, trade, address, phone, rating, review count,
   current site and its `web_checks`). List the three to five deficits of the current site against
   the trade playbook, in the customer's words. `build-workflow.md` §2.
2. **Plan from the data.** Take the section order, menu and primary CTA from `trades/<trade>.md`.
   Keep the common sections, add the ones with clear lift among top performers, and drop the rest.
3. **Choose a style direction** from `design-system.md` and derive the palette from the business's
   own colours if any; otherwise from the trade's colour families.
4. **Write content** from facts only. Use the H1 formula of trade + town + benefit, 4–6 service cards,
   and real trust signals. Mark gaps as `[[BITTE ERGÄNZEN]]`.
5. **Build** a static site with self-hosted fonts, optimised images and the motion system.
6. **Quality gate.** Pass every point in `build-workflow.md` §6 and `legal-at-de.md`.
7. **Preview and outreach.** Publish to a private noindex demo URL, send it by letter with a QR code,
   and log it in the Prospector.
8. **Handover and hosting.** Change web DNS records only and keep the mail records (MX/SPF/DKIM/DMARC).
   Add redirects, the Google Business Profile link and Search Console, then add the site to the registry.

## Why the rules are what they are

- **Beat the best, not the average.** The reference set is already the good third of the market.
  Matching its median is not enough to win a sale, so aim for what top performers do plus what
  almost nobody does well yet: self-hosted fonts and no consent banner needed, real reviews shown,
  tap-to-call and a short form above the fold, motion that respects `prefers-reduced-motion`, and
  sub-2.5 s LCP. The trade files show how rare each of these still is, which is the pitch.
- **Lift is a hint, not proof.** "Top performers" are businesses with ≥ 20 Google reviews at ≥ 4.7★.
  A feature that is more common among them travels with success. It does not cause it, and large
  established firms simply have more of everything. Prefer features with lift that are also cheap
  for the customer to use (a phone button, reviews, a short form).
- **Patterns, never copies.** Reference sites teach structure, order, signals and style. Their texts,
  photos, logos and distinctive layouts belong to them.
- **Categories are Google's, not ours.**
  - `garten` includes garden centres and shops as well as Garten- und Landschaftsbau.
  - `hausmeister` and `boden` pick up Umzug and Entrümpelung firms.
  - `werbetechnik` mixes sign makers with marketing and web agencies.
  - `folierung` mixes car wrapping, window film and sign shops.
  - `kfz`, `zweirad` and `metallbau` were sourced without Google ratings. Their "top performer"
    numbers are therefore thin, and their exemplars were picked on site quality alone.

  When the prospect is a classic trade business, weight the exemplars and hero lines that match it.
  The web agencies in the `werbetechnik` data, such as Werbeagentur or Digitalagentur für Handwerk,
  are competitors for this service: note how they sell ("Webseiten-Check", Festpreis, "Gefunden
  werden. Angefragt werden.").
- **Marked-up data has blind spots.** Pass A reads HTML and up to two stylesheets. It sees what is
  in the markup, not what renders after JavaScript, so app-style sites (Wix, Framer, Next.js) are
  under-measured for colours, fonts and motion. Pass B screenshots close that gap for the reference
  sites listed in each trade file.

## Refreshing the data

The pipeline lives in `backend/tools/prospector/`:

- `refsites.py` (Pass A) fetches each reference homepage plus two own stylesheets and writes one
  feature record per site. It is shardable and resumable.
- `refagg.py` aggregates the records into `references/trades/*.md`,
  `references/findings-overview.md`, `references/data/findings.json` and the "Current findings"
  block above.

- `refsheet.py pick` chooses the ~30 strongest sites per trade; `refvisual.js` (Pass B) renders them in
  Chromium (desktop and mobile hero screenshots, computed fonts and colours, running animations,
  LCP/CLS); `refsheet.py sheets` lays the screenshots out on contact sheets for visual review. The
  hand-picked exemplars from that review are passed to `refagg.py --exemplars` and appear at the end of
  each trade file.

```bash
python backend/tools/prospector/refsites.py --in sites.jsonl --out feat_0.jsonl --shard 0/4 --workers 40
python backend/tools/prospector/refagg.py --feat 'feat_*.jsonl' --sites sites.jsonl \
    --skill .claude/skills/hosting-manager --batch <n> [--visual visual.jsonl --exemplars exemplars.json]
python backend/tools/prospector/refsheet.py pick --feat 'feat_*.jsonl' --per-trade 32 --out picks.json
node backend/tools/prospector/refvisual.js picks.json shots/ > visual.jsonl
python backend/tools/prospector/refsheet.py sheets --visual visual.jsonl --shots shots/ --out sheets/
```

After each batch, regenerate and commit the skill so the playbooks always reflect the latest data.
Never edit generated files by hand. Put judgement in `design-system.md`, `build-workflow.md` or this file.
