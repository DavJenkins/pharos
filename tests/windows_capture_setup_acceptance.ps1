$ErrorActionPreference='Stop'
$repository = Split-Path -Parent $PSScriptRoot
$testRoot = Join-Path ([IO.Path]::GetTempPath()) ('dataark-capture-setup-test-' + [guid]::NewGuid().ToString('N'))
$env:LOCALAPPDATA=$testRoot
$global:CaptureSetupTestRegistryWrites=0
# Virtualize ONLY this native-host registration; never touch the real registry.
function Test-Path {
 param([string]$LiteralPath,[string]$PathType)
 if($LiteralPath -like 'HKCU:*'){return $false}
 if($PathType){return Microsoft.PowerShell.Management\Test-Path -LiteralPath $LiteralPath -PathType $PathType}
 return Microsoft.PowerShell.Management\Test-Path -LiteralPath $LiteralPath
}
function New-Item {
 param([string]$Path,[string]$ItemType,[switch]$Force)
 if($Path -like 'HKCU:*'){return [pscustomobject]@{Name=$Path}}
 Microsoft.PowerShell.Management\New-Item -Path $Path -ItemType $ItemType -Force:$Force
}
function Set-Item {
 param([string]$Path,$Value)
 if($Path -notlike 'HKCU:*'){throw 'Unexpected registration target'}
 if(-not (Microsoft.PowerShell.Management\Test-Path -LiteralPath $Value)){throw 'Missing helper manifest'}
 $global:CaptureSetupTestRegistryWrites++
}
$lines=[IO.File]::ReadAllLines((Join-Path $repository 'app\static\assets\downloads\dataark-capture-setup.cmd'))
$start=[Array]::IndexOf($lines,'# DATAARK-SETUP');$bootstrap=$lines[($start+1)..($lines.Length-1)] -join [Environment]::NewLine
$destination=Join-Path $testRoot 'DEJSoftware\DataArkCapture'
Microsoft.PowerShell.Management\New-Item -Path $destination -ItemType Directory -Force | Out-Null
$config=Join-Path $destination 'config.json'
[IO.File]::WriteAllText($config,'{"ark_host":"192.168.40.70","ssh_host_key_alias":"dataark","download_directories":["C:\\fixture"]}')
$before=[IO.File]::ReadAllBytes($config)
& ([scriptblock]::Create($bootstrap))
if($global:CaptureSetupTestRegistryWrites -ne 1){throw 'Registration was not virtualized correctly'}
$after=[IO.File]::ReadAllBytes($config)
if([Convert]::ToBase64String($before) -ne [Convert]::ToBase64String($after)){throw 'Pairing changed'}
if(-not (Microsoft.PowerShell.Management\Test-Path -LiteralPath (Join-Path $destination 'manifest.json'))){throw 'No unpacked extension'}
& ([scriptblock]::Create($bootstrap))
if($global:CaptureSetupTestRegistryWrites -ne 2){throw 'Repair registration failed'}
if([Convert]::ToBase64String($before) -ne [Convert]::ToBase64String([IO.File]::ReadAllBytes($config))){throw 'Repair changed pairing'}
# A corrupted download must fail before touching files or registration.
$bad = $bootstrap.Replace("$" + "actual -ne '", "$" + "actual -ne 'corrupted-")
$failed = $false
try { & ([scriptblock]::Create($bad)) } catch { $failed = $true }
if (-not $failed -or $global:CaptureSetupTestRegistryWrites -ne 2) { throw 'Corrupted payload was accepted' }
Write-Host 'PASS: actual Windows PowerShell bootstrap installed and repaired in isolated profile; registry mocked, existing pairing unchanged.'
Write-Host ('Evidence directory: '+$testRoot)

