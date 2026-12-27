from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from battle_engine import base_unit
from gateway import load_game_config
from equipment_bonds_104 import skill_id
from manual_ability_sim import SkillCompleteBattle
from native_skill_snapshot import _native_skill_snapshot
from six_star_ranged_106 import KITS

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / 'config/reconstruction/full-config.json'
FOLLOWUP_IDS = (1008,1024,1026,1027,1130,1131,1132,1133,1135,1138,1142,1202)
EXTENDED_IDS = (1115,1117,1119,1120,1123,1124,1125,1126,1128,1136,1206,1214,1223,1227,1998)
REACTION_IDS = (1029,1030,1032,1033,1036,1040)
FIGHTER_TANK_IDS = (1028, 1041, 1049, 1073, 1074, 1077, 1085, 1090, 1101, 1106, 1108, 1112, 1113, 1143)
NEXT_IDS = (1053,1054,1056,1060,1078,1086,1098,1103,1114,1127,1203,1205,1211)
MASTER_IDS = (1129, 1134, 1139, 1201, 1213, 1216, 1217, 1219, 1222, 1226, 1309, 1311)
IDS = {f'A_{i}_6' for i in range(1001,1026) if i not in (1008,1024)} | {f'A_{i}_6' for i in FOLLOWUP_IDS + EXTENDED_IDS + REACTION_IDS + NEXT_IDS + FIGHTER_TANK_IDS + MASTER_IDS} | {f'A_{number}_6' for number, *_ in KITS}


class SixStarBalanceTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = load_game_config(CONFIG)['cfg']

    def snapshot(self, ident, slot=10, level=10):
        aid = f'A_{ident}_6'
        sid = self.cfg['avatar'][aid]['pl'][slot]
        return _native_skill_snapshot(self.cfg, sid, level if slot==10 else 1)

    def arena(self, ident, enemies, allies=(), *, leader=True):
        owner = base_unit(self.cfg, f'A_{ident}_6', 60, 10, 0, .5, leader, 1)
        owner.update(pos=1700, ap=1000, hp=100000, hp_max=100000)
        def dummy(side, index, line, pos, hp):
            return dict(aid='A_1008_6', isme=side==1, tpl=[1,1,1,0,500], line=line, pos=pos,
                        lv=60, ap=500+index, hp=hp, hp_max=100000, de_ph=0, de_ma=0, new_4attrs={})
        battle = SkillCompleteBattle(
            [owner, *(dummy(1,i,*row) for i,row in enumerate(allies))],
            [dummy(2,i,*row) for i,row in enumerate(enemies)],
            config=self.cfg,
        )
        battle.rng.get_random = lambda *args: 99
        return battle, battle.a[0], battle.b

    def cast(self, battle, owner, slot='skill'):
        return battle._apply_native_skill(owner, battle.opponents(owner), slot)

    def test_exact_ids_timing_rank_endpoints_and_shared_unlocked_passives(self):
        self.assertEqual(set(self.cfg['six_star_balance_105']), IDS)
        for aid in IDS:
            slots = self.cfg['avatar'][aid]['pl']
            lower = self.cfg['avatar'].get(aid[:-1]+'5', {}).get('pl', [])
            for index in (10,11,13):
                sid = slots[index] if len(slots)>index else None
                if sid and self.cfg['skill'][sid].get('sixStarBalance105'):
                    if index == 13 and len(lower) > 13 and lower[13]:
                        self.assertEqual(sid, lower[13])
                    if index!=10:
                        self.assertEqual(_native_skill_snapshot(self.cfg,sid,10),_native_skill_snapshot(self.cfg,sid,1))
        endpoints = [
            (1001,10,1,1,4), (1003,10,2,1,.2), (1006,10,0,1,.4), (1006,10,1,1,.6),
            (1006,10,2,1,.6), (1007,10,1,1,3), (1007,11,0,1,1), (1007,11,1,1,4.5),
            (1009,13,1,6,.12), (1010,10,3,1,.7), (1011,11,0,4,3), (1011,13,0,4,2),
            (1012,10,0,4,4.2), (1012,11,0,4,.6), (1012,11,0,5,.2),
            (1013,11,0,4,5), (1013,13,0,6,.8), (1014,10,1,1,1), (1014,11,0,1,1.2),
            (1014,13,0,12,1.2), (1015,10,5,1,1), (1015,11,0,4,1.2), (1015,13,0,5,9),
            (1016,11,4,1,1.25), (1016,13,0,4,3.33), (1017,10,4,1,.5), (1017,10,5,1,1),
            (1018,10,0,4,.5), (1018,13,0,4,.5), (1018,13,0,5,.7),
            (1019,10,3,1,.22), (1019,10,3,2,.66), (1019,13,0,4,1),
            (1020,10,3,1,3), (1021,10,1,1,1.45), (1021,10,2,2,.15), (1021,11,3,1,3.25),
            (1021,13,0,5,1.5), (1022,11,0,4,2.8), (1022,11,0,5,1.4), (1022,13,0,4,3000),
            (1023,10,0,4,2.2), (1023,13,0,4,1.35),
            (1025,10,0,4,.25), (1025,10,0,5,7), (1025,11,0,4,8), (1025,13,0,4,2.5),
        ]
        for ident, slot, action, field, value in endpoints:
            with self.subTest(hero=ident,slot=slot,action=action,field=field):
                self.assertAlmostEqual(self.snapshot(ident,slot)['skills'][action][field],value)
                if slot==10:
                    self.assertAlmostEqual(self.snapshot(ident,slot,1)['skills'][action][field],value/2)
        for level in range(1,11):
            self.assertAlmostEqual(self.snapshot(1014,level=level)['skills'][0][1],1.2)
        timing = {
            (1001,10):(1,2), (1002,13):(0,0), (1003,10):(1,1), (1007,10):(0,2), (1007,11):(1,3),
            (1009,10):(1,1), (1010,10):(0,1), (1011,10):(0,1), (1011,11):(1,1),
            (1012,10):(1,2), (1012,11):(0,3), (1012,13):(0,0), (1013,11):(2,2), (1013,13):(0,5),
            (1015,10):(0,3), (1015,11):(0,0), (1015,13):(0,0), (1016,10):(1,1), (1016,13):(0,0),
            (1017,10):(0,2), (1018,13):(0,0), (1020,10):(1,2), (1021,13):(0,0),
            (1022,10):(1,1), (1022,11):(1,2), (1025,10):(0,3), (1025,11):(2,2),
        }
        for key, value in timing.items():
            with self.subTest(hero=key[0],slot=key[1]):
                self.assertEqual(tuple(self.snapshot(*key)['pl'][:2]),value)

    def test_sync_leaves_source_cards_and_non_playable_cards_unchanged(self):
        with patch('hero_active_quality_106.synchronize_hero_kits'):
            previous = load_game_config(CONFIG)['cfg']
        families = {f for b in self.cfg['system_simple']['bonds_104'] for f in b['families']}
        for aid, row in previous['avatar'].items():
            if aid.rpartition('_')[0] in families and not aid.endswith('_6'):
                continue
            with self.subTest(aid=aid):
                self.assertEqual(self.cfg['avatar'][aid], row)
                for sid in row['pl'][10:12] + row['pl'][13:14]:
                    if sid in previous['skill']:
                        self.assertEqual(self.cfg['skill'][sid], previous['skill'][sid])

    def test_rebound_equipment_still_strengthens_its_component(self):
        for ident, slot, gear_index, action, position in ((1014,10,0,0,1), (1017,10,1,4,1),
                       (1018,13,1,0,4), (1019,10,0,2,1), (1023,10,0,0,5), (1025,11,0,0,4),
                       (1033,11,0,0,4), (1036,11,0,0,6),
                       (1115,10,0,0,5), (1115,11,1,0,5), (1123,10,0,0,1),
                       (1125,10,0,0,5), (1125,11,1,0,4), (1214,10,1,0,4),
                       (1130,10,1,0,6), (1131,10,0,0,4), (1133,11,1,0,5)):
            with self.subTest(hero=ident,slot=slot):
                aid=f'A_{ident}_6'
                definition=self.cfg['system_simple']['equipment_bonds_104'][aid][gear_index]
                source=self.snapshot(ident,slot)
                equipped_id=skill_id(self.cfg,aid,source['skid'],[definition])
                self.assertNotEqual(equipped_id,source['skid'])
                equipped=_native_skill_snapshot(self.cfg,equipped_id,10 if slot==10 else 1)
                self.assertAlmostEqual(equipped['skills'][action][position],
                                       source['skills'][action][position]*(1+definition['strength']))

    def test_extended_rank_endpoints(self):
        endpoints = (
            (1115,10,0,4,1.8), (1115,11,0,4,3), (1117,13,0,4,3),
            (1119,10,1,1,1.9), (1119,10,2,1,2.6), (1119,13,0,5,.6),
            (1120,11,0,4,.99), (1123,10,0,1,.35), (1123,10,1,3,.2), (1123,11,2,1,2.35),
            (1124,10,0,4,1.6), (1124,11,0,4,8), (1125,10,0,4,1.2), (1125,11,0,4,5.5),
            (1126,11,1,3,.8), (1126,11,8,1,1.25), (1128,10,3,4,.8), (1128,11,0,1,1),
            (1136,11,0,4,.95), (1214,10,0,4,3), (1214,11,0,4,2.75), (1214,13,0,4,1.7),
            (1223,10,0,4,1.1), (1227,10,2,5,1.813), (1227,13,0,5,2.6),
            (1998,10,0,1,1.65), (1998,11,1,1,6), (1998,11,3,1,.75),
        )
        for aid, slot, i, j, number in endpoints:
            with self.subTest(aid=aid, slot=slot, action=i, field=j):
                self.assertAlmostEqual(self.snapshot(aid, slot)['skills'][i][j], number)
                if slot == 10:
                    low = .907 if aid == 1227 else number/2
                    self.assertAlmostEqual(self.snapshot(aid, slot, 1)['skills'][i][j], low)
        self.assertEqual(self.snapshot(1223,13)['skills'][0][1], 'dec_hunter_p')
        for level in (1,10):
            self.assertAlmostEqual(self.snapshot(1227,level=level)['skills'][0][12],.75)

    def test_reaction_annie_global_and_mixed_burn_layers(self):
        self.assertAlmostEqual(self.snapshot(1029)['skills'][0][2], .80)
        battle, owner, enemies = self.arena(1029, [(0,1300,100000), (1,1300,100000)])
        self.assertTrue(self.cast(battle, owner))
        self.assertTrue(all(battle._has_manual_dot_kind(u, 'burn') for u in enemies))
        target = enemies[1]
        battle._add_buff(target, 'burn', 2, 100, source=owner)
        target['_relic_dots'] = [dict(kind='burn', amount=400, left=2, source=owner)]
        battle._status_received(target, 'burn')
        self.assertEqual(target['hp'], 100000)
        battle._add_book_burn(target, 500, 3, owner)
        self.assertEqual(target['hp'], 97800)
        self.assertFalse(battle._has_manual_dot_kind(target, 'burn'))
        self.assertTrue(battle._has_manual_dot_kind(enemies[0], 'burn'))
        self.assertIsNotNone(battle._buff(target, 'stun'))
        for _ in range(4):
            battle._add_buff(target, 'burn', 2, 100, source=owner)
        self.assertEqual(target['hp'], 97480)
        self.assertIsNone(battle._buff(target, 'burn'))

    def test_pure_dot_rolls_on_application_per_target(self):
        battle, annie, (dodges, hit) = self.arena(1029, [(0,1300,100000), (1,1300,100000)])
        battle.rng.get_random = lambda *args: 0
        dodges['new_4attrs']['flee'] = 100000
        self.assertTrue(self.cast(battle, annie))
        self.assertFalse(battle._has_manual_dot_kind(dodges, 'burn'))
        self.assertTrue(battle._has_manual_dot_kind(hit, 'burn'))
        self.assertGreater(battle._get_manual_battle_stack(annie, 'flee'), 0)
        hit['new_4attrs']['flee'] = 100000
        battle._tick_manual_skill_dots(hit)
        self.assertLess(hit['hp'], 100000)

        battle, malzahar, (target,) = self.arena(1103, [(0,1300,100000)])
        battle.rng.get_random = lambda *args: 0
        target['new_4attrs']['flee'] = 100000
        self.assertTrue(self.cast(battle, malzahar))
        self.assertFalse(battle._has_manual_dot_kind(target, 'burn'))
        self.assertIsNone(battle._buff(target, 'silence'))
        self.assertEqual(target['hp'], 100000)

        battle.rng.get_random = lambda *args: 99
        self.assertTrue(self.cast(battle, malzahar))
        self.assertTrue(battle._has_manual_dot_kind(target, 'burn'))
        self.assertIsNotNone(battle._buff(target, 'silence'))

    def test_nurse_retribution_rolls_dodge_per_enemy_in_her_lane(self):
        battle, nurse, (dodges, hit, off_lane) = self.arena(1208, [
            (0,1300,100000), (0,1000,100000), (1,1300,100000)])
        battle.rng.get_random = lambda *args: 0
        dodges['new_4attrs']['flee'] = 100000
        battle._on_healing_received(nurse, 1000, overheal=1000)
        self.assertEqual(dodges['hp'], 100000)
        self.assertEqual(hit['hp'], 100000 - battle._fixed_true_amount(hit, 700))
        self.assertEqual(off_lane['hp'], 100000)

    def test_reaction_miss_fortune_sustain_and_barrage(self):
        from six_star_reaction_battle_105 import MF_SHIELD
        battle, owner, enemies = self.arena(1030, [(0,1100+i*100,100000) for i in range(6)] + [(1,1500,100000)])
        target = enemies[0]
        owner['hp'] -= 500
        battle._injured(target, 1000, 1, source=owner)
        self.assertEqual(owner['hp'], owner['hp_max'])
        self.assertEqual(battle._buff_value(owner, MF_SHIELD), 300)
        battle.turn_start(owner)
        battle._injured(owner, 100, 1, source=target)
        self.assertEqual(battle.state(owner)['reaction_mf_stacks'], 1)
        battle._injured(target, 1000, 1, source=owner)
        self.assertGreaterEqual(99000-target['hp'], 1149)
        before = target['hp']
        battle._remove_all_debuff(target)
        battle._injured(target, 1000, 4, source=target)
        self.assertEqual(target['hp'], before+850)
        for _ in range(6):
            battle.turn_start(owner)
        battle._injured(target, 1000, 1, source=owner)
        before = target['hp']
        battle._injured(target, 1000, 4, source=target)
        self.assertEqual(target['hp'], before)
        battle._injured(owner, battle._buff_value(owner, 'shield')+1, 1, source=target)
        self.assertEqual(battle.state(owner).get('reaction_mf_stacks', 0), 0)
        with patch.object(battle, '_native_damage', wraps=battle._native_damage) as hit:
            self.assertTrue(self.cast(battle, owner, 'leader_skill'))
        for target in enemies[:6]:
            coefficients = [call.args[2] for call in hit.call_args_list if call.args[1] is target]
            self.assertEqual(coefficients, [.7]*8)
        self.assertEqual(enemies[6]['hp'], 100000)

    def test_reaction_thresh_steals_only_after_accepted_same_lane_stuns(self):
        battle, owner, enemies = self.arena(1032, [(0,1050,100000), (0,1049,100000), (1,1050,100000)])
        for target in enemies:
            target.update(de_ph=1000, de_ma=500)
        owner_before = (battle._get_de_ph(owner), battle._get_de_ma(owner))
        battle._add_buff(enemies[0], 'purify', 1)
        battle._add_buff(enemies[0], 'stun', 1)
        battle._add_buff(enemies[2], 'stun', 1)
        self.assertEqual(battle._get_de_ph(enemies[0]), 1000)
        self.assertEqual(battle._get_de_ph(enemies[2]), 1000)
        self.assertTrue(self.cast(battle, owner, 'leader_skill'))
        self.assertTrue(battle._buff(enemies[0], 'stun'))
        self.assertTrue(battle._buff(enemies[0], 'curse'))
        self.assertIsNone(battle._buff(enemies[1], 'stun'))
        battle._remove_all_debuff(enemies[0])
        self.assertEqual((battle._get_de_ph(enemies[0]), battle._get_de_ma(enemies[0])), (800, 400))
        self.assertEqual((battle._get_de_ph(owner), battle._get_de_ma(owner)),
                         (owner_before[0]+200, owner_before[1]+100))

    def test_evelynn_targets_lowest_health_in_lane_and_retreats_after_cast(self):
        battle, owner, foes = self.arena(1033, [(0,1200,100000), (0,700,52000),(1,1100,100)])
        self.assertTrue(self.cast(battle, owner))
        self.assertEqual(owner['pos'], 1700)
        self.assertEqual(foes[0]['hp'], 100000)
        self.assertLess(foes[1]['hp'], 52000)
        for hp,ratio,position in ((40000,4.5,2100),(39999,9,2500)):
            foes[1]['hp'] = hp
            owner['hp'] = 45000
            with patch.object(battle, '_native_damage', wraps=battle._native_damage) as hit:
                self.assertTrue(self.cast(battle, owner, 'leader_skill'))
            self.assertEqual([call.args[2] for call in hit.call_args_list], [ratio, 2.75])
            self.assertEqual(owner['hp'], owner['hp_max'])
            self.assertEqual(owner['pos'], position)
            self.assertIsNotNone(battle._buff(foes[0], 'silence'))
        self.assertEqual(foes[2]['hp'], 100)

    def test_reaction_elise_protection_and_execution(self):
        battle, owner, foes = self.arena(1036, [(0,1200,100000)])
        owner['hp'] = 35000
        battle._injured(owner,100,1,source=foes[0])
        self.assertEqual(owner['_skill_cd_b'], 6)
        battle._injured(owner,2000,7,source=foes[0],dot_kind='burn')
        self.assertEqual(owner['hp'], 34900)
        battle._run_unit_turn_base(owner, {1:battle.a, 2:battle.b}, 1)
        self.assertEqual(foes[0]['hp'], 100000)
        battle.turn_start(owner)
        battle._injured(owner,100,1,source=foes[0])
        self.assertEqual(owner['hp'], 34800)
        foes[0]['hp'] = 300
        with patch.object(battle,'_native_damage',wraps=battle._native_damage) as hit:
            self.assertTrue(self.cast(battle, owner,'leader_skill'))
        self.assertEqual(hit.call_args.args[2], 8)
        self.assertEqual(battle._buff_value(owner,'shield'), owner['hp_max'])
        self.assertEqual(owner['hp'], 35100)
        self.assertEqual(owner['_skill_cd_b'], 3)

    def test_reaction_zyra_death_plants_bypass_shared_cap_and_heal(self):
        battle, owner, enemies = self.arena(1040, [(0,1200,100000)], [(0,1950,95000),(0,2000,100000),(1,1950,95000)])
        self.assertTrue(self.cast(battle, owner, 'leader_skill'))
        self.assertTrue(self.cast(battle, owner))
        self.assertTrue(self.cast(battle, owner))
        active = [u for u in battle.a if u.get('_reaction_counted_plant') and u['hp']>0]
        self.assertEqual(len(active), 3)
        battle._injured(owner,100000,1,source=enemies[0])
        plants = [u for u in battle.a if u['aid']=='A_2326_5' and u['hp']>0]
        self.assertEqual(len(plants), 7)
        self.assertTrue(all(u['skill']['pl'][:2]==[0,2] for u in plants))
        plant = plants[-1]
        self.assertEqual(plant['pos'], owner['pos'])
        self.assertTrue(self.cast(battle, plant))
        self.assertEqual(battle.a[1]['hp'], 95000+battle._get_damage(plant))
        self.assertIsNotNone(battle._buff(battle.a[2], 'purify'))
        self.assertEqual(battle.a[3]['hp'], 95000)

    def test_extended_death_observers_and_jinx_independent_stacks(self):
        battle, owner, enemies = self.arena(1115, [(0,1300,30), (1,900,10), (1,800,1000), (0,1050,90000)])
        battle._injured(enemies[0], 30, 3, source=owner)
        self.assertEqual(battle.six_batch_jinx_stacks(owner), [3])
        battle.turn_start(owner)
        self.assertTrue(self.cast(battle, owner, 'leader_skill'))
        self.assertEqual([u['hp'] for u in enemies[:3]], [0, 0, 0])
        self.assertEqual(battle.six_batch_jinx_stacks(owner), [3, 4, 4])
        self.assertEqual(battle.six_batch_speed(owner), 2.8)
        for _ in range(3):
            battle.turn_start(owner)
        self.assertEqual(battle.six_batch_jinx_stacks(owner), [4, 4])
        self.assertTrue(self.cast(battle, owner))
        self.assertLess(enemies[3]['hp'], 86000)

        battle, owner, enemies = self.arena(1117, [(0,1000,25), (0,700,100000), (0,699,100000), (1,1000,100000)])
        battle._injured(enemies[0], 25, 3, source=owner)
        self.assertLess(enemies[1]['hp'], 100000)
        self.assertEqual([u['hp'] for u in enemies[2:]], [100000, 100000])

    def test_extended_kayle_and_yasuo(self):
        battle, owner, enemies = self.arena(1119, [(0,1200,100000)])
        owner['new_4attrs']['crit'] = 250
        self.assertEqual(battle._get_crit(owner), 500)
        battle._injured(owner, 1000, 1, source=enemies[0])
        self.assertEqual(owner['hp'], owner['hp_max'])
        self.assertEqual(battle._buff_value(owner, 'shield'), 59000)
        self.assertEqual(owner['_skill_cd_b'], 8)
        battle._emit_mod_event(owner, 'crit', owner, enemies[0])
        self.assertEqual(owner['_skill_cd_b'], 7)
        battle._remove_buff(owner, 'shield')
        battle._injured(owner, 1000, 1, source=enemies[0])
        self.assertIsNone(battle._buff(owner, 'shield'))

        battle, owner, enemies = self.arena(1120, [(0,1200,100000),(0,1100,100000),(0,1000,100000),(1,1200,100000)])
        battle.round_index = 3
        self.assertEqual(battle._get_range(owner), 700)
        battle.round_index = 4
        self.assertEqual(battle._get_range(owner), 3000)
        battle.round_index = 12
        with patch.object(battle, '_native_damage', wraps=battle._native_damage) as hit:
            battle._basic_attack(owner, enemies[0])
        for foe in enemies[:3]:
            coefficients = [call.args[2] for call in hit.call_args_list if call.args[1] is foe]
            self.assertEqual(coefficients, [battle._true_skill_coefficient(x) for x in (3, 1.5, 1.5)])
        self.assertEqual(len({enemy['hp'] for enemy in enemies[:3]}), 1)
        self.assertLess(enemies[0]['hp'], 100000)
        self.assertEqual(enemies[3]['hp'], 100000)
        battle.round_index = 16
        old_hit = battle._get_hit(owner)
        self.assertTrue(self.cast(battle, owner, 'leader_skill'))
        battle._remove_all_good(owner)
        self.assertEqual(battle._get_hit(owner), old_hit+2000)
        self.assertEqual(battle.state(owner)['batch_kayle_guard'][0], battle.state(owner)['serial']+2)
        battle._injured(owner,1000,1,source=enemies[0])
        self.assertEqual(owner['hp'], owner['hp_max']-10)

    def test_kayle_final_stage_clears_and_blocks_common_debuffs(self):
        kinds = ('root', 'stun', 'silence', 'weak', 'sunder', 'poison', 'burn', 'evil', 'curse')
        for leader, interval in ((True, 4), (False, 5)):
            with self.subTest(leader=leader):
                battle, owner, (enemy,) = self.arena(1120, [(0,1200,100000)], leader=leader)
                for stage in range(1, 5):
                    battle.round_index = interval * stage - 1
                    self.assertEqual(battle.six_batch_kayle_stage(owner), stage - 1)
                    battle.round_index += 1
                    self.assertEqual(battle.six_batch_kayle_stage(owner), stage)
                battle.round_index -= 1
                for kind in kinds:
                    battle._add_buff(owner, kind, 3, .2, source=enemy)
                    self.assertIsNotNone(battle._buff(owner, kind), kind)
                battle.control(enemy, owner, 'root', 3)
                self.assertIn('root', battle.state(owner))
                self.assertTrue(battle._add_manual_skill_dot(owner, 'poison', 'poison', 100, 0, 3, enemy, 6, False))
                self.assertTrue(battle._add_manual_skill_dot(owner, 'bleed', 'bleed', 100, 0, 3, enemy, 6, False))
                owner['_relic_dots'] = [{'kind': 'burn'}]
                battle.round_index += 1
                battle._on_round_start()
                for kind in kinds:
                    self.assertIsNone(battle._buff(owner, kind), kind)
                self.assertNotIn('root', battle.state(owner))
                self.assertEqual(set(owner['_manual_dots']), {'bleed', 'poison'})
                self.assertFalse(owner.get('_relic_dots'))

                for kind in kinds:
                    battle._add_buff(owner, kind, 3, .2, source=enemy)
                    self.assertIsNone(battle._buff(owner, kind), kind)
                battle.control(enemy, owner, 'root', 3)
                self.assertNotIn('root', battle.state(owner))
                self.assertFalse(battle._add_manual_skill_dot(owner, 'burn', 'burn', 100, 0, 3, enemy, 6, False))
                battle._add_buff(owner, 'strong', 3, .2)
                self.assertIsNotNone(battle._buff(owner, 'strong'))
                battle._add_buff(owner, 'camille_wild', 3)
                self.assertIsNotNone(battle._buff(owner, 'camille_wild'))

    def test_extended_sand_soldier_and_shaco_summons(self):
        battle, owner, enemies = self.arena(1124, [(0,1300,100000)], [(0,1850,100000),(1,1750,100000)])
        owner['new_4attrs'].update(hit=137, flee=321, crit=444, tough=555)
        panel = battle._summon_panel_snapshot(owner)
        self.assertTrue(self.cast(battle, owner))
        soldier = battle.a[-1]
        self.assertEqual((soldier['aid'], soldier['hp_max'], soldier['ap']), ('A_3002_2',800000,0))
        self.assertEqual((soldier['de_ph'], soldier['de_ma']), tuple(int(panel[key]*1.35) for key in ('de_ph', 'de_ma')))
        self.assertEqual(soldier['new_4attrs'], dict(hit=0, flee=0, crit=0, tough=0))
        self.assertIsNone(soldier['skill'])
        before = enemies[0]['hp']
        battle._run_unit_turn_base(soldier, {1:battle.a, 2:battle.b}, 1)
        self.assertEqual(enemies[0]['hp'], before)
        self.assertEqual(battle._native_damage(soldier, enemies[0], 1, 1), 0)
        soldier['hp'] = 1
        self.assertTrue(self.cast(battle, owner, 'leader_skill'))
        self.assertEqual(soldier['hp'], soldier['hp_max'])
        self.assertEqual(battle._buff_value(battle.a[1], 'strong'), .55)
        self.assertIsNone(battle._buff(battle.a[2], 'strong'))

        battle, owner, enemies = self.arena(1128, [(0,1300,100000), (1,1600,100000)])
        self.assertTrue(self.cast(battle, owner))
        box = battle.a[-1]
        self.assertEqual((box['aid'], box['pos'], box['hp_max']), ('A_2019_5',1700,80000))
        self.assertTrue(self.cast(battle, owner, 'leader_skill'))
        clone = battle.a[-1]
        self.assertEqual(clone['hp_max'], owner['hp_max'])
        self.assertTrue(clone['skill'])
        self.assertIsNone(clone['leader_skill'])
        self.assertIsNone(clone['skillB'])
        battle._add_buff(enemies[1], 'purify', 1)
        battle._add_buff(enemies[1], 'curse', 2, source=owner)
        self.assertIsNone(battle._buff(enemies[1], 'poison'))
        battle._add_buff(enemies[1], 'curse', 2, source=owner)
        self.assertGreater(battle._buff_value(enemies[1], 'poison'), 0)

    def test_extended_global_targeting_and_ziggs_heal_reduction(self):
        battle, owner, enemies = self.arena(1123, [(0,1300,100000), (1,900,100000)])
        battle._add_buff(enemies[0], 'taunt', 2)
        self.assertTrue(self.cast(battle, owner))
        for foe in enemies:
            self.assertLess(foe['hp'], 100000)
            self.assertIsNotNone(battle._buff(foe, 'curse'))
            self.assertAlmostEqual(battle._buff_value(foe, 'weak'), .25)

        battle, owner, enemies = self.arena(1125, [(0,1600,100000), (1,1300,100000),(1,1000,100000),(1,899,100000)])
        enemies[1]['hp_max'] = 200000
        self.assertTrue(self.cast(battle, owner, 'leader_skill'))
        self.assertEqual(enemies[0]['hp'], 100000)
        self.assertLess(enemies[1]['hp'], enemies[2]['hp'])
        self.assertLess(enemies[2]['hp'], enemies[3]['hp'])
        missing = enemies[1]['hp']
        battle._injured(enemies[1], 1000, 4, source=enemies[1])
        self.assertEqual(enemies[1]['hp'], missing+400)
        battle._remove_all_debuff(enemies[1])
        battle._injured(enemies[1], 1000, 4, source=enemies[1])
        self.assertEqual(enemies[1]['hp'], missing+800)  # The independent wound lasts two turns.
        for _ in range(3):
            battle.turn_start(enemies[1])
        battle._injured(enemies[1], 1000, 4, source=enemies[1])
        self.assertEqual(enemies[1]['hp'], missing+1800)

        battle, owner, enemies = self.arena(1126, [(0,1300,100000)])
        for end_round, damage in ((9, 1000), (10, 1300), (20, 1600)):
            battle.round_index = end_round
            battle._remove_all_good(owner)
            before = enemies[0]['hp']
            battle._injured(enemies[0], 1000, 2, source=owner)
            self.assertEqual(before-enemies[0]['hp'], damage)

        battle, owner, enemies = self.arena(1136, [(0,300,100000), (1,1600,100000)])
        self.assertTrue(self.cast(battle, owner, 'leader_skill'))
        self.assertLess(enemies[0]['hp'], 92000)
        self.assertEqual(enemies[1]['hp'], 100000)

    def test_extended_vayne_and_twisted_fate(self):
        battle, owner, enemies = self.arena(1206, [(0,1300,100000), (0,400,100000), (1,300,100000)])
        battle._basic_attack(owner, battle._autonomous_target(owner, enemies[0]))
        self.assertLess(enemies[1]['hp'], 100000)
        before = enemies[1]['hp']
        self.assertTrue(self.cast(battle, owner))
        self.assertLess(enemies[1]['hp'], before)
        self.assertEqual(enemies[0]['hp'], 100000)
        with patch.object(battle, '_native_damage', wraps=battle._native_damage) as hit:
            self.assertTrue(self.cast(battle, owner, 'leader_skill'))
        self.assertTrue(any(call.args[1] is enemies[1] and call.args[2:4] == (battle._true_skill_coefficient(6), 3)
                            for call in hit.call_args_list))
        self.assertEqual(enemies[1]['pos'], 0)
        self.assertLess(enemies[1]['hp'], 100000)
        self.assertIsNotNone(battle._buff(enemies[1], 'curse'))
        self.assertIsNotNone(battle._buff(owner, 'bless'))

        battle, owner, enemies = self.arena(1214, [(0,1400,100000),(1,1300,100000),(1,1200,100000),(2,1300,100000),(2,2500,100000)])
        self.assertFalse(self.cast(battle, owner, 'leader_skill'))
        owner['hp'] = 80000
        self.assertTrue(self.cast(battle, owner, 'leader_skill'))
        self.assertEqual(owner['hp'], 86000)
        self.assertEqual(battle._buff_value(owner, 'shield'), 25000)
        self.assertEqual(battle._buff_value(owner, 'steel'), 2)
        self.assertTrue(self.cast(battle, owner))
        self.assertEqual(sum(foe['hp']<100000 for foe in enemies), 4)
        foe = enemies[1]
        battle._add_buff(foe, 'hitup', 2, 800)
        for _ in range(3):
            battle._injured(foe,100,2,source=owner)
        self.assertIsNone(battle._buff(foe, 'hitup'))
        self.assertEqual(battle._buff_value(owner, 'hitup'), 800)
        for _ in range(4):
            battle._injured(foe,100,2,source=owner)
        self.assertIsNotNone(battle._buff(foe, 'curse'))

    def test_gabriel_normal_cooldown_counts_live_lane_allies_once_per_cast(self):
        battle, owner, enemies = self.arena(1998, [(0, 1300, 100000)], [
            (0, 1800, 100000), (0, 1900, 100000), (1, 1800, 100000), (0, 2000, 0),
        ])
        allies = battle.a[1:3]
        normal_cd = '_skill_cd'
        base_cooldown = owner['skill']['pl'][1]
        owner[normal_cd] = -1
        emit = battle._emit_mod_event

        def leave_lane(unit, kind, *args):
            if unit is owner and kind == 'skill_cast':
                for ally in allies:
                    ally['line'] = 1
            return emit(unit, kind, *args)

        with patch.object(battle, '_emit_mod_event', side_effect=leave_lane):
            self.assertTrue(battle._use_skill_slot(owner, enemies, 'skill', normal_cd))
        self.assertEqual(owner[normal_cd], 2)
        for _ in range(2):
            battle._tick_slot_cd(owner, normal_cd)
            self.assertFalse(battle._use_skill_slot(owner, enemies, 'skill', normal_cd))
        battle._tick_slot_cd(owner, normal_cd)
        self.assertTrue(battle._use_skill_slot(owner, enemies, 'skill', normal_cd))
        self.assertEqual(owner[normal_cd], base_cooldown)

        for _ in range(5):
            summon = battle._spawn_summon(owner, 'A_2003_2', .5, 3)
            self.assertIsNotNone(summon)
        for _ in range(base_cooldown + 1):
            battle._tick_slot_cd(owner, normal_cd)
        self.assertTrue(battle._use_skill_slot(owner, enemies, 'skill', normal_cd))
        self.assertEqual(owner[normal_cd], 0)
        self.assertFalse(battle._use_skill_slot(owner, enemies, 'skill', normal_cd))
        battle._tick_slot_cd(owner, normal_cd)
        self.assertTrue(battle._use_skill_slot(owner, enemies, 'skill', normal_cd))
        self.assertEqual(owner[normal_cd], 0)
        self.assertEqual(owner['skill']['pl'][1], 4)

    def test_soraka_flat_hit_and_crown_healing_survive_both_stat_bonds(self):
        from abyss_relics import A_TYPES, variant_id
        aid = 'A_1004_6'
        simple = self.cfg['system_simple']
        bonds = simple['bond_skill_variants_104'][aid]
        base, captain = self.cfg['avatar'][aid]['pl'][10:12]
        for key in ('b033', 'b104', 'b033|b104'):
            self.assertEqual(bonds[key], {})
        source = base
        crowned = skill_id(self.cfg, aid, source, simple['equipment_bonds_104'][aid])
        self.assertNotEqual(crowned, source)
        for level in (1, 10):
            regular = _native_skill_snapshot(self.cfg, source, level)['skills']
            equipped = _native_skill_snapshot(self.cfg, crowned, level)['skills']
            self.assertGreater(equipped[0][1], regular[0][1])
            self.assertEqual(equipped[1:], regular[1:])
            self.assertEqual(regular[2], ['stat_flat', 'hit', 10000, 1, 'FX60_HIT'])
        for kind in A_TYPES:
            relic = self.cfg['skill'][variant_id(crowned, kind, True)]
            self.assertEqual(relic['skill'][2], regular[2])
            self.assertIn('10000点命中', relic['info'])
        for sid, amount in ((captain, 15000), (self.cfg['avatar']['A_1004_5']['pl'][11], 11250)):
            row = self.cfg['skill'][sid]
            self.assertEqual(row['skill'][2], ['stat_flat', 'hit', amount, 1, 'FX60_HIT'])
            self.assertEqual(row['skill'][3][2], 'tough')
            self.assertIn(f'命中提高{amount}点', row['info'])

    def test_sona_local_heal_and_shield_global_strength(self):
        allies = [(0, 1750, 80500), (0, 1780, 81000), (0, 2750, 81500), (1, 200, 100)]
        battle, owner, foes = self.arena(1006, [(0, 1400, 100000)], allies, leader=False)
        self.assertTrue(self.cast(battle, owner))
        self.assertEqual([u['hp'] for u in battle.a[1:]], [80900, 81400, 81900, 100])
        self.assertEqual([battle._buff_value(u, 'shield') for u in battle.a], [600]*4+[0])
        for u in battle.a:
            buff = battle._buff(u, 'strong')
            self.assertEqual((buff.value, buff.round), (.6, 1))
        self.assertIsNone(battle._buff(foes[0], 'strong'))
        aid = 'A_1006_6'
        simple = self.cfg['system_simple']
        self.assertFalse(simple['bond_skill_variants_104'][aid]['b021'])
        source = self.cfg['avatar'][aid]['pl'][10]
        crowned = skill_id(self.cfg, aid, source, simple['equipment_bonds_104'][aid])
        raw = _native_skill_snapshot(self.cfg, source, 10)['skills']
        boosted = _native_skill_snapshot(self.cfg, crowned, 10)['skills']
        self.assertEqual(raw[:2], boosted[:2])
        self.assertGreater(boosted[2][1], raw[2][1])

    def test_sona_captain_weak_before_stun_all_lane_and_crit(self):
        battle, owner, foes = self.arena(1006, [(0, 1300-i*80, 100000) for i in range(4)] +
                                          [(1, 1500, 100000)], [(0, 1800, 70000), (1, 1500, 50000)])
        battle._add_buff(foes[0], 'purify', 1, 1)
        self.assertTrue(self.cast(battle, owner, 'leader_skill'))
        self.assertFalse(battle._buff(foes[0], 'weak'))
        for enemy in foes[:4]:
            self.assertEqual(battle._buff(enemy, 'stun').round, 1)
            self.assertLess(enemy['hp'], 100000)
        self.assertEqual(battle._buff(foes[3], 'weak').round, 3)
        self.assertAlmostEqual(battle._buff_value(foes[3], 'weak'), .66/.34)
        self.assertEqual(foes[-1]['hp'], 100000)
        self.assertIsNone(battle._buff(foes[-1], 'stun'))
        self.assertEqual([battle._buff_value(u, 'critup') for u in battle.a], [5000, 5000, 0])
        self.assertFalse(any(battle._buff(u, 'strong') for u in battle.a))

    def test_soraka_base_ratios(self):
        small = self.snapshot(1004)['skills']
        big = self.snapshot(1004, 11)['skills']
        self.assertEqual((small[0][1], big[0][1]), (1.5, 4.5))
        self.assertEqual((big[3][1], big[3][3], big[4][1]), (.45, 0, .45))

    def test_pix_consumed_once_per_active_cast_not_by_basic_or_repeat_hits(self):
        battle, owner, foes = self.arena(1045, [(0, 1400, 100000), (0, 1300, 100000), (1, 1200, 100000)],
                                        [(0, 1700, 90000)], leader=False)
        ally = battle.a[1]
        ally['new_4attrs']['crit'] = 8000
        self.assertTrue(self.cast(battle, owner))
        self.assertEqual(battle._buff_value(ally, 'shield'), 60000)
        self.assertEqual(battle._buff_value(ally, 'critup'), 6400)
        self.assertAlmostEqual(battle._buff_value(ally, 'strong'), .30)
        self.assertTrue(all(foe['hp']==100000 for foe in foes))
        battle._basic_attack(ally, foes[0])
        self.assertIsNone(battle._buff(foes[0], 'silence'))
        battle._add_buff(foes[0], 'purify', 1, 1)
        with battle.context(ally, 'active', {'skid':'test'}):
            for foe in (foes[0], foes[0], foes[1]):
                battle._native_damage(ally, foe, 1, 1)
        self.assertIsNone(battle._buff(foes[0], 'silence'))
        self.assertEqual(battle._buff(foes[1], 'silence').round, 1)
        with battle.context(ally, 'active', {'skid':'test'}):
            battle._native_damage(ally, foes[2], 1, 1)
        self.assertIsNone(battle._buff(foes[2], 'silence'))
        self.assertTrue(self.cast(battle, owner))
        for _ in range(3):
            battle.turn_start(ally)
        self.assertNotIn('pix_silence', battle.state(ally))

    def test_orianna_frontline_defense_speed_shield_and_tough_no_pull(self):
        battle, owner, foes = self.arena(1071, [(0, 1350, 100000)], [(0, 1500, 50000), (0, 1850, 80000)])
        host = battle.a[1]
        host.update(de_ph=1000, de_ma=1500, speed=200)
        self.assertTrue(self.cast(battle, owner))
        self.assertEqual((battle._get_de_ph(host), battle._get_de_ma(host)), (4000, 6000))
        self.assertEqual(battle._get_speed(host), 260)
        self.assertEqual(battle._buff_value(host, 'shield'), 600)
        self.assertTrue(self.cast(battle, owner, 'leader_skill'))
        self.assertEqual(foes[0]['pos'], 1350)
        self.assertEqual(battle._get_tough(host), 20000)
        self.assertEqual(battle._get_tough(battle.a[2]), 0)
        host['pos'] = 1950
        self.assertTrue(self.cast(battle, owner))
        self.assertEqual(battle._get_de_ph(host), 1000)
        self.assertEqual(battle._get_speed(host), 200)

    def test_janna_repeats_healing_and_cleanse_not_push_until_interrupted(self):
        battle, owner, foes = self.arena(1094, [(0, 1350, 100000)], [(0, 1800, 60000), (1, 1700, 20000)])
        ally, remote = battle.a[1:]
        self.assertTrue(self.cast(battle, owner))
        self.assertEqual(battle._purify_layers(ally), 2)
        self.assertEqual(battle._buff_value(ally, 'shield'), 30000)
        self.assertEqual(battle._buff_value(ally, 'fleeup'), 5000)
        foes[0]['pos'] = 1300
        self.assertTrue(self.cast(battle, owner, 'leader_skill'))
        self.assertEqual((foes[0]['pos'], ally['hp'], remote['hp']), (700, 61500, 20000))
        self.assertEqual([battle._purify_layers(u) for u in battle.a], [2, 4, 0])
        foes[0]['pos'] = 1300
        battle._check_move(owner, True, 200)
        self.assertEqual(owner['pos'], 1700)
        before = foes[0]['hp']
        battle._basic_attack(owner, foes[0])
        self.assertEqual(foes[0]['hp'], before)
        self.assertTrue(battle._run_unit_turn_base(owner, [battle.a, battle.b], 0))
        self.assertEqual((foes[0]['pos'], ally['hp'], remote['hp']), (1300, 63000, 20000))
        self.assertEqual(battle._purify_layers(ally), 5)
        battle.control(foes[0], owner, 'silence', 1)
        self.assertIn('janna_channel', battle.state(owner))
        for _ in range(3):
            battle.control(foes[0], owner, 'silence', 1)
        self.assertNotIn('janna_channel', battle.state(owner))
        self.assertFalse(battle.six_next_channel_turn(owner))

    def test_gnar_shielded_hits_count_once_and_obey_rage_cooldown(self):
        battle, owner, foes = self.arena(1123, [(0, 1500, 100000), (1, 1500, 100000)])
        foe = foes[0]
        battle._add_buff(owner, 'shield', 3, 1000)
        battle._injured(owner, 500, 3, source=foe)
        self.assertEqual(owner['hp'], 100000)
        self.assertIsNone(battle._buff(foe, 'stun'))
        battle._injured(owner, 100, 3, source=foe)
        self.assertEqual(owner['hp'], 100000)
        self.assertEqual(battle._buff(foe, 'stun').round, 1)
        self.assertIsNone(battle._buff(foes[1], 'stun'))
        battle._remove_buff(foe, 'stun')
        battle.round_index += 1
        battle._injured(owner, 100, 3, source=foe)
        owner['_mod_owner_turn'] = owner['_mod_event_ready']
        battle._injured(owner, 800, 3, source=foe)
        self.assertLess(owner['hp'], 100000)
        self.assertIsNone(battle._buff(foe, 'stun'))
        battle._injured(owner, 100, 3, source=foe)
        self.assertTrue(battle._buff(foe, 'stun'))

    def test_zongzi_effective_heal_shares_owners_lane_passive(self):
        allies = [(0, 1540, 20000), (0, 1550, 30000), (1, 1540, 10000)]
        battle, owner, foes = self.arena(1212, [(0, 1400, 100000)], allies, leader=False)
        for _ in range(2):
            self.assertTrue(self.cast(battle, owner))
        pet, second = battle.a[-2:]
        pet['pos'] = second['pos'] = 1520
        a, b, remote = battle.a[1:4]
        battle._injured(second, 100, 4, source=pet)
        self.assertIsNone(battle._buff(owner, 'shield'))
        self.assertTrue(self.cast(battle, pet))
        self.assertGreater(a['hp'], 20000)
        self.assertGreater(b['hp'], 30000)
        for unit in (owner, a, b):
            self.assertGreater(battle._buff_value(unit, 'shield'), 0)
            self.assertIsNotNone(battle._buff(unit, 'purify'))
        self.assertIsNone(battle._buff(remote, 'shield'))
        battle._remove_buff(a, 'shield')
        battle._injured(a, 100, 4, source=second)
        battle._injured(a, 100, 4, source=owner)
        self.assertIsNone(battle._buff(a, 'shield'))
        battle.round_index += 1
        owner['_mod_owner_turn'] = owner['_mod_event_ready']
        battle._injured(a, 100, 4, source=second)
        self.assertGreater(battle._buff_value(a, 'shield'), 0)

    def test_existing_event_passives(self):
        b, owner, enemies = self.arena(1001, [(0,1400,100000)])
        foe=enemies[0]
        b._add_buff(owner,'weak',2,.1)
        self.assertTrue(b._emit_mod_event(owner,'shield_break',foe,owner))
        self.assertAlmostEqual(b._buff_value(owner,'strong'),.5)
        # The purify layer was spent cancelling the weakness.
        self.assertIsNone(b._buff(owner,'purify'))
        self.assertIsNone(b._buff(owner,'weak'))

        b, owner, enemies = self.arena(1002, [(0,1400,100000)])
        foe=enemies[0]
        b._add_buff(foe,'stun',1)
        self.assertEqual([b._emit_mod_event(owner,'hit',owner,foe,1) for _ in range(3)], [True,True,False])

        b, owner, enemies = self.arena(1004, [(0,1400,100000)], [(0,1650,100000)])
        ally=b.a[1]
        self.assertFalse(b._emit_mod_event(owner,'heal_done',owner,ally,100))
        ally['hp']-=10000
        self.assertTrue(b._emit_mod_event(owner,'heal_done',owner,ally,100))

        b, owner, enemies = self.arena(1015, [(0,1400,100000)])
        foe=enemies[0]
        self.assertFalse(b._emit_mod_event(owner,'damage_taken',foe,owner,1))
        for _ in range(3):
            self.assertTrue(b._emit_mod_event(owner,'dodge',foe,owner))
        passive = self.cfg['skill'][owner['skillB']['skid']]
        self.assertNotIn('次', passive['rankInfoTemplate'])

    def test_defense_and_formation(self):
        b, owner, enemies = self.arena(1007, [(0,1400,100000),(0,100,100000),(1,1400,100000)])
        self.assertTrue(self.cast(b,owner))
        self.assertEqual([bool(b._buff(e,'stun')) for e in enemies],[True,True,False])
        b._basic_attack(owner,enemies[0])
        self.assertAlmostEqual(b._buff_value(enemies[0],'weak'),.5)
        self.assertAlmostEqual(b._buff_value(enemies[0],'sunder'),.5)

        b, owner, enemies = self.arena(1013, [(0,1500,100000),(0,500,100000),(1,1500,100000)])
        for foe in enemies:
            b._add_buff(foe,'shield',2,5000)
            b._add_buff(foe,'purify',2)
        self.assertTrue(self.cast(b,owner,'leader_skill'))
        for foe in enemies[:2]:
            self.assertFalse(b._buff(foe,'shield'))
            self.assertFalse(b._buff(foe,'purify'))
            self.assertTrue(b._buff(foe,'silence'))
        self.assertTrue(b._buff(enemies[2],'shield'))
        self.assertTrue(b._use_turn_start_passive(owner,enemies))
        self.assertEqual(b._buff_value(owner,'shield'),80000)

        b, owner, enemies = self.arena(1018, [(0,1400,100000)],
                                       [(0,1750,90000),(1,1800,1000)])
        self.assertTrue(self.cast(b,owner,'leader_skill'))
        self.assertEqual(owner['line'],1)
        self.assertTrue(b._buff(b.a[2],'shield'))
        self.assertFalse(b._buff(b.a[1],'shield'))
        self.assertTrue(b._buff(owner,'taunt'))

    def test_active_skill_and_kill_recast(self):
        b, owner, enemies = self.arena(1006, [(0,1400,100000)], [(0,1750,50000),(0,1780,60000),(0,1500,70000)])
        self.assertTrue(self.cast(b,owner))
        self.assertEqual([ally['hp'] for ally in b.a[1:]],[52622,60400,70400])

        b, owner, enemies = self.arena(1010, [(0,1450,10),(0,1400,100000),(0,1350,100000)])
        with patch.object(b,'_apply_native_skill',wraps=b._apply_native_skill) as cast:
            self.assertTrue(self.cast(b,owner,'leader_skill'))
            self.assertEqual([call.args[2] for call in cast.call_args_list],['leader_skill','skill'])
        self.assertAlmostEqual(b._buff_value(owner,'strong'),.4)
        self.assertEqual(owner['_skill_cd'],1)

        b, owner, enemies = self.arena(1016, [(0,1450,100000),(0,1370,100000),(0,1290,100000),(1,1300,100000)])
        b._add_buff(enemies[0],'stun',2)
        self.assertEqual([u['hp'] for u in enemies],[100000]*4)
        b._add_buff(enemies[1],'stun',2)
        self.assertEqual([u['hp']<100000 for u in enemies],[True,True,False,False])
        after_first = [u['hp'] for u in enemies]
        b._add_buff(enemies[3],'stun',2)
        self.assertEqual([u['hp'] for u in enemies],after_first)
        b._add_buff(enemies[2],'stun',2)
        self.assertEqual([u['hp']<hp for u,hp in zip(enemies,after_first)],[True,True,True,False])
        owner['hp']=50000
        self.assertTrue(self.cast(b,owner))
        self.assertGreater(owner['hp'],50000)

        b, owner, enemies = self.arena(1021, [(0,1490,100000),(0,1360,100000),(0,1230,100000),(0,1080,100000),(1,1400,100000)])
        with patch.object(b,'_native_damage',wraps=b._native_damage) as hit:
            self.assertTrue(self.cast(b,owner,'leader_skill'))
            # The third hit also triggers the separate 150% passive.
            self.assertEqual([id(call.args[1]) for call in hit.call_args_list],
                             [id(enemies[i]) for i in (0,1,2,2,3)])
            self.assertEqual([round(call.args[2],4) for call in hit.call_args_list],
                             [3.25,2.7083,2.1667,1.5,1.625])

    def test_wukong_clone_and_heimer_turrets(self):
        b, owner, enemies = self.arena(1005, [(0,1550,100000)])
        self.assertTrue(self.cast(b,owner))
        clone=b.a[-1]
        self.assertEqual(clone['ap'],int(owner['ap']*.55))
        self.assertEqual(clone['hp_max'],int(owner['hp_max']*.55))
        with patch.object(b,'_native_damage',wraps=b._native_damage) as hit:
            b._basic_attack(owner,enemies[0])
            self.assertTrue(any(entry.args[0] is clone for entry in hit.call_args_list))
            hit.reset_mock()
            self.assertTrue(self.cast(b,owner,'leader_skill'))
            self.assertTrue(any(entry.args[0] is clone for entry in hit.call_args_list))

        b, owner, enemies = self.arena(1014, [(0,1500,100000),(0,1400,100000)])
        self.assertTrue(self.cast(b,owner))
        self.assertTrue(b._buff(enemies[0],'silence'))
        self.assertTrue(self.cast(b,owner,'leader_skill'))
        self.assertEqual(len(b.a),4)
        for turret in b.a[1:]:
            with self.subTest(turret=turret.get('_six_turret_cast','passive')):
                self.assertEqual(b._get_range(turret),1000)
                self.assertEqual(turret['ap'],1200)
                self.assertEqual(turret['hp_max'],120000)
                turret['hp']=100
                b.turn_start(turret)
                self.assertEqual(turret['hp'],36100)
                location=(turret['line'],turret['pos'])
                b._check_move(turret,True,300)
                b._reline(turret,2,0)
                self.assertEqual((turret['line'],turret['pos']),location)

    def test_kill_and_dot_state(self):
        b, owner, enemies = self.arena(1012, [(0,1500,1),(0,1400,100000),(0,1300,100000)])
        self.assertTrue(self.cast(b,owner,'leader_skill'))
        b._add_buff(owner,'weak',1,.5)
        self.assertFalse(b._buff(owner,'weak'))
        owner['_skill_cd']=-1
        self.assertTrue(b._use_skill_slot(owner,enemies,'skill','_skill_cd'))
        self.assertEqual(owner['_skill_cd'],-1)
        self.assertEqual(b.state(owner)['highlander']['until'],3)
        target=enemies[2]
        true_bonus=[]
        for defense in (0,1000000):
            target['de_ph']=defense
            with patch.object(b,'_injured',wraps=b._injured) as injure:
                b._basic_attack(owner,target)
                true_bonus.append([call.args[1] for call in injure.call_args_list if call.args[2]==3])
        self.assertEqual(true_bonus, [[320], [320, 208]])
        self.assertGreater(true_bonus[0][0],0)

        b, owner, enemies = self.arena(1019, [(0,1490,100000)])
        for _ in range(5):
            b._basic_attack(owner,enemies[0])
        dots=enemies[0]['_manual_dots']
        self.assertEqual(len(dots),5)
        self.assertTrue(b.state(owner)['six_bloodrage'])
        self.assertEqual(b._get_damage(owner),2000)
        b._tick_manual_skill_dots(enemies[0])
        b._basic_attack(owner,enemies[0])
        self.assertEqual([entry['round'] for entry in dots.values()],[3]*5)

        b, owner, enemies = self.arena(1023, [(0,1490,100000),(0,1800,100000)])
        self.assertTrue(self.cast(b,owner))
        self.assertEqual(enemies[1]['hp'],100000)
        self.assertEqual(len(enemies[0]['_manual_dots']),1)
        self.assertTrue(self.cast(b,owner))
        self.assertEqual(len(enemies[0]['_manual_dots']),1)

    def test_lanes_delayed_shots_and_fire_mark(self):
        b, owner, enemies = self.arena(1011, [(0,1550,100000),(0,1250,100000),(0,1040,100000),(1,1540,100000)])
        self.assertTrue(self.cast(b,owner,'leader_skill'))
        self.assertLess(enemies[0]['hp'],100000)
        self.assertLess(enemies[1]['hp'],100000)
        self.assertEqual(enemies[2]['hp'],100000)
        self.assertEqual(enemies[3]['hp'],100000)
        b._basic_attack(owner,enemies[0])
        fire=next(iter(enemies[0]['_manual_dots'].values()))
        self.assertEqual((fire['kind'],fire['round'],fire['apTick']),('burn',2,2000))

        b, owner, enemies = self.arena(1022, [(0,1490,100000),(0,620,100000),(0,200,100000),(1,1500,100000)])
        self.assertTrue(self.cast(b,owner))
        self.assertEqual([foe['hp']<100000 for foe in enemies],[True,True,False,False])
        b._injured(owner,1000,4)
        self.assertEqual(b._buff_value(owner,'hitup'),3000)
        self.assertEqual(b._buff_value(owner,'fleeup'),3000)

        b, owner, enemies = self.arena(1025, [(0,1510,100000),(1,10,90000)])
        self.assertTrue(self.cast(b,owner))
        target=enemies[0]
        before=target['hp']
        target.update(line=2,pos=0)
        b.turn_start(owner)
        self.assertLess(target['hp'],before)
        self.assertEqual(b._get_range(owner),1350)
        before=enemies[1]['hp']
        enemies[1]['hp']=1000
        self.assertTrue(self.cast(b,owner,'leader_skill'))
        self.assertLess(enemies[1]['hp'],1000)
        self.assertGreater(before,1000)

    def test_followup_rank_endpoints_and_timing(self):
        expected = {
            (1008,10):(1,1), (1008,11):(2,0), (1024,10):(0,1), (1024,11):(2,2),
            (1026,10):(1,2), (1026,11):(2,2), (1130,10):(0,1), (1130,11):(2,3),
            (1131,10):(0,2), (1131,11):(2,2), (1132,11):(3,3), (1133,10):(0,3),
            (1133,11):(0,4), (1135,10):(0,1), (1135,11):(2,2), (1142,10):(0,1),
        }
        for key, value in expected.items():
            with self.subTest(hero=key[0],slot=key[1]):
                self.assertEqual(tuple(self.snapshot(*key)['pl'][:2]),value)
        for ident,slot,step,field,value in (
            (1024,10,1,1,4.25),(1024,11,0,4,2),(1024,11,0,5,.5),(1024,11,0,6,3.75),
            (1026,10,3,1,.5),(1026,10,4,1,.6),(1026,11,0,4,6.75),(1026,11,0,5,3.5),
            (1130,10,0,4,2.5),(1130,10,0,5,.12),(1130,11,0,4,1.75),
            (1131,10,0,4,4),(1131,10,0,5,1.75),(1131,10,0,6,.66),
            (1132,10,0,4,1.6),(1133,10,0,4,2.75),(1133,11,0,5,6.66),
            (1138,10,0,1,2.5),(1138,11,4,1,15),(1138,11,1,1,1.2),(1138,11,2,1,3.5),
            (1142,10,0,4,1.6),(1202,10,0,4,0),
        ):
            with self.subTest(hero=ident,slot=slot,step=step,field=field):
                self.assertAlmostEqual(self.snapshot(ident,slot)['skills'][step][field],value)
        combo=self.snapshot(1026)['skills'][2]
        self.assertAlmostEqual(combo[1]+combo[4],4.7)
        self.assertEqual(self.snapshot(1130,level=1)['skills'][0][6],1)

    def test_irelia_front_recast_numbers_and_immunity(self):
        b, owner, enemies = self.arena(1024, [(0,700,100000),(0,1600,1),(0,1400,100000),(1,1620,100000)])
        with patch.object(b,'_native_damage',wraps=b._native_damage) as damage:
            self.assertTrue(self.cast(b,owner))
            hits=[call.args[1] for call in damage.call_args_list if call.args[2]==4.25]
            self.assertEqual([id(u) for u in hits],[id(enemies[1]),id(enemies[2])])
        self.assertTrue(self.cast(b,owner,'leader_skill'))
        self.assertTrue(b.state(owner)['six_irelia_immune'])
        self.assertAlmostEqual(b._buff_value(enemies[2],'sunder'),1)
        for kind in ('weak','silence','sunder','curse','stun'):
            b._add_buff(owner,kind,2,1)
            self.assertFalse(b._buff(owner,kind))
        self.assertEqual(enemies[-1]['hp'],100000)
        target=enemies[0]
        before=target['hp']
        b._injured(target,1000,3,source=owner)
        self.assertEqual(before-target['hp'],1250)

    def test_lee_sweeps_only_the_knockback_path_and_empowers_one_auto(self):
        b, owner, enemies = self.arena(1026, [(0,1550,100000),(0,1080,100000),(0,600,100000),(1,1100,100000)])
        with patch.object(b,'_native_damage',wraps=b._native_damage) as damage:
            self.assertTrue(self.cast(b,owner,'leader_skill'))
            self.assertEqual([call.args[2] for call in damage.call_args_list],[6.75,3.5])
        self.assertEqual(enemies[0]['pos'],750)
        self.assertEqual([u['hp'] for u in enemies[2:]],[100000,100000])
        with patch.object(b,'_native_damage',wraps=b._native_damage) as damage:
            b._basic_attack(owner,enemies[0])
            self.assertEqual([call.args[2] for call in damage.call_args_list],[1,2,2,2])
            damage.reset_mock()
            b._basic_attack(owner,enemies[0])
            self.assertEqual([call.args[2] for call in damage.call_args_list],[1])

    def test_veigar_growth_and_zed_lock(self):
        b, owner, enemies = self.arena(1027, [(0,200,100000),(0,1250,100000),(0,1550,100000),(1,1700,100000)])
        self.assertTrue(self.cast(b,owner))
        self.assertEqual([u['hp']<100000 for u in enemies],[False,True,True,False])
        self.assertEqual(b.state(owner)['master_evil'], 2)
        self.assertEqual(b._get_damage(owner), 1120)

        b, owner, enemies = self.arena(1132, [(0,1550,100000),(0,1000,100000),(1,1550,100000),(0,1500,100000)])
        enemies[-1]['tpl'][1]=3
        enemies[1]['hp'] = 50000
        b.rng.get_random=lambda bound: 1 if bound==2 else 99
        self.assertTrue(self.cast(b,owner))
        self.assertEqual([u['hp']<100000 for u in enemies],[True,True,False,True])
        self.assertGreater(50000-enemies[1]['hp'], 100000-enemies[0]['hp'])
        self.assertGreater(b.state(enemies[1])['zed_marks'],0)
        self.assertFalse(any(b.state(enemies[i]).get('zed_marks') for i in (0, 2, 3)))
        self.assertIsNone(b._buff(enemies[1],'poison'))

    def test_fiora_crit_and_waltz(self):
        b, owner, enemies = self.arena(1130, [(0,1400,100000),(0,1300,100000),(0,680,100000)])
        for foe in enemies:
            foe['new_4attrs']['tough']=25000
        with patch.object(b,'_final_direct_damage',wraps=b._final_direct_damage) as settle:
            self.assertTrue(self.cast(b,owner))
            self.assertEqual(len(settle.call_args_list),2)
            self.assertEqual([call.args[2] for call in settle.call_args_list],[1,1])
            settle.reset_mock()
            self.assertTrue(self.cast(b,owner))
            self.assertEqual(len(settle.call_args_list),2)
            self.assertTrue(settle.call_args_list[0].args[2]>1 and settle.call_args_list[0].args[3])
            self.assertEqual((settle.call_args_list[1].args[2], bool(settle.call_args_list[1].args[3])), (1, False))
        self.assertGreater(b._buff_value(owner,'shield'),0)
        owner['_buffs'].pop('shield',None)
        before=sum(u['hp'] for u in enemies)
        b.rng.get_random=lambda bound: 0 if bound<100 else 99
        self.assertTrue(self.cast(b,owner,'leader_skill'))
        loss=before-sum(u['hp'] for u in enemies)
        self.assertEqual(b._buff_value(owner,'shield'),int(loss*.5))

    def test_nami_one_charge_per_cast_and_one_bonus_per_hit(self):
        b, owner, enemies = self.arena(1131, [(0,1400,100000),(0,1320,100000),(1,1470,100000)],
                                       [(0,1750,70000),(0,1760,70000),(1,1800,70000)])
        first,target,cross=b.a[1:]
        self.assertTrue(self.cast(b,owner))
        self.assertEqual([u['hp'] for u in b.a[1:]],[70000,74000,70000])
        aura=b.state(target)['six_nami_bless']
        target['speed']=200
        cross['speed']=200
        self.assertEqual((b._get_speed(target),b._get_speed(cross)),(400,200))
        with b.context(target,'active',{'skid':'test'}):
            with patch.object(b,'_injured',wraps=b._injured) as injured:
                for victim in (enemies[0],enemies[0],enemies[1]):
                    b._native_damage(target,victim,1,1)
                # Fixed true damage: full panel (1750) under the global scale, then toughness.
                bonus = [call.args[:2] for call in injured.call_args_list if call.args[2] == 3]
                self.assertEqual(bonus, [(enemies[0], 924), (enemies[0], 924), (enemies[1], 924)])
        self.assertEqual(aura['left'],2)
        with patch.object(b, '_fixed_true_damage', wraps=b._fixed_true_damage) as bonus:
            for remaining in (1, 0):
                b._basic_attack(target, enemies[0])
                self.assertEqual(aura['left'], remaining)
            self.assertEqual(bonus.call_count, 2)
            b._basic_attack(target, enemies[0])
            self.assertEqual(bonus.call_count, 2)
        self.assertAlmostEqual(b._buff_value(enemies[0],'weak'),.66/.34)
        self.assertTrue(self.cast(b,owner,'leader_skill'))
        for ally in b.a:
            bless = b.state(ally)['six_nami_bless']
            self.assertEqual((bless['left'], bless['ratio']), (3, 1.75))
        self.assertEqual((first['hp'], target['hp'], cross['hp']), (72000, 76000, 72000))
        self.assertFalse(any(b._buff(u, 'stun') for u in enemies))
        self.assertEqual([u['pos'] for u in enemies], [1400, 1320, 1470])

    def test_morgana_links_amplify_direct_damage_only_and_expire(self):
        b, owner, enemies = self.arena(1133, [(0,1400,100000),(0,1250,100000),(1,1350,100000)])
        primary,enclosed,cross=enemies
        self.assertTrue(self.cast(b,owner,'leader_skill'))
        self.assertEqual(b._buff_value(owner,'shield'),20000)
        self.assertTrue(b._buff(owner,'purify'))
        b._injured(primary,1000,3,source=owner)
        b._injured(cross,1000,3,source=owner)
        self.assertEqual([primary['hp'],cross['hp']],[98400,99000])
        b._injured(primary,1000,6,source=owner,dot_kind='bleed')
        b._injured(cross,1000,6,source=owner,dot_kind='bleed')
        self.assertEqual(primary['hp']-cross['hp'],-600)
        enclosed['line']=1
        for _ in range(2):
            b.turn_start(owner)
        self.assertEqual(enclosed['hp'],100000)
        b.turn_start(owner)
        self.assertLess(enclosed['hp'],100000)
        self.assertTrue(b._buff(enclosed,'stun'))
        self.assertFalse(b.state(enclosed)['six_morgana_sources'])

    def test_rengar_skill_crit_tahm_grey_and_polar_growth(self):
        from combat_math import crit_chance
        b, owner, enemies = self.arena(1135, [(0,1480,100000)])
        target=enemies[0]
        roll=crit_chance(b._get_crit(owner),b._get_tough(target),b._attack,b._combat_rules)
        self.assertGreater(roll,0)
        with patch.object(b,'_final_direct_damage',wraps=b._final_direct_damage) as settle:
            with b.context(owner,'basic'):
                rng=iter([99,roll])
                b.rng.get_random=lambda limit:next(rng)
                b._native_damage(owner,target,1,1)
            with b.context(owner,'active',owner['skill']):
                rng=iter([99,roll])
                b.rng.get_random=lambda limit:next(rng)
                b._native_damage(owner,target,1,1)
            self.assertEqual(settle.call_args_list[0].args[2],1)
            self.assertGreater(settle.call_args_list[1].args[2],1)

        b, owner, enemies = self.arena(1138, [(0,600,100000)])
        self.assertFalse(self.cast(b,owner,'leader_skill'))
        self.assertIsNone(b._buff(owner,'strong'))
        enemies[0]['pos']=1550
        self.assertTrue(self.cast(b,owner,'leader_skill'))
        self.assertAlmostEqual(b._buff_value(owner,'strong'),1.2)
        b._injured(owner,10000,3,source=enemies[0])
        self.assertEqual(owner['hp'],90000)
        b.turn_start(owner)
        self.assertEqual(owner['hp'],95000)

        b, owner, enemies = self.arena(1202, [(0,1400,100000)])
        owner['new_4attrs']['crit']=1000
        self.assertTrue(self.cast(b,owner))
        self.assertFalse(b._buff(owner,'critup'))
        b.turn_start(owner)
        self.assertEqual(b._get_crit(owner),1100)
        b.turn_start(owner)
        self.assertEqual(b._get_crit(owner),1200)
        self.assertTrue(self.cast(b,owner,'leader_skill'))
        self.assertEqual(b._buff(enemies[0],'stun').round,2)
