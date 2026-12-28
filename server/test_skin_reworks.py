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

    def test_riven_and_caitlyn_stat_bonds_and_equipment_preserve_new_kit(self):
        cases = [(1210, 'b083', 'E_1003_6', 5), (1211, 'b088', 'E_5016_6', 4)]
        for number, bond, item, component in cases:
            with self.subTest(number=number):
                aid = f'A_{number}_6'
                binding = skill_ids(self.cfg, aid, [{'id': bond}])
                self.assertEqual(binding, {})
                sid = self.cfg['avatar'][aid]['pl'][10]
                self.assertNotIn('skinReworkBond', self.cfg['skill'][sid])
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

    def test_ekko_cannot_rewind_to_a_won_lane(self):
        for team in (1, 2):
            battle, (owner, *_), (front, _, _, remote) = self.battle(1140, team)
            remote['hp'] = 0
            battle.rework_state(owner)['ekko_previous'] = (1, remote['pos'], 0)
            before = front['hp']
            with patch.object(battle, '_roll_attack', return_value=1):
                self.assertTrue(self.cast(battle, owner, captain=True))
            self.assertEqual(owner['line'], 0)
            self.assertLess(front['hp'], before)

    def test_ekko_two_independent_targets_and_one_retreat_per_action(self):
        battle, (owner, *_), (front, back, far, _) = self.battle(1140)
        with patch.object(battle, '_roll_attack', return_value=1):
            self.assertTrue(self.cast(battle, owner))
            self.assertTrue(self.cast(battle, owner))
        key = ('skin_ekko', owner['_owner_token'])
        self.assertEqual([battle.rework_state(u).get(key, 0) for u in (front,back,far)], [1,1,0])
        self.assertEqual(owner['pos'], 2100)
        self.assertEqual(battle.rework_state(owner)['ekko_bursts'], 2)

    def test_garen_opens_on_highest_attack_and_rebinds_on_death(self):
        units = [self.unit(i, 1) for i in [1201, 1008, 1008, 1008]]
        units[2]['ap'] += 5000
        units[3].update(line=1, ap=50000)
        battle = SkillCompleteBattle(units, [self.unit(1008, 2)], config=self.cfg)
        knight, reserve, carry, remote = battle.a
        state = battle.rework_state(knight)
        self.assertIs(state['garen_guard'], carry)
        reserve['ap'] += 10000
        battle._emit_mod_event(knight, 'turn_end', knight, knight)
        self.assertIs(state['garen_guard'], carry)
        battle._injured(carry, 1000, 3, source=battle.b[0], ignore_toughness=True)
        carry['hp'] = 1
        battle._injured(carry, 1000, 3, source=battle.b[0], ignore_toughness=True)
        self.assertIs(state['garen_guard'], reserve)
        self.assertEqual(state['garen_charge'], 2)
        self.assertFalse(knight.get('leader'))
        battle._injured(reserve, 1000, 3, source=battle.b[0], ignore_toughness=True)
        self.assertEqual(reserve['hp'], 399700)
        self.assertEqual(remote['hp'], 400000)

    def test_garen_splits_direct_hits_before_shields(self):
        battle, (knight, ally, _), (enemy, *_) = self.battle(1201)
        battle.ranged_shield(knight, knight, 400)
        battle.ranged_shield(knight, ally, 100)
        for i in range(6):
            battle._injured(ally, 1000, 3, source=enemy, ignore_toughness=True)
            self.assertEqual(ally['hp'], 400100-300*(i+1))
        self.assertEqual(knight['hp_max'], 560000)
        self.assertEqual(knight['hp_max']-knight['hp'], sum([700,658,616,574,532,490])-400)
        self.assertEqual(battle.rework_state(knight)['garen_charge'], 5)
        knight['hp'] = 300000
        battle.ranged_heal(ally, knight, 1000)
        self.assertEqual(knight['hp'], 301250)
        battle.ranged_shield(ally, knight, 1000)
        self.assertEqual(battle._buff_value(knight, 'shield'), 1250)

    def test_garen_excludes_periodic_and_indirect_damage_even_with_an_enemy_source(self):
        battle, (knight, carry, _), (enemy, *_) = self.battle(1201)
        for kind in ('burn', 'poison'):
            battle._add_buff(carry, kind, 1, 1000, source=enemy)
            before = carry['hp']
            battle._tick_buffs(carry)
            self.assertLess(carry['hp'], before)
        battle._add_manual_skill_dot(carry, 'bleed', 'bleed', 1000, 0, 1, enemy, 1, False)
        battle._tick_buffs(carry)
        for damage_type, source, extras in (
                (6, enemy, {'dot_kind': 'phantasm'}), (3, enemy, {'dot_kind': 'burn'}),
                (3, enemy, {'derived': True}), (8, enemy, {}), (3, None, {}), (3, carry, {})):
            before = carry['hp']
            battle._injured(carry, 1000, damage_type, source=source, ignore_toughness=True, **extras)
            self.assertLess(carry['hp'], before)
        self.assertEqual((knight['hp'], knight['hp_max']), (400000, 400000))
        self.assertEqual(battle.rework_state(knight).get('garen_charge', 0), 0)
        for damage_type in (1, 2, 3):
            before = carry['hp']
            battle._injured(carry, 1000, damage_type, source=enemy, ignore_toughness=True)
            self.assertEqual(before - carry['hp'], 300)
        self.assertEqual(battle.rework_state(knight)['garen_charge'], 3)

    def test_garen_vows_are_exclusive_on_opening_and_rebinding(self):
        units = [self.unit(n, 1) for n in (1201, 1201, 1008, 1008, 1008)]
        for unit, attack in zip(units, (2000, 1000, 9000, 8000, 7000)):
            unit['ap'] = attack
        battle = SkillCompleteBattle(units, [self.unit(1008, 2)], config=self.cfg)
        first, second, carry, other, reserve = battle.a
        enemy = battle.b[0]
        self.assertIs(battle.garen_partner(first), carry)
        self.assertIs(battle.garen_partner(second), other)
        battle.garen_shields(second, .1)
        self.assertEqual(battle._buff_value(carry, 'shield'), 0)
        self.assertEqual(battle._buff_value(other, 'shield'), 40000)
        battle._add_buff(first, 'stun', 1)
        battle._injured(carry, 1000, 3, source=enemy, ignore_toughness=True)
        self.assertEqual(carry['hp'], 399000)
        carry['hp'] = 1
        battle._injured(carry, 1000, 3, source=enemy, ignore_toughness=True)
        self.assertIs(battle.rework_state(first)['garen_guard'], reserve)
        self.assertIs(battle.garen_partner(second), other)

    def test_garen_chain_stops_after_one_transfer(self):
        units = [self.unit(n, 1) for n in (1201, 1201, 1008)]
        units[-1]['ap'] = 50000
        battle = SkillCompleteBattle(units, [self.unit(1008, 2)], config=self.cfg)
        first, second, carry = battle.a
        enemy = battle.b[0]
        self.assertIs(battle.garen_partner(first), carry)
        self.assertIs(battle.garen_partner(second), first)
        battle._injured(carry, 1000, 3, source=enemy, ignore_toughness=True)
        self.assertEqual([u['hp_max'] - u['hp'] for u in battle.a], [700, 0, 300])
        battle.control(enemy, carry, 'silence', 1)
        self.assertTrue(battle._buff(first, 'silence'))
        self.assertIsNone(battle._buff(second, 'silence'))
        self.assertEqual(battle.rework_state(second).get('garen_charge', 0), 0)
        carry['hp'] = 1
        battle._injured(carry, 1000, 3, source=enemy, ignore_toughness=True)
        self.assertIs(battle.garen_partner(first), second)
        self.assertIs(battle.garen_partner(second), first)

    def test_garen_redirects_control_until_stunned_and_resumes_after_cleanse(self):
        battle, (knight, ally, _), (enemy, caster, *_) = self.battle(1201)
        battle.control(enemy, ally, 'silence', 2)
        self.assertIsNone(battle._buff(ally, 'silence'))
        self.assertTrue(battle._buff(knight, 'silence'))
        battle.control(enemy, ally, 'root', 1)
        self.assertIn('root', battle.state(knight))
        self.assertNotIn('root', battle.state(ally))
        battle._add_buff(ally, 'stun', 1, source=caster)
        self.assertTrue(battle._buff(knight, 'stun'))
        self.assertEqual(battle.rework_state(knight)['garen_charge'], 5)
        self.assertIs(battle.garen_verdict_target(knight, battle.b)[0], caster)
        battle.control(caster, ally, 'silence', 1)
        self.assertTrue(battle._buff(ally, 'silence'))
        battle._injured(ally, 1000, 3, source=enemy, ignore_toughness=True)
        self.assertEqual(ally['hp'], 399000)
        battle.add_purify_charges(knight, 3)
        self.assertIsNone(battle._buff(knight, 'stun'))
        battle._injured(ally, 1000, 3, source=enemy, ignore_toughness=True)
        self.assertEqual(ally['hp'], 398700)

    def test_garen_leaves_displacement_on_the_carry_but_redirects_blind(self):
        battle, (knight, ally, _), (enemy, *_) = self.battle(1201)
        old = knight['pos'], ally['pos']
        with battle.context(enemy, 'active'), patch.object(battle, '_roll_attack', return_value=1) as roll:
            battle._check_move(ally, False, 100, forced=True)
            roll.assert_not_called()
            battle.rework_blind(enemy, ally)
            roll.assert_called_once_with(enemy, knight, no_crit=True)
        self.assertEqual((knight['pos'], ally['pos']), (old[0], old[1]+100))
        self.assertIn('skin_rework_blind', battle.state(knight))
        self.assertNotIn('skin_rework_blind', battle.state(ally))
        self.assertEqual(battle.rework_state(knight)['garen_charge'], 2)
        with battle.context(enemy, 'active'):
            battle._reline(ally, 2, forced=True)
        self.assertEqual((knight['line'], ally['line']), (0, 2))
        self.assertEqual(battle.rework_state(knight)['garen_charge'], 2)

    def test_garen_native_control_rolls_once_against_the_actual_recipient(self):
        for kind in ('silence', 'stun'):
            for evaded, stunned in ((True, False), (False, False), (True, True)):
                with self.subTest(kind=kind, evaded=evaded, stunned=stunned):
                    battle, (knight, carry, _), (enemy, *_) = self.battle(1201)
                    if stunned:
                        battle._add_buff(knight, 'stun', 1)
                    elif evaded:
                        battle.add_purify_charges(knight, 1)
                    carry['_dj_dodge'] = True
                    with patch.object(battle, '_skill_targets', return_value=[carry]), \
                            patch.object(battle, '_roll_attack', return_value=int(not evaded)) as roll:
                        getattr(battle, '_act_' + kind)(enemy, [carry], [enemy], {}, [kind, 0, 0, 2], 0, {'targets': {}})
                    roll.assert_called_once_with(enemy, carry if stunned else knight, no_crit=True)
                    self.assertIsNone(battle._buff(carry, kind))
                    self.assertEqual(bool(battle._buff(knight, kind)), not evaded or (stunned and kind == 'stun'))
                    self.assertEqual(battle.rework_state(knight).get('garen_charge', 0), 0 if evaded else 2)
                    if evaded:
                        self.assertNotIn('villain', battle.rework_state(knight))
                        self.assertEqual(battle._purify_layers(knight), int(not stunned))

    def test_garen_sweep_all_in_400_only_silences_front_and_shields_pair(self):
        for side in (1, 2):
            battle, (knight, ally, remote), enemies = self.battle(1201, side)
            front, second, third, outside = enemies
            third['pos'] = front['pos'] + (-400 if side == 1 else 400)
            outside.update(line=0, pos=front['pos'] + (-401 if side == 1 else 401))
            battle.garen_will(knight, 5)
            with patch.object(battle, '_roll_attack', return_value=1):
                self.assertTrue(self.cast(battle, knight))
            self.assertEqual([u['hp'] < 400000 for u in enemies], [True, True, True, False])
            self.assertEqual([bool(battle._buff(u,'silence')) for u in enemies], [True, False, False, False])
            self.assertEqual([battle._buff_value(u,'shield') for u in (knight,ally,remote)], [140000,112000,0])

    def test_garen_verdict_hero_priority_mark_expiry_and_no_reward_on_survival(self):
        battle, (knight, ally, _), (front, low, marked, _) = self.battle(1201)
        front.update(hp=100000, hp_max=1000000)
        low.update(hp=80000, hp_max=100000)
        self.assertIs(battle.garen_verdict_target(knight, battle.b)[0], low)
        battle.control(marked, ally, 'silence', 1)
        battle.garen_will(knight, 3)
        with patch.object(battle, 'rework_hit', return_value=True) as strike:
            self.assertTrue(self.cast(battle, knight, True))
            self.assertIs(strike.call_args.args[1], marked)
            self.assertAlmostEqual(strike.call_args.args[2], 14.3)
            self.assertEqual(strike.call_args.args[3], 3)
        self.assertEqual(battle._purify_layers(knight), 0)
        self.assertTrue(battle._buff(knight, 'silence'))
        self.assertFalse(battle._buff(ally, 'shield'))
        battle.state(knight)['serial'] += 4
        self.assertIs(battle.garen_verdict_target(knight, battle.b)[0], low)

    def test_garen_verdict_kill_keeps_will_and_cooldown(self):
        battle, (knight, ally, remote), (enemy, *others) = self.battle(1201)
        battle.garen_will(knight, 5)
        knight['hp'] = 200000
        enemy['hp'] = 1
        with patch.object(battle, '_roll_attack', return_value=1):
            self.assertTrue(self.cast(battle, knight, True))
        self.assertLessEqual(enemy['hp'], 0)
        self.assertTrue(all(u['hp'] == 400000 for u in others))
        self.assertEqual(battle.rework_state(knight)['garen_charge'], 5)
        self.assertEqual(knight['_skill_cd_leader'], 3)
        self.assertEqual(knight['hp'], 445000)
        self.assertEqual([battle._purify_layers(u) for u in (knight,ally,remote)], [1,0,0])
        self.assertEqual([battle._buff_value(u,'shield') for u in (knight,ally,remote)], [175000,140000,0])

    def test_garen_rank_tooltips_and_shield_affinity_share_the_live_coefficients(self):
        aid = 'A_1201_6'
        panel = self.cfg['avatar'][aid]['pl']
        skills = self.cfg['skill']
        self.assertEqual([skills[panel[i]]['name'] for i in (10,11,13)],
                         ['金狮突击', '黄金裁决', '骑士之誓'])
        self.assertEqual(set(self.cfg['avatar'][aid]['tipTerms105']), {'黄金意志', '大反派', '誓约友军'})
        self.assertIn('大反派', dict(skills[panel[11]]['tipNotes105']))
        self.assertIn('黄金意志', dict(skills[panel[13]]['tipNotes105']))
        self.assertIn('直接伤害', skills[panel[13]]['info'])
        self.assertIn('未被其他盖伦守护', skills[panel[13]]['info'])
        normal = panel[10]
        base = _native_skill_snapshot(self.cfg, normal, 10)['skills'][0]
        for index, rate in enumerate([2., .10, .02], 4):
            self.assertAlmostEqual(base[index], rate)
            self.assertIn('{rank:0:' + str(index) + '}', skills[normal]['rankInfoTemplate'])
        perks = equipped_bonds(self.cfg, aid, ['E_3001_5'])
        equipped = skill_id(self.cfg, aid, normal, perks)
        modified = _native_skill_snapshot(self.cfg, equipped, 10)['skills'][0]
        self.assertEqual(modified[4], base[4])
        for index in (5, 6):
            self.assertAlmostEqual(modified[index], base[index]*(1+perks[0]['strength']))

    def test_garen_mutual_vows_never_return_the_same_hit(self):
        battle = SkillCompleteBattle([self.unit(1201, 1), self.unit(1201, 1)],
                                     [self.unit(1008, 2)], config=self.cfg)
        first, second = battle.a
        enemy = battle.b[0]
        battle._injured(first, 1000, 3, source=enemy, ignore_toughness=True)
        self.assertEqual([u['hp_max']-u['hp'] for u in battle.a], [300,700])
        battle.control(enemy, first, 'silence', 1)
        self.assertIsNone(battle._buff(first, 'silence'))
        self.assertTrue(battle._buff(second, 'silence'))
        self.assertEqual(battle.rework_state(second)['garen_charge'], 3)
