/** @type {import('tailwindcss').Config} */
module.exports = {
  darkMode: ["class"],
  content: ["./src/**/*.{js,jsx,ts,tsx}", "./public/index.html"],
  theme: {
    extend: {
      colors: {
        // ServiceMarket brand colors
        cream: '#fdf3e3',
        'cream-soft': '#fef7ea',
        'cream-deep': '#f9e9cf',
        paper: '#ffffff',
        // The two lighter greys used to fail WCAG AA on every surface they
        // appear on — muted at 2.94–3.52:1, faint at 1.68–2.01:1 — and
        // because almost all of this text is 8–11 px, none of it qualified
        // for the 3:1 large-text allowance. They are darkened here rather
        // than per-component so nothing new can be built on a failing pair.
        //
        // The values are the *lightest* that clear 4.5:1 on the darkest
        // surface each is used on (cream-deep), blended toward the brand ink
        // so the family is unchanged. The ladder still reads in the right
        // order — ink 0.038 < soft 0.099 < muted 0.120 < faint 0.142 in
        // relative luminance — which nearly did not survive: at these sizes
        // AA pushes both greys so far down that the hierarchy has to be
        // aimed for deliberately rather than falling out of the numbers.
        ink: { DEFAULT: '#1a3a52', soft: '#4a5a6c', muted: '#4d6477', faint: '#566c7e' },
        // `tint` is a third step mixed from the same hue, not a new colour.
        // It was added for a light-to-dark tile ramp that no longer exists;
        // what it does now is carry the focus card's kicker and meta line,
        // where it reaches 6.67:1 on `deep`.
        teal: { DEFAULT: '#2d6a7f', deep: '#1f4d5e', tint: '#cfdee3' },
        // Weather, and only weather. A cool family of its own so the forecast
        // can never be misread as an appointment. Tailwind ships a `sky`
        // scale; this replaces it, which is safe because nothing in the app
        // uses sky-50…sky-950 — and it is the blue the mockups were drawn in.
        // Without this the weather card's classes matched no colour at all
        // and it rendered flat white with a grey border.
        // `pale` is the mockup's rgba(91,143,176,.08) resolved to an opaque
        // colour. It has to be opaque: the mockup drew that wash over white,
        // but the calendar page is warm cream, and 8% of a cool blue over
        // #fdf3e3 cancels to grey — the card stopped reading as blue at all.
        sky: { DEFAULT: '#5b8fb0', deep: '#3d6c8a', tint: '#dde9f0', pale: '#eef4f9' },
        // `deep` is a fill, not a text colour: on white it is 2.03:1, so the
        // "free days" figure printed in it failed AA at 15 px. `text` is the
        // same hue darkened until it clears 4.5:1 on every cream surface —
        // use it whenever amber has to be read rather than looked at.
        amber: { DEFAULT: '#f5a623', deep: '#e8941a', tint: '#fbe0b4', text: '#905e11' },
        // Foreground for text sitting on an amber fill. The brand ink is a
        // blue navy and goes muddy on orange; this is the same hue family as
        // the amber itself, darkened. Named for its job, not its colour.
        'on-amber': '#3a2a08',
        // The home screen used to need two colour families of its own here —
        // six desaturated tile fills and a four-token focus card — because the
        // tiles were solid blocks and solid blocks drawn from `amber` and
        // `teal` at full strength left nothing on the screen leading.
        //
        // They are gone. The tiles are white cards with a tinted icon badge,
        // which is what the dashboard has always done, and that shape needs no
        // colours the brand does not already have: `paper` for the card,
        // `cream-deep` for its hairline, `amber`/`teal` at 10-15 % for the
        // badge, `amber-text`/`teal` for the icon inside it. The focus card is
        // `teal-deep` with the real brand `amber` on its button.
        //
        // Ten tokens removed, no new ones added. The measurements that used to
        // justify them now live where the classes are, in `utils/workflow.js`.
        'green-pos': '#4a8b3f',
        // `green-pos` is a fill, and it fails as text everywhere it has been
        // tried: 4.15:1 on plain white, which means every green figure and
        // every "accepted" badge in this app has been below AA. This is the
        // same hue darkened until it clears on the darkest surface it is put
        // on — a 20 % tint of itself — and it is what `text-` classes must
        // use. Exactly the arrangement `amber.DEFAULT` / `amber.text` already
        // has, for exactly the same reason.
        'green-text': '#3b6f32',
        'red-warn': '#c14655',
        // The same, for red on a tint of itself: `red-warn` reads 4.17:1 on
        // its own 10 % wash. Fine on paper, not fine on a coloured card.
        'red-text': '#ae3f4c',
        'sm-border': '#f0e3c8',
        // The calculation page is the one white screen in the app, and white
        // needs its own two tokens: `row` is the tint a list row is drawn in
        // when there is no cream to sit on (1.06:1 — shape by tone, the same
        // trick the ring uses), and `rule` is the hairline that replaces
        // cream-deep as joinery there. `navy` is the estimator's accent, the
        // same one the Aufträge list uses; it was hard-coded in three files.
        row: '#f4f8fb',
        rule: '#e3ebf3',
        navy: { DEFAULT: '#1e5490', wedge: '#eaf2fa', edge: '#cfdeeb' },
        // The estimate picker groups its templates into Innen and Außen zones,
        // each a tinted panel. A card *inside* a panel has to be lighter than
        // the panel or it stops reading as a card at all — and it cannot be
        // written as `bg-teal/[.035]`, because a Tailwind opacity utility
        // composites over whatever is behind the element, which here is the
        // panel and not the page. These two are that mix already resolved:
        // teal at 3.5 % and amber at 5 % over `paper`. Opaque on purpose.
        //
        // The panels themselves stay as opacity utilities (`bg-teal/[.09]`,
        // `bg-amber/[.09]`) because those genuinely do sit on `cream`.
        'zone-in': '#f8fafb',
        'zone-out': '#fefbf4',
        // How long an open quote has been sitting: paper, then two deepenings
        // of the brand teal over the cream page. Opaque for the same reason
        // `zone-in` is — a Tailwind opacity utility composites over whatever
        // is behind the element, and these have to be the colour teal becomes
        // over *cream* regardless of what they are nested in.
        //
        // One hue at three strengths rather than orange-to-red, and that is
        // the whole point: the orange and red that were tried first measured
        // 1.05:1 apart in luminance — different hues, near-identical lightness
        // — so "a week old" and "a fortnight old" were told apart by hue
        // alone, which is the channel a colour-blind reader does not have and
        // the first one to go in sunlight. These steps are 1.24:1 apart, so
        // the ladder survives greyscale.
        'age-warm': '#eae7da',
        'age-hot': '#cbd2cb',
        'age-warm-edge': '#d1d2ca',
        'age-hot-edge': '#b2bdba',
        // Text on those fills, each darkened until it clears AA on the step it
        // sits on. `teal` itself still works on `age-warm` (4.87:1); the deeper
        // step needs its own, and so does the meta line.
        'age-hot-text': '#285e74',
        'age-hot-meta': '#415a6e',
        // The job page's step chain. A step wears its own colour — green when
        // it happened, teal when it is the next thing to do, amber while the
        // timer runs — at two strengths: 25 % for the closed card and its
        // header, 12 % for the opened body. Opaque for the same reason
        // `zone-in` is: a Tailwind opacity utility composites over whatever is
        // behind the element, and these have to be the colour the brand green
        // becomes over *white* wherever the card is nested.
        //
        // 25 % is where it stopped: the dark ink still reads 10.1:1 there, but
        // past 30 % the card starts to look like a warning panel rather than a
        // step. The `-line` values are the same hue at 45 %, which is what a
        // 1 px border needs to stay visible against the fill it encloses.
        'step-done': '#d2e2cf',
        'step-done-soft': '#e8f0e6',
        'step-done-line': '#a9c9a2',
        'step-now': '#cad9df',
        'step-now-soft': '#e4edf0',
        'step-now-line': '#9dbdc8',
        'step-run': '#fce8c8',
        'step-run-soft': '#fdf5e9',
        'step-run-line': '#eccb92',
        // Shadcn system
        background: 'hsl(var(--background))',
        foreground: 'hsl(var(--foreground))',
        card: { DEFAULT: 'hsl(var(--card))', foreground: 'hsl(var(--card-foreground))' },
        popover: { DEFAULT: 'hsl(var(--popover))', foreground: 'hsl(var(--popover-foreground))' },
        primary: { DEFAULT: 'hsl(var(--primary))', foreground: 'hsl(var(--primary-foreground))' },
        secondary: { DEFAULT: 'hsl(var(--secondary))', foreground: 'hsl(var(--secondary-foreground))' },
        muted: { DEFAULT: 'hsl(var(--muted))', foreground: 'hsl(var(--muted-foreground))' },
        accent: { DEFAULT: 'hsl(var(--accent))', foreground: 'hsl(var(--accent-foreground))' },
        destructive: { DEFAULT: 'hsl(var(--destructive))', foreground: 'hsl(var(--destructive-foreground))' },
        border: 'hsl(var(--border))',
        input: 'hsl(var(--input))',
        ring: 'hsl(var(--ring))',
        chart: { '1': 'hsl(var(--chart-1))', '2': 'hsl(var(--chart-2))', '3': 'hsl(var(--chart-3))', '4': 'hsl(var(--chart-4))', '5': 'hsl(var(--chart-5))' },
      },
      borderRadius: {
        lg: 'var(--radius)',
        md: 'calc(var(--radius) - 2px)',
        sm: 'calc(var(--radius) - 4px)',
        '18': '18px',
        '14': '14px',
      },
      fontFamily: {
        headings: ['"Bricolage Grotesque Variable"', '"Bricolage Grotesque"', 'sans-serif'],
        // Bundled from @fontsource-variable (src/index.js) and served from
        // this origin; no request goes to Google.
        body: ['"Inter Variable"', 'Inter', 'system-ui', '-apple-system', 'Segoe UI', 'Roboto', 'Helvetica Neue', 'Arial', 'sans-serif'],
        sans: ['"Inter Variable"', 'Inter', 'system-ui', '-apple-system', 'Segoe UI', 'Roboto', 'Helvetica Neue', 'Arial', 'sans-serif'],
      },
      keyframes: {
        'accordion-down': { from: { height: '0' }, to: { height: 'var(--radix-accordion-content-height)' } },
        'accordion-up': { from: { height: 'var(--radix-accordion-content-height)' }, to: { height: '0' } },
        'fade-in': { from: { opacity: '0', transform: 'translateY(8px)' }, to: { opacity: '1', transform: 'translateY(0)' } },
        'slide-up': { from: { opacity: '0', transform: 'translateY(20px)' }, to: { opacity: '1', transform: 'translateY(0)' } },
        /* Bewegungskonzept (Nov. 2026): drei Dauern, zwei Kurven, sonst nichts. */
        rise: { from: { opacity: '0', transform: 'translateY(10px)' }, to: { opacity: '1', transform: 'none' } },
        pop: { '0%': { transform: 'scale(0)' }, '100%': { transform: 'scale(1)' } },
        drop: { from: { opacity: '0', transform: 'translateY(-14px) scale(.96)' }, to: { opacity: '1', transform: 'none' } },
        shimmer: { from: { backgroundPosition: '100% 0' }, to: { backgroundPosition: '-100% 0' } },
        delta: { '0%': { opacity: '0', transform: 'translateY(6px)' }, '18%': { opacity: '1', transform: 'none' }, '75%': { opacity: '1' }, '100%': { opacity: '0', transform: 'translateY(-8px)' } },
        'scrim-in': { from: { opacity: '0' }, to: { opacity: '1' } },
        'dialog-in': { from: { opacity: '0', transform: 'translateY(10px) scale(.96)' }, to: { opacity: '1', transform: 'none' } },
        'num-up': { from: { opacity: '0', transform: 'translateY(100%)' }, to: { opacity: '1', transform: 'none' } },
        'num-down': { from: { opacity: '0', transform: 'translateY(-100%)' }, to: { opacity: '1', transform: 'none' } },
        draw: { to: { strokeDashoffset: '0' } },
      },
      transitionDuration: { press: '120ms', ui: '220ms', sig: '480ms' },
      transitionTimingFunction: { out: 'cubic-bezier(.2,.8,.2,1)', spring: 'cubic-bezier(.34,1.4,.5,1)' },
      animation: {
        'accordion-down': 'accordion-down 0.2s ease-out',
        'accordion-up': 'accordion-up 0.2s ease-out',
        'fade-in': 'fade-in 0.3s ease-out',
        'slide-up': 'slide-up 0.4s ease-out',
        rise: 'rise 420ms cubic-bezier(.2,.8,.2,1) both',
        pop: 'pop 280ms cubic-bezier(.34,1.4,.5,1) both',
        drop: 'drop 420ms cubic-bezier(.2,.8,.2,1) both',
        shimmer: 'shimmer 1.3s linear infinite',
        delta: 'delta 900ms cubic-bezier(.2,.8,.2,1) forwards',
        'scrim-in': 'scrim-in 220ms cubic-bezier(.2,.8,.2,1) both',
        'dialog-in': 'dialog-in 220ms cubic-bezier(.34,1.4,.5,1) both',
        'num-up': 'num-up 220ms cubic-bezier(.2,.8,.2,1) both',
        'num-down': 'num-down 220ms cubic-bezier(.2,.8,.2,1) both',
      },
    },
  },
  plugins: [require("tailwindcss-animate")],
};
