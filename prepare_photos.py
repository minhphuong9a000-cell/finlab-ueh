#!/usr/bin/env python3
"""Cache original photographs locally before publishing FinLab."""
from pathlib import Path
from urllib.request import Request, urlopen
from concurrent.futures import ThreadPoolExecutor
import json, sys, time
root = Path(__file__).resolve().parent
assets = root / 'assets'
manifest = json.loads((assets / 'photos.json').read_text())
html = root / 'index.html'

def valid(data):
    return len(data) > 1024 and data.startswith(b'\xff\xd8\xff') and data.rstrip().endswith(b'\xff\xd9')

def fetch(item):
    code, entry = item
    path = assets / entry['file']
    if path.exists() and valid(path.read_bytes()):
        return code, True, 'cached'
    for attempt in range(3):
        try:
            req = Request(entry['url'], headers={'User-Agent':'Mozilla/5.0','Accept':'image/jpeg,image/*;q=0.9,*/*;q=0.1','Referer':entry['source']})
            with urlopen(req, timeout=25) as r:
                data = r.read(20_000_001)
            if len(data)>20_000_000 or not valid(data):
                raise ValueError('Response is not a valid JPEG')
            path.write_bytes(data)
            return code, True, f'{len(data):,} bytes'
        except Exception as exc:
            error = str(exc)
            if attempt < 2: time.sleep(2)
    return code, False, error

with ThreadPoolExecutor(max_workers=6) as pool:
    results = list(pool.map(fetch, manifest.items()))
for code, ok, msg in results: print(f'{code}: {"OK" if ok else "FAILED"} - {msg}')
if not all(ok for _, ok, _ in results):
    sys.exit('Some originals could not be downloaded. Website was not rewritten; no substitute images were generated.')
s = html.read_text(encoding='utf-8')
for entry in manifest.values(): s = s.replace(entry['url'], 'assets/' + entry['file'])
html.write_text(s, encoding='utf-8')
print('All six photos are now stored locally and linked in index.html.')
