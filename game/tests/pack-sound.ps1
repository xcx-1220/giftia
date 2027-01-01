# Combine browser-friendly listening copies so Web Audio works from file://.
param([string]$FFmpeg='ffmpeg')
$ErrorActionPreference = 'Stop'
$out = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../output/slowletter'))
$dest = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../audio/tape.js'))
$parts = [ordered]@{
  piano='day 0 24 0'; bridge='foley 0 2.0 19'; lake='foley 4 1.6 13'
  tea='foley 11.8 2.7 27'; book='textures 0 3.7 11'; meal='foley 15.8 1.6 6'
  loom='textures 8 3.9 20'; play='foley 7.8 1 3'; boat='textures 19.9 3.9 22'
}
$clips=[ordered]@{}
foreach($key in $parts.Keys){
  $src,$start,$duration,$gain=$parts[$key].Split(' ')
  $path=Join-Path $out "$key.mp3"
  $fade=([double]::Parse($duration,[Globalization.CultureInfo]::InvariantCulture)-0.34).ToString('0.00',[Globalization.CultureInfo]::InvariantCulture)
  & $FFmpeg -loglevel error -y -ss $start -t $duration -i "$out/audio/$src.wav" -af "volume=${gain}dB,afade=in:st=0:d=0.01,afade=out:st=${fade}:d=0.32" -codec:a libmp3lame -q:a 2 $path
  if($LASTEXITCODE -ne 0){throw "Audio encode failed: $key"}
  & $FFmpeg -loglevel error -i $path -f null -
  if($LASTEXITCODE -ne 0){throw "Audio decode failed: $key"}
  $clips[$key]=[Convert]::ToBase64String([IO.File]::ReadAllBytes($path))
}
[IO.File]::WriteAllText($dest,'JA.clips=' + ($clips | ConvertTo-Json -Compress) + ';',[Text.Encoding]::ASCII)
