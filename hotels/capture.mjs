// Node 22+, Chrome. Run from the repository root.
import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { setTimeout as delay } from 'node:timers/promises';


const output = process.argv[2];
if (!output) throw new Error('Supply a new output directory');
mkdirSync(output);
mkdirSync(join(output, 'evidence'));
const directory = mkdtempSync(join(tmpdir(), 'hotel-study-'));
const chrome = spawn(process.env.CHROME || 'google-chrome', [
  '--headless', '--remote-debugging-pipe', '--disable-background-networking',
  '--no-first-run', '--lang=en-US', '--user-data-dir=' + directory, 'about:blank'
], { stdio: ['ignore', 'ignore', 'inherit', 'pipe', 'pipe'] });

// Chrome's DevTools pipe carries NUL-delimited JSON messages.
let sequence = 0;
let buffer = '';
const pending = new Map();
chrome.stdio[4].setEncoding('utf8').on('data', chunk => {
  const messages = (buffer + chunk).split('\0');
  buffer = messages.pop();
  for (const message of messages) {
    const { id, result, error } = JSON.parse(message);
    if (!pending.has(id)) continue;
    const { resolve, reject, timer } = pending.get(id);
    clearTimeout(timer);
    pending.delete(id);
    if (error) reject(new Error(error.message));
    else resolve(result);
  }
});

function send(method, params = {}, sessionId) {
  return new Promise((resolve, reject) => {
    const id = ++sequence;
    const timer = setTimeout(() => {
      pending.delete(id);
      reject(new Error('Timeout in ' + method));
    }, 30000);
    pending.set(id, { resolve, reject, timer });
    chrome.stdio[3].write(JSON.stringify({ id, method, params, sessionId }) + '\0');
  });
}


const hotels = {
  life: ['herald-square', 'Classic Queen', 'Classic King Room', 'Classic Queen Accessible Roll In Shower'],
  pod: ['pod-times-square', 'Bunk Pod', 'Full Pod', 'Full Pod'],
  jewel: ['the-jewel-facing-rockefeller-center', 'Premier Room', 'Superior Room', 'Superior Room']
};
const stay = '?checkin=2027-02-09&checkout=2027-02-10&group_adults=2&group_children=0&no_rooms=1&selected_currency=USD';
const captures = {};

async function visit(hotel, mobile, round, product) {
  const [slug, room, nextDesktop, nextMobile] = hotels[hotel];
  const address = 'https://www.booking.com/hotel/us/' + slug + '.html' + stay;
  const name = [hotel, round, mobile ? 'mobile' : 'desktop'].join('-');
  const { browserContextId } = await send('Target.createBrowserContext');
  try {
    const { targetId } = await send('Target.createTarget', { url: 'about:blank', browserContextId });
    const { sessionId } = await send('Target.attachToTarget', { targetId, flatten: true });
    const call = (method, params) => send(method, params, sessionId);
    async function read(expression) {
      const { result } = await call('Runtime.evaluate', { expression, returnByValue: true });
      return result.value;
    }

    const token = mobile ? 'Linux; Android 13; Pixel 7' : 'Windows NT 10.0; Win64; x64';
    const userAgent = 'Mozilla/5.0 (' + token + ') AppleWebKit/537.36 (KHTML, like Gecko) Chrome/' +
      product.split('/')[1] + (mobile ? ' Mobile' : '') + ' Safari/537.36';
    await call('Emulation.setUserAgentOverride', {
      userAgent, platform: mobile ? 'Linux armv8l' : 'Win32'
    });
    await call('Emulation.setDeviceMetricsOverride', {
      width: mobile ? 390 : 1440, height: 1050, deviceScaleFactor: 1, mobile
    });
    await call('Page.navigate', { url: address });
    await delay(4500);
    const body = await read('document.body.innerText');
    if (/captcha|verify you are human|access denied|unusual activity|security verification/i.test(body)) {
      throw new Error('Verification required');
    }
    const time = new Date().toISOString();
    const start = body.indexOf('\n' + room + '\n');
    const end = body.indexOf('\n' + (mobile ? nextMobile : nextDesktop), start + 1);
    if (start < 0 || end < 0 || !['Feb 9', 'Feb 10', '2 adults'].every(t => body.includes(t))) {
      throw new Error(name + ' missing room, dates or occupancy. Check availability and page layout.');
    }
    const text = body.slice(start, end).trim();
    await read(`[...document.querySelectorAll('body *')].find(e =>
      e.innerText?.trim() === ${JSON.stringify(room)} && e.getClientRects().length
    )?.scrollIntoView({block:'start'})`);
    await read('window.scrollBy(0,-100)');
    await delay(650);
    const { data } = await call('Page.captureScreenshot', { format: 'jpeg', quality: 85 });
    writeFileSync(join(output, 'evidence', name + '.jpg'), Buffer.from(data, 'base64'));
    captures[name] = { address, time, userAgent, room, product, text };
    writeFileSync(join(output, 'captures.json'), JSON.stringify(captures, null, 2) + '\n');
    console.log(name, time);
  } finally {
    await send('Target.disposeBrowserContext', { browserContextId });
  }
}

try {
  const { product } = await send('Browser.getVersion');
  for (const round of [1, 2]) {
    const order = round === 1 ? [false, true] : [true, false];
    for (const hotel of Object.keys(hotels)) {
      for (const mobile of order) await visit(hotel, mobile, round, product);
    }
  }
} finally {
  const exited = once(chrome, 'exit');
  chrome.kill();
  if (chrome.exitCode === null && chrome.signalCode === null) await exited;
  rmSync(directory, { recursive: true, force: true });
}
