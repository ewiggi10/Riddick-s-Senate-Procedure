const { chromium, devices } = require('playwright');
const OUT = require('path').join(__dirname, '..', 'shots') + '/';
(async () => {
  const browser = await chromium.launch();
  const errs = [];
  // desktop
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  const page = await ctx.newPage();
  page.on('console', m => { if (m.type() === 'error' || m.type() === 'warning') errs.push('console ' + m.type() + ': ' + m.text()); });
  page.on('pageerror', e => errs.push('pageerror: ' + e.message));
  await page.goto('http://127.0.0.1:8791/index.html');
  await page.waitForSelector('#loadstate[hidden]', { state: 'attached', timeout: 20000 });
  await page.waitForTimeout(2500);
  await page.screenshot({ path: OUT + 'd1.png' });
  const info = await page.evaluate(() => ({ canv: [...document.querySelectorAll('#viewer canvas')].map(c => c.width + 'x' + c.height), h2: document.querySelector('#viewer h2')?.textContent, pstate: document.querySelector('#pstate')?.textContent }));
  console.log('desktop first', JSON.stringify(info));
  // click footnote 160 clause
  await page.click('.cl[data-fn="160"]');
  await page.waitForTimeout(2500);
  await page.screenshot({ path: OUT + 'd2.png' });
  console.log('fn160', await page.evaluate(() => document.querySelector('#viewer').innerText.slice(0, 600)));
  // toc click
  await page.click('#toclist a[data-id="usual-form"]');
  await page.waitForTimeout(800);
  console.log('hash', await page.evaluate(() => location.hash + ' current=' + document.querySelector('#toclist a[aria-current="true"]')?.dataset.id));
  await page.screenshot({ path: OUT + 'd3.png' });
  // law mention
  const law = await page.$('.law');
  if (law) { await law.click(); await page.waitForTimeout(2000); console.log('law', await page.evaluate(() => document.querySelector('#viewer').innerText.slice(0, 400))); await page.screenshot({ path: OUT + 'd4.png' }); }
  // search
  await page.fill('#q', 'regular order');
  await page.waitForTimeout(600);
  console.log('search', await page.evaluate(() => document.querySelector('#results .rc')?.textContent));
  await page.screenshot({ path: OUT + 'd5.png' });
  await page.fill('#q', '');
  // index
  await page.click('#tab-index');
  await page.waitForTimeout(800);
  await page.screenshot({ path: OUT + 'd6.png' });
  await page.click('.ixc[data-c="rule-XII"]');
  await page.waitForTimeout(2500);
  await page.screenshot({ path: OUT + 'd7.png' });
  console.log('index rows', await page.evaluate(() => document.querySelectorAll('#ixview tbody tr').length));
  // ext xref
  await page.click('#tab-read');
  await page.waitForTimeout(500);
  const xr = await page.$('.xref.ext');
  await xr.scrollIntoViewIfNeeded(); await xr.click(); await page.waitForTimeout(3000);
  console.log('xref', await page.evaluate(() => document.querySelector('#viewer').innerText.slice(0, 300)));
  await page.screenshot({ path: OUT + 'd8.png' });
  // internal xref + back
  const ix = await page.$('a.xref');
  await ix.scrollIntoViewIfNeeded(); await ix.click(); await page.waitForTimeout(800);
  console.log('after internal', await page.evaluate(() => location.hash + ' back=' + document.querySelector('#back').textContent + ' hidden=' + document.querySelector('#back').hidden));
  await page.screenshot({ path: OUT + 'd9.png' });
  await page.click('#back'); await page.waitForTimeout(600);
  await page.screenshot({ path: OUT + 'd10.png' });
  await ctx.close();
  // phone
  const pctx = await browser.newContext({ ...devices['iPhone 13'] });
  const pp = await pctx.newPage();
  pp.on('pageerror', e => errs.push('phone pageerror: ' + e.message));
  pp.on('console', m => { if (m.type() === 'error') errs.push('phone console: ' + m.text()); });
  await pp.goto('http://127.0.0.1:8791/index.html');
  await pp.waitForSelector('#loadstate[hidden]', { state: 'attached', timeout: 20000 });
  await pp.screenshot({ path: OUT + 'p1.png' });
  await pp.click('.cl[data-fn="3"]');
  await pp.waitForTimeout(3000);
  await pp.screenshot({ path: OUT + 'p2.png' });
  await pp.click('#close'); await pp.waitForTimeout(400);
  await pp.click('#tocbtn'); await pp.waitForTimeout(500);
  await pp.screenshot({ path: OUT + 'p3.png' });
  await pp.click('#toclist a[data-id="objection-to"]'); await pp.waitForTimeout(800);
  await pp.screenshot({ path: OUT + 'p4.png' });
  await pp.click('#tab-index'); await pp.waitForTimeout(800);
  await pp.screenshot({ path: OUT + 'p5.png' });
  await pctx.close();
  await browser.close();
  console.log('ERRORS:\n' + errs.join('\n'));
})();
