// SPDX-License-Identifier: GPL-3.0-or-later
// review lane F2: the computer's pages (no app mode) -- the partner install of the review's seeded pair, driven in its
// browser and mobile layouts: no shelf head, no kit asked for, the library's cards keep their two dates
import { device, sleep } from '/run/media/bruno/Data/allCoding/HelperSoftware/Parseh/.claude/worktrees/a071-ux/.claude/a071-build/ux-review/tools/common.mjs';
const dev = await device('phone', {repair: false});
const out = Deno.args[0] || '/tmp/computer';
try {
  for (const mode of ['browser', 'mobile']) {
    const ctx = await dev.browser.newContext({viewport: {width: mode === 'mobile' ? 390 : 1280, height: 844}, ignoreHTTPSErrors: true});
    const base = 'https://127.0.0.1:' + dev.partnerPort;
    await ctx.addCookies([{name: 'parseh_mode', value: mode, url: base}]);
    const p = await ctx.newPage();
    const asked = [];
    p.on('request', r => { if (/devkit|appshelf|appbar/.test(r.url())) asked.push(r.url().replace(base, '')); });
    for (const path of ['/m/books/', '/m/videos/', '/studio/', '/exercises/']) {
      if (mode === 'browser' && path.startsWith('/m/')) continue;
      await p.goto(base + path); await sleep(1800);
      const r = await p.evaluate(() => ({app: document.documentElement.getAttribute('data-app'), head: document.querySelectorAll('.dk-shelfhead,.dk-fab,#app-libfind').length,
        search: !!document.querySelector('.searchrow #search'), title: (document.querySelector('main h1') || {}).textContent || '',
        dates: [...document.querySelectorAll('#cards .card .dates')].map(d => d.textContent.trim()).slice(0, 2)}));
      console.log(mode, path, JSON.stringify(r));
      await p.screenshot({path: `${out}-${mode}-${path.replace(/\//g, '_')}.png`});
    }
    console.log(mode, 'kit/appshelf/appbar asked for:', JSON.stringify(asked));
    await ctx.close();
  }
} finally { await dev.close(); }
