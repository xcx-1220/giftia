#requires -Version 7.2
# Sign only the assembled release. Keep the protected signing folder outside the checkout.
[CmdletBinding()]
param(
    [string]$SdkRoot = $env:ANDROID_HOME,
    [string]$JdkRoot = $env:JAVA_HOME,
    [string]$KeyDirectory = (Join-Path $HOME '.android/giftia-xiyin')
)
$ErrorActionPreference = 'Stop'
if (!$IsWindows) { throw 'The local signing credential belongs to the Windows account that created it.' }
$java = Join-Path $JdkRoot 'bin/java.exe'
$tools = Join-Path $SdkRoot 'build-tools/35.0.0'
$signer = Join-Path $tools 'lib/apksigner.jar'
$apkDir = Join-Path $PSScriptRoot 'build/outputs/apk/release'
$metadata = Get-Content -Raw -LiteralPath (Join-Path $apkDir 'output-metadata.json') | ConvertFrom-Json
$package = 'icu.giftia.xiyin'
if ($metadata.applicationId -ne $package -or $metadata.variantName -ne 'release' -or
    $metadata.elements.Count -ne 1 -or $metadata.elements[0].outputFile -ne 'Xiyin-release-unsigned.apk') {
    throw 'Expected one unsigned Xiyin release APK.'
}
$version = $metadata.elements[0].versionName
if ($version -notmatch '^\d+\.\d+\.\d+$') { throw 'Expected a numeric release version.' }
$unsigned = Join-Path $apkDir 'Xiyin-release-unsigned.apk'
$label = '汐音'
$info = & (Join-Path $tools 'aapt2.exe') dump badging $unsigned
if ($LASTEXITCODE -or -not ($info -like "package: name='$package' *versionName='$version' *") -or
    -not ($info -eq "application-label:'$label'") -or
    -not ($info -like "launchable-activity: name='$package.XiyinActivity'*label='$label'*")) {
    throw 'Unexpected application ID, name or launcher.'
}
& (Join-Path $PSScriptRoot 'Test-XiyinManifest.ps1') -Apk $unsigned -SdkRoot $SdkRoot
$links = Get-Content -LiteralPath (Join-Path $PSScriptRoot '../web/.well-known/assetlinks.json') -Raw | ConvertFrom-Json
$target = @($links.target | Where-Object { $_.package_name -eq $package -and $_.namespace -eq 'android_app' })
if ($target.Count -ne 1 -or $target[0].sha256_cert_fingerprints.Count -ne 1) { throw 'Missing unique website association.' }
$expected = $target[0].sha256_cert_fingerprints[0].Replace(':','')
$cert = Join-Path $KeyDirectory 'xiyin-release.cer'
if ((Get-FileHash -LiteralPath $cert -Algorithm SHA256).Hash -ne $expected) { throw 'Wrong signing certificate.' }
$store = Join-Path $KeyDirectory 'xiyin-release.p12'
$protected = Join-Path $KeyDirectory 'xiyin-release.dpapi'
$signed = Join-Path $apkDir ('verified-' + [guid]::NewGuid().ToString('N') + '.apk')
$secret = Get-Content -LiteralPath $protected | ConvertTo-SecureString
try {
    $env:XIYIN_KEYSTORE_PASS = [Net.NetworkCredential]::new('xiyin', $secret).Password
    $options = @('sign', '--ks', $store, '--ks-type', 'PKCS12', '--ks-key-alias', 'xiyin',
        '--ks-pass', 'env:XIYIN_KEYSTORE_PASS', '--key-pass', 'env:XIYIN_KEYSTORE_PASS',
        '--v2-signing-enabled', 'true', '--v3-signing-enabled', 'true', '--v4-signing-enabled', 'false',
        '--out', $signed, $unsigned)
    & $java '-Duser.language=en' -jar $signer @options
    if ($LASTEXITCODE) { throw 'Signing failed.' }
} finally {
    $env:XIYIN_KEYSTORE_PASS = $null
    $secret.Dispose()
}
$result = & $java '-Duser.language=en' -jar $signer verify --verbose --print-certs $signed
if ($LASTEXITCODE -or -not ($result -match '^Verified using v2 .*: true$') -or
    -not ($result -match '^Verified using v3 .*: true$') -or -not ($result -eq 'Number of signers: 1') -or
    -not ($result -eq "Signer #1 certificate SHA-256 digest: $expected")) {
    throw 'Signature did not verify against the website association.'
}
& (Join-Path $tools 'zipalign.exe') -c -P 16 4 $signed
if ($LASTEXITCODE) { throw 'Alignment check failed.' }
$output = New-Item -ItemType Directory -Force -Path (Join-Path $PSScriptRoot 'dist')
$destination = Join-Path $output.FullName "$label-$version.apk"
$digest = (Get-FileHash -LiteralPath $signed -Algorithm SHA256).Hash.ToLowerInvariant()
if (Test-Path -LiteralPath $destination) {
    if ((Get-FileHash -LiteralPath $destination -Algorithm SHA256).Hash -ne $digest) {
        throw 'Another build already uses this version. Bump versionCode and versionName.'
    }
} else {
    [IO.File]::Copy($signed, $destination, $false)
}
$result | Select-String '^Verified using v[23] |^Signer #1 certificate SHA-256'
[pscustomobject]@{ Apk = $destination; Version = $version; SHA256 = $digest; Alignment = 'OK' } | Format-List
