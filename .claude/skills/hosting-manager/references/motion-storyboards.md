# 3D job storyboards (hand-written)

How to turn a trade into one continuous 3D story for a demo site. Read this before building any 3D or
scroll-animated hero. Written after the IdealX (Heizung/Gas/Sanitär, Wien) demo, where separate,
unconnected 3D pop-ups were rejected by the owner as "amateur": the animation has to follow the real
flow of work and move from one job to the next without a cut.

## Method

1. **Trade → jobs.** From the prospect's category, Firmenbuch/GISA activity, website and reviews, list the
   4–7 jobs the business actually does (not the whole trade). Each job becomes one chapter.
2. **Job → operations.** For each job write the real sequence of operations a craftsperson performs, in
   order (3–5 steps). These become the chapter's step list and the animation beats.
3. **One world.** Model one shared space where all jobs happen (a flat cut-away, a house section, a
   roof, a garden, a vehicle). Systems connect physically: the pipe from job 1 is the pipe used in job 4.
   Never build separate mini-scenes per job.
4. **One timeline, scroll-scrubbed.** Map the whole story to one scroll progress `u` (chapter index +
   local fraction). Every state (door angle, flame, flow, heat level, tool position) is a pure function of
   `u`, so scrolling back reverses it. Only idle details (flicker, drifting particles) use clock time.
5. **Camera as narrator.** One keyframe per chapter (eye + target). The first ~30% of a chapter
   moves the camera from the previous view to the new one; the rest dollies slowly. The camera
   travels along the system (e.g. follows the pipe from boiler to radiator) so the cut is motivated.
6. **A recurring tool as protagonist.** No people (house rule). A tool (wrench, brush, probe) flies from
   job to job and performs the operation, which gives continuity.
7. **State carries over.** What a chapter fixes stays fixed (flame stays on, radiator stays warm). The
   final chapter pulls back to the whole world with every system running.
8. **Text follows the beats.** A side card shows chapter number, title and the step list; the current
   step highlights in sync with the animation. A rail lets visitors jump to any job.
9. **Facts stay honest.** Steps describe generic, correct work; nothing claims certificates, times or
   prices that the business has not published. Label the scene as an illustration.

## Script template (per chapter)

| Beat (local 0–1) | Camera | Objects | Step highlighted |
|---|---|---|---|

## Example: Installateur Gas/Heizung/Sanitär (IdealX demo)

World: cut-away flat in Vienna. Back and left wall, Technik/Küche left, Wohnen middle, Bad right. Gas
meter on the left wall, gas line (yellow) to the wall boiler; flow (red) and return (blue) along the back
wall to the living-room radiator and the bathroom towel radiator; cold water (teal) to the basin.

0. **Intro** – wide view, cold blue light, room 14°, boiler display blinks red.
1. **Thermen-Notdienst** – call → camera flies to the boiler → wrench opens the front → faulty ignition
   part glows → swapped → sparks → flame on, display normal.
2. **Thermenwartung** – brush cleans the burner (dust) → probe into the flue, measurement bar fills →
   pressure needle to the green band → front closes.
3. **Thermentausch** – flame off → old unit sinks out → new unit comes down → wrench tightens the
   connections → first ignition.
4. **Heizung & Heizkörper** – camera follows the pipe → wrench bleeds the radiator (air bubbles) → hot
   water flows, radiator heats from bottom to top → thermostat turned → room 21°.
5. **Sanitär & Wasser** – drip under the basin → angle valve closed → leaking riser glows, replaced →
   valve open → tap runs; towel radiator warms.
6. **Gastechnik** – test gauge set on the gas line → line closed → needle rises and holds → soap
   bubbles at the joint, green check → line open again.
7. **Finale** – pull back to the whole flat, every system running, call to action.

## Other trades (starting points)

- **Elektro:** house section; meter cabinet → fault finding (breaker trips) → new circuit pulled through
  conduit → sockets/lights come on room by room → PV on roof feeds the battery → wallbox charges the car.
- **Maler:** room in raw state → protection film → filling/sanding (dust) → primer → roller strokes in
  colour → tape pulled, clean edge reveal.
- **Dach/Spengler:** roof section → old tiles off → membrane, battens → tiles laid row by row → gutter and
  flashing → rain runs off cleanly.
- **Garten:** plot from above → planning grid → soil, edging, paving laid stone by stone → planting →
  irrigation → evening lights.
- **Reinigung:** grey façade/room → step-by-step wipe reveal per surface → windows shine → final sweep.

## Build notes

- Self-contained WebGL (no library), soft "clay" shading, light warm palette, one context.
- Desktop: sticky full-screen canvas, story card left, rail right. Mobile: card at the bottom, camera
  further out.
- `prefers-reduced-motion`: show each chapter's end state, no idle motion.

## Variant: drawn isometric walkthrough (no photos, no AI video)

Reference method seen in a popular TikTok tutorial: AI product image → AI video with fixed first/last frame (exploded view) → JPG frame sequence scrubbed by scroll. That needs megabytes of frames and paid generation. A light alternative that keeps the same "object comes apart on scroll" effect:

- Draw the trade's world as an **isometric cut-away** on a 2D canvas (paper background, ink outlines, flat 3-tone faces, hatched section cuts). Everything is code, ~25 KB.
- **Lines draw themselves** on load (dash offset), and new parts (new boiler, new pipe) are drawn in pencil first, then filled.
- The **key device opens as an exploded view** with dashed axis lines and labelled parts (Wärmetauscher, Brenner, Zündelektrode …); the faulty part is flagged red, the new one green.
- **Camera = focus point + zoom per job**, with a slight pull-back mid-transition, so it glides along the pipes from one job to the next.
- Labels are drawn in screen space at constant size and clamped inside the viewport (mobile).
- Finale zooms out to the whole flat with a tag on every service = overview.

## Variant: photoreal image set + one signature interaction (approved by the owner, IdealX Dec 2026)

This is the version the owner liked best. Hand-built 3D (clay WebGL) and drawn isometric scenes both read as
"illustration" next to photoreal competitor pages; photoreal AI stills won.

**Recipe**
1. **One signature idea in the hero, tied to the trade's promise.** Heating: the *same* building shown fully
   dark and then fully lit, cross-faded by a 14° → 21° thermostat dial that runs once on load and can be
   dragged. Generate the warm image first, then the cold one **with the warm image as the reference** and
   "exactly the same photograph, same angle … every window dark", so the cross-fade has no jump.
2. **One image per service, one style.** Same light (night/blue hour or warm interior), same Viennese Altbau
   setting, clean and modern equipment, no people, no logos, no readable text. Heating set used:
   fault at night (boiler with torch beam and tool bag), clean blue burner macro, newly installed boiler,
   warm radiator under a window, new fittings under a basin with running water, gas meter with test gauge,
   tools flat-lay (stands in for the missing owner photo), exploded boiler (studio), aerial of the district.
   Cost about $0.03 per image (Gemini 3 Pro Image via treg), the whole set under $0.50.
3. **Layout system below the hero:** alternate dark (#0e1015) and paper (#f6f1ea) sections; huge display
   headings with a serif-italic second half in the accent colour; photo bento for services; exploded-part
   hotspots ("Wir kennen jedes Teil"); first-aid list → big dark answer panel (gas turns it red with 128);
   giant gradient "5,0" with large italic quotes; horizontal timeline from a real review; full-bleed aerial
   with a pin for the service area; credentials as check tiles; red gas band; two-column FAQ; contact over the
   warm hero image with a frosted form; dark footer repeating the hero line.
4. **Weight:** WebP at q60–74, 800–1600 px, embedded as data URIs; one image reused by CSS selector list
   instead of embedding twice. IdealX page: 894 KB. The owner uploads it with "Upload a file" in the
   Prospector drawer (the SQL route is only practical for pages under ~150 KB).

**Facts instead of placeholders.** When the owner wants a finished page, research public records before
writing copy, and drop any claim that cannot be sourced rather than inventing it:
- WKO Firmen A–Z: owner, trade licence wording, GISA number, authority, office hours, "Über uns" service list,
  social links.
- EVI / Firmenbuch: FN, court, registration date, business purpose.
- Vienna MA 36 list of authorised flue-gas testers (Prüfberechtigte, WHKG 2015): a Prüfnummer is a strong,
  verifiable trust point for Gastherme businesses.
- Check urgency claims against these sources. IdealX had been shown as "0–24" in earlier drafts, but WKO lists
  office hours only. Show the real hours and a live "Büro geöffnet / geschlossen" status in Vienna time.
- No brands, prices, districts, Meister title or UID unless a source states them; phrase FAQ answers so they
  stay true without them (for example "Hersteller und Modell stehen auf dem Typenschild").
