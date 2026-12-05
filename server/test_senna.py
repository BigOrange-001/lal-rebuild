import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from battle_engine import base_unit
from gateway import load_game_config
from manual_ability_sim import SkillCompleteBattle
from mod_packages import ModCatalog
from senna import AID, SKILLS, NORMAL


class SennaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1]
        cls.cfg = load_game_config(root / 'config/reconstruction/full-config.json')['cfg']
        cls.aid = AID

    def test_builtin_roster_media_and_recruitment_without_mods(self):
        from orange_ascension_104 import builtin_asset
        cfg = self.cfg
        hero = cfg['avatar'][AID]
        self.assertEqual(hero['name'], '赛娜')
        self.assertEqual(hero['pl'][10:14], [*SKILLS[:2], 'E_008', SKILLS[2]])
        for pool in ('advanced', 'vip'):
            cards = cfg['summon_calibration']['pools'][pool]['qualities']['orange']['cards']
            self.assertEqual(sum(c['id'] == AID and c['weight'] > 0 for c in cards), 1)
        activity = cfg['ploy_system_simple']['extract_avatar']['activity_pool']
        self.assertEqual(sum(c.get('aid') == AID for c in activity), 1)
        assets = [a for a in cfg['mod_runtime']['assets'] if a['packageId'] == 'builtin.senna']
        self.assertEqual({a['alias'] for a in assets}, {hero['res'], hero['res'] + '_icon0000'})
        for row in assets:
            data, mime = builtin_asset(cfg, row['contentDigest'], row['path'])
            self.assertEqual((len(data), mime), (row['bytes'], 'image/png'))

    def test_senna_and_varus_follow_standalone_skin_acquisition(self):
        from empyrean_varus import AID as varus
        from recruit_exchange import daily_orange_pool
        from roguelite_abyss import candidates, is_skin, unlocked_pool
        cfg = self.cfg
        peer = 'A_1806_6'  # Champion Kai'Sa, an existing six-star-only skin.
        simple = cfg['system_simple']
        ploy = cfg['ploy_system_simple']['extract_avatar']
        for aid in (AID, varus):
            with self.subTest(aid=aid):
                self.assertEqual(cfg['avatar'][aid]['hero_category_104'], 'skin')
                self.assertIn(aid, simple['skin_hero_ids'])
                self.assertIn(aid, cfg['summon_calibration']['normalization']['skin_hero_ids'])
                self.assertIn(aid, simple['vip_daily_pack_pools_105']['skin_orange'])
                self.assertNotIn(aid, simple['vip_daily_pack_pools_105']['ordinary_orange'])
                self.assertNotIn(aid, daily_orange_pool(cfg))
                for pool in ('normal', 'advanced', 'vip'):
                    rows = cfg['summon_calibration']['pools'][pool]['qualities']['orange']['cards']
                    weights = lambda key: [row['weight'] for row in rows if row['id'] == key]
                    self.assertEqual(weights(aid), weights(peer))
                self.assertEqual([r['weight'] for r in ploy['activity_pool'] if r.get('aid') == aid],
                                 [r['weight'] for r in ploy['activity_pool'] if r.get('aid') == peer])
                self.assertTrue(is_skin(aid, cfg))
                self.assertIn(aid, simple['roguelite_abyss']['enemy_skin_orange'])
                self.assertNotIn(aid, unlocked_pool({}, cfg)[2])
                old_save = {'avatars': {'owned-card': {'aid': aid}}}
                self.assertIn(aid, unlocked_pool(old_save, cfg)[2])
                run = {'difficulty': 3, 'pool': {}, 'seed': 0}
                node = {'type': 'boss', 'act': 2, 'id': '2-1'}
                offered = set()
                for seed in range(100):
                    run['seed'] = seed
                    offered.update(r['aid'] for r in candidates(old_save, run, node, cfg)['options'])
                    if aid in offered:
                        break
                self.assertIn(aid, offered)
                old_save['avatars'].clear()
                self.assertIn(aid, unlocked_pool(old_save, cfg)[2])

    def test_legacy_pack_keeps_its_existing_hero_id(self):
        directory = Path(__file__).resolve().parents[1] / 'examples/mods/senna'
        with ZipFile(directory / 'senna.lalhero') as project, ZipFile(directory / 'senna.heropack') as pack:
            draft = json.loads(project.read('manifest/project.json'))
            self.assertEqual(draft['data']['heroes'], json.loads(pack.read('heroes.json')))
        with tempfile.TemporaryDirectory() as tmp:
            catalog = ModCatalog(Path(tmp), {'cfg': self.cfg})
            installed = catalog.install(directory / 'senna.heropack')
            compiled = catalog.compile({'cfg': self.cfg}, [{k: installed[k] for k in ('packageId', 'version', 'digest')}])
        rows = compiled.document['cfg']['avatar']
        self.assertEqual(rows[AID]['name'], '赛娜')
        self.assertEqual(rows['A_180000_6']['pl'][10], NORMAL)

    def fight(self, rank=1):
        def make(aid, team, line, position, leader=False):
            unit = base_unit(self.cfg, aid, 1, rank, line, .5, leader, team)
            unit.update(pos=position, hp=20000, hp_max=40000, ap=1000)
            return unit
        allies = [make(self.aid, 1, 0, 1000, True), make('A_1001_5', 1, 0, 800),
                  make('A_1001_5', 1, 0, 1400), make('A_1001_5', 1, 1, 900)]
        foes = [make('A_1001_5', 2, line, 400) for line in (0, 1)]
        for foe in foes:
            foe.update(hp=100000, hp_max=100000)
        return SkillCompleteBattle(allies, foes, config=self.cfg)

    def test_builtin_card_preserves_soul_and_bond_highlights(self):
        self.assertEqual(self.cfg['avatar'][self.aid]['tl'][1], 2)
        terms = self.cfg['avatar'][self.aid]['tipTerms105']
        self.assertNotEqual(terms['赦魂'], terms['魂契'])
        self.assertIn('协攻', terms)
        for sid in SKILLS:
            row = self.cfg['skill'][sid]
            with self.subTest(skill=sid):
                keywords = {term for term in terms if term in row['info']}
                self.assertEqual({name for name, note in row['tipNotes105'] if note}, keywords)

    def test_beam_geometry_rank_and_bond(self):
        for rank, heal, damage in ((1, .9, 1.35), (10, 1.8, 2.7)):
            b = self.fight(rank)
            owner, front, rear, side = b.a
            self.assertEqual(owner['tpl'][3:5], [350, 850])
            self.assertEqual(owner['skill']['pl'][:2], [1, 2])
            self.assertEqual(owner['leader_skill']['pl'][:2], [0, 3])
            with patch.object(b, 'hit', return_value=True) as strike:
                self.assertTrue(b._apply_native_skill(owner, b.b))
            self.assertEqual([u['hp'] for u in (owner, front)], [20000 + int(1000 * heal)] * 2)
            self.assertIs(owner['_senna_partner'], front)
            self.assertEqual((rear['hp'], side['hp']), (20000, 20000))
            self.assertAlmostEqual(strike.call_args.args[2], damage)
            self.assertIs(strike.call_args.args[1], b.b[0])
            self.assertEqual(strike.call_count, 1)

    def test_assists_stacks_and_range_fallback(self):
        b = self.fight()
        owner, ally, rear, offlane = b.a
        enemy = b.b[0]
        owner['_senna_partner'] = ally
        owner['_skill_cd_leader'] = 9
        with patch.object(b, '_roll_attack', return_value=1):
            for _ in range(3):
                b._basic_attack(ally, enemy)
            self.assertEqual(owner.get('_senna_used', 0), 0)
            self.assertGreater(owner['hp'], 20000)
            self.assertEqual(owner['hp'], ally['hp'])
            self.assertEqual(owner['_senna_souls'], 3)
            self.assertEqual((b._get_damage(owner), b._get_crit(owner), b._get_range(owner)), (1150, 600, 925))
            enemy['pos'] = 0
            for _ in range(3):
                b._basic_attack(ally, enemy)
            self.assertEqual(owner['_senna_shots'], 5)
            b._basic_attack(offlane, enemy)
            self.assertEqual(owner['_senna_shots'], 5)
            b.round_index += 1
            b._basic_attack(rear, enemy)
            self.assertEqual(owner['_senna_shots'], 6)
        with patch.object(b, '_roll_attack', return_value=0):
            b._basic_attack(rear, enemy)
            self.assertEqual(owner['_senna_shots'], 6)
            b._basic_attack(owner, enemy)
            self.assertEqual((owner['_senna_shots'], owner['_senna_souls']), (7, 6))

    def test_bond_fires_on_partner_miss_even_from_another_lane(self):
        b = self.fight()
        owner, front, rear, side = b.a
        front['pos'] = rear['pos'] = 3000
        b._apply_native_skill(owner, b.b)
        self.assertIs(owner['_senna_partner'], side)
        owner_before, side_before = owner['hp'], side['hp']
        with patch.object(b, '_roll_attack', side_effect=[0, 1]):
            b._basic_attack(side, b.b[0])
        self.assertEqual((owner['_senna_souls'], owner['_senna_shots']), (1, 1))
        self.assertEqual(owner.get('_senna_used', 0), 0)
        self.assertGreater(side['hp'], side_before)
        self.assertEqual(owner['hp'] - owner_before, side['hp'] - side_before)

    def test_focus_uses_a_basic_hit_and_never_stacks_on_a_miss(self):
        from winter_skin_battle_106 import lane_focus
        b = self.fight()
        owner, friend = b.a[:2]
        target = b.b[0]
        owner['_senna_partner'] = friend
        with patch.object(b, '_roll_attack', return_value=1):
            lane_focus(b, friend, target)
        self.assertEqual((owner['_senna_souls'], owner['_senna_shots']), (1, 1))
        with patch.object(b, '_roll_attack', return_value=0):
            lane_focus(b, friend, target)
        self.assertEqual((owner['_senna_souls'], owner['_senna_shots']), (1, 2))

    def test_both_focus_commands_issue_one_basic_per_eligible_ally(self):
        from winter_skin_battle_106 import lane_focus
        for native in (True, False):
            for linked in (True, False):
                with self.subTest(native=native, linked=linked):
                    b = self.fight()
                    owner, friend, rear, side = b.a
                    target = b.b[0]
                    friend['pos'] = side['pos'] = target['pos'] + 10
                    rear['pos'] = 3000
                    if linked:
                        owner['_senna_partner'] = friend
                    with patch.object(b, '_roll_attack', return_value=1), patch.object(
                            b, '_basic_attack', wraps=b._basic_attack) as basic:
                        if native:
                            friend['skill'] = {'pl': [0, 0, 1000, 0, 0, 1],
                                               'skills': [['focus_fire', 'FX']]}
                            self.assertTrue(b._apply_native_skill(friend, b.b))
                        else:
                            lane_focus(b, friend, target)
                    direct = [id(c.args[0]) for c in basic.call_args_list if c.kwargs.get('focus')]
                    assists = [id(c.args[0]) for c in basic.call_args_list if not c.kwargs.get('focus')]
                    self.assertCountEqual(direct, [id(owner), id(friend)])
                    self.assertEqual(assists, [id(owner)])
                    self.assertTrue(all(c.args[1] is target for c in basic.call_args_list))
                    self.assertEqual((owner['_senna_souls'], owner['_senna_shots']), (2, 2))
                    self.assertEqual(owner.get('_senna_used', 0), 0 if linked else 1)

    def test_mutually_bound_sennas_end_the_assist_chain(self):
        b = self.fight()
        first, second = b.a[:2]
        second['skillB'] = first['skillB']
        second['pos'] = b.b[0]['pos'] + 10
        first['_senna_partner'], second['_senna_partner'] = second, first
        with patch.object(b, '_roll_attack', return_value=1):
            b._basic_attack(first, b.b[0])
        self.assertEqual([u['_senna_shots'] for u in (first, second)], [2, 1])
        self.assertTrue(all(not u.get('_senna_assisting') and not u.get('_senna_used')
                            for u in (first, second)))

    def test_lucian_counts_each_pistol_as_a_basic_even_on_focus_fire(self):
        for focus in (False, True):
            for rolls, linked, expected_assists in (([1, 1], False, 2), ([1, 0], False, 1),
                                                    ([0, 1], False, 1), ([0, 0], False, 0),
                                                    ([0, 0], True, 2)):
                with self.subTest(focus=focus, rolls=rolls, linked=linked):
                    b = self.fight()
                    senna, ally = b.a[:2]
                    target = b.b[0]
                    lucian = base_unit(self.cfg, 'A_1136_6', 1, 1, 0, .5, False, 1)
                    ally.update(aid=lucian['aid'], skillB=lucian['skillB'], tpl=lucian['tpl'],
                               pos=target['pos']+10, _skill_cd=5, _skill_cd_leader=5)
                    if linked:
                        senna['_senna_partner'] = ally
                    b._emit_mod_event(ally, 'skill_cast', ally)
                    b.state(ally)['master_vigilance'] = 3
                    shots = iter(rolls)
                    def roll(source, victim, **kwargs):
                        if source is ally and b._context(ally)['kind'] == 'basic':
                            return next(shots)
                        return 1
                    with patch.object(b, '_roll_attack', side_effect=roll), patch.object(
                            b, '_emit_mod_event', wraps=b._emit_mod_event) as events:
                        if focus:
                            b._focus_fire([ally], target)
                        else:
                            b._basic_attack(ally, target)
                    basic = [c for c in events.call_args_list if c.args[0] is ally and c.args[1]=='basic_attack']
                    self.assertEqual(len(basic), 2)
                    self.assertEqual(senna.get('_senna_shots', 0), expected_assists)
                    self.assertEqual(senna.get('_senna_used', 0), 0 if linked else expected_assists)
                    self.assertEqual((ally['_skill_cd'], ally['_skill_cd_leader']), (5-sum(rolls),)*2)
                    self.assertNotIn('master_double_shot', b.state(ally))

    def test_lucian_retargets_second_shot_and_resolves_vigilance_once(self):
        b = self.fight()
        ally = b.a[1]
        first, next_target = b.b
        lucian = base_unit(self.cfg, 'A_1136_6', 1, 1, 0, .5, False, 1)
        ally.update(aid=lucian['aid'], skillB=lucian['skillB'], tpl=lucian['tpl'])
        first['hp'] = 1
        next_target['line'] = first['line']
        b.state(ally).update(master_double_shot=True, master_vigilance=2)
        with patch.object(b, '_roll_attack', return_value=1), patch.object(
                b, '_native_damage', wraps=b._native_damage) as hits:
            b._basic_attack(ally, first)
            b._basic_attack(ally, next_target)
        shots = [(id(c.args[1]), *c.args[2:4]) for c in hits.call_args_list if c.args[0] is ally]
        self.assertEqual(shots, [(id(first), 1, 1), (id(next_target), .75, 1),
                                 (id(next_target), 1.9, 2), (id(next_target), 1, 1)])

    def test_eighth_shot_cleanse_shield_kills_and_cooldown(self):
        b = self.fight()
        owner = b.a[0]
        owner.update(_senna_shots=7, _senna_souls=7, _skill_cd_leader=-1)
        b._add_buff(owner, 'silence', 2, 0, source=b.b[1])
        b.b[1]['hp'] = 1
        with patch.object(b, '_roll_attack', return_value=1):
            b._basic_attack(owner, b.b[0])
        self.assertIsNone(b._buff(owner, 'silence'))
        self.assertEqual(b._purify_layers(owner), 1)
        self.assertEqual((owner['_senna_shots'], owner['_senna_souls'], owner['_skill_cd_leader']), (0, 9, 3))
        self.assertEqual([b._buff_value(u, 'shield') for u in b.a], [2310]*4)
        self.assertEqual(b.b[1]['hp'], 0)
        owner.update(_senna_shots=8, _skill_cd_leader=0)
        with patch.object(b, '_roll_attack', return_value=1):
            b._run_unit_turn(owner, {1:b.a, 2:b.b}, 1)
        self.assertEqual(owner['_skill_cd_leader'], 3)
