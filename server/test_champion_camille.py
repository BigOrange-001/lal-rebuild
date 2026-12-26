import unittest
from pathlib import Path
from unittest.mock import patch

from battle_engine import base_unit
from champion_camille import CHAMPION, TROPHY, builtin_asset
from gateway import load_game_config
from manual_ability_sim import SkillCompleteBattle


class ChampionCamilleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1]
        cls.cfg = load_game_config(root / 'config/reconstruction/full-config.json')['cfg']

    def test_builtin_media_and_acquisition(self):
        self.assertEqual(self.cfg['avatar'][CHAMPION]['role'], '功能型')
        self.assertEqual(self.cfg['avatar'][TROPHY]['modUnitType'], 'summon')
        for mode, pool in self.cfg['summon_calibration']['pools'].items():
            ids = {card['id'] for quality in pool['qualities'].values() for card in quality['cards']}
            self.assertNotIn(TROPHY, ids)
            if mode in ('advanced', 'vip'):
                self.assertIn(CHAMPION, ids)
        media = self.cfg['champion_camille']['media']
        aliases = {row['alias'] for row in self.cfg['mod_runtime']['assets']}
        for row in media['assets']:
            self.assertIn(row['alias'], aliases)
            content, mime = builtin_asset(self.cfg, media['digest'], row['path'])
            self.assertEqual(mime, 'image/png')
            self.assertEqual(len(content), row['bytes'])

    def unit(self, aid, side, lane, pos, *, level=10, rank=10, leader=False):
        return base_unit(self.cfg, aid, level, rank, lane, pos, leader, side)

    def battle(self, enemies=None, extra_allies=()):
        owner = self.unit(CHAMPION, 1, 0, .80, leader=True)
        enemies = enemies or [self.unit('A_1028_6', 2, 1, .20), self.unit('A_1001_5', 2, 1, .26)]
        return SkillCompleteBattle([owner, *extra_allies], enemies, config=self.cfg)

    def test_vow_keeps_hook_and_damage_on_carry_and_only_redirects_stun(self):
        for mode in ('hit', 'dodge', 'cleanse', 'stunned'):
            with self.subTest(mode=mode):
                enemies = [self.unit('A_1028_6', 2, 1, .15), self.unit('A_1201_6', 2, 1, .30)]
                for unit, ap in zip(enemies, (50000, 1000)):
                    unit.update(hp=1000000, hp_max=1000000, ap=ap)
                battle = self.battle(enemies)
                owner = battle.a[0]
                carry, knight = battle.b
                start = knight['pos']
                if mode == 'cleanse':
                    battle.add_purify_charges(knight, 1)
                if mode == 'stunned':
                    battle._add_buff(knight, 'stun', 1)
                # Settle one fixed hit through the real sharing path, independently of the stun.
                impacts = []
                def strike(source, victim, *args, **kwargs):
                    if not impacts:
                        battle._injured(victim, 1000, 3, source=source, ignore_toughness=True)
                    impacts.append(victim)
                with patch.object(battle, 'hit', side_effect=strike), \
                        patch.object(battle, '_roll_attack', return_value=int(mode != 'dodge')) as roll:
                    self.assertTrue(battle._apply_native_skill(owner, battle.b))
                self.assertEqual(knight['pos'], start)
                self.assertGreater(carry['pos'], start)
                self.assertIs(impacts[0], carry)
                self.assertEqual(carry['hp'], 1000000 - (1000 if mode == 'stunned' else 300))
                self.assertEqual(bool(battle._buff(carry, 'stun')), mode == 'stunned')
                if mode == 'stunned':
                    roll.assert_not_called()
                else:
                    roll.assert_called_once_with(owner, knight, no_crit=True)
                    self.assertEqual(bool(battle._buff(knight, 'stun')), mode == 'hit')
                    self.assertEqual(battle._purify_layers(knight), 0)
                    self.assertEqual(battle.rework_state(knight)['garen_charge'], 1 if mode == 'dodge' else 3)
                if mode == 'hit':
                    with battle.context(owner, 'active'):
                        battle._injured(carry, 1000, 3, source=owner, ignore_toughness=True)
                    self.assertEqual(carry['hp'], 1000000 - 300 - 1000)

    def test_engage_spawns_at_cast_origin_and_trophies_coexist(self):
        battle = self.battle(extra_allies=(self.unit(CHAMPION, 1, 2, .80),))
        owner, friend = battle.a
        target, front = battle.b
        for unit, ap in ((target, 100), (front, 10)):
            unit.update(ap=ap, hp=100000, hp_max=100000)
        self.assertEqual(owner['skill']['skills'][0][5:9], [2, .15, 4, .20])
        self.assertEqual(owner['skill']['pl'][:2], [0, 2])
        self.assertEqual(owner['leader_skill']['pl'][:2], [1, 2])
        self.assertEqual(owner['skillB']['pl'][:2], [0, 1])
        origin = owner['pos']
        with patch.object(battle, 'hit', wraps=battle.hit) as hit:
            self.assertTrue(battle._apply_native_skill(owner, battle.b))
            self.assertEqual([(call.args[3], bool(call.kwargs.get('no_crit'))) for call in hit.call_args_list],
                             [(1, False), (1, True), (1, False), (1, True),
                              (3, False), (3, True), (3, False), (3, True)])
        cup = battle.a[-1]
        self.assertEqual(cup['skill']['pl'][:2], [1, 0])
        self.assertEqual(cup['_skill_cd'], 1)
        self.assertEqual((owner['line'], cup['line'], cup['pos']), (1, 0, origin))
        self.assertGreater(target['pos'], front['pos'])
        self.assertEqual(battle._buff(target, 'stun').round, 2)
        self.assertEqual((cup['hp'], cup['de_ph'], cup['de_ma'], cup['ap']),
                         (owner['hp_max'], battle._get_de_ph(owner), battle._get_de_ma(owner), 0))
        self.assertTrue(battle._apply_native_skill(friend, battle.b))
        friend_cup = battle.a[-1]
        original_lifetime = battle._buff(cup, 'summon')
        battle._settle_turn_buffs(cup)
        battle._add_buff(cup, 'bless', 0)
        self.assertTrue(battle._apply_native_skill(owner, battle.b))
        self.assertGreater(cup['hp'], 0)
        self.assertIs(battle._buff(cup, 'summon'), original_lifetime)
        self.assertEqual(original_lifetime.round, 4)
        self.assertGreater(friend_cup['hp'], 0)
        new_cup = battle.a[-1]
        self.assertEqual(new_cup['line'], 1)
        self.assertEqual(battle._buff(new_cup, 'summon').round, 5)
        for _ in range(5):
            battle._settle_turn_buffs(cup)
        self.assertEqual(cup['hp'], 0)
        self.assertGreater(new_cup['hp'], 0)

    def test_rain_heals_each_champion_and_bless_does_not_extend_trophy_life(self):
        friend = self.unit(CHAMPION, 1, 2, .80)
        other = self.unit('A_1001_5', 1, 2, .90)
        battle = self.battle(extra_allies=(friend, other))
        owner, friend, other = battle.a
        battle._apply_native_skill(owner, battle.b)
        cup = battle.a[-1]
        for unit in (owner, friend, other, cup):
            unit.update(hp=500, hp_max=1000)
        battle._add_buff(owner, 'stun', 2)
        sides = {1: battle.a, 2: battle.b}
        self.assertTrue(battle._run_unit_turn(cup, sides, 1))
        self.assertEqual(cup['_skill_cd'], 0)
        self.assertEqual([unit['hp'] for unit in (owner, friend, other, cup)], [500, 500, 500, 500])
        self.assertTrue(battle._buff(owner, 'stun'))
        self.assertTrue(battle._run_unit_turn(cup, sides, 1))
        self.assertEqual(cup['_skill_cd'], 0)
        self.assertEqual([unit['hp'] for unit in (owner, friend, other, cup)], [700, 700, 500, 700])
        self.assertEqual([battle._buff(u, 'purify').value for u in (owner, friend, cup)], [1, 2, 2])
        self.assertFalse(battle._buff(owner, 'stun'))
        self.assertFalse(battle._buff(owner, 'bless'))
        self.assertTrue(battle._buff(cup, 'bless'))
        self.assertTrue(battle._run_unit_turn(cup, sides, 1))
        self.assertEqual([unit['hp'] for unit in (owner, friend, other, cup)], [900, 900, 500, 900])
        life = battle._buff(cup, 'summon')
        self.assertEqual(life.round, 2)
        battle._settle_turn_buffs(cup)
        self.assertEqual(cup['hp'], 900)
        self.assertEqual(life.round, 1)
        cup['hp'] = 0
        battle._resolve_lethal(cup)
        self.assertGreater(cup['hp'], 0)
        self.assertEqual(life.round, 1)
        self.assertFalse(battle._buff(cup, 'bless'))
        battle._add_buff(cup, 'bless', 0)
        self.assertFalse(battle._settle_turn_buffs(cup))
        self.assertTrue(battle._settle_turn_buffs(cup))
        self.assertEqual(cup['hp'], 0)

    def test_wild_form_keeps_stats_and_two_actions_and_can_be_prevented(self):
        battle = self.battle(extra_allies=(self.unit('A_1001_5', 1, 0, .90),))
        owner = battle.a[0]
        target = max(battle.b, key=lambda unit: unit['hp_max'])
        stats = {key: target[key] for key in ('hp_max', 'ap', 'de_ph', 'de_ma', 'line')}
        with patch.object(battle, '_fixed_true_damage', wraps=battle._fixed_true_damage) as smite:
            self.assertTrue(battle._apply_native_skill(owner, battle.b, 'leader_skill'))
            self.assertEqual(smite.call_args.args[2], target['hp_max'] * .40)
        self.assertEqual(stats, {key: target[key] for key in stats})
        self.assertTrue(target['_camille_wild_card'].endswith(target['aid'][-2:]))
        self.assertFalse(battle._apply_native_skill(target, battle.a))
        with patch.object(battle, '_run_unit_turn_base', return_value=True):
            for expected in (1, 0, None):
                battle._run_unit_turn(target, {1: battle.a, 2: battle.b}, 2)
                status = battle._buff(target, 'camille_wild')
                self.assertEqual(status.round if status is not None else None, expected)
        battle.add_purify_charges(target, 1)
        self.assertTrue(battle._apply_native_skill(owner, battle.b, 'leader_skill'))
        self.assertFalse(battle._buff(target, 'camille_wild'))

    def test_smite_pauses_pending_strikes_and_interrupts_channels(self):
        battle = self.battle(enemies=[self.unit('A_1028_6', 2, 0, .20)])
        owner, target = battle.a[0], battle.b[0]
        state = battle.state(target)
        state.update(channel={'pos': target['pos'], 'line': 0}, next_requiem=3)
        strike = {'target': owner, 'rounds': 2}
        target['_pending_strike'] = strike

        self.assertTrue(battle._apply_native_skill(owner, battle.b, 'leader_skill'))
        self.assertTrue(battle._buff(target, 'camille_wild'))
        self.assertNotIn('channel', state)
        self.assertNotIn('next_requiem', state)
        battle._resolve_pending_strike(target)
        self.assertEqual(strike['rounds'], 2)
        battle._remove_all_debuff(target)
        battle.add_purify_charges(target, 1)
        battle._resolve_pending_strike(target)
        self.assertTrue(battle._buff(target, 'camille_wild'))
        self.assertEqual(strike['rounds'], 2)

    def test_smite_stays_in_lane_when_camille_is_solo(self):
        same_lane = self.unit('A_1001_5', 2, 0, .20)
        other_lane = self.unit('A_1028_6', 2, 1, .20)
        same_lane.update(hp=10000, hp_max=10000)
        other_lane.update(hp=50000, hp_max=50000)
        battle = self.battle(enemies=[same_lane, other_lane])
        owner = battle.a[0]
        same_lane, other_lane = battle.b
        self.assertTrue(battle._apply_native_skill(owner, battle.b, 'leader_skill'))
        self.assertEqual(owner['line'], 0)
        self.assertTrue(battle._buff(same_lane, 'camille_wild'))
        self.assertIsNone(battle._buff(other_lane, 'camille_wild'))

        battle = self.battle(enemies=[self.unit('A_1028_6', 2, 1, .20)])
        owner, other_lane = battle.a[0], battle.b[0]
        self.assertFalse(battle._apply_native_skill(owner, battle.b, 'leader_skill'))
        self.assertEqual(owner['line'], 0)
        self.assertIsNone(battle._buff(other_lane, 'camille_wild'))

        battle = self.battle(enemies=[self.unit('A_1028_6', 2, 1, .20)],
                             extra_allies=(self.unit('A_1001_5', 1, 0, .90),))
        owner, other_lane = battle.a[0], battle.b[0]
        self.assertTrue(battle._apply_native_skill(owner, battle.b, 'leader_skill'))
        self.assertEqual(owner['line'], 1)
        self.assertTrue(battle._buff(other_lane, 'camille_wild'))

    def test_engage_and_smite_fall_back_to_non_hero_foes(self):
        monster = self.unit('A_4014_5', 2, 0, .20)
        monster.update(hp=100000, hp_max=100000, ap=5000)
        battle = self.battle(enemies=[monster])
        owner, foe = battle.a[0], battle.b[0]
        self.assertTrue(battle._apply_native_skill(owner, battle.b))
        self.assertEqual(battle._buff(foe, 'stun').round, 2)
        self.assertEqual(len(battle.a), 2)
        self.assertTrue(battle._apply_native_skill(owner, battle.b, 'leader_skill'))
        self.assertTrue(battle._buff(foe, 'camille_wild'))

        hero = self.unit('A_1001_5', 2, 0, .25)
        monster = self.unit('A_4014_5', 2, 0, .20)
        # Keep both targets alive until Smite so this also covers hero preference.
        hero.update(hp=100000, hp_max=100000, ap=100)
        monster.update(hp=900000, hp_max=900000, ap=9000)
        battle = self.battle(enemies=[monster, hero])
        owner = battle.a[0]
        foe_monster, foe_hero = battle.b
        self.assertTrue(battle._apply_native_skill(owner, battle.b))
        self.assertIsNotNone(battle._buff(foe_hero, 'stun'))
        self.assertIsNone(battle._buff(foe_monster, 'stun'))
        self.assertTrue(battle._apply_native_skill(owner, battle.b, 'leader_skill'))
        self.assertIsNotNone(battle._buff(foe_hero, 'camille_wild'))
        self.assertIsNone(battle._buff(foe_monster, 'camille_wild'))

    def test_percent_hp_damage_never_crits_by_default(self):
        battle = self.battle(enemies=[self.unit('A_1028_6', 2, 0, .20)])
        owner, target = battle.a[0], battle.b[0]
        owner['new_4attrs']['crit'] = 999999
        owner['new_4attrs']['hit'] = 999999
        target['new_4attrs']['tough'] = 0
        target['new_4attrs']['flee'] = 0
        target.update(hp=100000, hp_max=100000)
        rolls = []
        original_roll = battle._roll_attack
        def spy_roll(attacker, foe, **kwargs):
            mult = original_roll(attacker, foe, **kwargs)
            rolls.append((bool(kwargs.get('no_crit')), mult))
            return mult
        with patch.object(battle, '_roll_attack', side_effect=spy_roll):
            self.assertTrue(battle._apply_native_skill(owner, battle.b))
        no_crit_rolls = [mult for no_crit, mult in rolls if no_crit]
        self.assertEqual(len(no_crit_rolls), 2)
        self.assertTrue(all(mult == 1 for mult in no_crit_rolls))

        maokai = self.unit('A_1205_6', 1, 0, .80, leader=True)
        maokai['new_4attrs']['crit'] = 999999
        maokai['new_4attrs']['hit'] = 999999
        foe = self.unit('A_1028_6', 2, 0, .20)
        foe['new_4attrs']['tough'] = 0
        foe['new_4attrs']['flee'] = 0
        foe.update(hp=100000, hp_max=100000)
        mbattle = SkillCompleteBattle([maokai], [foe], config=self.cfg)
        mrolls = []
        morig = mbattle._roll_attack
        def mspy(attacker, victim, **kwargs):
            mult = morig(attacker, victim, **kwargs)
            mrolls.append((bool(kwargs.get('no_crit')), mult))
            return mult
        with patch.object(mbattle, '_roll_attack', side_effect=mspy):
            self.assertTrue(mbattle._apply_native_skill(mbattle.a[0], mbattle.b, 'leader_skill'))
        self.assertEqual(mrolls, [(True, 1)])

    def test_fmvp_requires_alive_crossing_and_has_opening_readiness(self):
        battle = self.battle()
        owner, source = battle.a[0], battle.b[0]
        owner.update(hp=510, hp_max=1000, _skill_cd_b=0)
        battle._injured(owner, 21, 3, source=source, derived=True)
        self.assertEqual(owner['hp'], 489)
        self.assertEqual(battle._buff(owner, 'purify').value, 1)
        self.assertEqual(battle._buff(owner, 'bless').round, 2)
        self.assertGreaterEqual(battle._buff_value(owner, 'shield'), 500)
        self.assertEqual(owner['_skill_cd_b'], 1)
        battle._remove_buff(owner, 'shield')
        owner['hp'] = 510
        battle._tick_slot_cd(owner, '_skill_cd_b')
        self.assertEqual(owner['_skill_cd_b'], 0)
        battle._injured(owner, 21, 3, source=source, derived=True)
        self.assertEqual(battle._buff_value(owner, 'shield'), 0)
        owner['hp'] = 510
        battle._tick_slot_cd(owner, '_skill_cd_b')
        self.assertEqual(owner['_skill_cd_b'], -1)
        battle._injured(owner, 21, 3, source=source, derived=True)
        self.assertGreaterEqual(battle._buff_value(owner, 'shield'), 500)
        self.assertEqual(owner['_skill_cd_b'], 1)

        battle = self.battle()
        owner, source = battle.a[0], battle.b[0]
        owner.update(hp=510, hp_max=1000)
        battle._injured(owner, 510, 3, source=source, derived=True)
        self.assertEqual(owner['hp'], 0)
        self.assertFalse(battle._buff(owner, 'bless'))
        self.assertFalse(owner.get('_camille_fmvp_fired'))

    def test_wild_form_keeps_demonblade_endless_rage_on_lethal_hit(self):
        battle = self.battle(enemies=[self.unit('A_1803_6', 2, 0, .2)])
        owner, target = battle.a[0], battle.b[0]
        self.assertTrue(battle._apply_native_skill(owner, battle.b, 'leader_skill'))
        self.assertTrue(battle._buff(target, 'camille_wild'))
        target['hp'] = 1
        battle._injured(target, 1000, 3, source=owner, derived=True)
        self.assertEqual(target['hp'], 1)
        self.assertTrue(battle.demon_fury(target))

    def test_wild_form_blocks_direct_on_hit_passives_without_blocking_basic_damage(self):
        for aid in ('A_1086_6', 'A_1103_6'):
            with self.subTest(aid=aid):
                battle = self.battle(enemies=[self.unit(aid, 2, 0, .2)])
                owner, transformed = battle.a[0], battle.b[0]
                self.assertTrue(battle._apply_native_skill(owner, battle.b, 'leader_skill'))
                self.assertTrue(battle._buff(transformed, 'camille_wild'))
                owner.update(hp=100000, hp_max=100000)
                with (patch.object(battle, '_roll_attack', return_value=1),
                      patch.object(battle, 'six_next_raw', wraps=battle.six_next_raw) as lunar,
                      patch.object(battle, 'six_next_command_void', wraps=battle.six_next_command_void) as command):
                    battle._basic_attack(transformed, owner)
                self.assertLess(owner['hp'], 100000)
                lunar.assert_not_called()
                command.assert_not_called()
                self.assertIsNone(battle._buff(owner, 'silence'))
