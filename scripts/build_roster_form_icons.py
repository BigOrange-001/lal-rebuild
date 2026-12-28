"""Rasterize the editable SVGs in deterministic 9x9 sheets for the native loader.

Build dependencies: resvg-py==0.6.0 and Pillow. Run this before prepared_config.py.
"""
import hashlib
from io import BytesIO
import json
from pathlib import Path

from PIL import Image
from resvg_py import svg_to_bytes

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / 'client/art/battle-forms/roster'
OUTPUT = ROOT / 'config/reconstruction/roster-form-media'
SIDE, SIZE, STRIDE = 9, 110, 112


def main():
    roster = json.loads((ROOT / 'server/roster_forms.json').read_text('utf-8'))
    OUTPUT.mkdir(exist_ok=True, parents=True)
    keys = [(aid, i) for aid in sorted(roster) for i in range(3)]
    entries, frames = [], {}
    for offset in range(0, len(keys), SIDE ** 2):
        group = keys[offset:offset + SIDE ** 2]
        alias = f'MOD_ROSTER_FORMS_{len(entries)}'
        # A clear gutter keeps adjacent emblems separate when downscaled.
        sheet = Image.new('RGBA', (STRIDE * SIDE, STRIDE * ((len(group) + SIDE - 1) // SIDE)))
        for pos, (aid, i) in enumerate(group):
            file = INPUT / aid / f'{i}.svg'
            png = svg_to_bytes(svg_path=str(file), width=SIZE, height=SIZE)
            tile = Image.open(BytesIO(png)).convert('RGBA')
            if not tile.getbbox():
                raise ValueError(f'Empty icon {file}')
            x, y = pos % SIDE * STRIDE + 1, pos // SIDE * STRIDE + 1
            sheet.paste(tile, (x, y))
            frames[f'MOD_FORM_{aid}_{i}'] = [alias, x, y, SIZE, SIZE]
        page = OUTPUT / f'forms-{len(entries)}.png'
        sheet.save(page, compress_level=9)
        data = page.read_bytes()
        entries.append(dict(alias=alias, path=page.name, sha256=hashlib.sha256(data).hexdigest(),
                            bytes=len(data), width=sheet.width, height=sheet.height,
                            kind='image', role='battleForm', packageId='builtin.roster-forms',
                            version='1.0.7'))
    digest = hashlib.sha256(json.dumps(entries, sort_keys=True).encode()).hexdigest()
    for row in entries:
        row['contentDigest'] = digest
    manifest = dict(digest=digest, assets=entries, frames=frames)
    (OUTPUT / 'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n', 'utf-8', newline='\n')
    print(f'{len(keys)} icons, {len(entries)} sheets, {sum(a["bytes"] for a in entries)} bytes')


if __name__ == '__main__':
    main()
