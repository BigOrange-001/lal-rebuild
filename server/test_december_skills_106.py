from pathlib import Path
from gateway import load_game_config
from battle_engine import base_unit
from manual_ability_sim import SkillCompleteBattle
from december_skills_106 import variants
from unittest import TestCase
import unittest
from unittest.mock import patch


class DecemberSkillsTests(TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1]
        cls.cfg = load_game_config(root/'config/reconstruction/full-config.json')['cfg']

    def battle(self, family, foe=1001):
        def unit(f, side):
            return base_unit(self.cfg, f'A_{f}_6', 50, 10, 0, .5, True, side)
        return SkillCompleteBattle([unit(family,1)], [unit(foe,2)], config=self.cfg)

    def test_shadow_mark_rescue_and_detonation(self):
        def unit(family, line, team):
            return base_unit(self.cfg, f'A_{family}_6', 50, 10, line, .5, True, team)
        b = SkillCompleteBattle([unit(1132,0,1)], [unit(1001,0,2), unit(1001,0,2), unit(1001,1,2)], config=self.cfg)
        owner = b.a[0]
        target, secondary, off_lane = b.b
        secondary['hp'] = secondary['hp_max'] = 10000000
        off_lane['hp'] = 1
        owner['new_4attrs']['hit'] = 100000
        target['hp_max'] = 10000000
        target['hp'] = 5000000
        with patch.object(b, '_native_damage', wraps=b._native_damage) as damage:
            self.assertTrue(b._apply_native_skill(owner,b.b))
        self.assertEqual(len(damage.call_args_list), 4)
        for index, shooter in enumerate(b.a):
            primary_hit, splash = damage.call_args_list[2*index:2*index+2]
            for call, victim, expected in ((primary_hit, target, 1.6), (splash, secondary, .8)):
                self.assertIs(call.args[0], shooter)
                self.assertIs(call.args[1], victim)
                self.assertAlmostEqual(call.args[2], expected)
        self.assertNotIn('zed_marks', b.state(secondary))
        self.assertEqual(off_lane['hp'], 1)
        self.assertEqual(len(b.a), 2)
        shadow = b.a[-1]
        self.assertIsNone(shadow['skill'])
        self.assertEqual(b._buff(shadow,'summon').round, 6)
        self.assertIn(b.state(target)['zed_marks'], (1,2))
        before = owner['pos'], shadow['pos']
        defenses = b._get_de_ph(owner), b._get_de_ma(owner)
        owner['hp'] = 0
        b._resolve_lethal(owner)
        self.assertEqual((b._get_de_ph(owner),b._get_de_ma(owner)),tuple(2*x for x in defenses))
        self.assertEqual((shadow['pos'],owner['pos']),before)
        self.assertEqual(owner['hp'],owner['hp_max']//2)
        self.assertTrue(b._apply_native_skill(owner,b.b,'leader_skill'))
        self.assertNotIn('zed_marks', b.state(target))

    def test_soul_form_morde_summons_on_lethal_hit(self):
        knight = base_unit(self.cfg, 'A_1137_6', 50, 10, 0, .5, True, 1, overrides={'battle_form':'spec1'})
        enemy = base_unit(self.cfg, 'A_1001_6', 50, 10, 0, .5, True, 2)
        b = SkillCompleteBattle([knight], [enemy], config=self.cfg)
        owner, target = b.a[0], b.b[0]
        self.assertEqual(owner['skill']['skills'][0][1], 'dec_morde_n')
        owner['new_4attrs']['hit'] = 100000
        target.update(hp=1)
        self.assertTrue(b._apply_native_skill(owner,b.b,'leader_skill'))
        self.assertEqual(len(b.a),2)
        ghost=b.a[-1]
        self.assertEqual(ghost['pos'],target['pos'])
        self.assertEqual(ghost['hp_max'],int(target['_dec_entry']['hp_max']*1.5))
        self.assertIsNone(ghost['leader_skill'])
        self.assertEqual(ghost['skill'],target['skill'])
        self.assertFalse(b._buff(ghost,'summon'))

    def test_zed_transmits_native_manual_and_relic_dots(self):
        for route in ('native','manual','relic'):
            with self.subTest(route=route):
                b = self.battle(1132)
                owner,target = b.a[0],b.b[0]
                if route == 'native':
                    b._add_buff(owner,'poison',3,80,target)
                elif route == 'manual':
                    b._add_manual_skill_dot(owner,'brand','burn',80,0,3,target,7,False)
                else:
                    owner['_relic_dots'] = [dict(kind='burn',amount=80,left=3,source=target)]
                b._add_buff(target,'shield',2,500,source=target)
                before=target['hp']
                with b.context(owner,'basic'):
                    b._injured(target,100,1,source=owner)
                self.assertEqual(target['hp'],before)
                if route == 'native':
                    self.assertEqual(b._buff(target,'poison').round,3)
                else:
                    dot = next(iter(target['_manual_dots'].values()))
                    self.assertEqual((dot['kind'],dot['apTick'],dot['round']),('burn',80,3))

    def test_target_preferences_and_cross_lane_boundaries(self):
        for family in (1103,1206):
            b=self.battle(family)
            owner,front=b.a[0],b.b[0]
            rear=base_unit(self.cfg,'A_1002_6',50,1,0,.4,False,2)
            rear.update(pos=300,hp=100000,hp_max=100000,_team=b.b)
            b.b.append(rear)
            owner.update(pos=1100)
            front.update(pos=800,hp=100000,hp_max=100000)
            b._add_buff(front,'silence',2,source=owner)
            b._roll_attack=lambda *a,**k: 1
            b._basic_attack(owner,b._autonomous_target(owner,front))
            self.assertLess(rear['hp'],100000)
            self.assertEqual(front['hp'],100000)

    def test_kassadin_cast_range_summon_and_lane_rotation(self):
        b=self.battle(1134)
        owner,target=b.a[0],b.b[0]
        owner.update(pos=2800)
        target.update(pos=200,hp=1000000,hp_max=1000000)
        b._roll_attack=lambda *a,**k: 1
        self.assertTrue(b._apply_native_skill(owner,b.b))
        self.assertEqual(b._buff(target,'silence').round,2)
        self.assertTrue(b._apply_native_skill(owner,b.b,'leader_skill'))
        self.assertEqual(owner['line'],0)
        enemy=base_unit(self.cfg,'A_1002_6',50,1,1,.4,False,2)
        b.b.append(enemy)
        self.assertTrue(b._apply_native_skill(owner,b.b,'leader_skill'))
        self.assertEqual(owner['line'],1)
        self.assertEqual(b.a[-1]['line'],0)
        self.assertEqual(b.a[-1]['ap'],int(b._summon_panel_snapshot(owner)['ap']*.85))

    def test_tahm_reaches_end_of_own_lane(self):
        b=self.battle(1138)
        owner,target=b.a[0],b.b[0]
        owner.update(pos=2800)
        target.update(pos=100,hp=1000000,hp_max=1000000)
        b._roll_attack=lambda *a,**k: 1
        self.assertTrue(b._apply_native_skill(owner,b.b))
        self.assertLess(target['hp'],1000000)
        self.assertEqual(b._buff(target,'silence').round,2)

    def test_cat_kill_queue_continues_past_five(self):
        b=self.battle(1129)
        owner=b.a[0]
        for _ in range(8):
            b.queue_cat_skin_kill(owner)
        self.assertEqual(b.state(owner)['cat_count'],8)
        self.assertFalse(b.state(owner)['cat_busy'])

    def test_ranges_and_skill_variants(self):
        cfg=self.cfg
        for family,reach in [(1103,1000),(1206,3000)]:
            self.assertEqual(cfg['avatar'][f'A_{family}_6']['pl'][9],reach)
        for family in (1138,1134):
            for row in variants(cfg,family,10):
                self.assertGreaterEqual(row['pl'][2],3001)
        for row in variants(cfg,1129,13):
            self.assertEqual(row['skill'][0][3],-1)
        ashe=self.battle(1202).a[0]
        self.assertAlmostEqual(ashe['skillB']['skills'][0][1]*.8,.75)

if __name__=='__main__':
    unittest.main()
