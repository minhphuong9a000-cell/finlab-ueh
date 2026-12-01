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
    # Reuse exactly the previously verified photo served by our own website.
    published = 'https://minhphuong9a000-cell.github.io/finlab-ueh/assets/' + entry['file']
    try:
        with urlopen(Request(published, headers={'User-Agent':'Mozilla/5.0','Accept':'image/jpeg'}), timeout=15) as response:
            cached = response.read(20_000_001)
        if len(cached) <= 20_000_000 and valid(cached):
            path.write_bytes(cached)
            return code, True, 'previously published original (' + str(len(cached)) + ' bytes)'
    except Exception as exc:
        print(f'{code}: existing published original unavailable: {exc}')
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

# Official original light-background UEH logo, verified by pixel colours.
import base64, io
from PIL import Image
logo_urls = ["https://ueh.edu.vn/images/upload/editer/Repositioning%20The%20University%20of%20Economics%20Ho%20Chi%20Minh%20city%20Towards%20A%20Multidisciplinary%20and%20Sustainable%20UEH%20University%20%284%29.png","https://ueh.edu.vn/images/upload/editer/Repositioning%20The%20University%20of%20Economics%20Ho%20Chi%20Minh%20city%20Towards%20A%20Multidisciplinary%20and%20Sustainable%20UEH%20University%20%289%29.jpg"]
logo_source = "https://ueh.edu.vn/en/news/repositioning-the-university-of-economics-ho-chi-minh-city-towards-a-multidisciplinary-and-sustainable-ueh-university-57611"
logo_error = None
for logo_url in logo_urls:
    try:
        req = Request(logo_url, headers={'User-Agent':'Mozilla/5.0','Accept':'image/png,image/jpeg,image/*;q=0.9','Referer':logo_source})
        with urlopen(req, timeout=25) as response:
            raw = response.read(8_000_001)
        if len(raw) > 8_000_000: raise ValueError('Logo too large')
        original = Image.open(io.BytesIO(raw)).convert('RGBA')
        img = Image.new('RGBA', original.size, 'white')
        img.alpha_composite(original)
        img = img.convert('RGB')
        w,h = img.size
        teal = []
        orange = []
        white = 0
        for y in range(h):
            for x in range(w):
                r,g,b = img.getpixel((x,y))
                if min(r,g,b)>235: white+=1
                if g>r+15 and b>r+12 and g>=b-20 and r<110 and g<170: teal.append((x,y))
                if r>g+25 and g>b+12 and r>110 and b<160: orange.append((x,y))
        print(f'UEH candidate {w}x{h}: teal={len(teal)}, orange={len(orange)}, white={white/(w*h):.3f}')
        if len(teal)<30 or len(orange)<20 or white/(w*h)<0.35:
            raise ValueError('Not the light-background teal-and-orange official logo')
        pts=teal+orange
        left,top,right,bottom=min(x for x,y in pts),min(y for x,y in pts),max(x for x,y in pts)+1,max(y for x,y in pts)+1
        pad=max(2,round(max(right-left,bottom-top)*.04))
        crop=img.crop((max(0,left-pad),max(0,top-pad),min(w,right+pad),min(h,bottom+pad)))
        out=io.BytesIO();crop.save(out,format='PNG')
        logo_uri='data:image/png;base64,'+base64.b64encode(out.getvalue()).decode('ascii')
        page=html.read_text(encoding='utf-8')
        if logo_urls[0] not in page: raise ValueError('UEH logo slot missing')
        html.write_text(page.replace(logo_urls[0],logo_uri),encoding='utf-8')
        print(f'UEH: verified original teal-and-orange logo on white; source {logo_url}; crop {crop.width}x{crop.height}')
        break
    except Exception as exc:
        logo_error=str(exc)
        print(f'UEH candidate rejected: {exc}')
else:
    sys.exit('No verified light-background official logo available: '+str(logo_error))
