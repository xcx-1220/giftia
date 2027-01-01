#requires -Version 7.2
param([switch]$Fetch,[switch]$Check,[string]$Release='')
$ErrorActionPreference='Stop'
$game=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$out=[IO.Path]::GetFullPath((Join-Path $game '../output/slowletter'))
$b="$out/build"
[IO.Directory]::CreateDirectory($b) | Out-Null
$env:DOTNET_CLI_HOME=$b
$env:NUGET_PACKAGES="$b/packages"
$env:DOTNET_NOLOGO='true'
$env:DOTNET_CLI_TELEMETRY_OPTOUT='1'
$env:DOTNET_SKIP_FIRST_TIME_EXPERIENCE='1'
$env:NUGET_XMLDOC_MODE='skip'
$deps=@{
  'microsoft.web.webview2'='AD98E9D951361E62B6EDC137273EC1787242C5C28539C1A101F98A1E07D060F9'
  'microsoft.netcore.app.runtime.win-x64'='1B66B1299B594B82939CB5CE1F8B38BE63169CE2BEF51E3241889B5E5CBF8D8B'
  'microsoft.windowsdesktop.app.runtime.win-x64'='4A4E7CB1E217DC7950FF0AEE46B0CA1C677658E87507CB7416653E8BE0484DCD'
  'microsoft.aspnetcore.app.runtime.win-x64'='6D3537DAFCFC28C3DBB667EF25F4202C0B2B5A973E1AF484437B134F4BD1814A'
  'microsoft.net.illink.tasks'='09FE3E852D724201EF570F9BAE72DF64A2C0052CA0A43B412FC4E30753AEBF58'
}
foreach($id in $deps.Keys){
    $v=if($id -eq 'microsoft.web.webview2'){'1.0.3351.48'}else{'10.0.6'}
    $n="$id.$v.nupkg"
    if($Fetch -and !(Test-Path -LiteralPath "$b/$n")){
        Invoke-WebRequest "https://api.nuget.org/v3-flatcontainer/$id/$v/$n" -OutFile "$b/$n" -TimeoutSec 180
    }
    if((Get-FileHash -LiteralPath "$b/$n").Hash -ne $deps[$id]){ throw "Dependency mismatch: $n" }
}
# Original pixel-art envelope, drawn directly from a three-colour pattern.
$rows=@(
'....tttttttt....','..tttttttttttt..','.tttttggtggtttt.','.ttttgggggggttt.',
'ttttttgggggttttt','tttttttgggtttttt','tttwwwwwwwwwwttt','tttwtwwwwwwtwttt',
'tttwwttwwttwwttt','tttwwwttttwwwttt','tttwwwwwwwwwwttt','tttwwwwwwwwwwttt',
'.ttwwwwwwwwwwtt.','.tttttttttttttt.','..tttttttttttt..','....tttttttt....')
$pal=@{'t'='FF205B56';'w'='FFFFF6DF';'g'='FFFFBD57';'.'='00000000'}
$ico=[IO.BinaryWriter]::new([IO.File]::Create("$b/letter.ico"))
try {
    $ico.Write([byte[]](0,0,1,0,1,0,64,64,0,0,1,0,32,0))
    foreach($n in @(16936,22,40,64,128,2097153,0,16384,0,0,0,0)){$ico.Write([int]$n)}
    for($y=63;$y -ge 0;$y--){for($x=0;$x -lt 64;$x++){
        $color=$pal[[string]$rows[$y -shr 2][$x -shr 2]]
        $ico.Write([Convert]::ToUInt32($color,16))
    }}
    $ico.Write([byte[]]::new(512))
} finally {$ico.Dispose()}
$payload="$b/desktop.zip"
$list=@('index.html')
foreach($folder in 'art','src','campus','audio'){
    foreach($p in Get-ChildItem -LiteralPath "$game/$folder" -File){
        if($p.Extension -in '.png','.js','.css','.svg','.mp3'){$list+="$folder/$($p.Name)"}
    }
}
$stream=[IO.File]::Create($payload)
$zip=[IO.Compression.ZipArchive]::new($stream,'Create')
try{
    foreach($file in $list){
        [IO.Compression.ZipFileExtensions]::CreateEntryFromFile($zip,"$game/$file",$file,[IO.Compression.CompressionLevel]::Fastest) | Out-Null
    }
} finally { $zip.Dispose();$stream.Dispose() }
$project="$PSScriptRoot/SlowLetter.csproj"
dotnet restore $project --source $b --nologo --verbosity quiet
if($LASTEXITCODE){throw 'restore failed'}
dotnet publish $project -c Release --no-restore --nologo --verbosity quiet -o "$b/portable"
if($LASTEXITCODE){throw 'publish failed'}
$app="$b/portable/JiangAnSlowLetter.exe"
if($Check){
    $probeHome=[IO.Directory]::CreateDirectory("$b/测试单文件").FullName
    $single="$probeHome/江安慢信.exe"
    [IO.File]::Copy($app,$single,$true)
    $probe=Start-Process -FilePath $single -ArgumentList '--check' -WorkingDirectory $b -WindowStyle Hidden -PassThru -RedirectStandardError "$b/desktop-errors.txt"
    if(!$probe.WaitForExit(75000)){throw 'Startup test timed out'}
    if ($probe.ExitCode -eq 0 -or $probe.ExitCode -eq 2){Get-Content -LiteralPath "$b/desktop-check.txt"}
    if($probe.ExitCode -ne 0){Get-Content "$b/desktop-errors.txt" -First 8;throw "Desktop test failed $($probe.ExitCode)"}
}
if($Release){
    if(!$Check -or $Release -notmatch '^[0-9]+(\.[0-9]+){1,2}$'){throw 'Use -Check and a version'}
    $dest="$out/江安慢信-$Release-Windows"
    if(Test-Path -LiteralPath $dest){throw 'Release directory already exists'}
    [IO.Directory]::CreateDirectory($dest) | Out-Null
    [IO.File]::Copy($app,"$dest/江安慢信.exe")
    if((Get-FileHash -LiteralPath "$dest/江安慢信.exe").Hash -ne (Get-FileHash -LiteralPath $single).Hash){throw 'EXE does not match the tested build'}
    foreach($file in 'README.md','制作手记.md'){[IO.File]::Copy("$game/$file","$dest/$file")}
    foreach($pkg in 'microsoft.web.webview2','microsoft.netcore.app.runtime.win-x64','microsoft.windowsdesktop.app.runtime.win-x64'){
        foreach($txt in Get-ChildItem -Path "$b/packages/$pkg/*/*.txt" -File){
            if($txt.Name -match 'NOTICE|LICENSE'){[IO.File]::Copy($txt.FullName,"$dest/$pkg-$($txt.Name)")}
        }
    }
    Get-ChildItem -LiteralPath $dest -File | ForEach-Object {(Get-FileHash $_).Hash+'  '+$_.Name} | Set-Content -LiteralPath "$dest/SHA256.txt"
    [IO.Compression.ZipFile]::CreateFromDirectory($dest,"$dest.zip",[IO.Compression.CompressionLevel]::Fastest,$true)
}
Get-Item -LiteralPath $app | Select-Object Name,Length
