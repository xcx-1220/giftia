async page => {
  const fixture = "__FIXTURE__";
  const login = async (target, token) => {
    await target.getByLabel('会话凭据').fill(token);
    await target.getByRole('button', { name: '进入', exact: true }).click();
  };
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
    await page.getByRole('button', {name:'退出', exact:true}).click();
    await login(page, fixture.guest);
    await page.getByText('访客 · 隔离会话', {exact:true}).waitFor();
    await resume.waitFor({state:'hidden'});
    if (await page.getByText('海桐清单之后再整理。', {exact:false}).count()) throw Error('Guest saw partner data');
    return {status:'PASS', width, secondDeviceAcknowledged:true, originalSource:true, guestIsolation:true};
  } finally {
    await second.close();
  }
}
