"""Build a single-file Windows setup download from the existing public ZIP.
The payload is bundled, bounded and integrity-checked; no runtime download,
UAC request, Chrome policy, machine execution-policy or SSH authorization change.
"""
import base64,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def build(archive):
    bootstrap=(ROOT/'tools/browser-capture/setup-bootstrap.ps1').read_text(encoding='utf-8')
    bootstrap=bootstrap.replace('__PAYLOAD__',base64.b64encode(archive).decode()).replace('__SHA256__',hashlib.sha256(archive).hexdigest())
    wrapper = r'''@echo off
setlocal
set "DATAARK_SETUP_SELF=%~f0"
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -Command "try { $lines=[IO.File]::ReadAllLines($env:DATAARK_SETUP_SELF); $start=[Array]::IndexOf($lines,'# DATAARK-SETUP'); if ($start -lt 0) { throw 'Setup is incomplete.' }; $script=$lines[($start+1)..($lines.Length-1)] -join [Environment]::NewLine; & ([scriptblock]::Create($script)) } catch { Write-Host $_.Exception.Message; exit 1 }"
set "DATAARK_SETUP_RESULT=%ERRORLEVEL%"
pause
exit /b %DATAARK_SETUP_RESULT%
# DATAARK-SETUP
'''
    return (wrapper.replace('\n','\r\n')+bootstrap.replace('\n','\r\n')).encode('utf-8')
