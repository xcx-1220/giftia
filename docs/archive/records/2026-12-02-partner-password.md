# 搭档自定义口令

2026-12-02（Asia/Shanghai）。基于 Harness 0.2.2-rc.3、`isla-test` 和正式站现有账号。搭档从网页或 Android TWA 顶部打开「口令」，用当前口令验证后设置 16～128 个可见字符的新口令。支持句点和汉字，首尾不能留空格。修改成功会签发新的会话 Cookie，撤销其他搭档会话。账号、历史、会话视图及访客凭据延续原来的绑定。

自定义口令使用 scrypt 加盐验证值，存放在 `web-sessions.db`。登录对自定义口令验证限流，并限制并发计算。配置中的初始令牌只在未设置自定义口令时用于搭档登录。服务器通过 `r3_deploy.py --rotate-owner` 重置搭档时传入新令牌摘要，重启后旧自定义口令和相关会话失效。回退到不认识自定义口令的版本前，先用该恢复路径轮换搭档凭据。

## 复现

```powershell
$env:PYTHONUTF8 = '1'
$env:PYTHONPATH = "$PWD;$PWD\harness"
$env:Path = "$PWD\harness\.stage1\toolchain\node-v24.11.1-win-x64;$env:Path"
$root = 'harness/.stage1/partner-password-20261202'
$openssl = 'C:/Program Files/Git/usr/bin/openssl.exe'
python harness/verify_r2_release.py --browser --root $root --openssl $openssl --gateway-port 18175 --model-port 18176
python harness/verify_r2_cache.py --openssl $openssl --previous-web "$root/v5"
```

`v5` 取自本功能发布前的 `harness/web`。隔离验收使用合成账号和模拟模型。

## 验收

- 隔离 HTTPS 验证同源、访客拒绝、当前口令校验和非法新口令拒绝。新口令可以登录，旧口令和原搭档会话失效。搭档历史与访客历史继续各自可见。
- Edge 的 360 像素窗口验证确认输入、修改后保留登录、刷新、新口令再登录和访客隐藏入口。v5 到 v6 缓存升级后原会话可恢复，API 响应缓存数为 0。
- 重启后自定义口令可登录。验证请求达到上限后限流，访客令牌仍可登录。登录和修改均为 0 次模型调用，普通聊天回归使用 1 次模拟请求。

证据位于 `harness/.stage1/partner-password-20261202/` 的 `https-acceptance.txt` 和 `cache-acceptance.txt`。详细证据见 `https-a3589b03e3/password-browser-result.json` 及 `harness/.stage1/r2-validation/cache-35dbe91324/browser-cache-result.json`。
