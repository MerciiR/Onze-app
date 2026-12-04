// Rendert scene.html beeld voor beeld in headless Chromium (WebGL via SwiftShader).
//   node render.js tijdlijn.json uit.mp4 30
//   node render.js tijdlijn.json uit-prefix 0 --stills 1.2,5.0,...
//   node render.js tijdlijn.json stuk.mp4 30 --range 50.0,54.7   (alleen dit stuk)
const { chromium } = require('playwright');
const http = require('http');
const fs = require('fs');
const path = require('path');
const os = require('os');
const { spawnSync } = require('child_process');

const HIER = __dirname;
const [tlPad, uit, fpsArg, vlag, stillsArg] = process.argv.slice(2);
const TL = JSON.parse(fs.readFileSync(tlPad, 'utf8'));
const W = 1080, H = 1920;
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json' };

function server() {
  return new Promise((ok) => {
    const s = http.createServer((req, res) => {
      const p = path.join(HIER, decodeURIComponent(req.url.split('?')[0]));
      if (!p.startsWith(HIER) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { res.writeHead(404); return res.end(); }
      res.writeHead(200, { 'Content-Type': TYPES[path.extname(p)] || 'application/octet-stream' });
      fs.createReadStream(p).pipe(res);
    }).listen(0, '127.0.0.1', () => ok(s));
  });
}

async function nieuwePagina(browser, poort) {
  const page = await browser.newPage({ viewport: { width: W, height: H }, deviceScaleFactor: 1 });
  page.on('pageerror', (e) => { console.error('scene-fout:', e.message); process.exitCode = 1; });
  await page.addInitScript((tl) => { window.TL = tl; }, TL);
  await page.goto(`http://127.0.0.1:${poort}/scene.html`);
  await page.waitForFunction(() => window.klaar === true, null, { timeout: 60000 });
  return page;
}

async function beeld(page, t, type, pad) {
  await page.evaluate((t) => window.renderFrame(t), t);
  await page.screenshot({ path: pad, type, quality: type === 'jpeg' ? 93 : undefined, clip: { x: 0, y: 0, width: W, height: H } });
}

(async () => {
  const srv = await server();
  const poort = srv.address().port;
  const browser = await chromium.launch({ args: ['--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  try {
    if (vlag === '--stills') {
      const page = await nieuwePagina(browser, poort);
      const ts = stillsArg.split(',').map(Number);
      for (let i = 0; i < ts.length; i++) {
        const pad = `${uit}-${String(i).padStart(2, '0')}.png`;
        await beeld(page, ts[i], 'png', pad);
        console.log('  still', ts[i].toFixed(2), '→', path.basename(pad));
      }
      return;
    }
    const fps = Number(fpsArg);
    let [i0, i1] = [0, Math.ceil(TL.totaal * fps)];
    if (vlag === '--range') { const [a, b] = stillsArg.split(',').map(Number); i0 = Math.round(a * fps); i1 = Math.round(b * fps); }
    const n = i1 - i0;
    const map = fs.mkdtempSync(path.join(os.tmpdir(), 'petryk-'));
    const werkers = Math.max(1, Math.min(4, os.cpus().length));
    const pages = await Promise.all(Array.from({ length: werkers }, () => nieuwePagina(browser, poort)));
    let klaar = 0;
    const start = Date.now();
    await Promise.all(pages.map(async (page, w) => {
      for (let i = w; i < n; i += werkers) {
        await beeld(page, (i0 + i) / fps, 'jpeg', path.join(map, `f${String(i).padStart(5, '0')}.jpg`));
        klaar++;
        if (klaar % (fps * 5) === 0) {
          const s = (Date.now() - start) / 1000;
          console.log(`  ${(klaar / fps).toFixed(0)}s / ${TL.totaal.toFixed(0)}s  (nog ~${Math.round(s / klaar * (n - klaar))}s)`);
        }
      }
    }));
    const r = spawnSync('ffmpeg', ['-y', '-loglevel', 'error', '-framerate', String(fps), '-i', path.join(map, 'f%05d.jpg'),
      '-c:v', 'libx264', '-preset', 'medium', '-crf', '16', '-pix_fmt', 'yuv420p', uit], { stdio: 'inherit' });
    fs.rmSync(map, { recursive: true, force: true });
    if (r.status !== 0) { console.error('ffmpeg mislukt'); process.exitCode = 1; }
  } finally {
    await browser.close();
    srv.close();
  }
})();
