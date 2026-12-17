# Legal checklist for trade websites in Austria and Germany

Hand-written. A site that looks great but breaks these rules is a liability for the client and for
us, so treat this list as part of the quality gate rather than an afterthought. This is a working
checklist, not legal advice: when a client has an unusual setup (shop, online contracts, regulated
trade with special rules), say so and recommend they have it checked.

## Contents
1. Impressum
2. Data protection (DSGVO / GDPR)
3. Cookies, consent and embeds
4. Accessibility
5. Demo sites for prospects
6. Outreach rules (how the demo may reach the prospect)

## 1. Impressum

Both countries require a provider identification that is reachable in one click from every page
(footer link "Impressum").

- **Germany: § 5 DDG** (Digitale-Dienste-Gesetz, replaced § 5 TMG in May 2024). Name and legal form,
  address that can receive post, e-mail and a fast second contact channel (phone), register and
  number (Handelsregister) if registered, USt-IdNr. if there is one, and for zulassungspflichtige
  Handwerke (Anlage A HwO: e.g. Elektrotechniker, Installateur und Heizungsbauer, Maler und Lackierer,
  Fliesenleger, Parkettleger) the Handwerkskammer, the Berufsbezeichnung and the state where it was
  awarded, with a pointer to the Handwerksordnung.
- **Austria: § 5 ECG + § 25 MedienG (Offenlegung) + § 14 UGB** for registered firms. Name, address,
  contact, Firmenbuchnummer and court, UID, Kammer (WKO, Landesinnung), Gewerbebehörde and the
  applicable trade rules (Gewerbeordnung, www.ris.bka.gv.at) for reglementierte Gewerbe such as
  Elektrotechnik and Installateur. The Offenlegung (Unternehmensgegenstand) can sit in the Impressum.
- Never invent register numbers or a UID. Mark unknown fields `[[BITTE ERGÄNZEN]]` so they stand out.

## 2. Data protection

- A Datenschutzerklärung page, linked in the footer, that matches what the site actually does:
  hosting provider and server logs, contact form (purpose, legal basis Art. 6(1)(b)/(f) DSGVO,
  retention), any embeds, consent tool, analytics, newsletter.
- **Fonts are self-hosted.** Loading Google Fonts from Google transfers visitor IPs to the US;
  LG München I (3 O 17493/20, January 2022) awarded damages for exactly that and triggered a wave of
  warning letters. The reference data shows how many good sites still do it (see the "Google Fonts
  extern" row in the trade files): it is an easy, visible improvement to pitch.
- Contact forms: send over HTTPS, ask only for what the job needs, no pre-ticked boxes, a short
  privacy note under the button with a link to the Datenschutzerklärung.
- File uploads (photos of the damage, the wall, the garden) are useful for trades, but store them
  with a processor that has a DPA (Auftragsverarbeitungsvertrag), not in a free form tool.

## 3. Cookies, consent and embeds

- Germany: § 25 TDDDG (formerly TTDSG). Austria: § 165 (3) TKG 2021. Anything not strictly needed
  for the site to work (analytics, marketing pixels, YouTube, Google Maps, external review widgets
  that set cookies) needs consent first.
- The best consent banner is the one you do not need: build sites that work with no tracking,
  self-hosted fonts and no third-party embeds at first load. Then no banner is required.
- If the client wants a map: a static map image or a "Karte laden" two-click placeholder that loads
  Google Maps or OpenStreetMap only after a click. Same for YouTube (`youtube-nocookie.com` plus
  click-to-load).
- Google reviews: show them as text with a link to the Google profile (no widget, no cookies), or
  use a widget whose processing is documented in the privacy policy and gated by consent.
- If analytics are wanted, prefer cookieless, EU-hosted options and document them.

## 4. Accessibility

- From 28 June 2025 the European Accessibility Act applies, through the BFSG in Germany and the
  BaFG in Austria. It covers consumer services in e-commerce (for example online booking or ordering
  with a contract concluded online). Micro-enterprises (fewer than 10 people and at most EUR 2 million
  turnover or balance sheet) that provide services are exempt. Most small trade information sites
  are outside its scope, but online booking or a shop can bring a larger client into it.
- Build to WCAG 2.1 AA anyway: it is also what makes a site fast, readable on a phone in the sun,
  and usable by older customers, who are a large share of trade clients. Minimum: text contrast
  4.5:1 (3:1 for large text), visible focus, real buttons and links, alt text, labels on every
  form field, no motion that cannot be stopped, `prefers-reduced-motion` respected, tap targets
  of at least 44×44 px, and a language attribute `lang="de-AT"` or `lang="de-DE"`.

## 5. Demo sites for prospects

A demo built for a business that has not asked for it must not look like the business's own
published site, and must not compete with it in search.

- Host it on a ServiceMarket preview address, never on a domain that looks like theirs.
- `noindex, nofollow` (meta tag and `X-Robots-Tag` header) and an unguessable URL. No sitemap.
- A visible but tasteful badge on the demo: "Entwurf von ServiceMarket für <Firma>, nicht
  öffentlich". Its Impressum names ServiceMarket as the provider of the demo.
- Use only facts the business publishes itself (name, address, phone, trade, service area,
  opening hours, public review count and rating). Do not copy their photos, texts or logo from
  their old site or from Google: use licensed stock, our own illustrations, or AI images that do
  not pretend to show their real work, and label sample projects as examples. Never show people or animals in
  generated or drawn images; if a person is needed, show only hands, arms or tools, never a head
  or face (house rule, `design-system.md` §8).
- Do not copy text, photos or distinctive design from the reference sites either. The reference
  analysis yields patterns (structure, order, signals, styles), not material to reuse.
- Delete the demo if the prospect declines or does not answer within the agreed period
  (default 60 days) and record that in the Prospector.

## 6. Outreach rules

How the demo is offered matters as much as the demo itself (see also the Prospector feedback report):

- **E-mail** to a business without prior consent is unsolicited advertising in both countries
  (DE: § 7 (2) Nr. 2 UWG; AT: § 174 (3) TKG 2021). Do not send cold e-mails with the demo link.
- **Phone**: Austria requires prior consent for advertising calls (§ 174 (1) TKG 2021), also to
  businesses. In Germany a B2B call needs at least presumed consent (mutmaßliche Einwilligung),
  which is a narrow and risky basis for selling a website.
- **Letters** are allowed in both countries unless the business opted out (Robinson list, sticker,
  explicit refusal). A printed letter with a short QR link to the private demo is the default channel.
- Visiting in person and replying to the business's own enquiries are fine.
