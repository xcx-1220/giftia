// Playwright CLI run-code snippet. verify_stage4.py supplies isolated fixture values.
async page => {
  const fixture = "__ISLA_FIXTURE__";
  const waitText = (text, root = page) => root.getByText(text, { exact: false }).first().waitFor({ timeout: 12000 });
  const send = async text => {
    await page.getByRole('textbox', { name: '消息', exact: true }).fill(text);
    await page.getByRole('button', { name: '发送', exact: true }).click();
  };
  const login = async token => {
    await page.getByLabel('会话凭据').fill(token);
    await page.getByRole('button', { name: '进入', exact: true }).click();
  };

  await login(fixture.owner);
  await waitText('搭档 · 隔离会话');
  await page.getByRole('button', {name: '一起读'}).click();
  await page.locator('.book-link').first().waitFor();
  if (await page.locator('.book-link').count() !== 7) throw Error('Unexpected bookshelf size');
  await page.locator('.book-link').first().click();
  await waitText('每天末班车开走');
  await page.getByRole('button', {name: '关闭书架'}).click();
  await send('网页验收的普通消息。');
  const toolTurn = page.locator('.turn').filter({ hasText: '网页验收的普通消息。' });
  await waitText('参考资料找到了，我接着整理回复。', toolTurn);
  if (await toolTurn.locator('.reply').count()) throw new Error('Tool result was presented as the final reply');
  await toolTurn.getByText('处理详情', {exact: true}).click();
  const motion = toolTurn.getByRole('checkbox', { name: '状态动效' });
  await motion.uncheck();
  await waitText('普通消息已收到。');
  await waitText('参考资料找到了');
  await motion.waitFor();
  if (await motion.isChecked()) throw new Error('Motion choice was reset on completion');

  await send('只聊天，提及计算和读 PDF。');
  const ordinary = page.locator('.turn').filter({ hasText: '只聊天，提及计算和读 PDF。' });
  await waitText('我在听。', ordinary);
  if (await ordinary.locator('.assistant-feedback,.feedback-details').count()) throw new Error('Ordinary words triggered tool status');

  const uploadUrl = '**/api/web/attachments';
  await page.route(uploadUrl, route => route.abort());
  await page.locator('#pdf').setInputFiles(fixture.pdf);
  await waitText('上传中断，请重试。');
  await page.unroute(uploadUrl);
  await page.getByRole('button', { name: '重试上传' }).click();
  await waitText('PDF · 2 页', page.locator('#selection'));
  const files = page.getByRole('complementary', { name: '会话资料' });
  await page.getByRole('button', { name: '资料', exact: true }).click();
  await waitText('synthetic-reference.pdf', files);
  await files.getByRole('button', { name: '关闭', exact: true }).click();
  await files.waitFor({ state: 'hidden' });

  await send('网页上两页分别有哪些标签？');
  const turn = page.locator('.turn').filter({ hasText: '网页上两页分别有哪些标签？' });
  await waitText('ORBIT-41', turn);
  await waitText('出处在回复里。', turn);
  await turn.getByRole('button', { name: '第 1 页', exact: true }).waitFor();
  await turn.getByRole('button', { name: '第 2 页', exact: true }).click();
  await waitText('Desk label: LANTERN-72', page.getByRole('dialog'));
  await page.screenshot({ path: fixture.root + '/browser-source.png' });
  await page.getByRole('button', { name: '关闭来源' }).click();

  const receipt = page.waitForResponse(response => response.url().endsWith('/api/web/turns')
    && response.request().method() === 'POST' && response.status() === 202);
  await send('网页追问归还时间呢？');
  await receipt;
  await page.context().setOffline(true);
  await waitText('连接中断，正在重连');
  if (await page.locator('.shell').getAttribute('data-offline') !== 'true') throw new Error('Live feedback was not suspended');
  await page.context().setOffline(false);
  await waitText('网页追问的截止时间是 16:30');
  await page.reload({ waitUntil: 'domcontentloaded' });
  await waitText('网页追问的截止时间是 16:30');
  await waitText('synthetic-reference.pdf · 已就绪');
  if (await page.locator('.shell').getAttribute('data-feedback-motion') !== 'off') throw new Error('Motion choice was lost after reload');

  await send('网页核对无效页码和重试。');
  await waitText('回答的页码引用无效，请重试。');
  await page.getByRole('button', { name: '重试回复' }).click();
  await waitText('有效引用是归还截止时间 16:30');
  const box = await page.evaluate(() => ({ viewport: window.innerWidth, content: document.documentElement.scrollWidth }));
  if (box.viewport > 460 || box.content !== box.viewport) throw new Error('Unexpected phone viewport or horizontal overflow');
  await page.screenshot({ path: fixture.root + '/browser-phone.png' });
  const mobile = page.viewportSize();
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.getByRole('button', { name: '资料', exact: true }).click();
  await waitText('synthetic-reference.pdf', files);
  await page.screenshot({ path: fixture.root + '/browser-desktop.png' });
  await files.getByRole('button', { name: '关闭', exact: true }).click();
  await page.setViewportSize(mobile);

  await page.getByRole('button', { name: '切回普通聊天', exact: true }).click();
  await send('网页验收取消这轮。');
  const cancelled = page.locator('.turn').filter({ hasText: '网页验收取消这轮。' });
  await waitText('我在准备这轮回复。', cancelled);
  await cancelled.getByRole('button', { name: '取消回复' }).click();
  await waitText('我停下了。', cancelled);
  if (await cancelled.locator('.reply').count()) throw new Error('Cancelled turn displayed a reply');

  await page.getByRole('button', { name: '更多设置', exact: true }).click();
  await page.getByRole('button', { name: '退出', exact: true }).click();
  await login(fixture.guest);
  await waitText('访客 · 隔离会话');
  await page.getByRole('heading', { name: '和艾拉聊聊' }).waitFor();
  if (await page.locator('.file,.turn').count()) throw new Error('Guest received private document or history');
  await page.screenshot({ path: fixture.root + '/browser-visitor.png' });

  const stateUrl = '**/api/web/state';
  await page.route(stateUrl, async route => {
    const response = await route.fetch();
    const state = await response.json();
    state.items.push({ id: 'synthetic-future-event', kind: 'turn', status: 'running', text: '未来工具合成状态',
      tools: [{ callId: 'synthetic-call', name: 'private_fixture_tool', status: 'running' }] });
    await route.fulfill({ response, json: state });
  });
  const unknown = page.locator('.turn').filter({ hasText: '未来工具合成状态' });
  await waitText('我在处理这一步…', unknown);
  if (await unknown.locator('.reply-avatar').getAttribute('data-tone') !== 'quiet' ||
      await unknown.getByText('private_fixture_tool').count()) throw new Error('Unknown tool did not fall back to the static status');
  await page.unroute(stateUrl);
  await unknown.waitFor({ state: 'detached' });
  return { status: 'PASS', viewport: box, toolStepVsReply: true, ordinary: true, cancelled: true,
    quietFallback: true, motionChoice: true, offlineRecovery: true, guestIsolation: true };
}
