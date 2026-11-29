"""Big Fish's code-painted effects (group F): run the AS timelines (types stripped) in Node,
keep a light budget so nothing floods the screen, and check the client wiring against her skills."""
from pathlib import Path
import json
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'scripts'), str(ROOT / 'server')]
from test_champion_camille_fx_106 import AVATAR, assert_synced, run_timelines  # noqa: E402
from dafeiyu import AID, SKILLS, WHALE  # noqa: E402

FX = ROOT / 'client/src/big_fish_fx_106.aspart'
SKILLSET = ROOT / 'client/src/stages/139_SkillSet.as'
KINDS = ['bubble', 'spout', 'feast', 'heart', 'slam', 'surge', 'drizzle', 'jingjing', 'bless', 'aqua', 'guard',
         'charge', 'crash', 'spray']
SOLID = ['bubble', 'heart', 'tail', 'bowl']
COVERAGE = dict(glow=.2, dot=.3, spark=.25, streak=.55, ring=.1, drop=.5, splash=.4, wave=.4, steam=.2)
LANDS = '''
for(const [sx,sy,tx,ty] of scenes){
 if(Math.hypot(tx-sx,ty-sy)<50)continue;
 const end=[];heroFxSpritesF106('bubble',HFX_F_HIT106-1e-6,sx,sy,tx,ty,3,end);
 const b=end.filter(s=>s.k==='bubble').pop();assert.ok(b&&Math.hypot(b.x-tx,b.y-(ty-8))<2,'bubble lands');
 const rain=[];heroFxSpritesF106('drizzle',HFX_F_HIT106-1e-6,sx,sy,tx,ty,3,rain);
 const d=rain.find(s=>s.k==='drop');assert.ok(d&&Math.abs(d.y-(ty-8))<2,'drop lands');
}
'''
KEYS = {'attack': 'dafeiyu_attack', 'captain': 'o_jingjing', 'guard': 'dafeiyu_guard', 'charge': 'whale_charge'}


class BigFishFxTimelineTests(unittest.TestCase):
    def test_timelines_run_in_node(self):
        run_timelines(self, FX, 'F', KINDS, SOLID, COVERAGE, LANDS)


class BigFishFxWiringTests(unittest.TestCase):
    def setUp(self):
        self.fx = FX.read_text('utf-8')
        self.claim = self.fx[self.fx.index('private function heroFxClaimF106('):]
        skills = json.loads((ROOT / 'config/reconstruction/dafeiyu/skills.json').read_text('utf-8'))['skills']
        self.steps = {skill['id']: skill['actions'] for skill in skills}

    def test_block_synced_into_avatar(self):
        assert_synced(self, FX, '      // BEGIN BIG FISH FX 106')

    def test_skill_ids_and_steps_match_her_kit(self):
        names = dict(re.findall(r'case "(S_\d+_6)": return "(\w+)";', self.fx))
        self.assertEqual({sid: KEYS[key] for sid, key in names.items()}, {sid: key for key, sid in SKILLS.items()})
        # Each drawn hit name sits on a damage step; each sequence look on a step of that type.
        for key, index, name in re.findall(r'case "(\w+)#(\d+)": return "(FX_DAFEIYU_\w+)";', self.fx):
            self.assertEqual(self.steps[KEYS[key]][int(index)]['type'], 'damage', name)
            self.assertIn(f'case "{name}":', self.claim)
        damage = {(key, i) for key, sid in KEYS.items() for i, step in enumerate(self.steps[sid]) if step['type'] == 'damage'}
        self.assertEqual({(k, int(i)) for k, i, _ in re.findall(r'case "(\w+)#(\d+)": return "(FX_DAFEIYU_\w+)";', self.fx)}, damage)
        for key, index, kind in re.findall(r'case "(\w+)#(\d+)#(\w+)":', self.claim):
            self.assertEqual(self.steps[KEYS[key]][int(index)]['type'], kind, key + index)
        self.assertIn(f'hfxFIs106("{AID[:6]}")', self.claim)
        self.assertIn(f'hfxFIs106("{WHALE[:9]}")', self.claim)

    def test_skillset_asks_for_drawn_hit_names(self):
        skillset = SKILLSET.read_text('utf-8')
        self.assertIn('         var effect:String = String(step[17]);\n         // Presentation only', skillset)
        self.assertIn('if(!effect && kind == "damage" && ("hfxFHitName106" in avatar)) effect = '
                      'avatar.hfxFHitName106(String(skillSetData.id),index);', skillset)
        self.assertIn('public function hfxFHitName106(', AVATAR.read_text('utf-8'))
        # The summon splash comes through group C's native hook in SkillSet.
        self.assertIn('avatar.hfxCHook106("native",effect || "SUMMON_EFF"', skillset)


if __name__ == '__main__':
    unittest.main()
