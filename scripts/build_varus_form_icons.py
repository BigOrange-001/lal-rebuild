"""Export the hand-drawn form vectors for the native texture loader.

Build only: pip install resvg-py==0.6.0
Run this script and then server/prepared_config.py after editing the SVGs.
"""
import hashlib
import json
from pathlib import Path

from resvg_py import svg_to_bytes


ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / 'client/art/battle-forms/empyrean-varus'
MEDIA = ROOT / 'config/reconstruction/empyrean-varus-media'
SIZE = 110  # 2x the game's 55px frame. Transparent margins are part of the SVG.


def main():
    manifest = MEDIA / 'manifest.json'
    rows = json.loads(manifest.read_text('utf-8'))['assets']
    entries = [row for row in rows if row['role'] != 'battleForm']
    for row in entries:
        row.pop('contentDigest')
    (MEDIA / 'forms').mkdir(exist_ok=True)
    for name in ('ascendant', 'instant', 'hunt'):
        path = f'forms/{name}.png'
        data = svg_to_bytes(svg_path=str(ART / f'{name}.svg'), width=SIZE, height=SIZE)
        (MEDIA / path).write_bytes(data)
        entries.append(dict(
            alias='MOD_EMPYREAN_VARUS_FORM_' + name.upper(), kind='image', path=path,
            sha256=hashlib.sha256(data).hexdigest(), bytes=len(data), width=SIZE, height=SIZE,
            role='battleForm', packageId=entries[0]['packageId'], version=entries[0]['version'],
        ))
    digest = hashlib.sha256(json.dumps(entries, sort_keys=True).encode()).hexdigest()
    for row in entries:
        row['contentDigest'] = digest
    with manifest.open('w', encoding='utf-8', newline='\r\n') as stream:
        json.dump(dict(digest=digest, assets=entries), stream, indent=2)
        stream.write('\n')


if __name__ == '__main__':
    main()
