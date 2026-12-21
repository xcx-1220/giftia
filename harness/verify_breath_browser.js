// Exercise the self-contained listening file in an isolated browser, without real votes or speakers.
// Run after package_listening.py, or use --story for the complete R7/R8 reading.
'use strict';

const {execFile} = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const {promisify} = require('node:util');

const browser = async (page, seventh, story, eighth, exchange) => {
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
      const name = exchange ? '汐音-窗边的六段对白-第十一阶段.html' :
        story ? (eighth ? '汐音-晚汐-海边的修理铺.html' : '汐音-浅夏-海边的修理铺.html') :
        eighth ? '汐音-窗边的声音-第十一阶段离线盲听.html' :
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
    if (exchange) {
      await p.waitForSelector('#tabs button');
      const manifest = await p.evaluate(async () => {
        player.muted = true;
        player.defaultPlaybackRate = 6;
        const ctx = new OfflineAudioContext(1,1,24000);
        let decoded = 0;
        for (const group of scenes) {
          for (const side of group.pair) {
            if (!side.audio.startsWith('data:audio/wav;base64,')) throw Error('Unexpected clip source');
            const wav = Uint8Array.from(atob(side.audio.split(',')[1]), c => c.charCodeAt(0));
            const raw = await ctx.decodeAudioData(wav.buffer);
            if (raw.numberOfChannels!==1 || side.cues.some((cue,i)=>cue.start>=raw.duration*1000 ||
                (i && cue.start<=side.cues[i-1].start))) throw Error('Bad dialogue audio or caption');
            decoded++;
          }
        }
        return {decoded,first:scenes.filter(x=>x.target===0).length,groups:scenes.length};
      });
      verify(manifest.decoded===12 && manifest.first===3 && manifest.groups===6, 'six matched dialogues');
      for (const width of [320,390,820]) {
        await p.setViewportSize({width,height:844});
        verify(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'fits width '+width);
      }
      verify(await p.evaluate(()=>id('reveal').disabled && !document.body.innerText.includes('晚汐')),
        'no early reveal');
      await p.locator('#a').click();
      await p.waitForFunction(()=>heard[0][0]);
      await p.locator('#b').click();
      await p.waitForFunction(()=>heard[0][1]);
      await p.locator('#reveal').click();
      verify(await p.evaluate(()=>id('answer').innerText.includes('晚汐') && id('answer').innerText.includes('浅夏')),
        'individual reveal after two ended events');
      await p.locator('#tabs button').nth(4).click();
      await p.waitForFunction(()=>current===4 && player.paused && id('reveal').disabled);
      await p.locator('#a').click();
      await p.waitForFunction(()=>cue===1 && !player.paused);
      await p.evaluate(()=>player.pause());
      await p.locator('#again').click();
      await p.waitForFunction(()=>player.paused && !player.seeking && Math.abs(player.currentTime*1000-track().cues[cue].start)<1);
      verify(await p.evaluate(()=>id('prompt').textContent.includes('先不读了')), 'interrupt and return cue');
      verify(!errors.length, 'no script errors');
      return {status:'PASS', checks, ...manifest};
    }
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
    verify(await p.evaluate(name=>testName===name && (name==='轻澜' || !id('stress').hidden),
      eighth?'晚汐':seventh?'浅夏':'轻澜'),
      'expected release and note categories');
    if (eighth) {
      verify(await p.evaluate(()=>bank.filter(r=>r.context && r.line==='我知道啦。').length===6 &&
          new Set(bank.filter(r=>r.context).map(r=>r.context)).size===6),
        'six different contexts for the same reply');
    }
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
        labels[testVersion==='第八版' && i===1?4:2].click();
      }
      id('show').click();
      return id('card').hidden && !id('result').hidden && report().every(x=>x.candidatePosition)
        && id('stats').textContent.includes(testName) && id('answers').children.length===32
        && (testVersion!=='第八版' || (id('stats').textContent.includes('1 次暂时听不出来') && id('stats').textContent.includes('「浅夏」获选 0 次')))
        && (!stress || id('answers').textContent.includes('后者重音或尾音待复核'))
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
  const exchange = process.argv.includes('--exchange');
  const eighth = exchange || process.argv.includes('--eighth');
  const seventh = eighth || process.argv.includes('--seventh');
  const tag = 'xiyin-voice'+(story?'story':eighth?'11':seventh?'10':'9')+'-'+process.pid;
  const driver = tag+'.js';
  const cli = async (...args) => {
    const command = ['playwright-cli','-s='+tag,...args];
    if (process.platform==='win32') command.unshift('cmd.exe','/d','/c');
    const {stdout} = await promisify(execFile)(command[0],command.slice(1),{
      cwd:output,windowsHide:true,timeout:120000,encoding:'utf8'
    });
    return stdout.trim();
  };
  fs.writeFileSync(path.join(output,driver), 'page=>('+browser.toString()+')(page,'+seventh+','+story+','+eighth+','+exchange+')', {flag:'wx'});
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
