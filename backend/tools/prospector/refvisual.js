// Pass B of the reference-site analysis: render the strongest reference sites in a real browser.
// Reads a JSON array of {id, url, trade} from argv[2], writes screenshots to argv[3]/<id>-d.jpg
// (desktop hero, 1440x900) and <id>-m.jpg (mobile hero, 390x844), and one JSON line per site to
// stdout with what only a browser can see: computed fonts and colours of the hero, the animations
// that actually run while scrolling, layout shift and largest contentful paint.
//
//   node refvisual.js picks.json shots/ > visual.jsonl
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const ACCEPT = /^(alle akzeptieren|alles akzeptieren|akzeptieren|alle cookies akzeptieren|zustimmen|alle zulassen|einverstanden|accept all|accept|ok|verstanden|alle auswählen|ich stimme zu)$/i;

async function dismissBanners(page) {
  // Only to see the design underneath; nothing is stored beyond this browser context.
  for (const frame of page.frames()) {
    try {
      const buttons = await frame.$$('button, a[role=button], [role=button], input[type=button]');
      for (const b of buttons.slice(0, 80)) {
        const t = ((await b.innerText().catch(() => '')) || '').trim();
        if (ACCEPT.test(t) && await b.isVisible().catch(() => false)) { await b.click({ timeout: 1500 }).catch(() => {}); return true; }
      }
    } catch (e) { /* cross-origin frames */ }
  }
  return false;
}

const PROBE = () => {
  const cs = (el) => el ? getComputedStyle(el) : null;
  const pick = (el) => { const s = cs(el); return s && { font: s.fontFamily.split(',')[0].replace(/["']/g, '').trim(), size: s.fontSize, weight: s.fontWeight, color: s.color, bg: s.backgroundColor, radius: s.borderRadius, transform: s.textTransform, letter: s.letterSpacing, line: s.lineHeight }; };
  const h1 = document.querySelector('h1');
  const btn = [...document.querySelectorAll('a,button')].find(e => {
    const s = getComputedStyle(e); const r = e.getBoundingClientRect();
    return r.top < innerHeight && r.width > 60 && r.height > 28 && s.backgroundColor !== 'rgba(0, 0, 0, 0)' && s.backgroundColor !== 'transparent' && (e.innerText || '').trim().length > 2 && (e.innerText || '').length < 40;
  });
  const header = document.querySelector('header') || document.querySelector('nav');
  const hs = cs(header);
  return {
    title: document.title, h1: h1 && h1.innerText.slice(0, 140), h1s: pick(h1), body: pick(document.body),
    cta: btn && { text: btn.innerText.trim().slice(0, 40), ...pick(btn) },
    header_sticky: !!(hs && (hs.position === 'sticky' || hs.position === 'fixed')),
    header_bg: hs && hs.backgroundColor, page_h: document.documentElement.scrollHeight,
    hero_img: !!document.querySelector('header img, section img, .hero img, [class*=hero] img, video'),
  };
};

(async () => {
  const picks = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
  const out = process.argv[3];
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch();
  let i = 0;
  const worker = async () => {
    while (i < picks.length) {
      const p = picks[i++];
      const rec = { id: p.id, trade: p.trade, url: p.url };
      const ctx = await browser.newContext({ ignoreHTTPSErrors: true, viewport: { width: 1440, height: 900 }, locale: 'de-DE',
        userAgent: 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36 ServiceMarketProspector/1.0 (+https://servicemarket.at)' });
      await ctx.addInitScript(() => {
        window.__lcp = 0; window.__cls = 0;
        try {
          new PerformanceObserver(l => { for (const e of l.getEntries()) window.__lcp = e.startTime; }).observe({ type: 'largest-contentful-paint', buffered: true });
          new PerformanceObserver(l => { for (const e of l.getEntries()) if (!e.hadRecentInput) window.__cls += e.value; }).observe({ type: 'layout-shift', buffered: true });
        } catch (e) {}
      });
      const page = await ctx.newPage();
      page.setDefaultTimeout(15000);
      // Hard cap per site: some pages spin the CPU or never settle; closing the context frees them.
      let timer, m = null;
      const cap = new Promise((_, rej) => { timer = setTimeout(() => rej(new Error('site timeout 75s')), 75000); });
      try {
       await Promise.race([cap, (async () => {
        const t0 = Date.now();
        await page.goto(p.url, { waitUntil: 'load', timeout: 30000 });
        rec.load_ms = Date.now() - t0;
        await page.waitForTimeout(1200);
        rec.lcp = Math.round(await page.evaluate(() => window.__lcp));
        rec.banner = await dismissBanners(page);
        await page.waitForTimeout(900);
        Object.assign(rec, await page.evaluate(PROBE));
        await page.screenshot({ path: path.join(out, `${p.id}-d.jpg`), type: 'jpeg', quality: 70 });
        // Scroll through the page in steps so scroll-triggered animations start, then count them.
        const steps = Math.min(14, Math.ceil(rec.page_h / 700));
        const seen = new Set();
        let running = 0;
        for (let s = 1; s <= steps; s++) {
          await page.mouse.wheel(0, 700);
          await page.waitForTimeout(220);
          const anims = await page.evaluate(() => document.getAnimations().map(a => a.animationName || a.transitionProperty || (a.effect && a.effect.getKeyframes && Object.keys(a.effect.getKeyframes()[0] || {}).filter(k => !['offset', 'easing', 'composite', 'computedOffset'].includes(k)).join('+')) || 'web-animation'));
          running = Math.max(running, anims.length);
          anims.forEach(a => seen.add(a));
        }
        rec.anim_peak = running;
        rec.anim_kinds = [...seen].slice(0, 20);
        rec.cls = Math.round((await page.evaluate(() => window.__cls)) * 1000) / 1000;
        m = await browser.newContext({ ignoreHTTPSErrors: true, ...require('playwright').devices['iPhone 13'], locale: 'de-DE' });
        const mp = await m.newPage();
        try {
          await mp.goto(p.url, { waitUntil: 'load', timeout: 30000 });
          await mp.waitForTimeout(1200);
          await dismissBanners(mp);
          await mp.waitForTimeout(700);
          rec.m_tel_visible = await mp.evaluate(() => [...document.querySelectorAll('a[href^="tel:"]')].some(a => { const r = a.getBoundingClientRect(); return r.top >= 0 && r.top < innerHeight && r.width > 0; }));
          rec.m_overflow = await mp.evaluate(() => document.documentElement.scrollWidth > innerWidth + 2);
          await mp.screenshot({ path: path.join(out, `${p.id}-m.jpg`), type: 'jpeg', quality: 70 });
        } catch (e) { rec.m_error = String(e).slice(0, 120); }
        await m.close().catch(() => {});
       })()]);
      } catch (e) {
        rec.error = String(e).slice(0, 160);
      }
      clearTimeout(timer);
      if (m) await m.close().catch(() => {});
      process.stdout.write(JSON.stringify(rec) + '\n');
      await ctx.close().catch(() => {});
    }
  };
  await Promise.all(Array.from({ length: Number(process.env.CONC || 3) }, worker));
  await browser.close();
})();
