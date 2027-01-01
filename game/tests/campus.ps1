# Preserve the original JPEG bytes. File URLs cannot normally be used as WebGL textures.
param([string]$Source='D:\江安\preview\360')
$dest = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\campus'))
[IO.Directory]::CreateDirectory($dest) | Out-Null
foreach($id in @('lake','white','entry','track','street','bridgeeye','teach','canteen2','calendar','gate','gymwater','eastavenue','bridge','auditorium','court','hum','easttower','canteen3','residence','southhall','pittcourt')) {
    $data = [Convert]::ToBase64String([IO.File]::ReadAllBytes((Join-Path $Source "$id.jpg")))
    [IO.File]::WriteAllText((Join-Path $dest "$id.js"), "JA.panorama('$id','data:image/jpeg;base64,$data');", [Text.Encoding]::ASCII)
}
