import unittest
from pathlib import Path
from unittest.mock import patch

from battle_engine import base_unit
from gateway import load_game_config
from manual_ability_sim import SkillCompleteBattle
from rune_wars_volibear import AID, CAPTAIN, NORMAL, PASSIVE, SKILLS, builtin_asset
from rune_wars_volibear_battle import attack_bonus, scale_factor, surge_stacks, ult_active


class RuneWarsVolibearTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1]
        cls.cfg = load_game_config(root / 'config/reconstruction/full-config.json')['cfg']

    def battle(self, rank=1, allies=None, foes=None):
        if allies is None:
            allies = [base_unit(self.cfg, AID, 60, rank, 0, .5, True, 1)]
        if foes is None:
            foes = [base_unit(self.cfg, 'A_1001_5', 60, 1, 0, .5, False, 2)]
        return SkillCompleteBattle(allies, foes, config=self.cfg, trace_abilities=True)

    def test_registration_panel_skills_media_and_pools(self):
        cfg = self.cfg
        hero = cfg['avatar'][AID]
        self.assertEqual(hero['name'], '符文战熊沃利贝尔')
        self.assertEqual(hero['role'], '坦克')
        self.assertFalse(hero['ranged_skill'])
        self.assertEqual(hero['tl'][:3], [3, 1, 1])
        self.assertEqual(hero['pl'][0:10], [27200, round(27200 / 24.5, 9), 1880, round(1880 / 24.5, 9),
                                           1800, round(1800 / 24.5, 9), 1800, round(1800 / 24.5, 9), 265, 350])
        self.assertEqual(hero['pl'][10:14], [NORMAL, CAPTAIN, 'E_008', PASSIVE])
        self.assertEqual(cfg['skill'][NORMAL]['pl'][:2], [0, 1])
        self.assertEqual(cfg['skill'][CAPTAIN]['pl'][:2], [1, 4])
        self.assertEqual(cfg['skill'][PASSIVE]['pl'][:2], [0, 0])

        terms = hero['tipTerms105']
        self.assertEqual(set(terms), {'雷涌', '创伤', '禁盾'})
        for sid in SKILLS:
            row = cfg['skill'][sid]
            keywords = {term for term in terms if term in row['info']}
            self.assertEqual({name for name, note in row['tipNotes105'] if note}, keywords)
            for forbidden in ('不干什么', '未进入', '仅对单人', '仅作用于自身'):
                self.assertNotIn(forbidden, row['info'])

        # Rank 1 -> Rank 10 strictly doubles slam scaling.
        for rank, expected in (
            (1, (1.00, 1.20, 0.40, 0.12)),
            (10, (2.00, 2.40, 0.80, 0.24)),
        ):
            unit = base_unit(cfg, AID, 60, rank, 0, .5, True, 1)
            action = unit['skill']['skills'][0]
            self.assertAlmostEqual(action[4], expected[0])
            self.assertAlmostEqual(action[10], expected[1])
            self.assertAlmostEqual(action[11], expected[2])
            self.assertAlmostEqual(action[12], expected[3])

        self.assertIn(AID, cfg['system_simple']['skin_hero_ids'])
        self.assertIn(AID, cfg['system_simple']['roguelite_abyss']['enemy_skin_orange'])
        self.assertNotIn(AID, cfg['system_simple'].get('skin_acquisition_blocked_heroes', []))
        for pool in ('advanced', 'vip'):
            cards = cfg['summon_calibration']['pools'][pool]['qualities']['orange']['cards']
            self.assertEqual(sum(card['id'] == AID and card['weight'] > 0 for card in cards), 1)
        assets = [row for row in cfg['mod_runtime']['assets'] if row['packageId'] == 'builtin.runeguard_volibear' or row['packageId'] == 'builtin.rune-wars-volibear']
        self.assertEqual({row['alias'] for row in assets}, {hero['res'], hero['res'] + '_icon0000'})
        for row in assets:
            data, mime = builtin_asset(cfg, row['contentDigest'], row['path'])
            self.assertEqual((len(data), mime), (row['bytes'], 'image/png'))

    def test_opening_shield_dual_resist_and_attack_conversion(self):
        voli_tpl = base_unit(self.cfg, AID, 60, 10, 0, .5, True, 1)
        voli_tpl.update(hp=92702, hp_max=92702, ap=6407, de_ph=6135, de_ma=6135, pos=1500)
        b = self.battle(rank=10, allies=[voli_tpl])
        voli, = b.a

        # Opening shield triggers +50% dual-resist -> 9202 / 9202, +45% dual-resist sum -> +8281 ATK.
        self.assertGreater(b._buff_value(voli, 'shield'), 0)
        self.assertEqual(b._get_de_ph(voli), int(6135 * 1.5))
        self.assertEqual(b._get_de_ma(voli), int(6135 * 1.5))
        self.assertEqual(attack_bonus(b, voli), int((b._get_de_ph(voli) + b._get_de_ma(voli)) * 0.45))
        self.assertAlmostEqual(scale_factor(b, voli), 1.08)

    def test_slam_chase_stun_wound_burst_and_chain_growth(self):
        # 5 enemies spaced 300 units apart so early chain only hits nearest and 4-stack chain hits all 5.
        voli_tpl = base_unit(self.cfg, AID, 60, 10, 0, .5, True, 1)
        voli_tpl.update(hp=92702, hp_max=92702, ap=6407, de_ph=6135, de_ma=6135, pos=1800)
        foe_tpls = [base_unit(self.cfg, 'A_1112_6', 60, 10, 0, .5, False, 2) for _ in range(5)]
        for idx, (foe_tpl, p) in enumerate(zip(foe_tpls, (1200, 950, 650, 350, 50))):
            foe_tpl.update(hp=100686, hp_max=100686, de_ph=4800, de_ma=5125, pos=p)
        b = self.battle(rank=10, allies=[voli_tpl], foes=foe_tpls)
        voli, = b.a
        f1, f2, f3, f4, f5 = b.b

        # Root must NOT prevent slam pursuit dash.
        b._add_buff(voli, 'root', 2)
        with patch.object(b, '_roll_attack', return_value=1):
            self.assertTrue(b._apply_native_skill(voli, b.b, 'skill'))
        # Dashed 1800 -> 1325 (chase = 475 >= 450 -> 2-turn stun and +40% chase bonus).
        self.assertEqual(voli['pos'], 1325)
        stun = b._buff(f1, 'stun')
        self.assertIsNotNone(stun)
        self.assertEqual(stun.round, 2)
        # Stack 0 before cast -> initial short chain hits primary f1 + 1 neighbor f2 (within 300), not f3..f5.
        self.assertLess(f2['hp'], 100686)
        self.assertEqual(f3['hp'], 100686)
        self.assertEqual(surge_stacks(voli), 1)

        # Heal f1 back to full, then execute 2nd bite on wounded f1 -> >50% tank HP burst!
        f1['hp'] = f1['hp_max']
        voli['pos'] = 1800  # reset distance to test 500+ chase 2nd bite as well
        b._skill_cd = {}
        with patch.object(b, '_roll_attack', return_value=1):
            self.assertTrue(b._apply_native_skill(voli, b.b, 'skill'))
        dealt = f1['hp_max'] - f1['hp']
        self.assertGreater(dealt, f1['hp_max'] * 0.5)
        self.assertEqual(surge_stacks(voli), 2)

        # At 4 stacks, chain covers the entire lane (hits even f5 at pos 50).
        voli['_voli_surge'] = 4
        f5['hp'] = f5['hp_max']
        b._skill_cd = {}
        with patch.object(b, '_roll_attack', return_value=1):
            self.assertTrue(b._apply_native_skill(voli, b.b, 'skill'))
        self.assertLess(f5['hp'], f5['hp_max'])
        self.assertEqual(surge_stacks(voli), 4)

    def test_normal_turn_preserves_bite_chase_and_moves_when_on_cooldown(self):
        for cooldown in (0, 9):
            with self.subTest(cooldown=cooldown):
                b = self.battle()
                owner, target = b.a[0], b.b[0]
                owner.update(pos=1800, leader=False, _skill_cd=cooldown)
                target.update(pos=1200, hp=1000000, hp_max=1000000)
                with patch.object(b, '_roll_attack', return_value=1):
                    b._run_unit_turn_base(owner, (b.a, b.b), 0)
                casts = [e for e in b.ability_events if e['kind'] == 'voli_slam']
                if cooldown:
                    self.assertEqual(casts, [])
                    self.assertEqual(owner['pos'], 1800 - b._get_speed(owner))
                else:
                    self.assertEqual([(e['chase'], e['stun']) for e in casts], [(475, 2)])

    def test_chain_always_connects_but_only_attack_component_can_crit(self):
        from rune_wars_volibear_battle import trigger_lightning_chain
        b = self.battle()
        owner, target = b.a[0], b.b[0]
        target.update(hp=1000000, hp_max=1000000, _dj_dodge=True)
        with b.context(owner, 'passive'), patch('battle_engine.roll_percent', return_value=True), \
                patch.object(b, '_final_direct_damage', wraps=b._final_direct_damage) as finalize:
            self.assertEqual(trigger_lightning_chain(b, owner, target), 1)
        crits = [call.args[2] for call in finalize.call_args_list]
        self.assertEqual(len(crits), 2)
        self.assertGreater(crits[0], 1)
        self.assertEqual(crits[1], 1)
        self.assertTrue(target['_dj_dodge'])

    def test_prohibition_preserves_existing_independent_shields_until_expiry(self):
        from laughing_batman import HERO
        from laughing_batman_battle import shield_at_turn_start
        from rune_wars_volibear_battle import apply_no_shield
        enemy = base_unit(self.cfg, HERO, 60, 1, 0, .5, False, 2)
        b = self.battle(foes=[enemy])
        target = b.b[0]
        shield_at_turn_start(b, target)
        original = target['_buffs']['laughing_batman_shield']
        original.value = 17
        b.six_next_stack_shield(target, 'nextDianaShield', 40)
        existing = target['_buffs']['nextDianaShield']
        before = existing.value
        apply_no_shield(b, target, 2)
        shield_at_turn_start(b, target)
        b.six_next_stack_shield(target, 'nextDianaShield', 40)
        self.assertIs(target['_buffs']['laughing_batman_shield'], original)
        self.assertEqual((original.value, existing.value), (17, before))
        b.state(target)['serial'] += 3
        shield_at_turn_start(b, target)
        b.six_next_stack_shield(target, 'nextDianaShield', 40)
        self.assertGreater(target['_buffs']['laughing_batman_shield'].value, 17)
        self.assertGreater(existing.value, before)

    def test_lightning_chain_250pct_shield_damage(self):
        voli_tpl = base_unit(self.cfg, AID, 60, 10, 0, .5, True, 1)
        voli_tpl.update(hp=92702, hp_max=92702, ap=6407, de_ph=6135, de_ma=6135, pos=1500)
        f1_tpl = base_unit(self.cfg, 'A_1112_6', 60, 10, 0, .5, False, 2)
        f1_tpl.update(hp=100686, hp_max=100686, de_ph=4800, de_ma=5125, pos=1400)
        f2_tpl = base_unit(self.cfg, 'A_1112_6', 60, 10, 0, .5, False, 2)
        f2_tpl.update(hp=100686, hp_max=100686, de_ph=4800, de_ma=5125, pos=1250)
        f3_tpl = base_unit(self.cfg, 'A_1112_6', 60, 10, 0, .5, False, 2)
        f3_tpl.update(hp=100686, hp_max=100686, de_ph=4800, de_ma=5125, pos=1250)
        b = self.battle(rank=10, allies=[voli_tpl], foes=[f1_tpl, f2_tpl, f3_tpl])
        voli, = b.a
        f1, f2, f3 = b.b
        voli['_voli_surge'] = 1  # bounce cap = 2 so both f2 (shielded) and f3 (unshielded) take one chain hit
        b._add_buff(f2, 'shield', 2, 100000)
        shield_before = b._buff_value(f2, 'shield')
        with patch.object(b, '_roll_attack', return_value=1):
            self.assertTrue(b._apply_native_skill(voli, b.b, 'skill'))
        shield_lost = shield_before - b._buff_value(f2, 'shield')
        unshielded_lost = 100686 - f3['hp']
        # Shield takes 250% chain damage relative to an identical unshielded target.
        self.assertGreater(unshielded_lost, 0)
        self.assertAlmostEqual(shield_lost / unshielded_lost, 2.5, delta=0.05)
        self.assertEqual(f2['hp'], 100686)

    def test_ult_unstoppable_knockback_all_noshield_infinite_range_and_basic_chain(self):
        voli_tpl = base_unit(self.cfg, AID, 60, 10, 0, .5, True, 1)
        voli_tpl.update(hp=92702, hp_max=92702, ap=6407, de_ph=6135, de_ma=6135, pos=1500)
        foe1_tpl = base_unit(self.cfg, 'A_1045_6', 60, 10, 0, .5, False, 2)
        foe1_tpl.update(hp=200000, hp_max=200000, pos=1400)
        foe2_tpl = base_unit(self.cfg, 'A_1112_6', 60, 10, 0, .5, False, 2)
        foe2_tpl.update(hp=200000, hp_max=200000, pos=1100)
        b = self.battle(rank=10, allies=[voli_tpl], foes=[foe1_tpl, foe2_tpl])
        voli, = b.a
        lulu, zack = b.b

        # Step Volibear on Turn 2 after leader skill warmup=1 -> casts ult, knocks back both 500,
        # applies undispellable anti-shield, gains infinite range this turn, and follows up with basic attack + chain!
        b.turn_start(voli)
        b.turn_start(voli)  # warmup=1 becomes ready after 2 cooldowns on step, so clear leader cd for clean step()
        b._skill_cd_leader = {id(voli): -1}
        b._skill_cd = {id(voli): 99}
        with patch.object(b, '_roll_attack', return_value=1):
            b._run_unit_turn_base(voli, (b.a, b.b), 0)

        self.assertTrue(ult_active(b, voli))
        self.assertAlmostEqual(scale_factor(b, voli), 1.30)
        self.assertEqual(b._get_de_ph(voli), int(6135 * 2.5))
        # Both hit enemies knocked back 500 units (1400->900, 1100->600) AND basic attack still hit despite 500 distance!
        self.assertEqual(lulu['pos'], 900)
        self.assertEqual(zack['pos'], 600)
        self.assertTrue(any(ev['kind'] == 'voli_chain' for ev in b.ability_events))
        # Infinite range is cleared after his turn.
        self.assertEqual(b._get_range(voli), 350)

        # Undispellable anti-shield blocks shields even after purify/remove_all_debuff.
        b._remove_all_debuff(lulu)
        b._add_buff(lulu, 'purify', 2)
        b._add_buff(lulu, 'shield', 2, 50000)
        b._add_buff(zack, 'shield', 2, 50000)
        self.assertEqual(b._buff_value(lulu, 'shield'), 0)
        self.assertEqual(b._buff_value(zack, 'shield'), 0)

        b.control(lulu, voli, 'weak', 2, .25)
        b.control(lulu, voli, 'stun', 2)
        b.control(lulu, voli, 'silence', 2)
        b.control(lulu, voli, 'root', 2)
        self.assertEqual(b._check_move(voli, False, 400, forced=True), 0)
        self.assertEqual(b._check_move(voli, True, 100, forced=True), 0)
        for buff_name in ('weak', 'stun', 'silence', 'root'):
            self.assertIsNone(b._buff(voli, buff_name))
        self.assertNotIn('root', b.state(voli))
        self.assertTrue(b._reline(voli, 1, 1200, forced=True))
        b._add_buff(voli, 'sunder', 2, .25)
        b._add_buff(voli, 'camille_wild', 2)
        self.assertTrue(b.ranged_state(voli, 'ranged_polymorph', 2, debuff=True, attack=0.35))
        for buff_name in ('sunder', 'camille_wild'):
            self.assertIsNotNone(b._buff(voli, buff_name))

        for _ in range(2):
            b.turn_start(voli)
        b.control(lulu, voli, 'weak', 2, .25)
        self.assertIsNone(b._buff(voli, 'weak'))
        b.turn_start(voli)
        b.control(lulu, voli, 'weak', 2, .25)
        self.assertIsNotNone(b._buff(voli, 'weak'))
        b.control(lulu, voli, 'root', 2)
        self.assertIsNotNone(b._buff(voli, 'root'))
        self.assertGreater(b._check_move(voli, True, 100, forced=True), 0)
        self.assertGreater(b._check_move(voli, False, 100, forced=True), 0)
        self.assertTrue(ult_active(b, voli))
        self.assertAlmostEqual(scale_factor(b, voli), 1.30)
        b.turn_start(voli)
        self.assertFalse(ult_active(b, voli))
        for _ in range(3):
            b.turn_start(lulu)
        b._add_buff(lulu, 'shield', 2, 10000)
        self.assertEqual(b._buff_value(lulu, 'shield'), 10000)

    def test_unstoppable_blocks_pulls_that_reposition_directly(self):
        for aid, slot in (('A_1805_6', 'skill'), ('A_1086_6', 'leader_skill')):
            with self.subTest(aid=aid):
                owner = base_unit(self.cfg, AID, 60, 10, 0, .4, True, 1)
                front = base_unit(self.cfg, 'A_1001_5', 60, 1, 0, .5, False, 1)
                enemy = base_unit(self.cfg, aid, 60, 10, 0, .4, True, 2)
                b = self.battle(allies=[owner, front], foes=[enemy])
                voli, ally = b.a
                caster, = b.b
                for unit in (voli, ally, caster):
                    unit.update(hp=1000000, hp_max=1000000)
                self.assertTrue(b._apply_native_skill(voli, b.b, slot='leader_skill'))

                for immune in (True, False):
                    voli['pos'], ally['pos'], caster['pos'] = 2000, 1550, 1300
                    with patch.object(b, '_roll_attack', return_value=1):
                        self.assertTrue(b._apply_native_skill(caster, b.a, slot=slot))
                    self.assertEqual(voli['pos'] == 2000, immune)
                    if immune:
                        for _ in range(3):
                            b.turn_start(voli)
