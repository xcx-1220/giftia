"""Rehearse a site's browser cache change at one unchanged HTTPS origin."""

import argparse
import json
import os
from pathlib import Path
import re
from secrets import token_urlsafe
import shutil
import subprocess
from uuid import uuid4

from release_config import digest
from role_service import RoleService
from stage1 import Lab, SOURCE
from stage5_probe import prepare
from verify import require
from verify_r2_release import TLSProxy, client, run_candidate, tls_proxy, verify_assets
from verify_stage4 import OWNER


class SwitchableOrigin(TLSProxy):
    old = True
    previous_web = None

    def do_POST(self):
        if self.path == '/__rehearsal/candidate':
            type(self).old = False
            self.send_response(204)
            self.end_headers()
        else:
            super().do_POST()

    def do_GET(self):
        if not self.old or self.path.startswith('/api/'):
            return super().do_GET()
        assets = {'/': ('index.html', 'text/html'), '/index.html': ('index.html', 'text/html'),
                  '/sw.js': ('sw.js', 'text/javascript'), '/app.js': ('app.js', 'text/javascript'),
                  '/chat.js': ('chat.js', 'text/javascript'), '/chat.css': ('chat.css', 'text/css'),
                  '/room.js': ('room.js', 'text/javascript'), '/room.css': ('room.css', 'text/css'),
                  '/together.js': ('together.js', 'text/javascript'), '/together.css': ('together.css', 'text/css'),
                  '/desk.js': ('desk.js', 'text/javascript'), '/desk.css': ('desk.css', 'text/css'),
                  '/window-motion.js': ('window-motion.js', 'text/javascript'),
                  '/workshop.js': ('workshop.js', 'text/javascript'), '/workshop.css': ('workshop.css', 'text/css'),
                  '/listening.js': ('listening.js', 'text/javascript'),
                  '/mic-worklet.js': ('mic-worklet.js', 'text/javascript'),
                  '/isla-0659c342.webp': ('isla-0659c342.webp', 'image/webp'),
                  '/xiyin-avatar-9a44addc.webp': ('xiyin-avatar-9a44addc.webp', 'image/webp'),
                  '/xiyin-window-8471cd39.webp': ('xiyin-window-8471cd39.webp', 'image/webp'),
                  '/push.js': ('push.js', 'text/javascript'),
                  '/style.css': ('style.css', 'text/css'), '/manifest.json': ('manifest.json', 'application/json'),
                  '/icons/icon-192.png': ('icons/icon-192.png', 'image/png'),
                  '/icons/icon-512.png': ('icons/icon-512.png', 'image/png')}
        if self.path not in assets:
            self.send_error(404)
            return
        file, content_type = assets[self.path]
        directory = SOURCE.parent / 'web'
        if self.previous_web and (self.previous_web / file).is_file():
            directory = self.previous_web
        source = directory / file
        if not source.is_file():
            self.send_error(404)
            return
        data = source.read_bytes()
        self.send_response(200)
        self.send_header('Content-Type', content_type)
        self.send_header('Cache-Control', 'no-cache' if file.endswith(('.html', '.js', '.css')) else 'public, max-age=86400')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)


BROWSER = r"""async page => {
  const fixture = __FIXTURE__;
  const context = await page.context().browser().newContext({ ignoreHTTPSErrors: true, viewport: {width:390,height:844} });
  try {
    const prior = await context.newPage();
    await prior.goto(fixture.origin, {waitUntil:'domcontentloaded'});
    await prior.evaluate(async () => {
      await navigator.serviceWorker.register('/sw.js');
      await navigator.serviceWorker.ready;
      await caches.open('unrelated-app-cache');
      localStorage.setItem('ella.history.test', '["old browser data retained"]');
    });
    await prior.waitForFunction(() => navigator.serviceWorker.controller);
    if (fixture.previousHarness) {
      await prior.getByLabel('会话凭据').fill(fixture.token);
      await prior.getByRole('button', {name:'进入', exact:true}).click();
      await prior.getByText('搭档 · 隔离会话', {exact:true}).waitFor();
    }
    await prior.evaluate(() => { window.priorWorker = navigator.serviceWorker.controller; });
    if (!(await prior.evaluate(() => caches.keys())).includes(fixture.previousCache)) throw Error('Previous shell did not cache');
    await prior.evaluate(() => fetch('/__rehearsal/candidate', {method:'POST'}));
    await prior.evaluate(async () => (await navigator.serviceWorker.getRegistration('/')).update());
    await prior.waitForFunction(async ({previousCache, currentCache}) => {
      const keys = await caches.keys();
      const current = navigator.serviceWorker.controller;
      return current && current !== window.priorWorker && current.state === 'activated' &&
        keys.includes(currentCache) && !keys.includes(previousCache);
    }, fixture);
    await prior.close();

    const current = await context.newPage();
    const navigation = await current.goto(fixture.origin, {waitUntil:'domcontentloaded'});
    const marker = '<h1>汐音</h1>';
    const coldNewShell = (await navigation.text()).includes(marker);
    if (!coldNewShell) {
      const fetched = await current.evaluate(async () => (await fetch('/', {cache:'no-store'})).text());
      const refreshed = await current.reload({waitUntil:'domcontentloaded'});
      if (!(await refreshed.text()).includes(marker)) {
        throw Error(`Cold open and reload both served the old shell; live fetch new shell=${fetched.includes(marker)}`);
      }
    }
    if (!fixture.previousHarness) {
      await current.getByLabel('会话凭据').fill(fixture.token);
      await current.getByRole('button', {name:'进入', exact:true}).click();
    }
    await current.getByText('搭档 · 隔离会话', {exact:true}).waitFor();
    await current.getByRole('button', {name:'一起读', exact:true}).waitFor();
    await current.getByRole('heading', {name:'汐音', exact:true}).waitFor();
    const policy = await current.evaluate(async cache => {
      const home = await (await caches.open(cache)).match('/');
      return ['cache-control', 'content-security-policy', 'permissions-policy'].map(name => home.headers.get(name) || '');
    }, fixture.currentCache);
    if (!['no-transform','no-store'].every(v => policy[0].split(/,\s*/).includes(v)) ||
        !policy[1].includes("script-src 'self';") || !policy[2].includes('microphone=(self)')) {
      throw Error('Unexpected cached home policy');
    }
    const manifest = await current.evaluate(async cache =>
      (await (await caches.open(cache)).match('/manifest.json')).json(), fixture.currentCache);
    if (manifest.short_name !== '汐音') throw Error('Old app name in cached manifest');
    for (const url of ['./#voice', './#books']) {
      if (!manifest.shortcuts?.some(entry => entry.url === url)) throw Error('Missing shortcut ' + url);
    }
    await current.goto(fixture.origin + '/#voice');
    await current.locator('#presence-dialog[open]').waitFor({timeout: 5000});
    await current.getByRole('button', {name:'关闭声音与表情设置'}).click();
    await current.locator('.portrait').evaluate(image => image.decode());
    await current.locator('#open-room').click();
    await current.locator('#room[data-painted=true]').waitFor({timeout:5000});
    await current.locator('#open-room').click();
    const studio = await current.evaluate(async () => {
      const session = await (await fetch('/api/web/state')).json();
      const call = (opts, view = session.conversation) => fetch('/api/web/studio', {
        headers: {'Content-Type':'application/json', 'X-Conversation':view},
        method: opts ? 'POST' : 'GET', body: opts ? JSON.stringify(opts) : undefined
      });
      const first = await call();
      if (!first.ok || (await call(null, 'old')).status !== 409) return 'view-' + first.status;
      const original = await first.json();
      const change = {action:'add', title:'一把伞', consent:true, version:original.version,
        text:'走廊里放着一把很大的伞。她每天都去擦一遍伞柄。等到雨真的落下来，她才发现那把伞里住了一只小猫。'};
      const saved = await call(change);
      if (!saved.ok || (await call(change)).status !== 409) return 'stale-' + saved.status;
      const state = await (await call()).json();
      const item = state.items.at(-1);
      if (!item || item.text !== change.text || item.author) return 'consent';
      const removed = await call({version:state.version, id:item.id, action:'remove'});
      if (!removed.ok || (await removed.json()).items.length !== original.items.length) return 'remove';
      return 'roundtrip';
    });
    if (studio !== 'roundtrip') throw Error('Studio check: ' + studio);
    const state = await current.evaluate(async cache => ({
      entries: (await (await caches.open(cache)).keys()).map(request => new URL(request.url).pathname),
      keys: await caches.keys(),
      prior: localStorage.getItem('ella.history.test'),
    }), fixture.currentCache);
    const shell = ['/', '/chat.css', '/chat.js', '/room.css', '/room.js', '/listening.js', '/mic-worklet.js',
                   '/window-motion.js', '/workshop.js', '/workshop.css', '/together.js', '/together.css',
                   '/desk.js', '/desk.css',
                   '/manifest.json', '/icons/icon-192.png', '/icons/icon-512.png'];
    if (state.entries.length !== shell.length || shell.some(name => !state.entries.includes(name)) ||
        state.entries.some(name => name.startsWith('/api')) ||
        !state.keys.includes('unrelated-app-cache') || !state.prior?.includes('old browser data retained')) throw Error('Cache scope is wrong');
    await context.setOffline(true);
    await current.reload({waitUntil:'domcontentloaded'});
    await current.getByText('连接中断，正在重连', {exact:true}).waitFor();
    await context.setOffline(false);
    await current.getByText('搭档 · 隔离会话', {exact:true}).waitFor();
    return {studio, updatedLegacyWorker:true, previousCache:fixture.previousCache, currentCache:fixture.currentCache,
      priorSessionRetained:fixture.previousHarness, shortcuts:true, windowPortrait:true,
      coldOpen:true, coldNewShell, offlineShell:true, recoveredSession:true, cachedApiResponses:0};
  } finally {
    await context.close();
  }
}"""


def main(openssl, previous_web=None):
    cli = shutil.which('playwright-cli')
    require(cli, 'The Playwright CLI package is required')
    playwright = Path(cli).parent / 'node_modules/@playwright/cli/node_modules/playwright'
    require(playwright.is_dir(), 'Could not locate the installed Playwright package')
    root = SOURCE / '.stage1' / 'r2-validation' / ('cache-' + uuid4().hex[:10])
    print(f'Evidence directory: {root}', flush=True)
    lab = Lab(root, 18183, 18184)
    prepare(lab)
    RoleService(lab.database, root).store.close()
    config = SOURCE.parent / 'config'
    token = token_urlsafe(32)
    SwitchableOrigin.old = True
    SwitchableOrigin.previous_web = previous_web.resolve() if previous_web else None
    previous_cache = 'ella-shell-quality-v2-time'
    cache_pattern = r"const CACHE = '(ella-shell-harness-v[0-9]+)';"
    current_worker = (SOURCE / "web" / "sw.js").read_text(encoding="utf-8")
    current = re.search(cache_pattern, current_worker)
    require(current, 'Missing current Harness worker cache')
    if previous_web:
        worker = (previous_web / 'sw.js').read_text(encoding='utf-8')
        cache = re.search(cache_pattern, worker)
        require(cache and cache[1] != current[1], 'Expected a previous Harness worker')
        previous_cache = cache[1]
    with tls_proxy(lab, openssl, SwitchableOrigin) as (origin, cert):
        manifest = root / 'release.json'
        manifest.touch(mode=0o600)
        manifest.write_text(json.dumps({'origin': origin, 'owner': OWNER, 'accounts': {OWNER: digest(token)},
                                        'settings_file': str(config / 'settings.toml'),
                                        'persona_file': str(config / 'persona.toml')}), encoding='utf-8')
        script = root / 'browser-cache.cjs'
        test = BROWSER.replace('__FIXTURE__', json.dumps({'origin': origin, 'token': token, 'currentCache': current[1],
                                                         'previousHarness': bool(previous_web), 'previousCache': previous_cache}))
        script.write_text(f'const test = {test};\n' + r"""
const {createHash, X509Certificate} = require('node:crypto');
const {readFileSync} = require('node:fs');
const {chromium} = require(process.argv[2]);
(async () => {
  const certificate = new X509Certificate(readFileSync(process.argv[3]));
  const key = certificate.publicKey.export({type:'spki', format:'der'});
  const pin = createHash('sha256').update(key).digest('base64');
  const browser = await chromium.launch({channel:'msedge', args:[`--ignore-certificate-errors-spki-list=${pin}`]});
  try {
    console.log(JSON.stringify(await test(await browser.newPage())));
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error.message); process.exitCode = 1; });
""", encoding='utf-8')
        with run_candidate(lab, manifest, 'https-cache', client(origin, cert)):
            try:
                env = {**os.environ, 'TEMP': str(root), 'TMP': str(root)}
                result = subprocess.run([lab.node, script, playwright, cert], cwd=root, env=env, encoding='utf-8',
                                        capture_output=True)
                require(result.returncode == 0, result.stderr or result.stdout)
                evidence = json.loads(result.stdout)
                require(evidence['coldOpen'] and evidence['recoveredSession'], 'Missing cache transition evidence')
                verify_assets(client(origin, cert))
                (root / 'browser-cache-result.json').write_text(result.stdout, encoding='utf-8')
                print(result.stdout.strip())
            finally:
                script.unlink(missing_ok=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--openssl', default=shutil.which('openssl'), required=shutil.which('openssl') is None)
    parser.add_argument('--previous-web', type=Path)
    options = parser.parse_args()
    main(options.openssl, options.previous_web)
