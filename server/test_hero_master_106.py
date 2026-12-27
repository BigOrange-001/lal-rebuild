"""Acceptance checks for the six-star roster pass and new battle state."""

from unittest import TestCase
from unittest.mock import patch

from battle_engine import base_unit
from gateway import load_game_config
from manual_ability_sim import SkillCompleteBattle
from panel_balance_106 import PANELS, blend_panel
from prepared_config import SOURCE


class MasterHeroBalanceTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = load_game_config(SOURCE)['cfg']

    def battle(self, number, *, two_enemies=True, quality=6):
        a = base_unit(self.cfg, f'A_{number}_{quality}', 60, 10, team=1, leader=True)
        b = base_unit(self.cfg, 'A_1008_6', 60, 10, team=2, leader=True)
        c = base_unit(self.cfg, 'A_1001_6', 60, 10, team=2)
        a.update(pos=1750, hp=100_000, hp_max=100_000)
        b.update(pos=1500, hp=300_000, hp_max=300_000)
        c.update(pos=1420, hp=300_000, hp_max=300_000)
        return SkillCompleteBattle([a], [b, c] if two_enemies else [b], config=self.cfg)

    def test_panel_roster_contains_non_abandoned_orange_heroes(self):
        applied = self.cfg['panel_balance_106']
        self.assertEqual(len(applied), 133)
        for aid, role in applied.items():
            with self.subTest(aid=aid):
                panel = self.cfg['avatar'][aid]['pl']
                self.assertTrue(aid.endswith('_6'))
                self.assertIn(role, PANELS)
                for i in (0, 2, 4, 6):
                    self.assertAlmostEqual(panel[i+1], panel[i]/24.5)
        for family in ('A_1224', 'A_1997', 'A_1999', 'A_4001'):
            self.assertNotIn(family+'_6', applied)
        self.assertEqual(applied['A_1225_6'], 'juggernaut')
        self.assertEqual(self.cfg['avatar']['A_1225_6']['pl'][9], 700)
        for aid, value in (('A_1005_6',350), ('A_1027_6',750), ('A_1105_6',650)):
            self.assertEqual(self.cfg['avatar'][aid]['pl'][9], value)

    def test_extreme_original_stat_cannot_dominate_role_budget(self):
        panel = blend_panel(PANELS['artillery'], (1, 900000, 1, 1))
        for actual, base in zip(panel, PANELS['artillery'], strict=True):
            self.assertLessEqual(abs(actual/base-1), .106)

    def test_kindred_wolf_uses_its_owner_position_on_each_team(self):
        for team, direction in ((1, -1), (2, 1)):
            with self.subTest(team=team):
                owner = base_unit(self.cfg, 'A_1142_6', 60, 10, team=team, leader=True)
                ally = base_unit(self.cfg, 'A_1001_6', 60, 10, team=team)
                enemy = base_unit(self.cfg, 'A_1008_6', 60, 10, team=3-team, leader=True)
                owner['pos'] = 1500
                ally['pos'] = owner['pos'] + 450 * direction
                enemy['pos'] = owner['pos'] + 1000 * direction
                sides = ([owner, ally], [enemy]) if team == 1 else ([enemy], [owner, ally])
                battle = SkillCompleteBattle(*sides, config=self.cfg)
                owner = (battle.a if team == 1 else battle.b)[0]
                enemy = (battle.b if team == 1 else battle.a)[0]
                wolf, = battle.master_pets(owner, 'wolf')
                self.assertEqual(wolf['pos'], owner['pos'] + 200 * direction)

                enemy['pos'] = owner['pos'] + 300 * direction
                replacement = battle.master_spawn(owner, 'wolf')
                self.assertEqual(replacement['pos'], owner['pos'] + 100 * direction)

    def test_kindred_wolf_respite_and_two_global_round_respawn(self):
        battle = self.battle(1142)
        owner, wolf = battle.a
        self.assertEqual(wolf['aid'], 'A_2021_6')
        self.assertEqual(self.cfg['avatar'][wolf['aid']]['name'], '狼灵')
        self.assertEqual(wolf['hp_max'], 140000)
        battle.state(owner)['master_marks'] = 10
        marked_attack = battle._get_damage(wolf)
        enemy = battle.b[0]
        self.assertTrue(battle._apply_native_skill(owner, battle.b, 'leader_skill'))
        battle._injured(owner, 300000, 2, source=enemy)
        self.assertEqual(owner['hp'], 15000)
        battle._injured(wolf, 300000, 2, source=enemy)
        self.assertEqual(wolf['hp'], 21000)
        battle.turn_start(owner)
        battle.turn_start(owner)
        self.assertGreater(owner['hp'], 15000)
        battle._injured(wolf, 300000, 2, source=enemy)
        self.assertFalse(battle.master_pets(owner, 'wolf'))
        battle.round_index = 1
        battle.turn_start(owner)
        self.assertFalse(battle.master_pets(owner, 'wolf'))
        battle.round_index = 2
        battle.turn_start(owner)
        self.assertEqual(len(battle.master_pets(owner, 'wolf')), 1)

        replacement, = battle.master_pets(owner, 'wolf')
        self.assertEqual(replacement['aid'], wolf['aid'])
        self.assertIs(replacement['_ability_focus'], battle.state(owner)['master_prey'])
        self.assertAlmostEqual(battle._get_damage(replacement), marked_attack, delta=2)
        battle.master_hunt(owner)
        self.assertGreater(battle._get_damage(replacement), marked_attack)

    def test_five_star_kindred_respite_finishes_without_passive(self):
        battle = self.battle(1142, quality=5)
        owner, = battle.a
        self.assertIsNone(owner.get('skillB'))
        self.assertTrue(battle._apply_native_skill(owner, battle.b, 'leader_skill'))
        wolf, = battle.master_pets(owner, 'wolf')
        owner['hp'], wolf['hp'] = 15_000, 21_000
        battle._add_buff(owner, 'silence', 4, source=battle.b[0])

        with patch.object(battle, 'ranged_hit', wraps=battle.ranged_hit) as finisher:
            battle.turn_start(owner)
            self.assertIn('master_respite', battle.state(owner))
            self.assertEqual((owner['hp'], wolf['hp']), (15_000, 21_000))
            finisher.assert_not_called()
            battle.turn_start(owner)
            self.assertNotIn('master_respite', battle.state(owner))
            self.assertGreater(owner['hp'], 15_000)
            self.assertGreater(wolf['hp'], 21_000)
            self.assertFalse(battle._buff(owner, 'silence'))
            self.assertEqual([call.args[1] for call in finisher.call_args_list], battle.b)

        battle._injured(wolf, 300_000, 2, source=battle.b[0])
        battle.round_index = 3
        battle.turn_start(owner)
        self.assertFalse(battle.master_pets(owner, 'wolf'))

    def test_lulu_giant_survives_dispel_and_stacks_additively(self):
        battle = self.battle(1045)
        owner = battle.a[0]
        owner['hp'] = 1
        previous = owner['hp_max']
        self.assertTrue(battle._apply_native_skill(owner, battle.b, 'leader_skill'))
        self.assertGreater(owner['hp_max'], previous)
        owner['hp'] = owner['hp_max']
        raised = owner['hp_max']
        battle._add_buff(owner, 'strong', 2, .5)
        battle._remove_all_good(owner)
        self.assertIsNone(battle._buff(owner, 'strong'))
        self.assertEqual((owner['hp_max'], owner['hp']), (raised, raised))
        state = battle.state(owner)
        self.assertEqual(raised, 130000)
        for _ in range(4):
            battle.turn_start(owner)
        self.assertEqual(owner['hp_max'], raised)
        for expected in (160000, 190000):
            self.assertTrue(battle._apply_native_skill(owner, battle.b, 'leader_skill'))
            self.assertEqual(owner['hp_max'], expected)
        self.assertEqual(state['ranged_giant']['layers'], 3)
        self.assertAlmostEqual(battle.ranged_defense_bonus(owner)[1], 1.30)

    def test_teemo_selects_lowest_ratio_heroes_before_summons(self):
        for number in (1309, 1139):
            with self.subTest(number=number):
                battle = self.battle(number)
                owner = battle.a[0]
                skill = owner['skill']
                heroes = [dict(battle.b[0], hp=hp, pos=1500-hp) for hp in (90, 80, 70, 60)]
                summon = dict(heroes[0], hp=1, summon_owner_token='summoned')
                targets = battle._skill_targets(owner, [summon, *heroes], [0,0,9999,0,3], skill=skill, index=0)
                self.assertEqual([target['hp'] for target in targets], [60, 70, 80])

    def test_karma_dispels_and_stuns_three_lowest_ratio_heroes_across_lanes(self):
        owner = base_unit(self.cfg, 'A_1139_6', 60, 10, team=1)
        enemies = [base_unit(self.cfg, 'A_1002_6', 60, 10, team=2) for _ in range(5)]
        battle = SkillCompleteBattle([owner], enemies, config=self.cfg)
        battle.a[0].update(pos=1800, line=0)
        for i, target in enumerate(battle.b):
            target.update(line=i%3, pos=1750-i*50, hp_max=1000000, hp=(9-2*i)*100000)
            battle._add_buff(target,'strong',3,.2)
            battle._add_buff(target,'bless',3,1)
            battle._add_buff(target,'shield',3,1000000)
        with patch.object(battle, '_roll_attack', return_value=1):
            self.assertTrue(battle._apply_native_skill(battle.a[0], battle.b))
        for i, target in enumerate(battle.b):
            self.assertEqual(bool(battle._buff(target,'strong')), i < 2)
            self.assertEqual(bool(battle._buff(target,'bless')), i < 2)
            self.assertEqual(bool(battle._buff(target,'stun')), i >= 2)
            self.assertGreater(battle._buff_value(target,'shield'), 0)

    def test_karma_passive_requires_weakness_even_at_low_health(self):
        battle = self.battle(1139)
        owner, = battle.a
        enemy = battle.b[0]
        with patch.object(battle, '_apply_native_skill', wraps=battle._apply_native_skill) as cast:
            battle._injured(owner, 50_000, 2, source=enemy)
            self.assertEqual(cast.call_count, 0)
        self.assertLess(owner['hp'], 55_000)

        battle._add_buff(owner, 'sunder', 2, .25, source=enemy)
        self.assertFalse(battle._use_turn_start_passive(owner, battle.b))
        battle._add_buff(owner, 'weak', 2, .25, source=enemy)
        self.assertTrue(battle._use_turn_start_passive(owner, battle.b))
        self.assertIsNotNone(battle._buff(owner, 'shield'))

        row = self.cfg['skill'][owner['skillB']['skid']]
        for field in ('info', 'rankInfoTemplate'):
            self.assertTrue(row[field].startswith('受到弱化效果时触发'))

    def test_clone_pays_out_once_on_expiry_and_replacement(self):
        for removal in ('expiry', 'replacement'):
            with self.subTest(removal=removal):
                battle = self.battle(1005)
                owner = battle.a[0]
                battle.summon(owner, owner['aid'], 1, .55, 1, 'wukong', clone=True)
                clone, = battle.state(owner)['summons_wukong']
                owner.update(hp=1000, _skill_cd=4)
                if removal == 'expiry':
                    battle._buff(clone, 'summon').round = 0
                    battle._settle_turn_buffs(clone)
                else:
                    battle.summon(owner, owner['aid'], 1, .55, 1, 'wukong', clone=True)
                self.assertEqual((clone['hp'], owner['hp'], owner['_skill_cd']), (0, 11000, 3))
                battle.death(clone)
                self.assertEqual((owner['hp'], owner['_skill_cd']), (11000, 3))

    def test_egg_skips_action_until_rebirth(self):
        battle = self.battle(1216)
        owner = battle.a[0]
        owner['hp'] = 0
        self.assertTrue(battle.rework_lethal(owner))
        before = [(e['hp'], e['pos']) for e in battle.b]
        battle._run_unit_turn_base(owner, [battle.a, battle.b], 0)
        self.assertEqual(before, [(e['hp'], e['pos']) for e in battle.b])
        self.assertEqual(battle.state(owner)['serial'], 1)
        self.assertTrue(battle.rework_state(owner)['anivia_egg'])
        battle._run_unit_turn_base(owner, [battle.a, battle.b], 0)
        self.assertNotIn('anivia_egg', battle.rework_state(owner))

    def test_azir_summons_and_refreshes_two_real_sand_soldiers(self):
        battle = self.battle(1124)
        owner = battle.a[0]
        with patch.object(battle, '_roll_attack', return_value=1):
            for _ in range(2):
                self.assertTrue(battle._apply_native_skill(owner, battle.b))
            soldiers = battle.master_pets(owner, 'sand')
            self.assertEqual(len(soldiers), 2)
            self.assertTrue(all(u['ap'] == 0 and u['hp_max'] == 800000 for u in soldiers))
            soldiers[0]['hp'] = 1
            self.assertTrue(battle._apply_native_skill(owner, battle.b))
            self.assertEqual(soldiers[0]['hp'], soldiers[0]['hp_max'])
            self.assertEqual(len(battle.master_pets(owner, 'sand')), 2)
            target = battle.b[0]
            before = target['hp']
            battle._basic_attack(owner, target)
            self.assertLess(target['hp'], before)
            hitdown = battle.state(target)[('master_hitdown', battle.state(owner)['index'])]
            self.assertEqual(hitdown['amount'], 2000)

    def test_fizz_recovery_has_no_round_cap(self):
        battle = self.battle(1052)
        owner, source = battle.a[0], battle.b[0]
        owner.update(hp=50000, _skill_cd=3)
        for _ in range(3):
            battle._emit_mod_event(owner, 'dodge', source, owner)
        self.assertEqual(owner['hp'], 80000)
        self.assertEqual(owner['_skill_cd'], 0)

    def test_ashe_frost_takes_three_hits_and_can_reapply(self):
        battle = self.battle(1002)
        owner, target = battle.a[0], battle.b[0]
        with patch.object(battle, '_roll_attack', return_value=1):
            for _ in range(2):
                for _ in range(3):
                    battle._basic_attack(owner, target)
                self.assertIsNotNone(battle._buff(target, 'stun'))
                battle._remove_buff(target, 'stun')

    def test_jax_shield_duration_and_manual_equipment_variant_copy(self):
        jax_n = self.cfg['skill']['S_985100810_6']
        self.assertIn('{flat:1:2}回合', jax_n['rankInfoTemplate'])
        self.assertIn('最大生命护盾1回合与5000闪避1回合', jax_n['info'])
        ev = self.cfg['system_simple']['equipment_skill_variants_104']
        gp_base = self.cfg['skill']['S_985101110_6']
        gp_eq = self.cfg['skill'][ev['A_1011_6']['S_985101110_6']['E_3004_5']]
        self.assertIn('34.9%攻击力', gp_base['info'])
        self.assertIn('41.6%攻击力', gp_eq['info'])
        self.assertIn('装备·枪火谈判', gp_eq['info'])
        wk_eq = self.cfg['skill'][ev['A_1005_6']['S_985100510_6']['E_1017_6']]
        self.assertIn('107.7%物理伤害', wk_eq['info'])
        self.assertIn('装备·真假猴王', wk_eq['info'])
