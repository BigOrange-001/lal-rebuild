"""Code-painted effects for the fourteen six-star fighters and tanks reworked in 1.0.6 (group T): run every
timeline in Node against the light budget and check that each kit hook lands on a drawn kind."""
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'scripts')]
from test_champion_camille_fx_106 import assert_synced, run_timelines  # noqa: E402

FX = ROOT / 'client/src/fighter_tank_fx_106.aspart'
KITS = [ROOT / f'client/src/fighter_tank_{part}_106.aspart' for part in 'abc']
HEROES = ['trynd', 'jayce', 'renekton', 'aatrox', 'illaoi', 'sejuani', 'amumu', 'malphite', 'alistar', 'gragas',
          'zac', 'nunu', 'rammus', 'poppy']
SOLID = ['rock', 'crystal', 'tentacle', 'barrel', 'blob', 'bandage', 'buckler', 'wing', 'spike', 'jaw']
COVERAGE = dict(glow=.2, dot=.3, spark=.25, streak=.55, ring=.1, crescent=.3, flame=.35, bolt=.2, flake=.3, swirl=.12)


def kinds():
    fx = FX.read_text('utf-8')
    body = fx[fx.index('public static function heroFxLifeT106('):fx.index('public static function heroFxSpritesT106(')]
    return re.findall(r'case "(\w+)":', body)


class FighterTankFxTimelineTests(unittest.TestCase):
    def test_timelines_run_in_node(self):
        run_timelines(self, FX, 'T', kinds(), SOLID, COVERAGE)

    def test_world_ender_wings_stay_open_after_cast_animation(self):
        run_timelines(self, FX, 'T', ['aatrox_wings_cast'], SOLID, COVERAGE, '''
let fxTime104 = 7;
const row = {kind:'ftaWorldEnder', openedAt:7};
const left = {}, right = {};
assert.ok(heroFxAnimateT106(left,row,0));
fxTime104 += .45;
assert.ok(heroFxAnimateT106(left,row,0));
assert.ok(heroFxAnimateT106(right,row,1));
assert.ok(left.alpha > .9 && right.alpha > .9);
assert.ok(left.x === -right.x && left.scaleX === -right.scaleX);
const open = JSON.stringify([left,right]);
fxTime104 += 120;
heroFxAnimateT106(left,row,0);
heroFxAnimateT106(right,row,1);
assert.strictEqual(JSON.stringify([left,right]),open);
''')

    def test_master_skill_timelines_and_bindings(self):
        sources = ROOT / 'client/src'
        hooks = '\n'.join((sources / name).read_text('utf-8') for name in (
            'master_skill_fx_106.aspart', 'master_ranged_kits_106.aspart',
            'master_promoted_kits_106.aspart', 'ranged_reworks_106.aspart', 'volley_fx_106.aspart'))
        master = sorted(set(re.findall(r'"t:(master_\w+)"', hooks)))
        self.assertEqual(set(master), {'master_shark', 'master_sanctuary', 'master_wall',
                                      'master_sand', 'master_clock', 'master_cage', 'master_spear'})
        run_timelines(self, FX, 'T', master, SOLID, COVERAGE)
        groups = dict(t=FX, **{g: sources / f'hero_fx_{g}_106.aspart' for g in 'abcde'})
        for group, path in groups.items():
            code = path.read_text('utf-8')
            life = code.split(f'function heroFxLife{group.upper()}106(', 1)[1].split('return 0;', 1)[0]
            for kind in set(re.findall(fr'"{group}:(\w+)"', hooks)):
                self.assertIn(f'"{kind}"', life, f'{group}:{kind}')


class FighterTankFxWiringTests(unittest.TestCase):
    def setUp(self):
        self.kits = ''.join(path.read_text('utf-8') for path in KITS)
        self.kinds = set(kinds())

    def test_block_synced_into_avatar(self):
        assert_synced(self, FX, '      // BEGIN FIGHTER TANK FX 106')
        avatar = (ROOT / 'client/src/stages/137_Avatar.as').read_text('utf-8')
        for path in KITS:
            self.assertIn(path.read_text('utf-8').replace('\r\n', '\n').rstrip(), avatar)

    def test_every_hook_has_a_drawn_kind(self):
        pulses = set(re.findall(r'fxPulse104\("ft_(\w+)"', self.kits))
        pulses.update(re.findall(r'heroFx106\("t:(\w+)"', self.kits))
        hits = {name.lower() for name in re.findall(r'"FX_FT_(\w+)"', self.kits)}
        self.assertGreaterEqual(len(pulses), 40)
        self.assertGreaterEqual(len(hits), 30)
        self.assertFalse(pulses - self.kinds, 'pulses without a look')
        self.assertFalse(hits - self.kinds, 'hits without a look')
        # Every look is reachable: from a hook, or as a basic attack.
        basics = {f'{hero}_basic' for hero in HEROES} | {'jayce_bolt', 'gragas_brew'}
        # The preview draws the full cast in one timeline. The game attaches
        # the wings to the persistent World Ender state instead.
        self.assertEqual(self.kinds, pulses | hits | basics | {'aatrox_wings'})
        # The basic look is keyed by the six-star passive "six_ft<batch>_<hero>_p" the server defines.
        server = ''.join((ROOT / f'server/six_star_ft{part}_106.py').read_text('utf-8') for part in 'abc')
        self.assertEqual(set(re.findall(r"action\((?:row|passive\(\d+\)), '(\w+)_p'", server)), set(HEROES))

    def test_no_rework_hit_keeps_a_borrowed_native_effect(self):
        self.assertNotRegex(self.kits, r'"FX_A_1\d{3}_')
        self.assertNotIn('String(action[3])', self.kits)
        self.assertNotIn('String(passive[3])', self.kits)
        self.assertNotIn('String(normal[3])', self.kits)


if __name__ == '__main__':
    unittest.main()
