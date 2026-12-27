from pathlib import Path
import unittest
from unittest.mock import patch

from battle_engine import base_unit
from bonds_104 import active_bonds, skill_ids
from equipment_bonds_104 import equipped_bonds, skill_id
from gateway import load_game_config
from manual_ability_sim import SkillCompleteBattle
from native_skill_snapshot import _native_skill_snapshot


class DecemberBondTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = load_game_config(Path(__file__).resolve().parents[1] / 'config/reconstruction/full-config.json')['cfg']
        cls.simple = cls.cfg['system_simple']

    def resolved(self, family, slot, bond=None, items=(), rank=1, form=None):
        aid = f'A_{family}_6'
        members = next((b['families'] for b in self.simple['bonds_104'] if b['id'] == bond), [])
        active = active_bonds(self.cfg, aid, [member+'_6' for member in members])
        if bond:
            self.assertIn(bond, [b['id'] for b in active])
        base = self.cfg['avatar'][aid]['pl'][{'skill': 10, 'leader_skill': 11, 'skillB': 13}[slot]]
        source = skill_ids(self.cfg, aid, active).get(slot, base)
        sid = skill_id(self.cfg, aid, source, equipped_bonds(self.cfg, aid, items))
        if form is not None:
            from battle_forms import form_snapshot
            return form_snapshot(self.cfg, self.cfg['avatar'][aid]['battleForms'][form], sid, rank)
        return _native_skill_snapshot(self.cfg, sid, rank)

    def battle(self, family):
        def unit(fam, side):
            return base_unit(self.cfg, f'A_{fam}_6',50,10,0,.5,True,side)
        return SkillCompleteBattle([unit(family,1)], [unit(1001,2)], config=self.cfg)

    def test_party_and_equipment_combine_on_correct_components(self):
        cases = [
            (1132, 'skill', 'b055', ('E_1019_6','E_3008_6'), (.8*(1+1.6*2/15),.74)),
            (1132, 'leader_skill', 'b055', (), (1.,)),
            (1137, 'skill', 'b055', ('E_4016_6',), (1+1.6*.12/.65,)),
            (1137, 'leader_skill', 'b055', ('E_3009_6',), (5*1.192,)),
            (1207, 'skill', 'b079', ('E_5008_6',), (1.192,)),
            (1207, 'leader_skill', 'b079', ('E_4014_6',), (.35*1.192,)),
            (1223, 'skill', 'b088', ('E_1001_5',), (.55,1.576)),
            (1223, 'leader_skill', 'b088', ('E_5006_6',), ((1.1*1.192),)),
            (1228, 'skill', 'b087', ('E_4007_6',), (.9*(1+1.6*.2057142857),)),
            (1228, 'leader_skill', 'b087', ('E_3005_6',), (5.2*1.192,)),
            (1218, 'skill', None, ('E_1030_6','E_4010_6'), (1.25*(1+1.6*.134),.5*(1+1.6*.7657142857))),
        ]
        for family, slot, bond, items, expected in cases:
            with self.subTest(family=family, slot=slot):
                actual = self.resolved(family,slot,bond,items,form=1 if family==1137 else None)['skills'][0][4:]
                self.assertEqual(len(actual),len(expected))
                for value, target in zip(actual,expected):
                    self.assertAlmostEqual(value,target)
        self.assertAlmostEqual(self.resolved(1132,'skill','b055',('E_1019_6',),10)['skills'][0][4],1.6*(1+1.6*2/15))
        for slot in ('skill', 'leader_skill'):
            self.assertEqual(self.resolved(1137, slot), self.resolved(1137, slot, 'b055'))
        self.assertNotEqual(self.resolved(1137,'skill',None,('E_4016_6',))['skills'][0][0], 'manual_ability')
        bare = self.resolved(1311,'leader_skill')['skills'][0]
        equipped = self.resolved(1311,'leader_skill',items=('E_1032_6',))['skills'][0]
        self.assertAlmostEqual(equipped[4],bare[4]*1.24)
        polar = self.resolved(1202,'skillB',None,('E_5006_5',))
        self.assertAlmostEqual(polar['skills'][0][1]*self.simple['hero_skill_output_rate_104'],.75*1.192)

    def test_hunter_third_arrow_and_fiddle_recovery_in_battle(self):
        battle = self.battle(1223)
        owner, target = battle.a[0], battle.b[0]
        owner['skill'] = self.resolved(1223,'skill','b088',('E_1001_5',))
        target['hp'] = target['hp_max'] = 10**7
        with patch.object(battle,'_native_damage', wraps=battle._native_damage) as hit:
            self.assertTrue(battle._apply_native_skill(owner,[target]))
        hits = [c.args[2] for c in hit.call_args_list if c.args[3]==3]
        self.assertEqual(len(hits),3)
        for actual, expected in zip(hits,(.55,.55,.55*1.576)):
            self.assertAlmostEqual(actual,battle._true_skill_coefficient(expected))

        battle = self.battle(1218)
        owner, target = battle.a[0], battle.b[0]
        owner['skill'] = self.resolved(1218,'skill',None,('E_1030_6','E_4010_6'))
        self.assertTrue(battle._apply_native_skill(owner,[target]))
        owner['skill'] = self.resolved(1218,'skill')
        def damage(source, victim, amount, kind):
            self.assertAlmostEqual(amount,1.25*(1+1.6*.134))
            victim['hp'] -= 1000
        with patch.object(battle,'_native_damage',side_effect=damage), patch.object(battle,'_injured') as heal:
            battle._emit_mod_event(owner,'turn_end',None,owner)
        self.assertEqual(heal.call_args.args[:3], (owner,1112,4))

    def test_hunter_clone_inherits_bonded_skill_and_cannot_repeat_captain(self):
        battle = self.battle(1223)
        owner = battle.a[0]
        items = ('E_1001_5', 'E_5006_6')
        owner['skill'] = self.resolved(1223,'skill','b088',items)
        owner['leader_skill'] = self.resolved(1223,'leader_skill','b088',items)
        starting_ap = battle._summon_panel_snapshot(owner)['ap']
        self.assertTrue(battle._apply_native_skill(owner,battle.b,'leader_skill'))
        clone = battle.a[-1]
        self.assertEqual(clone['ap'],int(starting_ap*(1.1*1.192)))
        self.assertEqual(clone['skill'],owner['skill'])
        self.assertIsNone(clone['leader_skill'])
        self.assertEqual(battle._buff(clone,'summon').round,4)

    def test_winter_bond_keeps_normal_gift_and_freezes_extra_shot_count(self):
        battle = self.battle(1217)
        owner, target = battle.a[0], battle.b[0]
        owner['skill'] = self.resolved(1217,'skill','b107',('E_4012_6',),10)
        self.assertEqual(owner['skill'], self.resolved(1217,'skill',None,('E_4012_6',),10))
        self.assertEqual(owner['skill']['skills'][0][:2], ['manual_ability', 'santa_n'])
        self.assertGreater(owner['skill']['skills'][0][4], self.resolved(1217,'skill',rank=10)['skills'][0][4])
        target['hp'] = target['hp_max'] = 10**7
        owner['pos'], target['pos'] = 1800, 1600
        state = battle.state(owner)
        state['santa_kills'] = 0
        def shot(*args):
            state['santa_kills'] += 1
            return True
        with patch.object(battle,'hit',side_effect=shot) as hits:
            self.assertTrue(battle._apply_native_skill(owner,[target]))
            self.assertEqual(hits.call_count,1)
            state['santa_kills'] = 2
            self.assertTrue(battle._apply_native_skill(owner,[target]))
            self.assertEqual(hits.call_count,4)
            self.assertEqual(state['santa_stacks'],4)
            target['line'] = 1
            # The self stack still applies without a target in this lane.
            self.assertTrue(battle._apply_native_skill(owner,[target]))
            self.assertEqual(hits.call_count,4)

    def test_exclusive_effects_keep_their_rank_text_for_every_variant(self):
        counts = {}
        for family, opcode, position, low, high in [
                (1137,'caster_ap_shield',1,.256,.512), (1218,'sunder_percent',3,.096,.192),
                (1228,'caster_hp_heal',1,.016,.032)]:
            sids = {sid for group in self.simple['equipment_skill_variants_104'][f'A_{family}_6'].values()
                    for sid in group.values()}
            count = 0
            for sid in sids:
                row = self.cfg['skill'][sid]
                if row['skill'][0][0]!='manual_ability' or not row['skill'][0][1].startswith('dec_'):
                    continue
                for idx, action in enumerate(row['skill'][1:],1):
                    if action[0]!=opcode:
                        continue
                    count += 1
                    self.assertIn('【装备·',row['info'])
                    # The 1.0.7 balance pass renders the explicit rank range on these two kits.
                    expected = {1218: '9.6%至19.2%', 1228: '1.6%至3.2%'}.get(family, f'{{rank:{idx}:{position}}}')
                    self.assertIn(expected, row['rankInfoTemplate'].split('【装备·', 1)[1])
                    self.assertAlmostEqual(action[position],low)
                    self.assertAlmostEqual(_native_skill_snapshot(self.cfg,sid,10)['skills'][idx][position],high)
            counts[family] = count
        self.assertEqual(counts,{1137:8,1218:2,1228:2})
