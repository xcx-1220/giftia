# Store unchanged game sprites in a local script. file:// canvas export needs inline data.
foreach($name in @('xiyin','mood')){
    $png = Join-Path $PSScriptRoot "../art/$name.png"
    $data = [Convert]::ToBase64String([IO.File]::ReadAllBytes($png))
    [IO.File]::WriteAllText((Join-Path $PSScriptRoot "../campus/$name.js"), "JA.panorama('$name','data:image/png;base64,$data');", [Text.Encoding]::ASCII)
}
