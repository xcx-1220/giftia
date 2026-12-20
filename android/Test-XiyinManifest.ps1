#requires -Version 7.2
# Check the packaged manifest after shrinking, including components reached only at runtime.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Apk,
    [string]$SdkRoot = $env:ANDROID_HOME
)
$ErrorActionPreference = 'Stop'
$tree = & (Join-Path $SdkRoot 'build-tools/35.0.0/aapt2.exe') dump xmltree $Apk --file AndroidManifest.xml
if ($LASTEXITCODE) { throw 'Cannot read the packaged manifest.' }

# Each E: starts a new element. A metadata string or an activity alias is not a declaration.
$activities = (($tree -join "`n") -split '(?m)^\s*E: ') | Where-Object { $_ -match '^activity\s' }
foreach ($name in @('ManageDataLauncherActivity', 'FocusActivity', 'NotificationPermissionRequestActivity')) {
    $component = "com.google.androidbrowserhelper.trusted.$name"
    $entry = @($activities | Where-Object { $_ -match (':name\(0x[\da-f]+\)="' + [regex]::Escape($component) + '"') })
    if ($entry.Count -ne 1 -or $entry[0] -notmatch ':exported\(0x[\da-f]+\)=false\b') {
        throw "Expected one private activity in the APK manifest: $component"
    }
}
