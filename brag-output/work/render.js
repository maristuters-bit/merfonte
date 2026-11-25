// usage: node render.js stills t1,t2,... | node render.js video
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path'), { spawn } = require('child_process');
const SITE = path.resolve(__dirname, '../../site');
const WORK = __dirname;
const FPS = 30, DUR = 34 * (60 / 90), N = Math.round(DUR * FPS);
const types = { '.css': 'text/css', '.woff2': 'font/woff2', '.png': 'image/png', '.webp': 'image/webp', '.html': 'text/html' };
(async () => {
  const mode = process.argv[2];
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
  await page.route('http://brag.local/**', r => {
    const u = new URL(r.request().url()).pathname;
    const f = u === '/video.html' ? path.join(WORK, 'video.html') : path.join(SITE, u);
    if (!f.startsWith(SITE) && f !== path.join(WORK, 'video.html')) return r.abort();
    if (!fs.existsSync(f)) { console.error('404', u); return r.fulfill({ status: 404, body: '' }); }
    r.fulfill({ status: 200, body: fs.readFileSync(f), contentType: types[path.extname(f)] || 'application/octet-stream' });
  });
  await page.goto('http://brag.local/video.html');
  await page.evaluate(() => window.ready());
  if (mode === 'stills') {
    fs.mkdirSync(path.join(WORK, 'stills'), { recursive: true });
    for (const t of process.argv[3].split(',').map(Number)) {
      await page.evaluate(t => window.renderAt(t), t);
      await page.screenshot({ path: path.join(WORK, 'stills', `t${t.toFixed(2)}.png`) });
    }
  } else {
    const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'png', '-i', '-',
      '-c:v', 'libx264', '-preset', 'slow', '-crf', '16', '-pix_fmt', 'yuv420p', '-r', String(FPS), path.join(WORK, 'video-silent.mp4')], { stdio: ['pipe', 'inherit', 'inherit'] });
    for (let i = 0; i < N; i++) {
      await page.evaluate(t => window.renderAt(t), i / FPS);
      const buf = await page.screenshot({ type: 'png' });
      if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r));
      if (i % 60 === 0) console.log('frame', i, '/', N);
    }
    ff.stdin.end();
    await new Promise(r => ff.on('close', r));
  }
  await browser.close();
})();
