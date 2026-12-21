// Exercise the self-contained listening file in an isolated browser, without real votes or speakers.
// Run after package_listening.py, or use --story for the complete R7 reading.
'use strict';

const {execFile} = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const {promisify} = require('node:util');

const browser = async (page, seventh, story) => {
  const test = await page.context().browser().newContext({
    viewport:{width:390,height:844},serviceWorkers:'block',deviceScaleFactor:1
  });
  const origin = 'http://127.0.0.1:8122/blind';
  const errors = [], checks = [];
  const verify = (value, message) => {
    if (!value) throw Error(message);
    checks.push(message);
  };
  await test.route('**/*', route => {
    if (route.request().url() === origin) {
      const name = story ? '汐音-浅夏-海边的修理铺.html' :
        seventh ? '汐音-窗边的声音-第十阶段离线盲听.html' : '汐音-窗边的声音-第九阶段离线盲听.html';
      return route.fulfill({path:name,contentType:'text/html; charset=utf-8'});
    }
    return route.abort();
  });
  const p = await test.newPage();
  p.on('pageerror', error => errors.push(String(error)));
  p.setDefaultTimeout(15000);
  try {
    await p.goto(origin);
    if (story) {
      await p.waitForFunction(()=>document.querySelector('#player')?.duration>600);
      verify(await p.evaluate(()=>audio.paused && audio.currentTime===0 && audio.currentSrc.startsWith('data:audio/wav;')
        && chapters.length===20 && cues.length>180 && cues.every((c,i)=>c.end>c.start && (!i || c.start>=cues[i-1].end))
        && Math.abs(cues.at(-1).end+420-audio.duration*1000)<1), 'complete local audio and ordered captions');
      for (const width of [320,390,820]) {
        await p.setViewportSize({width,height:844});
        verify(await p.evaluate(()=>document.documentElement.scrollWidth <= innerWidth), 'no overflow at '+width);
      }
      await p.locator('#next').click();
      await p.waitForFunction(()=>section===1 && current===chapters[1]);
      await p.locator('#previous').click();
      await p.waitForFunction(()=>section===0 && id('previous').disabled);
      await p.locator('#chapter').selectOption('15');
      await p.waitForFunction(()=>section===15 && current===chapters[15]);
      await p.locator('.line').nth(2).press('Enter');
      await p.waitForFunction(()=>current===chapters[15]+2 && !audio.seeking);
      verify(await p.evaluate(()=>audio.paused && Math.abs(audio.currentTime*1000-cues[current].start)<1
        && document.querySelector('.line[aria-current]').textContent===cues[current].text),
        'chapter and keyboard sentence navigation preserve pause');
      await p.evaluate(async()=>{audio.muted=true;audio.playbackRate=5;await audio.play();});
      await p.waitForFunction(()=>current>chapters[15]+2);
      await p.evaluate(()=>audio.pause());
      await p.locator('#again').click();
      await p.waitForFunction(()=>!audio.seeking && Math.abs(audio.currentTime*1000-cues[current].start)<1);
      verify(await p.evaluate(()=>audio.muted && audio.paused && current>chapters[15]+2), 'captions follow playback and repeat');
      await p.locator('#chapter').selectOption('19');
      await p.waitForFunction(()=>id('next').disabled && section===19);
      await p.locator('.line').last().click();
      await p.waitForFunction(()=>current===cues.length-1 && !audio.seeking);
      verify(!errors.length, 'no script errors');
      return {status:'PASS',checks,...await p.evaluate(()=>({seconds:audio.duration,cues:cues.length}))};
    }
    await p.waitForSelector('#scene:not(:empty)');
    verify(await p.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), 'mobile width');
    verify(await p.evaluate(() => labels.every(x=>x.disabled)
      && [baseName,testName].every(name=>!document.body.innerText.includes(name))),
      'choices locked and versions hidden');
    verify(await p.evaluate(flag=>testName===(flag?'浅夏':'轻澜') && (!flag || !id('stress').hidden), seventh),
      'expected release and note categories');
    const manifest = await p.evaluate(async () => {
      const ctx = new OfflineAudioContext(1,1,24000);
      let decoded = 0;
      for (const trial of bank) {
        for (const uri of trial.audio) {
          if (!uri.startsWith('data:audio/wav;base64,')) throw Error('Nonlocal audio');
          const raw = Uint8Array.from(atob(uri.split(',')[1]), c=>c.charCodeAt(0));
          const audio = await ctx.decodeAudioData(raw.buffer);
          if (audio.numberOfChannels !== 1 || audio.duration < .2) throw Error('Invalid WAV');
          decoded++;
        }
      }
      return {decoded, ids:new Set(bank.map(x=>x.id)).size,
        swaps:bank.filter(x=>x.candidate===1).length, multi:bank.filter(x=>x.long).length};
    });
    verify(manifest.decoded===64 && manifest.ids===32 && manifest.swaps===16 && manifest.multi===16,
      '64 decoded WAVs in 32 balanced pairs');
    await p.evaluate(() => {player.muted=true;player.defaultPlaybackRate=8;});
    for (let i=0;i<2;i++) {
      await p.locator(i?'#b':'#a').click();
      await p.waitForFunction(i=>row().heard[i], i);
    }
    verify(await p.evaluate(()=>player.muted && labels.every(x=>!x.disabled)), 'two natural ended events');
    await p.locator('#firstBreak').check();
    if (seventh) await p.locator('#secondStress').check();
    await p.locator('#note').fill('synthetic browser test');
    await p.locator('#vote button').nth(2).click();
    await p.reload();
    verify(await p.evaluate(flag=>row().abrupt[0] && (!flag || row().stiff[1])
        && row().vote===2 && row().note==='synthetic browser test',seventh),
      'local notes survive reload');
    verify(await p.evaluate(()=>{
      for (let i=1;i<bank.length;i++) {
        id('next').click();
        row().heard=[true,true];
        lock();
        labels[2].click();
      }
      id('show').click();
      return id('card').hidden && !id('result').hidden && report().every(x=>x.candidatePosition)
        && id('stats').textContent.includes(testName) && id('answers').children.length===32
        && (testVersion!=='第七版' || id('answers').textContent.includes('后者重音或尾音待复核'))
        && id('answers').textContent.includes('开口或停顿待复核');
    }), 'synthetic votes unlock version and pause notes');
    verify(!errors.length, 'no script errors');
    return {status:'PASS', checks, ...manifest};
  } finally {
    await p.evaluate(()=>localStorage.clear()).catch(()=>{});
    await test.close();
  }
};

async function run() {
  const output = path.resolve(__dirname, '../output/voice');
  const story = process.argv.includes('--story');
  const seventh = process.argv.includes('--seventh');
  const tag = 'xiyin-voice'+(story?'story':seventh?'10':'9')+'-'+process.pid;
  const driver = tag+'.js';
  const cli = async (...args) => {
    const command = ['playwright-cli','-s='+tag,...args];
    if (process.platform==='win32') command.unshift('cmd.exe','/d','/c');
    const {stdout} = await promisify(execFile)(command[0],command.slice(1),{
      cwd:output,windowsHide:true,timeout:120000,encoding:'utf8'
    });
    return stdout.trim();
  };
  fs.writeFileSync(path.join(output,driver), 'page=>('+browser.toString()+')(page,'+seventh+','+story+')', {flag:'wx'});
  try {
    await cli('open','about:blank','--browser=msedge');
    await cli('snapshot');
    const data = await cli('--raw','run-code','--filename',driver);
    if (!data.startsWith('{')) throw Error(data.slice(0,1400));
    const result = JSON.parse(data);
    if (result.status!=='PASS') throw Error(data);
    console.log(data);
  } finally {
    await cli('close').catch(()=>{});
    fs.unlinkSync(path.join(output,driver));
  }
}
run().catch(e=>{console.error(e.message);process.exitCode=1;});
