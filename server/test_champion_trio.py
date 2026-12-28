"""Focused combat contracts using the shipped rows and the normal manual-skill pipeline."""
import hashlib
import unittest
from unittest.mock import patch

from battle_engine import base_unit
from bonds_104 import profile_bonds, apply_stats
from champion_trio import FIORA, IRELIA, LEBLANC, BASE_HEROES, CHAMPIONS, BOND
from champion_trio_battle import image, pre_action, finish_images
from gateway import load_game_config
from manual_ability_sim import SkillCompleteBattle
from mod_packages import validate_media
from orange_ascension_104 import builtin_asset
from prepared_config import SOURCE

FOE = 'A_1001_5'


class SummitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = load_game_config(SOURCE)['cfg']

    def unit(self, aid, side, lane, pos, form=None):
        u = base_unit(self.cfg, aid, 99, 10, lane, .8, True, side,
                      overrides={'battle_form': form} if form else None)
        u.update(pos=pos, hp=200000, hp_max=200000, new_4attrs=dict(crit=0, flee=0, hit=0, tough=0))
        return u

    def setup_fight(self, aid, lanes=(0,), allies=(), side=1, bond=False, form=None, foe_aid=FOE):
        units = [self.unit(aid, side, 0, 1750 if side==1 else 1250, form)]
        units += [self.unit(k, side, lane, 1900 if side==1 else 1100) for k, lane in allies]
        if bond:
            units[0]['bonds_104'] = [BOND]
        foes = [self.unit(foe_aid, 3-side, lane, 1050+100*i if side==1 else 1950-100*i)
                for i,lane in enumerate(lanes)]
        self.b = SkillCompleteBattle(*((units,foes) if side==1 else (foes,units)), config=self.cfg, trace_abilities=True)
        self.b.round_index=0
        roll=patch.object(self.b, '_roll_attack', return_value=1)
        roll.start()
        self.addCleanup(roll.stop)
        self.us, self.foes = (self.b.a,self.b.b) if side==1 else (self.b.b,self.b.a)
        self.hero=self.us[0]
        return self.hero

    def cast(self, captain=False):
        return self.b._apply_native_skill(self.hero,self.foes,'leader_skill' if captain else 'skill')

    def events(self, kind):
        return [e for e in self.b.ability_events if e['kind']==kind]

    def tick(self):
        self.b.round_index+=1
        self.b._on_round_start()

    def test_registration_and_growth(self):
        cfg=self.cfg
        for aid,rate in [(FIORA,3.),(IRELIA,2.8),(LEBLANC,4.4)]:
            row=cfg['avatar'][aid]
            self.assertNotEqual(row['res'], cfg['avatar'][BASE_HEROES[aid]]['res'])
            self.assertEqual(cfg['system_simple']['skin_hero_ids'].count(aid),1)
            self.assertEqual(len(cfg['system_simple']['equipment_bonds_104'][aid]),2)
            self.assertIn(aid,cfg['system_simple']['roguelite_abyss']['enemy_skin_orange'])
            for pool in ('advanced','vip','normal'):
                rows=cfg['summon_calibration']['pools'][pool]['qualities']['orange']['cards']
                self.assertEqual(sum(r['id']==aid for r in rows),int(pool!='normal'))
            self.assertEqual([cfg['skill'][row['pl'][i]]['pl'][:2] for i in (10,11,13)],[[0,1],[1,3],[0,0]])
            self.assertAlmostEqual(self.unit(aid,1,0,2200)['skill']['skills'][0][4],rate)

    def test_all_six_champions_load_distinct_portraits_and_framed_icons(self):
        art = {'A_1810_6': 'RAKAN', 'A_1806_6': 'KAISA', 'A_1805_6': 'CAMILLE',
               FIORA: 'FIORA', IRELIA: 'IRELIA', LEBLANC: 'LEBLANC'}
        self.assertEqual(set(art), CHAMPIONS)
        hashes = set()
        for aid, name in art.items():
            res = self.cfg['avatar'][aid]['res']
            self.assertEqual(res, 'MOD_CHAMPION_' + name + '_6')
            for role, alias, size in [('portrait', res, (600, 300)), ('icon', res + '_icon0000', (160, 160))]:
                with self.subTest(alias=alias):
                    rows = [r for r in self.cfg['builtin_assets_104']['assets'] if r['alias'] == alias]
                    self.assertEqual(len(rows), 1)
                    entry = rows[0]
                    self.assertEqual([r for r in self.cfg['mod_runtime']['assets'] if r['alias'] == alias], rows)
                    self.assertEqual(entry['role'], role)
                    raw, mime = builtin_asset(self.cfg, entry['contentDigest'], entry['path'])
                    self.assertEqual(mime, 'image/png')
                    self.assertEqual(len(raw), entry['bytes'])
                    self.assertEqual(hashlib.sha256(raw).hexdigest(), entry['sha256'])
                    hashes.add(entry['sha256'])
                    decoded = validate_media(raw, entry['path'])
                    for info in (entry, decoded):
                        self.assertEqual((info['width'], info['height']), size)
                        if role == 'icon':
                            self.assertEqual(info['cardFrame'], [24, 16, 112, 128])
        self.assertEqual(len(hashes), 12)
        with self.assertRaises(ValueError):
            builtin_asset(self.cfg, self.cfg['champion_trio']['media']['digest'], 'missing.png')

    def test_summit_requires_five_deployed_and_one_distinct_enabled_global_slot(self):
        simple=self.cfg['system_simple']
        self.assertTrue({'champion_twins_106','rakan_champion_107'}.isdisjoint(b['id'] for b in simple['bonds_104']))
        self.assertTrue({'璀璨登场','巅峰赛场','冠军野王'} <= {b['name'] for b in simple['bonds_104']})
        nodes=[k for k,v in simple['dn'].items() if len(v)>5 and v[5]=='all']
        for reserve in CHAMPIONS:
            ids=[a+'|1' for a in sorted(CHAMPIONS-{reserve})]
            bench=reserve+'|1'
            p={'avatars':{i:{'aid':i.split('|')[0]} for i in ids+[bench]},'attrs':{'dn':{}},'team':[ids+[None]]}
            def on(i):
                return [b for b in profile_bonds(self.cfg,p,i) if b['id']==BOND]
            for dn in ({},{nodes[0]:[0,bench]},{nodes[0]:[1,ids[0]]}):
                p['attrs']['dn']=dn
                self.assertFalse(on(ids[0]))
            p['attrs']['dn']={nodes[0]:[1,bench]}
            self.assertFalse(on(bench))
            for i in ids:
                bonds = on(i)
                self.assertEqual(len(bonds),1)
                aid = i.split('|')[0]
                rates = bonds[0]['benefits'][aid.rsplit('_',1)[0]]['stats']
                stats = dict.fromkeys(('hp','ap','de_ph','de_ma','hit','flee','crit','tough'), 10000)
                expected = {key: 10000 + round(10000 * rates.get(key, 0)) for key in stats}
                apply_stats(stats, aid, bonds)
                self.assertEqual(stats, expected, aid)
            if len(nodes)>1:
                p['attrs']['dn'][nodes[1]]=[1,ids[-1]]
                p['team'][0][4]=None
                self.assertFalse(on(ids[0]))

    def test_summit_rakan_adds_a_separate_feather_to_the_aid_target(self):
        from champion_rakan_battle import SHIELD_PREFIX

        for active in (False, True):
            rakan = self.setup_fight('A_1810_6', allies=[(FOE, 0)], bond=active)
            ally = self.us[1]
            def layers(unit):
                return [v.value for k,v in unit['_buffs'].items() if k.startswith(SHIELD_PREFIX)]
            feather, = layers(rakan)
            self.b._add_buff(ally, 'stun', 1)
            self.assertEqual(len(layers(ally)), 2 if active else 1)
            if active:
                self.assertEqual(layers(ally)[1], feather)
            self.assertEqual(len(layers(rakan)), 2)
            self.b._add_buff(ally, 'silence', 1)
            self.assertEqual(len(layers(ally)), 2 if active else 1)

    def test_summit_rain_waits_for_fmvp_and_keeps_the_normal_trophy_turn(self):
        for form in ('balanced', 'spec1', 'spec2'):
            for active in (False, True):
                with self.subTest(form=form, bond=active):
                    hero = self.setup_fight('A_1805_6', bond=active, form=form)
                    self.assertTrue(self.cast())
                    cup = self.us[-1]
                    self.assertIsNot(cup, hero)
                    self.assertFalse(self.b._buff(cup,'bless'))
                    self.assertEqual(self.b._purify_layers(hero), 0)
                    hero['hp'] = 110000
                    # The defensive form shields Camille when she engages.
                    damage = self.b._buff_value(hero, 'shield') + 10000
                    self.b._injured(hero, damage, 3, source=self.foes[0], derived=True)
                    self.assertEqual(hero['hp'], 140000 if active else 100000)
                    self.assertEqual(self.b._purify_layers(hero), 3 if active else 1)
                    self.assertEqual(bool(self.b._buff(cup,'bless')), active)
                    self.assertEqual((cup['_skill_cd'], self.b._buff(cup,'summon').round), (1,5))
                    self.b._run_unit_turn(cup, {1:self.us, 2:self.foes}, 1)
                    self.assertEqual(cup['_skill_cd'], 0)
                    self.assertEqual(hero['hp'], 140000 if active else 100000)
                    self.b._run_unit_turn(cup, {1:self.us, 2:self.foes}, 1)
                    self.assertEqual(hero['hp'], 180000 if active else 140000)

    def test_summit_rain_preserves_lifesteal_and_aid_on_the_triggering_hit(self):
        from champion_rakan_battle import SHIELD_PREFIX

        hero = self.setup_fight('A_1805_6', allies=[('A_1810_6',0)], bond=True, foe_aid=IRELIA)
        self.assertTrue(self.cast())
        source = self.foes[0]
        source['hp'] = 50000
        hero['hp'] = 120000
        receipt = {}
        with self.b.context(source, 'basic'):
            self.b._injured(hero, 20000, 3, source=source, receipt=receipt)
        self.assertEqual(receipt['actual'], 20000)
        self.assertEqual(source['hp'], 58000)
        self.assertTrue(any(k.startswith(SHIELD_PREFIX) for k in hero['_buffs']))
        self.assertEqual(hero['hp'], 140000)

    def test_summit_fmvp_uses_one_injured_trophy_or_none(self):
        for count in (0, 2):
            hero = self.setup_fight('A_1805_6', bond=True)
            self.foes[0].update(hp=2000000, hp_max=2000000)
            for _ in range(count):
                self.assertTrue(self.cast())
            if count:
                first, second = self.us[-2:]
                first.update(hp=40000, hp_max=50000)
                second.update(hp=60000, hp_max=200000)
            self.b._injured(hero, 110000, 3, source=self.foes[0], derived=True)
            self.assertEqual(hero['hp'], 130000 if count else 90000)
            self.assertEqual(self.b._purify_layers(hero), 3 if count else 1)
            if count:
                self.assertEqual((first['hp'], second['hp']), (40000, 100000))
                self.assertFalse(self.b._buff(first,'bless'))
                self.assertTrue(self.b._buff(second,'bless'))
                self.b._remove_buff(hero, 'shield')
                self.b._injured(hero, 40000, 3, source=self.foes[0], derived=True)
                self.assertEqual(hero['hp'], 90000)
                self.assertEqual(second['hp'], 100000)

    def test_summit_duel_executes_only_after_a_solo_hit(self):
        for form in ('balanced', 'spec1', 'spec2'):
            for solo in (False, True):
                left = []
                for active in (False, True):
                    self.setup_fight(FIORA, allies=[] if solo else [(FOE, 0)], bond=active, form=form)
                    self.foes[0]['hp'] = 150000
                    self.assertTrue(self.cast())
                    left.append(self.foes[0]['hp'])
                self.assertGreater(left[1], 0)
                self.assertEqual(left[0]-left[1], int((200000-left[0])*.15) if solo else 0)
        self.setup_fight(FIORA, bond=True)
        self.foes[0]['hp'] = 150000
        self.b._roll_attack.return_value = 0
        self.cast()
        self.assertEqual(self.foes[0]['hp'], 150000)

    def test_summit_chase_hits_lowest_health_ratio_once_per_round(self):
        hero = self.setup_fight(IRELIA, (0,0,0,1), bond=True, form='spec2')
        self.cast(True)
        front, rear, weak, remote = self.foes
        rear.update(hp_max=40000, hp=35000)
        weak['hp'], remote['hp'] = 90000, 5000
        def attack(unit):
            with self.b.context(unit, 'basic'):
                self.b._injured(hero, 10000, 1, source=unit)
        with patch.object(self.b, 'hit', wraps=self.b.hit) as hit:
            attack(front)
            self.assertEqual(hit.call_count, 2)
            self.assertIs(hit.call_args.args[1], weak)
            self.assertEqual(hit.call_args.args[2:4], (1.8, 1))
            attack(rear)
            self.assertEqual(hit.call_count, 3)
            self.tick()
            attack(front)
            self.assertEqual(hit.call_count, 5)
        self.assertEqual(len(self.events('summit_counter')), 3)
        self.assertEqual(sum(hero['_summit_encore']['counts'].values()), 3)

    def test_summit_tour_echoes_once_per_image_and_keeps_finale(self):
        for form, rate in [('balanced',4.4), ('spec1',7.2), ('spec2',3)]:
            hero = self.setup_fight(LEBLANC, (1,1,2), bond=True, form=form)
            self.foes[1]['hp'] = 90000
            image(self.b, hero, 2, 1800)
            with patch.object(self.b, 'hit', return_value=True) as hit:
                self.cast()
                finish_images(self.b, hero)
                self.assertEqual(hit.call_count, 5)
                for call, foe in zip(hit.call_args_list[1:3], self.foes[1:]):
                    self.assertIs(call.args[1], foe)
                    self.assertAlmostEqual(call.args[2], rate*.3)
                    self.assertEqual(call.args[3], 2)
            self.assertEqual(len(self.events('summit_finale')), 2)

    def test_all_six_reserves_match_the_native_panel(self):
        from test_stat_power_103 import StatPower103Tests
        StatPower103Tests.setUpClass()
        native=StatPower103Tests()
        node=next(k for k,v in self.cfg['system_simple']['dn'].items() if len(v)>5 and v[5]=='all')
        for reserve in sorted(CHAMPIONS):
            with self.subTest(reserve=reserve):
                ids=[a+'|1' for a in sorted(CHAMPIONS-{reserve})]
                bench=reserve+'|1'
                profile={'avatars':{i:{'aid':i.split('|')[0],'lv':99,'slv':10,'phase':0} for i in ids+[bench]},
                         'attrs':{'dn':{node:[1,bench,[0]*6]},'team_num':0}, 'team':[ids+[None]],
                         'my_equips':{},'as_equips':[[] for _ in range(6)]}
                native.compare(profile)

    def test_reserve_uses_its_own_unlocked_form_before_the_node_rate(self):
        from gameplay_roster import GameplayRosterEquipment
        from test_stat_power_103 import StatPower103Tests
        StatPower103Tests.setUpClass()
        native = StatPower103Tests()
        node = next(k for k,v in self.cfg['system_simple']['dn'].items() if len(v)>5 and v[5]=='all')
        bench, active = LEBLANC+'|1', FIORA+'|2'
        profile = {'avatars': {bench: {'aid': LEBLANC, 'lv': 99},
                               active: {'aid': FIORA, 'lv': 99}},
                   'attrs': {'dn': {node: [1, bench, [0]*6]}, 'team_num': 0},
                   'team': [[active]+[None]*5], 'my_equips': {}, 'as_equips': [[] for _ in range(6)]}
        roster = GameplayRosterEquipment(None, native.document)
        locked = roster._destiny_team_bonuses(profile)
        native.compare(profile)
        profile['avatars'][bench]['battle_form'] = 'spec2'
        self.assertEqual(roster._destiny_team_bonuses(profile), locked)
        profile['avatars'][bench]['unlocked_forms'] = ['spec2']
        native.compare(profile)
        self.assertLess(roster._destiny_team_bonuses(profile)['hp'], locked['hp'])

    def test_active_cooldown_needs_targets_but_relief_always_cleanses(self):
        h=self.setup_fight(IRELIA,(1,),allies=[(FOE,0)])
        self.assertFalse(self.cast())
        self.assertFalse(self.cast(True))
        self.b._add_buff(h,'silence',3)
        self.b._reline(self.us[1],2)
        self.assertFalse(self.b._buff(h,'silence'))
        self.assertEqual(len(self.events('summit_relief')),1)
        self.assertEqual(h['_summit_guard'],2)
        self.assertFalse(self.events('hit'))

    def test_scheduled_turn_can_cast_both_slots_including_from_an_empty_lane(self):
        for aid in (FIORA, IRELIA, LEBLANC):
            with self.subTest(aid=aid):
                h=self.setup_fight(aid, (1,) if aid==LEBLANC else (0,))
                h.update(_skill_cd=0, _skill_cd_leader=0, _skill_cd_b=0, _skill_cd_book=0)
                self.b._run_unit_turn(h,{1:self.b.a,2:self.b.b},1)
                self.assertEqual((h['_skill_cd'],h['_skill_cd_leader']),(1,3))
                self.assertEqual(h['line'],0)
                self.assertTrue(self.events('hit'))
                if aid==LEBLANC:
                    self.assertEqual(len(self.events('summit_image')),1)
                    self.assertEqual(len(self.events('summit_chain')),2)

    def test_chain_source_death_and_dead_targets(self):
        h=self.setup_fight(LEBLANC,(0,1))
        image(self.b,h,1,1700)
        self.assertTrue(self.cast(True))
        foe=self.foes[0]
        self.b._injured(foe,999999,3,source=h)
        self.tick()
        self.assertFalse(self.b._buff(foe,'stun'))
        self.assertTrue(self.b._buff(self.foes[1],'stun'))
        self.assertTrue(self.cast(True))
        self.b._injured(h,999999,3,source=self.foes[1])
        self.assertFalse(h.get('_summit_images'))
        self.assertFalse(h.get('_summit_chains'))
        previous=len(self.events('hit'))
        self.tick()
        self.assertEqual(len(self.events('hit')),previous)

    def test_fiora_duel_forms_target_count_and_sustain(self):
        for form, hits, rate, shield, healed in [('spec1', 2, 6.4, 30000, 24000),
                                                ('spec2', 3, 2.4, 56000, 40000),
                                                ('balanced', 3, 3.6, 30000, 24000)]:
            with self.subTest(form=form):
                hero = self.setup_fight(FIORA, (0, 0), form=form)
                hero['hp'] = 100000
                self.assertTrue(self.cast())
                self.assertEqual(len(self.events('hit')), hits)
                self.assertEqual(self.events('hit')[-1]['damage_type'], 3)
                self.assertAlmostEqual(hero['skill']['skills'][0][6], rate)
                self.assertEqual(self.b._buff_value(hero,'shield'), shield)
                self.assertEqual(hero['hp'], 100000 + healed)

    def test_irelia_forms_also_apply_to_the_extra_cast(self):
        for form, rate, duration, reduction, counter in [('spec1', 4.5, 1, .30, 1.8),
                                                        ('spec2', 1.8, 2, .50, 3.6)]:
            with self.subTest(form=form):
                hero = self.setup_fight(IRELIA, allies=[(FOE, 0)], form=form)
                self.b._reline(self.us[1], 2, forced=True)
                self.assertEqual(hero['_summit_guard'], duration)
                self.assertAlmostEqual(hero['skill']['skills'][0][4], rate)
                hero['hp'] = 200000
                with self.b.context(self.foes[0], 'basic'):
                    self.b._injured(hero, 10000, 1, source=self.foes[0])
                self.assertEqual(len(self.events('summit_counter')), 1)
                self.assertAlmostEqual(hero['skillB']['skills'][0][6], reduction)
                self.assertAlmostEqual(self.events('hit')[-1]['coefficient'], .8 * counter)
                self.assertTrue(self.cast(True))
                self.assertEqual(hero['_summit_guard'], 2)

    def test_leblanc_form_duration_and_finale_are_private_to_the_owner(self):
        for form, tour, duration, finale in [('spec2', 3, 3, 3.2), ('spec1', 7.2, 1, 1.8),
                                             ('balanced', 4.4, 2, 1.8)]:
            with self.subTest(form=form):
                hero = self.setup_fight(LEBLANC, (1,), form=form)
                self.assertAlmostEqual(hero['skill']['skills'][0][4], tour)
                copy = image(self.b, hero, 1, 1800)
                self.assertEqual(copy['expires'], duration)
                self.foes[0]['hp'] = 100000
                with patch.object(self.b, 'hit', return_value=True) as hit:
                    finish_images(self.b, hero)
                    self.assertAlmostEqual(hit.call_args.args[2], 1.5 * finale)
                for _ in range(duration):
                    self.tick()
                self.assertEqual(len(self.events('summit_finale')), duration)
                self.assertNotIn(1, hero['_summit_images'])

    def test_fiora_front_retarget_and_cleanse(self):
        for side in (1,2):
            h=self.setup_fight(FIORA,(0,0,0),side=side)
            h['hp']=100000
            self.foes[-1]['hp']=1
            start=self.foes[0]['hp']
            self.assertTrue(self.cast())
            self.assertEqual(self.foes[-1]['hp'],0)
            self.assertEqual(self.foes[0]['hp'],start)
            self.assertEqual([e['damage_type'] for e in self.events('hit')],[1,1,3])
            self.assertEqual(self.b._buff_value(h,'shield'),30000)
            self.assertEqual(h['hp'],124000)
            self.b.control(self.foes[0],h,'root',2)
            self.b._add_buff(h,'silence',2)
            self.b._add_buff(h,'weak',2,.2)
            pre_action(self.b,h)
            self.assertFalse(self.b._rooted(h))
            self.assertFalse(self.b._buff(h,'silence'))
            self.assertTrue(self.b._buff(h,'weak'))
            self.b.control(self.foes[0],h,'stun',2)
            self.assertFalse(self.b._buff(h,'stun'))
            self.tick()
            self.b._add_buff(h,'stun',2)
            pre_action(self.b,h)
            self.assertIsNotNone(self.b._buff(h,'stun'))
            self.tick()
            pre_action(self.b,h)
            self.assertIsNone(self.b._buff(h,'stun'))

    def test_fiora_not_alone_and_captain(self):
        h=self.setup_fight(FIORA,allies=[(FOE,0)])
        self.cast()
        self.assertEqual([e['damage_type'] for e in self.events('hit')],[1,1])
        self.assertTrue(self.cast(True))
        self.assertEqual(len(self.events('hit')),6)
        self.assertAlmostEqual(self.b._buff_value(h,'strong'),.35)
        self.b.control(self.foes[0],h,'charm',1)
        self.assertIsNone(self.b._buff(h,'charm'))

    def test_reinforcements_are_forced_from_the_largest_lane(self):
        for side in (1,2):
            h=self.setup_fight(FIORA,(0,1,1,2,2,2),side=side,bond=True)
            self.foes[0]['hp']=100010
            self.cast()
            self.assertEqual([u['line'] for u in self.foes],[0,1,1,2,2,0])
            self.assertEqual(self.b._purify_layers(h),1)
            self.b._reline(self.foes[-1],2,forced=True)
            self.foes[0]['hp']=100010
            self.cast()
            self.assertEqual(self.foes[-1]['line'],2)
            self.assertEqual(len(self.events('summit_reinforcement')),1)

    def test_irelia_guard_reduction_and_independent_counter_bonus(self):
        h=self.setup_fight(IRELIA,(0,0,1))
        self.assertEqual(self.b._get_tough(h),8000)
        self.cast(True)
        self.assertIsNotNone(self.b._buff(h,'taunt'))
        def damage(src,kind='basic'):
            with self.b.context(src,kind):
                self.b._injured(h,10000,1,source=src)
        damage(self.foes[0])
        damage(self.foes[0])
        damage(self.foes[1],'active')
        damage(self.foes[2])
        damage(self.foes[1],'response')
        self.assertEqual(len(self.events('summit_counter')),2)
        self.tick()
        damage(self.foes[0])
        self.tick()
        self.assertEqual(len(self.events('summit_counter')),3)
        for actual,expected in zip(self.events('hit')[-2:],[5.4,7.2]):
            self.assertAlmostEqual(actual['coefficient'],.8*expected)
        damage(self.foes[0])
        self.assertEqual(len(self.events('summit_counter')),3)

    def test_irelia_reacts_once_even_while_controlled_and_keeps_her_cooldown(self):
        h=self.setup_fight(IRELIA,allies=[(FOE,0),(FOE,0),(FOE,0)],bond=True)
        h.update(hp=40000,_skill_cd=2)
        self.b._add_buff(h,'stun',3)
        self.b._add_buff(h,'curse',0,2)
        self.b.control(self.foes[0],h,'root',2)
        self.b._reline(self.us[1],1,forced=True)
        self.assertFalse(self.b._buff(h,'stun') or self.b._buff(h,'curse') or self.b._rooted(h))
        self.assertEqual(h['_skill_cd'],2)
        self.assertEqual(len(self.events('hit')),2)
        self.assertAlmostEqual(h['hp']-40000,(200000-self.foes[0]['hp'])*.5,delta=2)
        self.b._injured(self.us[2],9999999,3,source=self.foes[0])
        self.assertEqual(len(self.events('summit_relief')),1)
        self.tick()
        self.b._injured(self.us[3],9999999,3,source=self.foes[0])
        self.assertEqual(len(self.events('summit_relief')),2)

    def test_single_lane_tour_summons_one_image_in_each_form(self):
        for form, duration, tour, finale in (('balanced',2,4.4,1.8), ('spec1',1,7.2,1.8), ('spec2',3,3.,3.2)):
            for bond in (False, True):
                with self.subTest(form=form, bond=bond):
                    h = self.setup_fight(LEBLANC, (0,0), allies=[(FOE,0)] if bond else [],
                                         bond=bond, form=form)
                    weak = self.foes[1]
                    weak['hp'] //= 2
                    with patch.object(self.b, 'hit', return_value=True) as hit:
                        self.assertTrue(self.cast())
                        clone = h['_summit_images'][0]
                        self.assertEqual((h['line'], clone['expires'], clone['panel']['ap']),
                                         (0, duration, h['ap']))
                        self.assertEqual([u['aid'] for u in self.us], [LEBLANC, FOE] if bond else [LEBLANC])
                        rates = [tour, tour*.3, finale*1.5] if bond else [tour, finale*1.5]
                        self.assertEqual(hit.call_count, len(rates))
                        for call, ratio in zip(hit.call_args_list, rates):
                            self.assertIs(call.args[1], weak)
                            self.assertAlmostEqual(call.args[2], ratio)
                        self.assertTrue(self.cast(True))
                        self.assertEqual(len({id(x['target']) for x in h['_summit_chains']}), 2)
                        self.assertFalse(any(self.b._buff(u,'stun') for u in self.foes))
                        self.tick()
                        self.assertTrue(all(self.b._buff(u,'stun') for u in self.foes))
                        self.assertFalse(h['_summit_chains'])
                        for _ in range(duration - 1):
                            self.tick()
                        self.assertFalse(h['_summit_images'])
                        self.assertEqual(len(self.events('summit_finale')), duration)

    def test_single_lane_refresh_keeps_snapshot_then_arrival_dismisses_image(self):
        h = self.setup_fight(LEBLANC, form='spec2')
        with patch.object(self.b, 'hit', return_value=True):
            self.assertTrue(self.cast())
            clone = h['_summit_images'][0]
            self.tick()
            self.tick()
            h['ap'] *= 2
            self.assertTrue(self.cast())
            self.assertIs(h['_summit_images'][0], clone)
            self.assertEqual((clone['expires'], clone['panel']['ap']), (5, h['ap']//2))
            self.assertEqual(len(self.events('summit_image')), 1)
            self.assertEqual(len(self.events('summit_finale')), 3)
            self.assertTrue(self.b._reline(h, 1, 1800, forced=True))
            self.assertIn(0, h['_summit_images'])
            self.assertTrue(self.b._reline(h, 0, 1800, forced=True))
            self.assertFalse(h['_summit_images'])

    def test_tour_falls_back_when_the_other_lane_is_eliminated(self):
        h = self.setup_fight(LEBLANC, (0,1), side=2)
        self.assertTrue(self.cast())
        self.assertEqual(set(h['_summit_images']), {1})
        self.foes[1]['hp'] = 0
        self.assertTrue(self.cast())
        self.assertEqual(set(h['_summit_images']), {0,1})
        self.foes[0]['hp'] = 0
        self.tick()
        self.assertFalse(self.cast())
        self.assertEqual(h['_summit_images'][0]['expires'], 2)

    def test_tour_solo_and_snapshot(self):
        h=self.setup_fight(LEBLANC,(0,1,2))
        h['new_4attrs'].update(hit=10000, crit=3200, flee=250, tough=500)
        self.foes[2]['hp']=100000
        self.assertTrue(self.cast())
        self.assertEqual(h['line'],0)
        self.assertEqual(len(self.b.a),1)
        clone=h['_summit_images'][2]
        for key in ('ap','hp_max'):
            self.assertEqual(clone['panel'][key],h[key])
        for key in ('hit','flee','crit','tough'):
            self.assertEqual(clone['panel'][key],h['new_4attrs'][key])
        self.assertEqual(len(self.events('summit_finale')),1)
        finish_images(self.b,h)
        self.assertEqual(len(self.events('summit_finale')),1)
        h['ap']*=4
        self.tick()
        self.assertEqual(len(self.events('summit_finale')),2)
        self.assertEqual(clone['panel']['ap'],h['ap']//4)
        self.tick()
        self.assertFalse(h['_summit_images'])

    def test_tour_swap_disappearance_and_bond_duration(self):
        h=self.setup_fight(LEBLANC,(0,1,2),[('A_1806_6',0),(FOE,0)],bond=True)
        self.b._reline(self.us[1],1,1400,forced=True)
        self.assertFalse(h.get('_summit_images'))
        self.b._reline(self.us[1],0,1800,forced=True)
        self.b._reline(self.us[1],1,1800)
        self.assertEqual(h['_summit_images'][1]['expires'],3)
        self.foes[1]['hp']=60000
        self.cast()
        self.assertEqual(h['line'],1)
        self.assertEqual(list(h['_summit_images']),[0])
        self.assertEqual(h['_summit_images'][0]['expires'],2)

    def test_chains_prefer_unique_then_nearest_and_stun_next_round_only(self):
        for lanes in [(0,1,2),(0,1),(0,)]:
            h=self.setup_fight(LEBLANC,lanes)
            image(self.b,h,1,1400)
            image(self.b,h,2,1400)
            self.assertTrue(self.cast(True))
            links=h['_summit_chains']
            self.assertEqual(len(links),3)
            self.assertEqual(len({id(row['target']) for row in links}),len(lanes))
            self.assertIs(links[-1]['target'],self.foes[-1])
            self.assertFalse(any(self.b._buff(u,'stun') for u in self.foes))
            self.tick()
            self.assertFalse(links)
            self.assertTrue(all(self.b._buff(u,'stun') for u in self.foes))
            self.assertEqual(sum(e['coefficient']==.8*3 for e in self.events('hit')),3)
