// Node 22+, Chrome. Run from the repository root.
import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { setTimeout as delay } from 'node:timers/promises';
import assert from 'node:assert/strict';

const url = 'https://www.python.org/downloads/';
const platforms = { windows: 'Win32', mac: 'MacIntel' };
const tokens = { windows: 'Windows NT 10.0; Win64; x64', mac: 'Macintosh; Intel Mac OS X 10_15_7' };
const directory = mkdtempSync(join(tmpdir(), 'downloads-'));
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

function readPage() {
  const panel = document.querySelector('.download-for-current-os');
  if (!panel || document.readyState !== 'complete') return null;
  const visible = element => element.getClientRects().length && getComputedStyle(element).visibility === 'visible';
  const buttons = [...panel.querySelectorAll('.download-buttons a')].filter(visible);
  if (buttons.length !== 1) return null;
  return {
    url: location.href, userAgent: navigator.userAgent, platform: navigator.platform,
    heading: [...panel.querySelectorAll('h1')].find(visible)?.innerText,
    button: buttons[0].innerText, destination: buttons[0].href,
    panelText: panel.innerText.trim(), inViewport: buttons[0].getBoundingClientRect().bottom <= innerHeight
  };
}

async function capture(round, agent, platform, version) {
  const { browserContextId } = await send('Target.createBrowserContext');
  try {
    const { targetId } = await send('Target.createTarget', { url: 'about:blank', browserContextId });
    const { sessionId } = await send('Target.attachToTarget', { targetId, flatten: true });
    const call = (method, params) => send(method, params, sessionId);
    const userAgent = 'Mozilla/5.0 (' + tokens[agent] + ') AppleWebKit/537.36 (KHTML, like Gecko) Chrome/' + version + ' Safari/537.36';
    await call('Emulation.setUserAgentOverride', { userAgent, platform: platforms[platform] });
    await call('Emulation.setDeviceMetricsOverride', { width: 1280, height: 800, deviceScaleFactor: 1, mobile: false });
    const navigation = await call('Page.navigate', { url });
    if (navigation.errorText) throw new Error(navigation.errorText);
    let observed;
    for (let attempt = 0; attempt < 100; attempt++) {
      await delay(200);
      const { result } = await call('Runtime.evaluate', {
        expression: '(' + readPage.toString() + ')()', returnByValue: true
      });
      observed = result.value;
      if (observed) break;
    }
    assert.ok(observed, 'No unique visible download button');
    assert.equal(observed.url, url);
    assert.equal(observed.userAgent, userAgent);
    assert.equal(observed.platform, platforms[platform]);
    assert.ok(observed.inViewport && observed.heading);
    const sample = { round, agent, platform, time: new Date().toISOString(), ...observed };
    if (round === 1 && agent === platform) {
      sample.screenshot = agent + '.jpg';
      const { data } = await call('Page.captureScreenshot', { format: 'jpeg', quality: 88 });
      writeFileSync(sample.screenshot, Buffer.from(data, 'base64'));
    }
    console.log(round, agent, platform, observed.heading, observed.destination);
    return sample;
  } finally {
    await send('Target.disposeBrowserContext', { browserContextId });
  }
}

try {
  const { product } = await send('Browser.getVersion');
  const cases = [['windows', 'windows'], ['mac', 'mac'], ['windows', 'mac'], ['mac', 'windows']];
  const samples = [];
  for (let round = 1; round <= 3; round++) {
    for (const [agent, platform] of cases) {
      samples.push(await capture(round, agent, platform, product.split('/')[1]));
    }
    cases.push(cases.shift());
  }
  writeFileSync('downloads.json', JSON.stringify({ product, samples }, null, 2) + '\n');
} finally {
  const exited = once(chrome, 'exit');
  chrome.kill();
  if (chrome.exitCode === null && chrome.signalCode === null) await exited;
  rmSync(directory, { recursive: true, force: true });
}
