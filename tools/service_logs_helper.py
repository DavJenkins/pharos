#!/usr/bin/python3
"""Root-owned, read-only journal reader with fixed services and bounded output."""
import json
import re
import subprocess
import sys
import threading

SERVICES={'reporting-check':'dataark-reporting-watch.service','application':'dataark.service','publisher-checks':'dataark-reference-checks.service',
          'publisher-updates':'dataark-publisher-auto.service','archive-updates':'dataark-update.service',
          'web-server':'apache2.service','software-updates':'dataark-software-update.service'}
WINDOWS={'15m':'15 minutes ago','1h':'1 hour ago','today':'today','24h':'24 hours ago'}
MAX_LINES=5000
LIMIT=2*1024*1024


def redact(text):
    text=re.sub(r'https://login\.tailscale\.com/a/[^\s<>"\']+','[redacted enrollment link]',text)
    text=re.sub(r'(?is)-----BEGIN [^-]*PRIVATE KEY-----.*?(?:-----END [^-]*PRIVATE KEY-----|$)','[redacted private key]',text)
    text=re.sub(r'(?i)\b(Bearer|Basic)\s+[A-Za-z0-9+/=_\-.]+',r'\1 [redacted]',text)
    text=re.sub(r'(?i)(["\']?(?:authorization|password|passwd|token|secret|cookie|api[_-]?key)["\']?\s*[:=]\s*)("[^"]*"|\'[^\']*\'|[^\s,;]+)',r'\1[redacted]',text)
    return re.sub(r'(https?://)[^/\s]+@',r'\1[redacted]@',text)


def read_logs(payload):
    if not isinstance(payload,dict) or set(payload)!={'service','window'} or payload['service'] not in SERVICES or payload['window'] not in WINDOWS:
        raise ValueError('Choose a listed service and time range')
    command=['/usr/bin/journalctl','--unit='+SERVICES[payload['service']],'--since='+WINDOWS[payload['window']],
             f'--lines={MAX_LINES}','--no-pager','--no-full','--output=short-iso']
    process=subprocess.Popen(command,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env={'PATH':'/usr/bin:/bin','LC_ALL':'C.UTF-8','COLUMNS':'160'})
    expired=threading.Event()
    def stop():expired.set();process.kill()
    timer=threading.Timer(8,stop);timer.start()
    try:
        raw=process.stdout.read(LIMIT+1)
        if len(raw)>LIMIT and process.poll() is None:process.kill()
        process.wait(timeout=2)
    finally:
        timer.cancel();process.stdout.close()
        if process.poll() is None:process.kill();process.wait()
    if expired.is_set():raise ValueError('Log read timed out; try a shorter time range')
    if process.returncode and len(raw)<=LIMIT:raise ValueError('Unable to read the selected service journal')
    original=raw[:LIMIT].decode('utf-8',errors='replace');text=redact(original)
    return {'service':payload['service'],'unit':SERVICES[payload['service']],'window':payload['window'],
            'text':text,'truncated':len(raw)>LIMIT,'redacted':text!=original,'max_lines':MAX_LINES,'max_bytes':LIMIT}


if __name__=='__main__':
    try:
        data=sys.stdin.buffer.read(513)
        if len(data)>512:raise ValueError('Request too large')
        print(json.dumps(read_logs(json.loads(data))))
    except Exception as error:
        print(json.dumps({'error':str(error)[:200]}));raise SystemExit(1)
