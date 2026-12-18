const puppeteer = require('puppeteer-core');
const fs = require('fs');
const OUT = process.env.HOME + '/Desktop/RateWatch/docs/screenshots/';
const ADMIN = fs.readFileSync('adminkey.txt','utf8').trim();
const BASE = 'https://api.halyna-yarkun.politechlinux.webuniverseua.com';
const sleep = ms => new Promise(r => setTimeout(r, ms));

(async () => {
  const browser = await puppeteer.launch({
    executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    headless: 'new', defaultViewport: { width: 1000, height: 900, deviceScaleFactor: 1.5 },
  });
  const page = await browser.newPage();
  const fresh = async () => { await page.goto(BASE + '/docs', { waitUntil: 'networkidle2' }); await page.waitForSelector('.opblock'); };

  async function setKey(k) {
    await page.click('.btn.authorize');
    await page.waitForSelector('.auth-container');
    const lo = await page.$('.auth-container .btn.modal-btn.auth.button:not(.authorize)');
    const hasLogout = await page.evaluate(() => [...document.querySelectorAll('.auth-container button')].some(b => b.textContent.trim() === 'Logout'));
    if (hasLogout) await page.evaluate(() => [...document.querySelectorAll('.auth-container button')].find(b => b.textContent.trim() === 'Logout').click());
    if (k) {
      await page.type('.auth-container input[type=text], .auth-container input[type=password]', k);
      await page.evaluate(() => [...document.querySelectorAll('.auth-container button')].find(b => b.textContent.trim() === 'Authorize').click());
    }
    await page.evaluate(() => (document.querySelector('.auth-container .btn-done') || document.querySelector('.modal-ux-header .close-modal')).click());
    await sleep(300);
  }
  const block = async (method, p) => {
    const h = await page.evaluateHandle((method, p) => {
      return [...document.querySelectorAll('.opblock.opblock-' + method)].find(b => b.querySelector('.opblock-summary-path').getAttribute('data-path') === p);
    }, method, p);
    return h.asElement();
  };
  async function exec(name, method, p, o = {}) { try { await exec2(name, method, p, o); } catch (e) { await page.screenshot({ path: 'fail.png' }); throw e; } }
  async function exec2(name, method, p, { params = {}, body = null } = {}) {
    let b = await block(method, p);
    if (!await b.$('.opblock-body')) await b.$eval('.opblock-summary-control', e => e.click());
    await page.waitForFunction(el => !!el.querySelector('.try-out__btn'), {}, b);
    if (await b.$('.try-out__btn:not(.cancel)')) await b.$eval('.try-out__btn', e => e.click());
    await sleep(200);
    for (const [n, v] of Object.entries(params)) {
      await page.evaluate((el, n, v) => {
        const row = [...el.querySelectorAll('tr[data-param-name]')].find(r => r.getAttribute('data-param-name') === n);
        const inp = row.querySelector('input'); inp.focus(); inp.select();
      }, b, n);
      await page.keyboard.type(String(v), { delay: 30 }); await page.keyboard.press('Tab');
    }
    if (body !== null) {
      const ta = await b.$('textarea.body-param__text');
      await ta.click({ clickCount: 3 });
      await page.keyboard.down('Meta'); await page.keyboard.press('KeyA'); await page.keyboard.up('Meta');
      await page.keyboard.press('Backspace');
      await page.evaluate((el, v) => { el.value = v; el.dispatchEvent(new Event('input', { bubbles: true })); }, ta, body);
      await ta.type(' '); await page.keyboard.press('Backspace');
    }
    await b.$eval('.execute', e => e.click());
    await page.waitForFunction(el => !!el.querySelector('.live-responses-table'), { timeout: 20000 }, b);
    await sleep(700);
    // сховати довгий перелік відповідей-схем, залишити лише «Server response»
    await page.evaluate(el => { const t = el.querySelectorAll('.responses-table:not(.live-responses-table)'); t.forEach(x => x.style.display = 'none');
      const h = [...el.querySelectorAll('.responses-inner h4')].filter(x => x.textContent.trim() === 'Responses' ); h.forEach((x,i)=>{ if(i>0) x.style.display='none'; }); }, b);
    await b.scrollIntoView();
    await b.screenshot({ path: OUT + name + '.png' });
    console.log('shot', name);
  }

  // --- без ключа ---
  await fresh();
  await exec('5_1_health', 'get', '/health');
  await exec('5_2_version', 'get', '/version');
  await exec('5_3_no_key', 'get', '/api/rates');
  // --- неправильний ключ ---
  await setKey('wrong-key-123');
  await exec('5_4_bad_key', 'get', '/api/rates');
  // --- адмін ---
  await setKey(ADMIN);
  await exec('5_5_create_key', 'post', '/api/keys', { body: '{\n  "name": "Мобільний застосунок",\n  "role": "user"\n}' });
  const created = await page.evaluate(() => { const t = [...document.querySelectorAll('.live-responses-table pre.microlight')].map(x => x.textContent).find(x => x.includes('api_key')); return t; });
  const userKey = JSON.parse(created).api_key;
  fs.writeFileSync('userkey.txt', userKey);
  // --- звичайний користувач ---
  await setKey(userKey);
  await exec('5_6_forbidden', 'get', '/api/keys');
  await exec('5_7_rates', 'get', '/api/rates/{code}', { params: { code: 'USD' } });
  await exec('5_8_convert', 'get', '/api/rates/convert', { params: { from: 'USD', to: 'UAH', amount: 100 } });
  await exec('5_9_stats', 'get', '/api/rates/{code}/stats', { params: { code: 'USD', days: 14 } });
  await exec('5_10_create_watch', 'post', '/api/watchlist', { body: '{\n  "currency": "USD",\n  "direction": "above",\n  "threshold": 45,\n  "note": "Купити валюту"\n}' });
  await fresh(); await setKey(userKey);
  await exec('5_12_validation', 'post', '/api/watchlist', { body: '{\n  "currency": "US",\n  "direction": "up",\n  "threshold": -1\n}' });
  // ще пара записів для /api/alerts
  for (const b of ['{"currency":"EUR","direction":"below","threshold":40,"note":"Поїздка"}', '{"currency":"PLN","direction":"above","threshold":12}'])
    await fetch(BASE + '/api/watchlist', { method: 'POST', headers: { 'X-API-Key': userKey, 'Content-Type': 'application/json' }, body: b });
  await fresh(); await setKey(userKey);
  await exec('5_11_alerts', 'get', '/api/alerts');
  await fresh(); await setKey(userKey);
  await exec('5_14_usage', 'get', '/api/usage', { params: { limit: 5 } });
  // --- ліміт: вичерпуємо хвилину і робимо запит у Swagger ---
  for (let i = 0; i < 70; i++) await fetch(BASE + '/api/usage', { headers: { 'X-API-Key': userKey } });
  await fresh(); await setKey(userKey);
  await exec('5_13_rate_limit', 'get', '/api/usage', { params: { limit: 5 } });
  await browser.close();
})().catch(e => { console.error('FAIL', e.message); process.exit(1); });
