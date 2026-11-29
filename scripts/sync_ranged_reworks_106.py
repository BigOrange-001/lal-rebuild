"""Embed the six-star mage/backline kits in the final Avatar build stage."""

from sync_fighter_tank_106 import AVATAR, CLIENT
from sync_fighter_tank_106 import sync as update_build_hashes

START = '      // BEGIN RANGED REWORKS 106 SOURCE\n'
END = '      // END RANGED REWORKS 106 SOURCE\n'
ANCHOR = '      private function sixNextPassive105(name:String) : Array\n'


def sync():
    source = AVATAR.read_text(encoding='utf-8')
    if START in source:
        start = source.index(START)
        end = source.index(END, start) + len(END)
        source = source[:start] + source[end:]
    if source.count(ANCHOR) != 1:
        raise ValueError('Expected exactly one reserved Avatar insertion point')
    body = (CLIENT / 'src/ranged_reworks_106.aspart').read_text(encoding='utf-8').rstrip()
    AVATAR.write_text(source.replace(ANCHOR, START + body + '\n' + END + ANCHOR),
                      encoding='utf-8', newline='')
    update_build_hashes()


if __name__ == '__main__':
    sync()
