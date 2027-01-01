using System.IO.Compression;
using System.Reflection;
using System.Text;
using System.Text.Json;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

namespace SlowLetter;

internal static class Program
{
    [STAThread]
    static int Main(string[] args)
    {
        bool test = args.SequenceEqual(new[] { "--check" });
        using var mutex = new Mutex(true, test ? null : @"Local\JiangAnSlowLetter.Window", out bool first);
        // Windows Forms also needs writable storage before the first form is created.
        // The environment here is private to this process and its WebView children.
        var data = test ? Environment.CurrentDirectory : Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"JiangAnSlowLetter");
        var tmp = Directory.CreateDirectory(Path.Combine(data,"Temp")).FullName;
        Environment.SetEnvironmentVariable("TEMP",tmp,EnvironmentVariableTarget.Process);
        Environment.SetEnvironmentVariable("TMP",tmp,EnvironmentVariableTarget.Process);
        ApplicationConfiguration.Initialize();
        if (!first) {
            MessageBox.Show("请切回已打开的《江安慢信》，避免同一进度被两次保存。","江安慢信");
            return 1;
        }
        // The small native loader ships inside the game. Keep its version apart from the profile.
        // Pick the exact embedded bytes before WebView2 first resolves its native dependency.
        try {
            using var input=Assembly.GetExecutingAssembly().GetManifestResourceStream("BrowserLoader")!;
            var payload=new byte[input.Length];
            input.ReadExactly(payload);
            var folder=Directory.CreateDirectory(Path.Combine(data,"Runtime","1.0.3351.48")).FullName;
            var path=Path.Combine(folder,"WebView2Loader.dll");
            if(!File.Exists(path)) {
                using var target=new FileStream(path,FileMode.CreateNew,FileAccess.Write,FileShare.None);
                target.Write(payload);
            }
            if(!File.ReadAllBytes(path).AsSpan().SequenceEqual(payload))
                throw new InvalidDataException("游戏运行组件内容不完整，请移走 "+path+" 后再启动。");
            CoreWebView2Environment.SetLoaderDllFolderPath(folder);
        } catch(Exception ex) {
            if(test)File.WriteAllText("desktop-check.txt",ex.ToString(),Encoding.UTF8);
            else MessageBox.Show("无法准备游戏组件。\n"+ex.Message,"江安慢信");
            return 2;
        }
        using var form = new Campus(test);
        Application.Run(form);
        return form.Result;
    }
}

internal sealed class Campus : Form
{
    private const string Origin = "https://slowletter.invalid/";
    private readonly bool test;
    private readonly string userFolder;
    private readonly WebView2 browser = new() { Dock=DockStyle.Fill, DefaultBackgroundColor = Color.FromArgb(30,74,68) };
    private readonly ZipArchive content;
    private Rectangle normalBounds;
    private FormWindowState normalState;
    private bool fullscreen;
    private bool finished;
    private static readonly Dictionary<string,string> Mime = new() {
        [".html"]="text/html; charset=utf-8", [".js"]="text/javascript; charset=utf-8", [".css"]="text/css; charset=utf-8",
        [".svg"]="image/svg+xml", [".png"]="image/png", [".mp3"]="audio/mpeg"
    };
    internal int Result { get; private set; }
    internal Campus(bool checking)
    {
        test = checking;
        userFolder = test ? Path.Combine(Path.GetTempPath(),"JiangAn-test-"+Guid.NewGuid().ToString("N"))
            : Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"JiangAnSlowLetter","Profile");
        content = new ZipArchive(Assembly.GetExecutingAssembly().GetManifestResourceStream("Game.zip")!,ZipArchiveMode.Read);
        Text = "江安慢信  ·  汐音";
        Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        MinimumSize = new Size(740,510);
        StartPosition = FormStartPosition.CenterScreen;
        var area = Screen.PrimaryScreen?.WorkingArea ?? new Rectangle(0,0,1440,900);
        ClientSize = new Size(Math.Min(1366,area.Width-80),Math.Min(768,area.Height-92));
        BackColor=browser.DefaultBackgroundColor;
        if (test) { ShowInTaskbar=false; Opacity=0; Result=2; }
        Controls.Add(browser);
        Shown += async (_,_) => await Start();
        FormClosed += (_,_) => { browser.Dispose(); content.Dispose(); };
    }
    private void Finish(bool ok,string message)
    {
        if (finished) return;
        finished=true; Result=ok ? 0 : 2;
        if (test) File.WriteAllText("desktop-check.txt",message,Encoding.UTF8);
        else if (!ok) MessageBox.Show(this,message,"江安慢信",MessageBoxButtons.OK,MessageBoxIcon.Information);
        Close();
    }
    private async Task Start()
    {
        try {
            var options = new CoreWebView2EnvironmentOptions { Language="zh-CN" };
            var env = await CoreWebView2Environment.CreateAsync(null,userFolder,options);
            if (IsDisposed) return;
            await browser.EnsureCoreWebView2Async(env);
            if (IsDisposed) return;
            var core = browser.CoreWebView2;
            var trace=new StringBuilder();
            core.Settings.AreDefaultContextMenusEnabled=false;
            core.Settings.IsWebMessageEnabled=true;
            // Embedded downloads have no HTTP endpoint. Forward only local, explicitly named exports.
            core.WebMessageReceived+=(_,e)=>{
                if(e.Source!=Origin+"index.html")return;
                var fields=JsonSerializer.Deserialize<string[]>(e.WebMessageAsJson);
                if(fields==null||fields.Length!=2||fields[1].Length>40000000)return;
                var name=Path.GetFileName(fields[0]);
                var ext=Path.GetExtension(name).ToLowerInvariant();
                if(!new[]{".json",".jpg",".jpeg",".png",".wav",".txt"}.Contains(ext))return;
                BeginInvoke(()=>{
                    try {
                        string file;
                        if(test){
                            if(ext!=".json")return;
                            file=Path.Combine(userFolder,"check-progress.json");
                        }else{
                            using var dialog=new SaveFileDialog{FileName=name,DefaultExt=ext.TrimStart('.'),OverwritePrompt=true,Title="把回忆带走"};
                            if(dialog.ShowDialog(this)!=DialogResult.OK)return;
                            file=dialog.FileName;
                        }
                        File.WriteAllBytes(file,Convert.FromBase64String(fields[1]));
                    } catch(Exception err){
                        if(test)trace.Append(err.Message);
                        else MessageBox.Show(this,"导出未完成。"+err.Message,"江安慢信");
                    }
                });
            };
            await core.AddScriptToExecuteOnDocumentCreatedAsync("""
                (()=>{
                  const click=HTMLAnchorElement.prototype.click;
                  HTMLAnchorElement.prototype.click=function(){
                    if(!this.download||!this.href.startsWith('blob:'))return click.call(this);
                    const name=this.download,x=new XMLHttpRequest();
                    x.open('GET',this.href);x.responseType='blob';
                    x.onload=()=>{const r=new FileReader();r.onload=()=>chrome.webview.postMessage([name,r.result.split(',')[1]]);r.readAsDataURL(x.response)};
                    x.send();
                  };
                })()
                """);
            core.Settings.AreHostObjectsAllowed=false;
            core.Settings.IsStatusBarEnabled=false;
            core.Settings.AreDevToolsEnabled=false;
            core.Settings.AreBrowserAcceleratorKeysEnabled=false;
            core.Settings.IsZoomControlEnabled=false;
            core.Settings.IsGeneralAutofillEnabled=false;
            core.Settings.IsPasswordAutosaveEnabled=false;

            core.PermissionRequested+=(_,e)=>{if(test)trace.Append(" permission "+e.PermissionKind);e.State=CoreWebView2PermissionState.Deny;};
            core.NewWindowRequested+=(_,e)=>e.Handled=true;
            core.NavigationStarting+=(_,e)=>e.Cancel=e.Uri!=Origin+"index.html" && e.Uri!=Origin;
            core.AddWebResourceRequestedFilter("*",CoreWebView2WebResourceContext.All);
            core.WebResourceRequested+=(_,e)=>Serve(env,e);
            core.ContainsFullScreenElementChanged+=(_,_)=>LayoutFull(core.ContainsFullScreenElement);
            browser.KeyDown+=(_,e)=>{
                if(e.KeyCode==Keys.F11) {
                    e.Handled=true;
                    BeginInvoke(()=>LayoutFull(!fullscreen));
                }
            };
            core.DownloadStarting+=(_,e)=>{
                var name=Path.GetFileName(e.ResultFilePath);
                if(test){
                    trace.Append(" download "+name);
                    var operation=e.DownloadOperation;
                    operation.StateChanged+=(_,_)=>trace.Append(" state "+operation.State+" reason "+operation.InterruptReason);
                }
                if(!new[]{".json",".jpg",".jpeg",".png",".wav",".txt"}.Contains(Path.GetExtension(name).ToLowerInvariant())){
                    e.Cancel=true; return;
                }
                e.Handled=true;
                if(test){
                    if(Path.GetExtension(name)!=".json"){e.Cancel=true;return;}
                    e.ResultFilePath=Path.Combine(userFolder,"check-progress.json");
                    return;
                }
                var defer=e.GetDeferral();
                BeginInvoke(()=>{
                    try {
                        using var save = new SaveFileDialog{FileName=name,AddExtension=false,OverwritePrompt=true,Title="把回忆带走"};
                        if(save.ShowDialog(this)!=DialogResult.OK)e.Cancel=true;
                        else e.ResultFilePath=save.FileName;
                    } finally {defer.Complete();}
                });
            };
            core.Navigate(Origin+"index.html");
            if(test) await Check(core,trace);
        } catch(Exception ex) {
            if(!IsDisposed) Finish(false,test?ex.ToString():"暂时没能打开游戏。请确认电脑已安装 Microsoft Edge WebView2 运行时，再试一次。\n"+ex.Message);
        }
    }
    private void LayoutFull(bool value)
    {
        if(fullscreen==value)return;
        fullscreen=value;
        if(value) {
            normalState=WindowState;
            normalBounds=WindowState==FormWindowState.Normal?Bounds:RestoreBounds;
            var monitor=Screen.FromControl(this);
            WindowState=FormWindowState.Normal;
            FormBorderStyle=FormBorderStyle.None; Bounds=monitor.Bounds;
        } else {
            FormBorderStyle=FormBorderStyle.Sizable; Bounds=normalBounds; WindowState=normalState;
        }
    }
    private void Serve(CoreWebView2Environment env, CoreWebView2WebResourceRequestedEventArgs e)
    {
        var req=e.Request;
        if(req.Uri.StartsWith("blob:", StringComparison.Ordinal)||req.Uri.StartsWith("data:",StringComparison.Ordinal))return;
        e.Response=env.CreateWebResourceResponse(null,404,"Missing","Content-Length: 0");
        if(!req.Uri.StartsWith(Origin,StringComparison.Ordinal)||req.Method!="GET")return;
        string name=req.Uri[Origin.Length..];
        if(name.Length==0)name="index.html";
        var entry=content.GetEntry(name);
        if(entry==null || !Mime.TryGetValue(Path.GetExtension(name),out var type))return;
        var size=entry.Length;
        long start=0,end=size-1;
        bool ranged=false;
        if(req.Headers.Contains("Range")){
            var range=req.Headers.GetHeader("Range");
            if(range.StartsWith("bytes=",StringComparison.Ordinal)){
                var parts=range[6..].Split('-');
                if(parts.Length==2&&long.TryParse(parts[0],out long from)&&from>=0&&from<size){
                    start=from;ranged=true;
                    if(long.TryParse(parts[1],out long to)&&to>=start)end=Math.Min(end,to);
                }
            }
        }
        using var file=entry.Open();
        byte[] data=new byte[size]; file.ReadExactly(data);
        int count=checked((int)(end-start+1));
        string headers=$"Content-Type: {type}\r\nContent-Length: {count}\r\nAccept-Ranges: bytes\r\nCache-Control: no-store\r\nX-Content-Type-Options: nosniff";
        if(ranged)headers+=$"\r\nContent-Range: bytes {start}-{end}/{size}";
        if(name=="index.html")headers+="\r\nContent-Security-Policy: default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; media-src 'self' blob:; connect-src blob:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'";
        e.Response=env.CreateWebResourceResponse(new MemoryStream(data,(int)start,count,false),ranged?206:200,ranged?"Partial Content":"OK",headers);
    }
    // Only the isolated --check profile runs these fixed actions. No input from the user's saves.
    private async Task Check(CoreWebView2 core,StringBuilder trace)
    {
        async Task Wait(string expression) {
            for(int i=0;i<160;i++){
                await Task.Delay(120);
                if(await core.ExecuteScriptAsync("Boolean("+expression+")")=="true")return;
            }
            throw new Exception("Timed out: "+expression);
        }
        await Wait("document.getElementById('newgame') && document.querySelector('#scenery .scenic')");
        await core.ExecuteScriptAsync("JA.prefs.slow=0;JA.prefs.motion=false;JA.change();JA.$('#newgame').click()");
        await Wait("document.querySelector('.textpaper')");
        await core.ExecuteScriptAsync("for(let i=0;i<35&&JA.s.phase==='intro';i++){if(JA.$('#name')){JA.$('#name').value='测试';JA.$('#hello button').click()}else (JA.$('[data-opt]')||JA.$('.textpaper')).click()}");
        await Wait("document.querySelector('#world img')?.naturalWidth>1000 && JA.valid(JA.s)");
        await core.ExecuteScriptAsync("JA.$('#camera').click()");
        await Wait("document.querySelector('#shutter:enabled')");
        core.Reload();
        await Wait("document.getElementById('resume')");
        await core.ExecuteScriptAsync("JA.$('#resume').click()");
        await Wait("document.querySelector('#world')&&JA.s.name==='测试'");
        await core.ExecuteScriptAsync("JA.home()");
        await Task.Delay(800);
        using(var image=File.Create("desktop-title.png"))await core.CapturePreviewAsync(CoreWebView2CapturePreviewImageFormat.Png,image);
        await core.ExecuteScriptAsync("JA.$('#springStart').click();JA.$('#sprName').value='春天';JA.$('#sprForm button[type=submit]').click();JA.$('#yes')?.click()");
        await Wait("document.querySelector('#sprNext') && JA.valid(JA.s)");
        await core.ExecuteScriptAsync("JA.$('#sprNext').click();for(let i=0;i<64&&JA.s.phase==='spring';i++)(JA.$('[data-opt]')||JA.$('.textpaper')).click()");
        await Wait("document.querySelector('#hintTask')");
        await core.ExecuteScriptAsync("JA.$('#hintTask').click()");
        core.Reload();
        await Wait("document.getElementById('resume')");
        await core.ExecuteScriptAsync("JA.$('#resume').click()");
        await Wait("document.querySelector('#doneTask') && JA.s.spring.work.moves===1 && JA.valid(JA.s)");
        trace.Append(await core.ExecuteScriptAsync("(()=>{try{JA.$('#menu').click();JA.$('#m1').click();JA.$('#export').click();return 'exported'}catch(e){return String(e)}})()"));
        string saved=Path.Combine(userFolder,"check-progress.json");
        for(int i=0;i<60&&!File.Exists(saved);i++)await Task.Delay(120);
        if(!File.Exists(saved))throw new Exception(trace.ToString());
        using var json=JsonDocument.Parse(await File.ReadAllBytesAsync(saved));
        if(json.RootElement.GetProperty("spring").GetProperty("work").GetProperty("moves").GetInt32()!=1)
            throw new InvalidDataException("Save export lost a move");
        await core.ExecuteScriptAsync("JA.hide();JA.$('#menu').click();JA.$('#yardOpen').click();for(let i=0;i<12&&JA.$('#yNext');i++)JA.$('#yNext').click();JA.$('[data-answer]').click();JA.$('#yNext').click();JA.$('[data-bed]').click();JA.$('#yRain').click();JA.$('[data-drop]').click()");
        await Wait("JA.s.yard.grid[0]==='1' && JA.valid(JA.s)");
        core.Reload();
        await Wait("document.querySelector('#yardTitle')");
        await core.ExecuteScriptAsync("JA.$('#yardTitle').click()");
        await Wait("document.querySelector('#yNight') && JA.s.yard.beds[0].k===0 && JA.s.yard.grid[0]==='1'");
        await core.ExecuteScriptAsync("JA.$('#yardBack').click()");
        await Wait("document.querySelector('#doneTask') && JA.s.spring.work.moves===1 && JA.valid(JA.s)");
        Finish(true,"PASS · Embedded title, naming, map, panorama, reload, spring, JSON export, garden, rain map, spring resume. Runtime "+core.Environment.BrowserVersionString);
    }
}
