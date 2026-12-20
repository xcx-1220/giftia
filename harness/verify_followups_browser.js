async page => {
  const fixture = "__FIXTURE__";
  const login = async (target, token) => {
    await target.getByLabel('会话凭据').fill(token);
    await target.getByRole('button', { name: '进入', exact: true }).click();
  };
  const scrollDevice = await page.context().browser().newContext({ viewport: { width: 360, height: 760 } });
  try {
    let size = 16;
    await scrollDevice.route('**/api/web/state', route => route.fulfill({ json: {
      conversation: 'synthetic-scroll', role: '搭档', historyRevision: 1, followups: [],
      items: Array.from({ length: size }, (_, i) => ({
        kind: 'turn', status: 'ready', id: `scroll-${i + 1}`,
        text: `合成滚动用例 ${i + 1}`, reply: '这条回复用来让聊天列表有足够的长度。', citations: [],
      })),
    } }));
    const scrollPage = await scrollDevice.newPage();
    const timeline = scrollPage.locator('#timeline');
    const waitForLast = index => timeline.locator(`[data-turn-id="scroll-${index}"]`).waitFor();
    const position = () => timeline.evaluate(element => ({
      top: element.scrollTop, gap: element.scrollHeight - element.clientHeight - element.scrollTop,
    }));
    const atLatest = async description => {
      const { top, gap } = await position();
      if (top < 100 || gap > 2) throw Error(`${description}: top ${top}, distance from latest ${gap}`);
    };
    await scrollPage.goto(page.url(), { waitUntil: 'domcontentloaded' });
    await waitForLast(16);
    await atLatest('Cold open did not show the latest turn');
    await timeline.evaluate(element => { element.scrollTop = 96; });
    size = 17;
    await waitForLast(17);
    if (Math.abs((await position()).top - 96) > 2) throw Error('Polling moved a reader away from older turns');
    await scrollPage.reload({ waitUntil: 'domcontentloaded' });
    await waitForLast(17);
    await atLatest('Reload did not show the latest turn');
    size = 18;
    await waitForLast(18);
    await atLatest('A reader at the bottom did not follow a new turn');
  } finally {
    await scrollDevice.close();
  }
  await login(page, fixture.owner);
  const resume = page.getByRole('region', { name: '上次聊到这儿' });
  await resume.getByRole('button', { name: '回到原话' }).click();
  const history = page.getByRole('dialog', { name: '普通聊天历史' });
  await history.locator('[aria-current="true"]').getByText('海桐清单之后再整理。', {exact:false}).waitFor();
  await history.getByRole('button', { name: '关闭', exact: true }).click();
  const cited = page.locator('.turn').filter({hasText: '苍松夹放在窗边对吗'});
  await cited.getByRole('button', { name: '记忆出处', exact: true }).click();
  const source = page.getByRole('dialog', { name: '记忆出处 · 用户原话或转述' });
  await source.getByText('苍松夹现在放在窗边。', {exact:false}).waitFor();
  await page.screenshot({path: fixture.root + '/phone-memory-source.png'});
  await source.getByRole('button', { name: '打开原对话' }).click();
  await history.locator('[aria-current="true"]').getByText('海桐清单之后再整理。', {exact:false}).waitFor();
  await history.getByRole('button', { name: '关闭', exact: true }).click();
  const second = await page.context().browser().newContext({viewport: {width:360, height:760}});
  try {
    const device = await second.newPage();
    await device.goto(page.url());
    await login(device, fixture.owner);
    const resumeOnDevice = device.getByRole('region', {name:'上次聊到这儿'});
    await resumeOnDevice.getByRole('button', {name:'查看结果'}).waitFor();
    await resume.getByRole('button', { name: '查看结果' }).click();
    await resumeOnDevice.getByRole('button', {name:'查看结果'}).waitFor({state:'hidden'});
    const answer = page.locator('.turn:focus');
    await answer.getByRole('button', { name: '第 2 页', exact: true }).click();
    await page.getByRole('dialog', { name: /第 2 页/ }).getByText('LANTERN-72', {exact:false}).waitFor();
    await page.getByRole('button', { name: '关闭来源' }).click();
    const width = await page.evaluate(() => ({ viewport:document.documentElement.clientWidth,
      content:document.documentElement.scrollWidth }));
    if (width.viewport !== width.content) throw Error('Follow-up layout overflow');
    await page.screenshot({path: fixture.root + '/phone-followups.png'});
    await page.getByRole('button', {name:'更多设置', exact:true}).click();
    await page.getByRole('button', {name:'退出', exact:true}).click();
    await login(page, fixture.guest);
    await page.getByText('访客 · 隔离会话', {exact:true}).waitFor();
    await resume.waitFor({state:'hidden'});
    if (await page.getByText('海桐清单之后再整理。', {exact:false}).count()) throw Error('Guest saw partner data');
    return {status:'PASS', width, secondDeviceAcknowledged:true, originalSource:true, guestIsolation:true,
      latestOnOpenAndReload:true, keptReadingPosition:true, followedNewTurn:true};
  } finally {
    await second.close();
  }
}
