// Renders JavaScript-only sites for webscore.py: reads a JSON array of URLs
// from argv[2], writes one {url, final, html} JSON line per page to stdout.
const { chromium } = require('playwright');
const fs = require('fs');
(async () => {
  const urls = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ ignoreHTTPSErrors: true, viewport: { width: 390, height: 800 } });
  await ctx.route('**/*', r => ['image', 'media', 'font'].includes(r.request().resourceType()) ? r.abort() : r.continue());
  let i = 0;
  const worker = async () => {
    while (i < urls.length) {
      const url = urls[i++];
      const page = await ctx.newPage();
      try {
        await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 20000 });
        await page.waitForLoadState('networkidle', { timeout: 6000 }).catch(() => {});
        process.stdout.write(JSON.stringify({ url, final: page.url(), html: (await page.content()).slice(0, 1500000) }) + '\n');
      } catch (e) {
        process.stdout.write(JSON.stringify({ url, error: String(e).slice(0, 200) }) + '\n');
      }
      await page.close().catch(() => {});
    }
  };
  await Promise.all(Array.from({ length: 6 }, worker));
  await browser.close();
})();
