"""Use the local archive or download the exact competition release once."""
import hashlib
import os
from pathlib import Path
import tempfile
from urllib.request import urlopen

URL = 'https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip'
DIGEST = '51695f151f550dbf3268389acac242c2fae7973002977125c353b34df342946e'

def source(root):
    path = root / 'data' / 'source.zip'
    if path.is_file():
        return path
    cache = Path(tempfile.gettempdir()) / ('nightowl-' + DIGEST + '.zip')
    if cache.exists() and hashlib.sha256(cache.read_bytes()).hexdigest() == DIGEST:
        return cache
    try:
        with urlopen(URL, timeout=40) as response:
            content = response.read(12000000)
    except OSError as exc:
        raise RuntimeError('Dataset unavailable. Restore the original v1.1 archive at data/source.zip or retry the official download.') from exc
    if hashlib.sha256(content).hexdigest() != DIGEST:
        raise ValueError('Unexpected dataset download. Restore the original data/source.zip.')
    with tempfile.NamedTemporaryFile(delete=False,dir=cache.parent) as tmp:
        tmp.write(content)
    os.replace(tmp.name,cache)
    return cache
