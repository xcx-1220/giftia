async page => {
  const fixture = __FIXTURE__;
  const context = await page.context().browser().newContext({
    ignoreHTTPSErrors: true, viewport: { width: 360, height: 780 },
  });
  try {
    const tab = await context.newPage();
    const click = name => tab.getByRole('button', { name, exact: true }).click();
    const login = async (value, role) => {
      await tab.getByLabel('会话凭据').fill(value);
      await click('进入');
      await tab.locator('#identity').getByText(role, { exact: false }).waitFor();
    };
    await tab.goto(fixture.origin, { waitUntil: 'domcontentloaded' });
    await login(fixture.owner, '搭档');
    await click('更多设置');
    await click('口令');
    const dialog = tab.getByRole('dialog', { name: '修改搭档口令' });
    await dialog.getByLabel('当前口令').fill(fixture.owner);
    await dialog.getByLabel('新口令', { exact: true }).fill(fixture.replacement);
    await dialog.getByLabel('确认新口令').fill('synthetic.mismatch');
    await click('更换口令');
    await dialog.getByText('两次输入的新口令不一致。', { exact: true }).waitFor();
    await dialog.getByLabel('确认新口令').fill(fixture.replacement);
    await click('更换口令');
    await dialog.waitFor({ state: 'hidden' });
    await tab.getByText('口令已更新。其他设备需要用新口令登录。', { exact: true }).waitFor();
    await tab.reload({ waitUntil: 'domcontentloaded' });
    await click('更多设置');
    await tab.getByRole('button', { name: '口令', exact: true }).waitFor();
    const fits = await tab.evaluate(() => document.documentElement.scrollWidth <= innerWidth);
    if (!fits) throw Error('Password entry overflows a 360px viewport');
    await click('退出');
    await login(fixture.replacement, '搭档');
    await click('更多设置');
    await click('退出');
    await login(fixture.guest, '访客');
    await click('更多设置');
    if (await tab.locator('#open-password').isVisible()) throw Error('Guest can see the password settings');
    return { confirmation: true, change: true, restart: true, guestHidden: true, mobileWidth: true };
  } finally {
    await context.close();
  }
}
