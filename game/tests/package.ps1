param([ValidatePattern('^[a-zA-Z0-9.-]+$')][string]$Version='1.2')
$ErrorActionPreference='Stop'
$root=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$dest=[IO.Path]::GetFullPath((Join-Path $root '../output/slowletter'))
[IO.Directory]::CreateDirectory($dest) | Out-Null
$arc=if($Version -eq '1.0'){'秋日篇'}elseif($Version -eq '1.1'){'秋冬篇'}else{'四季篇'}
$target=Join-Path $dest "江安慢信-$arc-$Version.zip"
if(Test-Path -LiteralPath $target){throw '已有同名包，请指定新的版本号'}
$items=@('index.html','README.md','制作手记.md')
foreach($folder in @('src','art','campus','audio')){
    foreach($file in Get-ChildItem -LiteralPath (Join-Path $root $folder) -File){
        if($file.Extension -in @('.css','.js','.png','.mp3','.svg')){$items+="$folder/$($file.Name)"}
    }
}
$zip=[IO.Compression.ZipFile]::Open($target,'Create')
try{
    foreach($item in $items){
        [IO.Compression.ZipFileExtensions]::CreateEntryFromFile($zip,(Join-Path $root $item),"江安慢信/$item",[IO.Compression.CompressionLevel]::Optimal) | Out-Null
    }
} finally { $zip.Dispose() }
$zip=[IO.Compression.ZipFile]::OpenRead($target)
try{
    if($zip.Entries.Count -ne $items.Count){throw '文件数不符'}
    foreach($item in $items){
        $entry=$zip.GetEntry("江安慢信/$item")
        if(!$entry -or $entry.Length -ne (Get-Item -LiteralPath (Join-Path $root $item)).Length){throw "文件校验失败 $item"}
        $stream=$entry.Open()
        try{$compressed=[Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($stream))
            if($compressed -ne (Get-FileHash -LiteralPath (Join-Path $root $item)).Hash){throw "包内内容不符 $item"}
        }finally{$stream.Dispose()}
    }
}finally{$zip.Dispose()}
Get-Item -LiteralPath $target | Select-Object FullName,Length
