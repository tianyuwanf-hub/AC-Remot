#!/usr/bin/env python3
"""Pack the editable local UI into the sole asset accepted by MainActivity."""
from pathlib import Path
import sys
import hashlib
ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / 'ui'
OUT = ROOT / 'app/src/main/assets/index.html'

def bundle():
    data = (SRC / "index.html").read_text(encoding="utf-8")
    for name in ('theme.css', 'room.svg', 'sky.svg', 'conflicts.js', 'app.js'):
        marker = '<!-- include ' + name + ' -->'
        if data.count(marker) != 1:
            raise ValueError(f'expected exactly one {marker}')
        data = data.replace(marker, (SRC / name).read_text(encoding='utf-8').rstrip())
    if '<!-- include' in data:
        raise ValueError('unresolved include')
    return data.encode('utf-8')

if __name__ == '__main__':
    html = bundle()
    if '--check' in sys.argv:
        if OUT.read_bytes() != html:
            raise SystemExit('Stale asset. Run python3 tools/bundle.py')
    else:
        OUT.parent.mkdir(exist_ok=True, parents=True)
        OUT.write_bytes(html)
    print("index.html SHA-256", hashlib.sha256(html).hexdigest())
