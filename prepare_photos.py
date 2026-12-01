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

# Preserve the official UEH logo without redrawing, recolouring or stretching it.
import base64
logo_urls = ["https://ueh.edu.vn/images/upload/editer/Repositioning%20The%20University%20of%20Economics%20Ho%20Chi%20Minh%20city%20Towards%20A%20Multidisciplinary%20and%20Sustainable%20UEH%20University%20%284%29.png","https://ueh.edu.vn/images/upload/editer/Repositioning%20The%20University%20of%20Economics%20Ho%20Chi%20Minh%20city%20Towards%20A%20Multidisciplinary%20and%20Sustainable%20UEH%20University%20%289%29.jpg"]
logo_source = "https://ueh.edu.vn/en/news/repositioning-the-university-of-economics-ho-chi-minh-city-towards-a-multidisciplinary-and-sustainable-ueh-university-57611"
logo_error = None
for logo_url in logo_urls:
    try:
        req = Request(logo_url, headers={'User-Agent':'Mozilla/5.0','Accept':'image/png,image/jpeg,image/*;q=0.9','Referer':logo_source})
        with urlopen(req, timeout=25) as response:
            logo_data = response.read(8_000_001)
        if logo_data.startswith(b'\x89PNG\r\n\x1a\n') and len(logo_data) > 1024:
            mime = 'image/png'
        elif valid(logo_data):
            mime = 'image/jpeg'
        else:
            raise ValueError('Logo response is not PNG or JPEG')
        if len(logo_data) > 8_000_000:
            raise ValueError('Logo response too large')
        # Embed the official original bytes in the published HTML for reliable loading.
        logo_uri = 'data:' + mime + ';base64,' + base64.b64encode(logo_data).decode('ascii')
        page = html.read_text(encoding='utf-8')
        if logo_urls[0] not in page:
            raise ValueError('UEH logo slot missing')
        html.write_text(page.replace(logo_urls[0], logo_uri), encoding='utf-8')
        print(f'UEH: official main logo embedded - {len(logo_data):,} bytes ({mime}); source: {logo_url}')
        break
    except Exception as exc:
        logo_error = str(exc)
else:
    # Preserve the direct official URL as a fallback so other website edits can still publish.
    print(f'::warning::UEH logo could not be cached; retaining direct official image URL. {logo_error}')
