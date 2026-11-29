"""Refresh the fighter/tank implementation embedded in the final Avatar build stage."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLIENT = ROOT / 'client'
AVATAR = CLIENT / 'src/stages/137_Avatar.as'
START = '      // BEGIN FIGHTER TANK 106 SOURCE\n'
END = '      // END FIGHTER TANK 106 SOURCE\n'
ANCHOR = '      private function sixNextPassive105(name:String) : Array\n'


def sync():
    source = AVATAR.read_text(encoding='utf-8')
    if START in source:
        start = source.index(START)
        end = source.index(END, start) + len(END)
        source = source[:start] + source[end:]
    if source.count(ANCHOR) != 1:
        raise ValueError('Expected exactly one fighter/tank source insertion point')
    sections = ('common', 'a', 'b', 'c')
    body = '\n\n'.join(
        (CLIENT / f'src/fighter_tank_{section}_106.aspart').read_text(encoding='utf-8').rstrip()
        for section in sections
    )
    source = source.replace(ANCHOR, START + body + '\n' + END + ANCHOR)
    AVATAR.write_text(source, encoding='utf-8', newline='')

    build = CLIENT / 'build.json'
    config = json.loads(build.read_text(encoding='utf-8'))
    synced_stages = {
        'client/src/stages/137_Avatar.as',
        'client/src/stages/139_SkillSet.as',
        'client/src/stages/175_GameMap.as',
    }
    for stage in config['stages']:
        if stage['source'] in synced_stages:
            stage['source_sha256'] = hashlib.sha256((ROOT / stage['source']).read_bytes()).hexdigest()
    newline = '\r\n' if b'\r\n' in build.read_bytes() else '\n'
    build.write_text(json.dumps(config, indent=2, ensure_ascii=False) + '\n', encoding='utf-8', newline=newline)


if __name__ == '__main__':
    sync()
