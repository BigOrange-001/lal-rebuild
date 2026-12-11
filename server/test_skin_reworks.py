"""Coverage for the rebuilt six-star skins through the native battle dispatcher."""
from unittest import TestCase
from unittest.mock import patch

from battle_engine import base_unit
from bonds_104 import skill_ids
from equipment_bonds_104 import equipped_bonds, skill_id
from gateway import load_game_config
from manual_ability_sim import SkillCompleteBattle
from native_skill_snapshot import _native_skill_snapshot
from prepared_config import SOURCE

TIMINGS = {
    1209: (850, 1, 1), 1211: (1800, 1, 1), 1215: (350, 1, 2), 1210: (420, 1, 1),
    1097: (350, 1, 1), 1216: (850, 1, 1), 1140: (350, 0, 1), 1201: (350, 0, 1),
}


class SkinReworkTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = load_game_config(SOURCE)['cfg']

    def unit(self, number, team, lane=0, pos=1500, *, leader=False, rank=10):
        unit = base_unit(self.cfg, f'A_{number}_6', 60, rank, lane, .5, leader, team)
        unit.update(pos=pos, hp=400_000, hp_max=400_000)
        return unit

    def battle(self, number, team=1):
        pos = (lambda value: value) if team == 1 else (lambda value: 3000-value)
        allies = [self.unit(number, team, pos=pos(1750), leader=True),
                  self.unit(1008, team, pos=pos(2300)), self.unit(1008, team, 1, pos(2100))]
        foes = [self.unit(1008, 3-team, pos=pos(1450)), self.unit(1008, 3-team, pos=pos(1100)),
                self.unit(1008, 3-team, pos=pos(500)), self.unit(1008, 3-team, 1, pos(1200))]
        teams = (allies, foes) if team == 1 else (foes, allies)
        battle = SkillCompleteBattle(*teams, config=self.cfg)
        return (battle, battle.a, battle.b) if team == 1 else (battle, battle.b, battle.a)

    def cast(self, battle, owner, captain=False):
        slot = 'leader_skill' if captain else 'skill'
        key = '_skill_cd_leader' if captain else '_skill_cd'
        owner[key] = -1
        return battle._use_skill_slot(owner, battle.opponents(owner), slot, key)

    def test_rank_growth_and_cooldowns_of_all_eight_cards(self):
        for number, (reach, cooldown, warmup) in TIMINGS.items():
            with self.subTest(number=number):
                panel = self.cfg['avatar'][f'A_{number}_6']['pl']
                self.assertEqual(panel[9], reach)
                for position, expected in ((10, [0, cooldown]), (11, [warmup, 3]), (13, [0, 0])):
                    rank1, rank10 = [_native_skill_snapshot(self.cfg, panel[position], lv) for lv in (1, 10)]
                    self.assertEqual(rank1['pl'][:2], expected)
                    self.assertEqual(rank1['skills'][0][1], f'skin_rework_{number}_{(10, 11, 13).index(position)}')
                    for start, end in zip(rank1['skills'][0][4:], rank10['skills'][0][4:], strict=True):
                        self.assertAlmostEqual(end, start*(2 if position == 10 else 1))

    def test_dispatches_both_active_skills_from_either_side(self):
        for number in TIMINGS:
            for team in (1, 2):
                with self.subTest(number=number, team=team):
                    battle, (owner, *_), _ = self.battle(number, team)
                    with patch.object(battle, '_roll_attack', return_value=1):
                        self.assertTrue(self.cast(battle, owner))
                        self.assertTrue(self.cast(battle, owner, True))

    def test_riven_and_caitlyn_bond_variants_and_equipment_preserve_new_kit(self):
        cases = [(1210, 'b083', 'E_1003_6', 5), (1211, 'b088', 'E_5016_6', 4)]
        for number, bond, item, component in cases:
            with self.subTest(number=number):
                aid = f'A_{number}_6'
                binding = skill_ids(self.cfg, aid, [{'id': bond}])
                sid = binding['skill']
                self.assertTrue(self.cfg['skill'][sid]['skinReworkBond'])
                equipped = skill_id(self.cfg, aid, sid, equipped_bonds(self.cfg, aid, [item]))
                self.assertNotEqual(sid, equipped)
                row = self.cfg['skill'][equipped]
                self.assertEqual(row['skill'][0][:2], ['manual_ability', f'skin_rework_{number}_0'])
                self.assertGreater(row['skill'][0][component], self.cfg['skill'][sid]['skill'][0][component])

    def test_khazix_equipment_buffs_both_updated_slots(self):
        aid = 'A_1097_6'
        panel = self.cfg['avatar'][aid]['pl']
        for slot, gear, positions in ((10, 'E_1016_6', (4, 5)), (11, 'E_4022_6', (4,))):
            base = panel[slot]
            perks = equipped_bonds(self.cfg, aid, [gear])
            variant = skill_id(self.cfg, aid, base, perks)
            self.assertNotEqual(variant, base)
            start, modified = [self.cfg['skill'][sid]['skill'][0] for sid in (base, variant)]
            for index in positions:
                self.assertAlmostEqual(modified[index], start[index]*(1+perks[0]['strength']))

    def test_teemo_blind_is_consumed_and_counter_is_limited_globally(self):
        battle, (owner, ally, _), (target, *_) = self.battle(1209)
        target['ap'] += 5000
        with patch.object(battle, '_roll_attack', return_value=1):
            self.assertTrue(self.cast(battle, owner))
        self.assertEqual(len(target['_manual_dots']), 3)
        with battle.context(target, 'basic'):
            self.assertEqual(battle._roll_attack(target, ally, guaranteed_hit=True), 0)
        self.assertNotIn('skin_rework_blind', battle.state(target))
        self.assertEqual(battle.state(owner)['skin_teemo_counter'][1], 1)
        for _ in range(4):
            battle._emit_mod_event(ally, 'dodge', target, ally)
        self.assertEqual(battle.state(owner)['skin_teemo_counter'][1], 3)
        battle.round_index += 1
        battle._emit_mod_event(ally, 'dodge', target, ally)
        self.assertEqual(battle.state(owner)['skin_teemo_counter'][1], 1)

    def test_ally_movement_charges_teemos_next_basic_attack(self):
        battle, (teemo, ally, _), (target, *_) = self.battle(1209)
        battle._check_move(ally, False, 350)
        self.assertEqual(battle.rework_state(teemo)['teemo_darts'], 1)
        self.assertNotIn('teemo_darts', battle.rework_state(ally))
        with patch.object(battle, '_roll_attack', return_value=1):
            battle._basic_attack(teemo, target)
        self.assertNotIn('teemo_darts', battle.rework_state(teemo))

    def test_caitlyn_receives_reward_for_cross_lane_death_and_shortens_cooldown(self):
        battle, (owner, _, remote_ally), (*_, target) = self.battle(1211)
        remote_ally['hp'] //= 2
        target['hp'] //= 2
        before = remote_ally['hp']
        battle.rework_mark(owner, target)
        self.assertLess(battle._defense_against(remote_ally, target, 1), battle._get_de_ph(target))
        with patch.object(battle, '_roll_attack', return_value=1):
            self.assertTrue(self.cast(battle, owner, True))
        self.assertEqual(owner['_skill_cd_leader'], 3)
        battle._injured(target, target['hp_max']*2, 3, source=remote_ally)
        self.assertGreater(remote_ally['hp'], before)
        self.assertEqual(owner['_skill_cd_leader'], 2)

    def test_lee_bottom_line_bypasses_shield_bless_and_death_events(self):
        for side, home in ((1, 0), (2, 3000)):
            with self.subTest(side=side):
                battle, (owner, *_), (target, *_) = self.battle(1215, side)
                for enemy in battle.opponents(owner):
                    if enemy['line'] == target['line']:
                        enemy['pos'] = home
                battle._add_buff(target, 'bless', 2)
                battle._add_buff(target, 'shield', 2, 1_000_000)
                with patch.object(battle, '_emit_mod_event', wraps=battle._emit_mod_event) as events:
                    with patch.object(battle, '_roll_attack', return_value=1):
                        self.assertTrue(self.cast(battle, owner, True))
                self.assertEqual(target['hp'], 0)
                self.assertTrue(battle._buff(target, 'bless'))
                self.assertTrue(battle._buff_value(target, 'shield'))
                forbidden = {'death', 'kill', 'hit', 'damage_taken'}
                self.assertFalse(any(call.args[1] in forbidden for call in events.call_args_list))

    def test_riven_shield_refresh_and_cast_store_two_strikes(self):
        battle, (owner, ally, _), _ = self.battle(1210)
        with patch.object(battle, '_roll_attack', return_value=1):
            self.assertTrue(self.cast(battle, owner))
        self.assertEqual(battle.rework_state(owner)['riven_basic'], 2)
        self.assertEqual(battle.rework_crit_damage(ally), 1.18)
        battle._remove_buff(owner, 'shield')
        self.assertEqual(battle.rework_crit_damage(ally), 1)

    def test_khazix_isolation_checks_live_heroes_in_the_same_lane(self):
        battle, (owner, *_), (front, rear, _, remote) = self.battle(1097)
        self.assertFalse(battle.rework_isolated(owner, front))
        self.assertTrue(battle.rework_isolated(owner, remote))
        rear['hp'] = 0
        self.assertTrue(battle.rework_isolated(owner, front))
        battle.rework_state(owner)['evolutions'].add(2)
        with patch.object(battle, '_roll_attack', return_value=1):
            self.assertTrue(self.cast(battle, owner, True))
        self.assertEqual(owner['line'], remote['line'])

    def test_khazix_takedown_reward_requires_dodge_or_tenacity_evolution(self):
        for evolved in (False, True):
            with self.subTest(evolved=evolved):
                battle, (kha, ally, _), (target, *_) = self.battle(1097)
                battle.rework_state(kha)['evolutions'] = {0, 2} if evolved else {0}
                kha['hp'] //= 2
                before = kha['hp']
                kha['_skill_cd'] = 1
                battle._injured(target, 1000, 3, source=kha)
                battle._injured(target, target['hp_max']*2, 3, source=ally)
                self.assertEqual(kha['_skill_cd'], -1 if evolved else 1)
                if evolved:
                    self.assertGreater(kha['hp'], before)
                else:
                    self.assertEqual(kha['hp'], before)

    def test_anivia_cross_lane_assist_cap_and_one_skipped_egg_action(self):
        battle, (owner, _, ally), (*_, target) = self.battle(1216)
        battle._add_buff(target, 'stun', 2)
        with patch.object(battle, '_roll_attack', return_value=1):
            for _ in range(5):
                battle._emit_mod_event(ally, 'hit', ally, target)
        self.assertEqual(battle.state(owner)['skin_anivia_follow'][1], 4)
        battle._add_buff(target, 'shield', 2, 5000)
        battle._add_buff(target, 'strong', 2, .50)
        battle.rework_dispel(target, 2)
        self.assertEqual(battle._buff_value(target, 'shield'), 5000)
        self.assertIsNone(battle._buff(target, 'strong'))
        owner['hp'] = 0
        self.assertTrue(battle.rework_lethal(owner))
        self.assertEqual(owner['hp'], 180_000)
        self.assertTrue(battle.rework_turn(owner))
        self.assertFalse(battle.rework_turn(owner))
        self.assertEqual(owner['hp'], 240_000)
        self.assertFalse(battle.rework_state(owner).get('anivia_egg'))
        self.assertEqual(owner['_skill_cd'], -1)

    def test_ekko_two_independent_targets_and_one_retreat_per_action(self):
        battle, (owner, *_), (front, back, far, _) = self.battle(1140)
        with patch.object(battle, '_roll_attack', return_value=1):
            self.assertTrue(self.cast(battle, owner))
            self.assertTrue(self.cast(battle, owner))
        key = ('skin_ekko', owner['_owner_token'])
        self.assertEqual([battle.rework_state(u).get(key, 0) for u in (front,back,far)], [1,1,0])
        self.assertEqual(owner['pos'], 2100)
        self.assertEqual(battle.rework_state(owner)['ekko_bursts'], 2)

    def test_garen_guard_transfer_and_next_action_cleanse(self):
        battle, (owner, ally, _), (attacker, *_) = self.battle(1201)
        battle._emit_mod_event(owner, 'turn_end', owner, owner)
        with battle.context(attacker, 'active'):
            battle._injured(ally, 1000, 3, source=attacker, ignore_toughness=True)
        self.assertEqual(ally['hp'], 400_000-510)
        self.assertEqual(owner['hp'], 400_000-170)
        self.assertTrue(battle._buff_value(ally, 'shield'))
        self.assertEqual(battle.rework_state(owner)['garen_charge'], 1)
        battle.rework_turn(owner)
        with patch.object(battle, '_roll_attack', return_value=1):
            self.assertTrue(self.cast(battle, owner, True))
        self.assertEqual(battle._purify_layers(ally), 1)
