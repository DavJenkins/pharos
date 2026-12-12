$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.IO.Compression
$payload = [Convert]::FromBase64String('__PAYLOAD__')
$sha = [Security.Cryptography.SHA256]::Create()
$actual = ([BitConverter]::ToString($sha.ComputeHash($payload))).Replace('-','').ToLowerInvariant()
if ($actual -ne '__SHA256__') { throw 'The setup download is incomplete or damaged. Download it again from your Ark.' }
$destination = Join-Path $env:LOCALAPPDATA 'DEJSoftware\DataArkCapture'
$allowed = @('popup.html','popup.js','README.md','background.js','content.js','install.ps1','install.cmd','manifest.json','native_host.py','targets.json')
# Never replace an existing pairing with defaults. An older installation may live elsewhere.
$priorConfiguration = $null
$registration = 'HKCU:\Software\Google\Chrome\NativeMessagingHosts\com.dejsoftware.dataark_capture'
if (Test-Path -LiteralPath $registration) {
 $registeredManifest = (Get-Item -LiteralPath $registration).GetValue('')
 if ($registeredManifest) {
  $oldConfig = Join-Path (Split-Path -Parent $registeredManifest) 'config.json'
  if (Test-Path -LiteralPath $oldConfig -PathType Leaf) { $priorConfiguration = [IO.File]::ReadAllText($oldConfig); $null = $priorConfiguration | ConvertFrom-Json }
 }
}
# Refuse junctions/symlinks instead of following them into an unrelated directory.
$cursor = $destination
while ($cursor) {
 if ((Test-Path -LiteralPath $cursor) -and ((Get-Item -LiteralPath $cursor -Force).Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'Setup destination contains a link. Choose a normal local profile directory.' }
 $cursor = Split-Path -Parent $cursor
}
$python = Get-Command python.exe -ErrorAction SilentlyContinue
$ssh = Get-Command ssh.exe -ErrorAction SilentlyContinue
if (-not $python -or $python.Source -like '*\WindowsApps\*') { throw 'Python 3 is required. See the Windows prerequisites in the capture setup guide; no software was installed.' }
if (-not $ssh) { throw 'Windows OpenSSH Client is required. See the capture setup guide; no software was installed.' }
& $python.Source -c 'import sys; sys.exit(0 if sys.version_info >= (3,9) else 1)'
if ($LASTEXITCODE -ne 0) { throw 'Python 3.9 or newer is required; no software was installed.' }
$stream = New-Object IO.MemoryStream(,$payload)
$archive = New-Object IO.Compression.ZipArchive($stream,[IO.Compression.ZipArchiveMode]::Read)
try {
 if ($archive.Entries.Count -ne $allowed.Count) { throw 'Unexpected setup contents.' }
 $seen = @{}
 foreach ($entry in $archive.Entries) {
  if ($entry.FullName -cnotin $allowed -or $seen.ContainsKey($entry.FullName)) { throw 'Unexpected setup file.' }
  $seen[$entry.FullName] = $true
  $target = Join-Path $destination $entry.FullName
  if ((Test-Path -LiteralPath $target) -and ((Get-Item -LiteralPath $target -Force).Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'Setup file is a link.' }
 }
 New-Item -ItemType Directory -Path $destination -Force | Out-Null
 $backup = Join-Path $destination ('previous-' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff'))
 New-Item -ItemType Directory -Path $backup | Out-Null
 $prepared = @{}
 foreach ($entry in $archive.Entries) {
  $inputStream = $entry.Open(); $buffer = New-Object IO.MemoryStream
  try { $inputStream.CopyTo($buffer); $prepared[$entry.FullName] = $buffer.ToArray() } finally { $inputStream.Dispose(); $buffer.Dispose() }
 }
 $written = @()
 try {
  foreach ($name in $allowed) {
   $target = Join-Path $destination $name
   if (Test-Path -LiteralPath $target) { Copy-Item -LiteralPath $target -Destination (Join-Path $backup $name) }
   $written += $name
   [IO.File]::WriteAllBytes($target,$prepared[$name])
  }
 } catch {
  foreach ($name in $written) {
   $target = Join-Path $destination $name; $saved = Join-Path $backup $name
   if (Test-Path -LiteralPath $saved) { Copy-Item -LiteralPath $saved -Destination $target -Force }
   elseif (Test-Path -LiteralPath $target -PathType Leaf) { Remove-Item -LiteralPath $target }
  }
  throw
 }
} finally { $archive.Dispose(); $stream.Dispose() }
$configPath = Join-Path $destination 'config.json'
if (-not (Test-Path -LiteralPath $configPath) -and $priorConfiguration) { [IO.File]::WriteAllText($configPath,$priorConfiguration,(New-Object Text.UTF8Encoding($false))) }
if (Test-Path -LiteralPath $configPath) { & (Join-Path $destination 'install.ps1') }
else {
 Write-Host 'Enter the Ark address shown on the capture setup page. No http:// or port.'
 $arkHost = Read-Host 'Ark address (Enter for dataark)'
 if (-not $arkHost) { $arkHost = 'dataark' }
 & (Join-Path $destination 'install.ps1') -ArkHost $arkHost
}
Write-Host ''
Write-Host 'Files and helper installed. Chrome still needs your confirmation:'
Write-Host 'Already enabled in Chrome? Return to the page and Check connection first.'
Write-Host 'For a new browser installation:'
Write-Host '1. In Chrome, open chrome://extensions and enable Developer mode.'
Write-Host '2. Choose Load unpacked (or reload this same folder if already loaded).'
Write-Host ('3. Select: ' + $destination)
Write-Host '4. Return to the SAME Chrome tab and choose Check connection.'
Write-Host 'A green Connected result verifies the helper AND its Ark access.'
