// Render SVGs to PNG with a white background (headless Chromium)
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
(async () => {
  const b = await chromium.launch();
  for (const [inp, out, w] of JSON.parse(process.argv[2])) {
    const svg = fs.readFileSync(inp, 'utf8');
    const p = await b.newPage({ viewport: { width: w, height: 100 }, deviceScaleFactor: 1 });
    await p.setContent(`<html><body style="margin:0;background:#fff"><div id=c style="width:${w}px">${svg}</div></body></html>`);
    await p.evaluate((w) => { const s = document.querySelector('svg'); s.setAttribute('width', w); s.removeAttribute('height'); s.style.display='block'; s.style.height='auto'; }, w);
    const el = await p.$('#c'); await el.screenshot({ path: out });
  }
  await b.close();
})();
