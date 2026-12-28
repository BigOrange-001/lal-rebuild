import unittest
from pathlib import Path
from unittest.mock import patch

from battle_engine import base_unit
from corporate_mundo import AID, CAPTAIN, NORMAL, PASSIVE, SKILLS, builtin_asset
from corporate_mundo_battle import attack_bonus, scale_factor, stacks
from gateway import load_game_config
from manual_ability_sim import SkillCompleteBattle


class CorporateMundoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1]
        cls.cfg = load_game_config(root / 'config/reconstruction/full-config.json')['cfg']

    def battle(self, rank=1, allies=None, foes=None):
        if allies is None:
            allies = [
                base_unit(self.cfg, AID, 60, rank, 0, .5, True, 1),
                base_unit(self.cfg, 'A_1001_5', 60, 1, 0, .2, False, 1),
            ]
        if foes is None:
            foes = [base_unit(self.cfg, 'A_1001_5', 60, 1, 0, .5, False, 2)]
        return SkillCompleteBattle(allies, foes, config=self.cfg, trace_abilities=True)

    def test_registration_panel_skills_media_and_pools(self):
        cfg = self.cfg
        hero = cfg['avatar'][AID]
        self.assertEqual(hero['name'], '律政大亨蒙多')
        self.assertEqual(hero['role'], '坦克')
        self.assertFalse(hero['ranged_skill'])
        self.assertEqual(hero['tl'][:3], [3, 1, 1])
        self.assertEqual(hero['pl'][0:14:2], [31500, 1520, 1180, 1180, 245, NORMAL, 'E_008'])
        self.assertEqual(hero['pl'][9], 350)
        self.assertEqual(hero['pl'][10:14], [NORMAL, CAPTAIN, 'E_008', PASSIVE])
        self.assertEqual(cfg['skill'][NORMAL]['pl'][:2], [0, 1])
        self.assertEqual(cfg['skill'][CAPTAIN]['pl'][:2], [1, 3])
        self.assertEqual(cfg['skill'][PASSIVE]['pl'][:2], [0, 0])

        self.assertEqual(cfg['skill'][PASSIVE]['skill'][0][9], 4)

        terms = hero['tipTerms105']
        self.assertIn('心之钢', terms)
        self.assertIn('彻底上市', terms)
        for sid in SKILLS:
            row = cfg['skill'][sid]
            for forbidden in ('不对友军', '仅对单人', '仅作用于自身', '不致死', '无代价'):
                self.assertNotIn(forbidden, row['info'])
                self.assertNotIn(forbidden, row['rankInfoTemplate'])
        for sid in (NORMAL, PASSIVE):
            row = cfg['skill'][sid]
            keywords = {term for term in terms if term in row['info']}
            self.assertEqual({name for name, note in row['tipNotes105'] if note}, keywords)
            for _, note in row['tipNotes105']:
                self.assertNotIn('无代价', note)

        for rank, expected_heal, expected_atk, expected_hp in (
            (1, 0.08, 1.20, 0.168),
            (10, 0.16, 2.40, 0.336),
        ):
            unit = base_unit(cfg, AID, 60, rank, 0, .5, True, 1)
            action = unit['skill']['skills'][0]
            self.assertAlmostEqual(action[4], expected_heal)
            self.assertAlmostEqual(action[7], expected_atk)
            self.assertAlmostEqual(action[8], expected_hp)

        self.assertIn(AID, cfg['system_simple']['skin_hero_ids'])
        self.assertIn(AID, cfg['system_simple']['roguelite_abyss']['enemy_skin_orange'])
        for pool in ('advanced', 'vip'):
            cards = cfg['summon_calibration']['pools'][pool]['qualities']['orange']['cards']
            self.assertEqual(sum(card['id'] == AID and card['weight'] > 0 for card in cards), 1)
        assets = [row for row in cfg['mod_runtime']['assets'] if row['packageId'] == 'builtin.corporate_mundo']
        self.assertEqual({row['alias'] for row in assets}, {hero['res'], hero['res'] + '_icon0000'})
        for row in assets:
            data, mime = builtin_asset(cfg, row['contentDigest'], row['path'])
            self.assertEqual((len(data), mime), (row['bytes'], 'image/png'))
        with self.assertRaises(ValueError):
            builtin_asset(cfg, assets[0]['contentDigest'], 'missing.png')

    def test_heartsteel_share_extends_to_other_lanes_on_listing(self):
        from corporate_mundo_battle import try_heartsteel
        owner = base_unit(self.cfg, AID, 60, 10, 0, .5, True, 1, overrides={'battle_form': 'spec2'})
        owner.update(hp=100000, hp_max=100000)
        allies = [base_unit(self.cfg, 'A_1001_5', 60, 1, lane, .5, False, 1) for lane in (0, 1)]
        battle = self.battle(allies=[owner, *allies])
        owner, local, remote = battle.a
        target = battle.b[0]
        target.update(hp=1000000, hp_max=1000000)
        start = [(u['hp'], u['hp_max']) for u in (local, remote)]
        for action in range(4):
            battle.round_index = action * 2
            self.assertTrue(try_heartsteel(battle, owner, target))
            for i, ally in enumerate((local, remote)):
                increase = 1000 * (action+1 if i == 0 else int(action == 3))
                self.assertEqual((ally['hp'], ally['hp_max']), tuple(x+increase for x in start[i]))
        self.assertEqual(owner['hp_max'], 120000)
        self.assertEqual(owner['_mundo_panel'], int(120000 * .07))

    def test_conversions_enter_defense_comparison_exactly_once(self):
        from rune_wars_volibear import AID as bear
        from combat_math import damage_before_final
        for aid in (AID, bear, 'A_1090_6'):
            for form in ('balanced', 'spec1', 'spec2'):
                with self.subTest(hero=aid, form=form):
                    unit = base_unit(self.cfg, aid, 60, 10, 0, .5, True, 1, overrides={'battle_form': form})
                    unit.update(hp=100000, hp_max=100000, ap=5000, de_ph=6000, de_ma=6000)
                    battle = self.battle(allies=[unit])
                    source, target = battle.a[0], battle.b[0]
                    target.update(hp=1000000, hp_max=1000000, de_ph=30000, de_ma=30000)
                    power = battle._get_damage(source)
                    self.assertGreater(power, 5000)
                    self.assertEqual(power, battle._get_damage(source))
                    if aid == AID:
                        self.assertEqual(source['ap'], power)
                    def strike(base):
                        start = target['hp']
                        with patch('manual_ability_sim.damage_before_final', wraps=damage_before_final) as formula:
                            battle._native_damage(source, target, 1, 1, raw_override=20000,
                                                  guaranteed=True, no_crit=True, defense_base=base)
                            self.assertEqual(formula.call_args_list[0].kwargs['base_attack'],
                                             power if base is None else base)
                        return start-target['hp']
                    # At extreme armor both hits may reach the mitigation cap.
                    self.assertGreaterEqual(strike(None), strike(5000))
                    target.update(de_ph=11000, de_ma=11000)
                    self.assertGreater(strike(None), strike(5000))

    def test_hp_to_attack_and_heartsteel_growth_and_scale(self):
        mundo_tpl = base_unit(self.cfg, AID, 60, 1, 0, .5, True, 1)
        mundo_tpl.update(hp=100000, hp_max=100000, ap=5000, pos=1500)
        hero_tpl = base_unit(self.cfg, 'A_1001_5', 60, 1, 0, .5, False, 2)
        hero_tpl.update(hp=300000, hp_max=300000, de_ph=0, pos=1300)
        summon_tpl = base_unit(self.cfg, 'A_2001_4', 60, 1, 0, .5, False, 2)
        summon_tpl.update(hp=100000, hp_max=100000, de_ph=0, pos=1300)
        b = self.battle(allies=[mundo_tpl], foes=[hero_tpl, summon_tpl])
        mundo, = b.a
        hero_foe, summon_foe = b.b

        self.assertEqual(mundo['_mundo_entry_hp'], 100000)
        self.assertEqual(attack_bonus(b, mundo), 7000)
        self.assertEqual(mundo['ap'], 12000)
        self.assertEqual(b._get_damage(mundo), 12000)
        self.assertAlmostEqual(scale_factor(b, mundo), 1.12)

        with patch.object(b, '_roll_attack', return_value=1):
            # Summons never trigger Heartsteel.
            b._basic_attack(mundo, summon_foe)
            self.assertEqual(stacks(mundo), 0)

            # First hit on hero triggers Heartsteel: +5% entry HP_max, +1 stack, 2-round CD.
            b._basic_attack(mundo, hero_foe)
            self.assertEqual(stacks(mundo), 1)
            self.assertEqual(mundo['hp_max'], 105000)
            self.assertEqual(mundo['hp'], 105000)
            self.assertAlmostEqual(scale_factor(b, mundo), 1.16)
            self.assertEqual(attack_bonus(b, mundo), int(105000 * 0.07))

            # Same hero within 2 rounds does not trigger.
            b.round_index += 1
            b._basic_attack(mundo, hero_foe)
            self.assertEqual(stacks(mundo), 1)

            # After 2 rounds, triggers again.
            b.round_index += 1
            b._basic_attack(mundo, hero_foe)
            self.assertEqual(stacks(mundo), 2)

            # Stack 3 is not yet listed (7% HP-to-ATK); stack 4 unlocks 彻底上市 (9.8% HP-to-ATK).
            b.round_index += 2
            b._basic_attack(mundo, hero_foe)
            self.assertEqual(stacks(mundo), 3)
            self.assertEqual(attack_bonus(b, mundo), int(115000 * 0.07))
            self.assertAlmostEqual(scale_factor(b, mundo), 1.24)

            b.round_index += 2
            b._basic_attack(mundo, hero_foe)
            self.assertEqual(stacks(mundo), 4)
            self.assertEqual(attack_bonus(b, mundo), int(120000 * 0.098))
            self.assertEqual(mundo['ap'], 5000 + int(120000 * .098))
            self.assertAlmostEqual(scale_factor(b, mundo), 1.28)

            # Verify scale caps at 1.55 while HP grows.
            for _ in range(8):
                b.round_index += 2
                b._basic_attack(mundo, hero_foe)
        self.assertEqual(stacks(mundo), 12)
        self.assertEqual(mundo['hp_max'], 160000)
        self.assertEqual(attack_bonus(b, mundo), int(160000 * 0.098))
        self.assertAlmostEqual(scale_factor(b, mundo), 1.55)

    def test_entry_hp_snapshot_ignores_temporary_hp_buffs_and_reflect_death_stops_growth(self):
        mundo_tpl = base_unit(self.cfg, AID, 60, 1, 0, .5, True, 1)
        mundo_tpl.update(hp=100000, hp_max=100000, ap=5000, pos=1500)
        foe_tpl = base_unit(self.cfg, 'A_1001_5', 60, 1, 0, .5, False, 2)
        foe_tpl.update(hp=300000, hp_max=300000, de_ph=0, pos=1300)
        b = self.battle(allies=[mundo_tpl], foes=[foe_tpl])
        mundo, = b.a
        foe, = b.b

        # Simulate a temporary max-HP buff (like Lulu captain) before first Heartsteel proc.
        mundo['hp_max'] = 120000
        mundo['hp'] = 120000
        with patch.object(b, '_roll_attack', return_value=1):
            b._basic_attack(mundo, foe)
        # Permanent growth must use entry_hp (100000 * 5% = 5000), not boosted 120000.
        self.assertEqual(stacks(mundo), 1)
        self.assertEqual(mundo['hp_max'], 125000)

        # Simulate reflect-kill occurring inside Heartsteel's _native_damage call: must not resurrect Mundo.
        b.round_index += 2
        orig_native = b._native_damage

        def reflect_kill(attacker, target, *args, **kwargs):
            res = orig_native(attacker, target, *args, **kwargs)
            if kwargs.get('raw_override'):
                attacker['hp'] = 0
            return res

        with patch.object(b, '_roll_attack', return_value=1), patch.object(b, '_native_damage', side_effect=reflect_kill):
            b._basic_attack(mundo, foe)
        self.assertEqual(mundo['hp'], 0)
        self.assertEqual(stacks(mundo), 1)
        self.assertEqual(mundo['hp_max'], 125000)

    def test_displacement_and_control_immunity_cost(self):
        mundo_tpl = base_unit(self.cfg, AID, 60, 1, 0, .5, True, 1)
        mundo_tpl.update(hp=10000, hp_max=10000, pos=1500)
        b = self.battle(allies=[mundo_tpl])
        mundo, = b.a
        foe, = b.b

        # Displacement immunity.
        self.assertEqual(b._check_move(mundo, False, 400, forced=True), 0)
        self.assertFalse(b._reline(mundo, 1, 500, forced=True))
        self.assertEqual((mundo['line'], mundo['pos']), (0, 1500))

        # Shield does not absorb control immunity cost; control() does not double-charge.
        b._add_buff(mundo, 'shield', 2, 5000)
        b.control(foe, mundo, 'stun', 2)
        self.assertIsNone(b._buff(mundo, 'stun'))
        self.assertEqual(mundo['hp'], 9000)
        self.assertEqual(b._buff_value(mundo, 'shield'), 5000)

        for kind in ('silence', 'root', 'camille_wild'):
            before = mundo['hp']
            b._add_buff(mundo, kind, 2)
            self.assertIsNone(b._buff(mundo, kind))
            self.assertEqual(mundo['hp'], before - int(before * 0.10))

        # Lulu polymorph via ranged_state respects transformation immunity without spending purify.
        b._add_buff(mundo, 'purify', 2)
        before_poly = mundo['hp']
        self.assertFalse(b.ranged_state(mundo, 'ranged_polymorph', 2, debuff=True, attack=0.35))
        self.assertNotIn('ranged_polymorph', b.state(mundo))
        self.assertEqual(mundo['hp'], before_poly - int(before_poly * 0.10))
        self.assertIsNotNone(b._buff(mundo, 'purify'))

        # Non-lethal at 1 HP.
        mundo['hp'] = 1
        b.control(foe, mundo, 'stun', 1)
        self.assertEqual(mundo['hp'], 1)

        # At 3 stacks, immunity still charges 10% current HP.
        mundo['hp'] = 8000
        mundo['_mundo_stacks'] = 3
        b.control(foe, mundo, 'stun', 2)
        self.assertEqual(mundo['hp'], 7200)

        # At 4 stacks (彻底上市), immunity has zero HP cost (including Lulu polymorph).
        mundo['hp'] = 8000
        mundo['_mundo_stacks'] = 4
        for kind in ('stun', 'silence', 'root', 'camille_wild'):
            b.control(foe, mundo, 'stun' if kind == 'stun' else kind, 2)
            self.assertIsNone(b._buff(mundo, kind))
        self.assertFalse(b.ranged_state(mundo, 'ranged_polymorph', 2, debuff=True, attack=0.35))
        self.assertNotIn('ranged_polymorph', b.state(mundo))
        self.assertEqual(mundo['hp'], 8000)

        # Full six-star Lulu (A_1045_6) normal skill cannot polymorph a 4-stack Mundo.
        lulu_tpl = base_unit(self.cfg, 'A_1045_6', 60, 1, 0, .8, False, 2)
        mundo_tpl2 = base_unit(self.cfg, AID, 60, 1, 0, .5, True, 1)
        mundo_tpl2.update(hp=100000, hp_max=100000, ap=5000, _mundo_stacks=4)
        b_lulu = self.battle(allies=[mundo_tpl2], foes=[lulu_tpl])
        m2, = b_lulu.a
        lulu, = b_lulu.b
        m2['_mundo_stacks'] = 4
        dmg_before = b_lulu._get_damage(m2)
        with patch.object(b_lulu, '_roll_attack', return_value=1):
            self.assertTrue(b_lulu._apply_native_skill(lulu, b_lulu.a, 'skill'))
        self.assertNotIn('ranged_polymorph', b_lulu.state(m2))
        self.assertEqual(b_lulu._get_damage(m2), dmg_before)

    def test_slam_heal_ramp_and_listed_knockback_aoe(self):
        mundo_tpl = base_unit(self.cfg, AID, 60, 10, 0, .5, True, 1)
        mundo_tpl.update(hp=50000, hp_max=100000, ap=5000, pos=1500)
        foe_tpls = [base_unit(self.cfg, 'A_1001_5', 60, 1, 0, .5, False, 2) for _ in range(3)]
        for foe_tpl, pos in zip(foe_tpls, (1400, 1000, 200)):
            foe_tpl.update(hp=200000, hp_max=200000, de_ph=0, pos=pos)
        b = self.battle(rank=10, allies=[mundo_tpl], foes=foe_tpls)
        mundo, = b.a
        front, mid, far = b.b

        with patch.object(b, '_roll_attack', return_value=1):
            self.assertTrue(b._apply_native_skill(mundo, b.b, 'skill'))
        # 3 enemies in lane -> heal = 16% * (1 + 0.6) = 25.6% of 100000 = 25600 -> hp 75600 + Heartsteel 5000 = 80600
        self.assertEqual(mundo['hp'], 80600)
        self.assertEqual(stacks(mundo), 1)
        self.assertEqual(front['pos'], 1400)
        self.assertLess(front['hp'], 200000)
        self.assertEqual(mid['hp'], 200000)
        self.assertEqual(far['hp'], 200000)

        # Post-4 stacks: knocks front back 600 (1400 -> 800) and splashes mid (pos 1000 in [800, 1400]), not far (pos 200).
        # Listed slam splash also triggers Heartsteel on each hit enemy hero (front + mid -> +2 stacks).
        mundo['_mundo_stacks'] = 4
        b.round_index += 3
        mid_before = mid['hp']
        far_before = far['hp']
        with patch.object(b, '_roll_attack', return_value=1), patch.object(
                b, '_native_damage', wraps=b._native_damage) as dmg:
            self.assertTrue(b._apply_native_skill(mundo, b.b, 'skill'))
        # Rank-10 slam at full HP uses exact 2.40 attack coeff (not attenuated by hero_skill_output_rate_104=0.8)
        # and exact 1.80 (2.40 * 0.75) splash attack coeff.
        direct_mults = [c.args[2] for c in dmg.call_args_list if c.kwargs.get('raw_override') is None]
        self.assertEqual(len(direct_mults), 2)
        self.assertAlmostEqual(direct_mults[0], 2.40)
        self.assertAlmostEqual(direct_mults[1], 1.80)
        self.assertEqual(front['pos'], 800)
        self.assertLess(mid['hp'], mid_before)
        self.assertEqual(far['hp'], far_before)
        self.assertEqual(stacks(mundo), 6)
        self.assertIn(id(front), mundo.get('_mundo_steel_cd', {}))
        self.assertIn(id(mid), mundo.get('_mundo_steel_cd', {}))

    def test_heartsteel_target_prioritization_and_taunt(self):
        mundo_tpl = base_unit(self.cfg, AID, 60, 1, 0, .5, True, 1)
        mundo_tpl.update(hp=100000, hp_max=100000, ap=5000, pos=1500)
        near_tpl = base_unit(self.cfg, 'A_1001_5', 60, 1, 0, .5, False, 2)
        near_tpl.update(hp=300000, hp_max=300000, de_ph=0, pos=1350)
        ready_tpl = base_unit(self.cfg, 'A_1001_5', 60, 1, 0, .5, False, 2)
        ready_tpl.update(hp=300000, hp_max=300000, de_ph=0, pos=1200)
        far_tpl = base_unit(self.cfg, 'A_1001_5', 60, 1, 0, .5, False, 2)
        far_tpl.update(hp=300000, hp_max=300000, de_ph=0, pos=800)
        b = self.battle(allies=[mundo_tpl], foes=[near_tpl, ready_tpl, far_tpl])
        mundo, = b.a
        near_foe, ready_foe, far_foe = b.b

        # Put near_foe on Heartsteel CD via an opening hit, leaving ready_foe eligible within 350 range.
        with patch.object(b, '_roll_attack', return_value=1):
            b._basic_attack(mundo, near_foe)
        self.assertEqual(stacks(mundo), 1)
        self.assertIs(b._autonomous_target(mundo, near_foe), ready_foe)

        # Small skill also prioritizes the in-range Heartsteel-ready hero over nearer CD enemy.
        with patch.object(b, '_roll_attack', return_value=1):
            self.assertTrue(b._apply_native_skill(mundo, b.b, 'skill'))
        self.assertEqual(stacks(mundo), 2)

        # Now both in-range heroes are on CD; far_foe is out of range (dist 700 > 350),
        # so basic falls back to nearest and slam falls back to front-most (near_foe).
        self.assertIs(b._autonomous_target(mundo, near_foe), near_foe)
        near_before, far_before = near_foe['hp'], far_foe['hp']
        b._skill_cd = {}
        with patch.object(b, '_roll_attack', return_value=1):
            self.assertTrue(b._apply_native_skill(mundo, b.b, 'skill'))
        self.assertLess(near_foe['hp'], near_before)
        self.assertEqual(far_foe['hp'], far_before)

        # Normal taunt overrides Heartsteel prioritization on both basic attack and slam.
        b.round_index += 3
        b._add_buff(near_foe, 'taunt', 2)
        self.assertIs(b._autonomous_target(mundo, near_foe), near_foe)
        near_before, ready_before = near_foe['hp'], ready_foe['hp']
        with patch.object(b, '_roll_attack', return_value=1):
            self.assertTrue(b._apply_native_skill(mundo, b.b, 'skill'))
        self.assertLess(near_foe['hp'], near_before)
        self.assertEqual(ready_foe['hp'], ready_before)

    def test_ult_temp_missing_hp_regen_burn_basic_and_expiry(self):
        mundo_tpl = base_unit(self.cfg, AID, 60, 1, 0, .5, True, 1)
        mundo_tpl.update(hp=40000, hp_max=100000, ap=5000, pos=1500)
        ally_tpl = base_unit(self.cfg, 'A_1001_5', 60, 1, 0, .2, False, 1)
        ally_tpl.update(hp=10000, hp_max=50000, pos=1700)
        foe_tpls = [base_unit(self.cfg, 'A_1001_5', 60, 1, 0, .5, False, 2) for _ in range(2)]
        for foe_tpl, pos in zip(foe_tpls, (1300, 400)):
            foe_tpl.update(hp=300000, hp_max=300000, de_ph=0, de_ma=0, pos=pos)
        b = self.battle(allies=[mundo_tpl, ally_tpl], foes=foe_tpls)
        mundo, ally = b.a
        near_foe, far_foe = b.b

        # Cast ult: missing = 60000 -> temp_hp = +30000 (hp_max=130000, hp=70000).
        # 2 enemies in lane -> mult = 1.5 -> instant heal = (60000*0.16 + 130000*0.10)*1.5 = 33900 -> hp=103900.
        self.assertTrue(b._apply_native_skill(mundo, b.b, 'leader_skill'))
        self.assertEqual(mundo['hp_max'], 130000)
        self.assertEqual(mundo['ap'], mundo_tpl['ap'] + attack_bonus(b, mundo))
        self.assertEqual(mundo['hp'], 103900)
        # Ally receives zero buffs or heals.
        self.assertEqual(ally['hp'], 10000)
        self.assertEqual(ally.get('_buffs', {}), {})
        self.assertAlmostEqual(scale_factor(b, mundo), 1.22)

        # Basic attack during ult deals extra 8.4% hp_max physical + Heartsteel 11.2% hp_max physical.
        with patch.object(b, '_roll_attack', return_value=1), patch.object(
                b, '_native_damage', wraps=b._native_damage) as dmg:
            b._basic_attack(mundo, near_foe)
        raw_overrides = [c.kwargs.get('raw_override') for c in dmg.call_args_list if c.kwargs.get('raw_override')]
        self.assertEqual(raw_overrides, [int(130000 * 0.084), int(130000 * 0.112)])
        # Heartsteel grew hp_max by 5% of entry 100000 -> 135000.
        self.assertEqual(mundo['hp_max'], 135000)

        # 3 turn starts tick regen + 350-range burn on near_foe only.
        mundo['hp'] = 50000
        with patch.object(b, '_roll_attack', return_value=1):
            for _ in range(3):
                far_before = far_foe['hp']
                near_before = near_foe['hp']
                b.turn_start(mundo)
                self.assertLess(near_foe['hp'], near_before)
                self.assertEqual(far_foe['hp'], far_before)
        self.assertEqual(mundo['hp'], 122900)

        # 4th turn start expires ult: removes temp_hp (30000) and clamps hp <= 105000.
        b.turn_start(mundo)
        self.assertNotIn('_mundo_ult', mundo)
        self.assertEqual(mundo['ap'], mundo_tpl['ap'] + attack_bonus(b, mundo))
        self.assertEqual(mundo['hp_max'], 105000)
        self.assertEqual(mundo['hp'], 105000)
        self.assertAlmostEqual(scale_factor(b, mundo), 1.16)
