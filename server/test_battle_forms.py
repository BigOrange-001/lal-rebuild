import copy
import sqlite3
import unittest
from pathlib import Path
from unittest.mock import patch

from battle_engine import base_unit, serialize_player_team
from battle_forms import PANEL_STATS, apply_panel, register_forms
from empyrean_varus import AID
from empyrean_varus_battle import mark
from gameplay_roster import GameplayRosterEquipment
from gateway import load_game_config
from manual_ability_sim import SkillCompleteBattle
from player_store import GameplayFault, PlayerStore


class BattleFormsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = load_game_config(Path(__file__).resolve().parents[1] / 'config/reconstruction/full-config.json')
        cls.cfg = cls.config['cfg']

    def test_definitions_and_fallback(self):
        heroes = self.cfg['avatar']
        forms = {aid: row['battleForms'] for aid, row in heroes.items() if row.get('battleForms')}
        self.assertEqual(len(forms), 141)
        self.assertFalse(set(forms).intersection({'A_19999_6','A_1224_6','A_1997_6','A_1999_6'}))
        for aid, rows in forms.items():
            self.assertEqual(len(rows), 3, aid)
            self.assertEqual(len({r['id'] for r in rows}), 3, aid)
            self.assertEqual(rows[0]['stats'], dict.fromkeys(PANEL_STATS, .1), aid)
            self.assertNotIn('stoneCost', rows[0])
            for row in rows[1:]:
                self.assertEqual(row['stoneCost'], [50] * 5, aid)
        options = heroes[AID]['battleForms']
        self.assertEqual([row['name'] for row in options], ['至高天', '瞬灭', '共猎'])
        other = {}
        register_forms(other, copy.deepcopy(options))
        other['battleForms'][0]['stats'] = {'tough': .5}
        stats = {'ap': 100, 'tough': 200}
        apply_panel(other, 'retired', stats)
        self.assertEqual(stats, {'ap': 100, 'tough': 300, 'battle_form': 'ascendant'})
        origin = {'new_4attrs': dict(hit=1000, flee=500, crit=100, tough=400)}
        for _ in range(2):
            unit = base_unit(self.cfg, AID, overrides=origin)
            self.assertEqual(unit['new_4attrs']['hit'], 1100)
            self.assertEqual(origin['new_4attrs']['hit'], 1000)

    def test_distinct_form_textures_are_shipped_with_the_hero(self):
        from mod_packages import validate_media
        from orange_ascension_104 import builtin_asset

        forms = self.cfg['avatar'][AID]['battleForms']
        assets = {row['alias']: row for row in self.cfg['mod_runtime']['assets']}
        textures = set()
        for form in forms:
            row = assets[form['icon']]
            self.assertEqual(row['role'], 'battleForm')
            self.assertNotIn('cardFrame', row)
            data, mime = builtin_asset(self.cfg, row['contentDigest'], row['path'])
            self.assertEqual(mime, 'image/png')
            self.assertEqual(len(data), row['bytes'])
            image = validate_media(data, row['path'])
            self.assertEqual((image['width'], image['height']), (row['width'], row['height']))
            self.assertEqual(image['width'], image['height'])
            textures.add(row['sha256'])
        self.assertEqual(len(textures), len(forms))

    def test_native_roster_icons_are_complete_and_do_not_overlap(self):
        from mod_packages import validate_media
        from orange_ascension_104 import builtin_asset
        from battle_forms import MEDIA
        import json

        sheets = {a['alias']: a for a in self.cfg['mod_runtime']['assets']
                  if a.get('packageId') == 'builtin.roster-forms'}
        frames = json.loads((MEDIA / 'manifest.json').read_text('utf8'))['frames']
        self.assertEqual(len(sheets), 6)
        self.assertEqual(len(frames), 420)
        locations = set()
        for row in sheets.values():
            data, mime = builtin_asset(self.cfg, row['contentDigest'], row['path'])
            self.assertEqual(mime, 'image/png')
            self.assertEqual(len(data), row['bytes'])
            image = validate_media(data, row['path'])
            self.assertEqual((image['width'], image['height']), (row['width'], row['height']))
        for aid, template in self.cfg['avatar'].items():
            if aid == AID:
                continue
            for index, form in enumerate(template.get('battleForms', [])):
                icon = f'MOD_FORM_{aid}_{index}'
                self.assertEqual(form['icon'], icon)
                self.assertEqual(form['iconSheet'], frames[icon])
                alias, x, y, w, h = frames[icon]
                self.assertEqual((w, h, x % 112, y % 112), (110, 110, 1, 1))
                self.assertTrue(x+w < sheets[alias]['width'] and y+h < sheets[alias]['height'])
                self.assertNotIn((alias, x, y), locations)
                locations.add((alias, x, y))
        self.assertEqual(len(locations), 420)

    def test_every_specialization_has_private_skills_including_equipment(self):
        from battle_forms import form_snapshot
        for aid, hero in self.cfg['avatar'].items():
            if not hero.get('battleForms') or aid == AID:
                continue
            variants = self.cfg['system_simple']['equipment_skill_variants_104'].get(aid, {})
            for form in hero['battleForms'][1:]:
                with self.subTest(hero=aid, form=form['id']):
                    rows = form.get('skillOverrides', {})
                    for source in (hero['pl'][10], hero['pl'][11], hero['pl'][13]):
                        if source in rows:
                            self.assertTrue(set(variants.get(source, {}).values()) <= rows.keys())
                    for sid, row in rows.items():
                        self.assertIsNot(row, self.cfg['skill'][sid])
                        self.assertEqual(sid, row['id'])
                        for level in (1, 10):
                            spell = form_snapshot(self.cfg, form, sid, level)
                            self.assertEqual(spell['skid'], sid)
                            self.assertEqual(spell['pl'][:3], row['pl'][:3])
                            self.assertIsInstance(spell['skills'], list)

    def test_mirrored_hero_definitions_remain_separate(self):
        for aid, hero in self.cfg['avatar'].items():
            if not hero.get('battleForms'):
                continue
            forms = hero['battleForms']
            units = [base_unit(self.cfg, aid, 99, 10, 0, .4, True, i+1, overrides={'battle_form': f['id']})
                     for i, f in enumerate(forms[1:])]
            b = SkillCompleteBattle(units[:1], units[1:], config=self.cfg)
            for unit, form in zip((b.a[0], b.b[0]), forms[1:]):
                for field in ('skill', 'leader_skill', 'skillB'):
                    if unit.get(field):
                        sid = unit[field]['skid']
                        row = form.get('skillOverrides', {}).get(sid, self.cfg['skill'][sid])
                        self.assertIs(b.skill_definition(unit[field]), row, (aid, field, form['id']))

    def test_form_skills_compose_lineup_and_equipment_bonuses(self):
        from battle_forms import form_snapshot
        from gameplay_roster import GameplayRosterEquipment
        roster = GameplayRosterEquipment(None, self.config)
        ids = ['A_1022_6|1', 'A_1811_6|2']
        profile = dict(avatars={i: dict(aid=i, lv=99, slv=10, battle_form='spec1',
                                        unlocked_forms=['spec1', 'spec2']) for i in ids},
                       team=[ids + [None]*4], attrs={'team_num': 0, 'dn': {}},
                       my_equips={'orb': dict(eid='E_1002_5', lv=1)}, as_equips=[[] for _ in range(6)])
        for gear, multiplier in [([], 1), (['orb'], 1.48)]:
            profile['as_equips'][0] = gear
            spell = roster.battle_attributes(profile, ids[0])['skill']
            self.assertEqual([a[0] for a in spell['skills']], ['damage', 'true_damage'])
            self.assertAlmostEqual(spell['skills'][1][1], 3.3 * 1.1 * multiplier)
        profile['avatars'][ids[0]]['battle_form'] = 'spec2'
        spell = roster.battle_attributes(profile, ids[0])['skill']
        self.assertEqual([a[0] for a in spell['skills']], ['damage', 'heal_damage_sum', 'purify'])
        self.assertAlmostEqual(spell['skills'][0][1], 2.5 * 1.1)
        self.assertAlmostEqual(spell['skills'][1][1], .9)

        simple = self.cfg['system_simple']
        for aid, variants in simple['bond_skill_variants_104'].items():
            hero = self.cfg['avatar'][aid]
            equipment = simple['equipment_skill_variants_104'].get(aid, {})
            for form in hero.get('battleForms', [])[1:]:
                overrides = form.get('skillOverrides', {})
                for binds in variants.values():
                    for slot, field in ((10, 'skill'), (11, 'leader_skill'), (13, 'skillB')):
                        if field not in binds or hero['pl'][slot] not in overrides:
                            continue
                        sid = binds[field]
                        for variant in (sid, *equipment.get(sid, {}).values()):
                            self.assertIn(variant, overrides, (aid, form['id'], variant))
                            self.assertEqual(form_snapshot(self.cfg, form, variant, 10)['skid'], variant)
        yone = self.cfg['avatar']['A_1811_6']
        sid = simple['bond_skill_variants_104'][yone['id']]['yone_soul_105|yone_wind_105']['skill']
        for form in yone['battleForms'][1:]:
            actions = form_snapshot(self.cfg, form, sid, 10)['skills']
            self.assertEqual([a[0] for a in actions[1:4]], ['true_damage', 'damage', 'true_damage'])
            self.assertIn('真实伤害', form['skillOverrides'][sid]['formInfo'])

    def test_persistence_receipt_and_player_projection(self):
        db = sqlite3.connect(':memory:', check_same_thread=False)
        self.addCleanup(db.close)
        store = PlayerStore(db, self.config)
        uid = store.login('form-test')['uid']
        roster = GameplayRosterEquipment.for_config(store, self.config)
        first, second, other = AID+'|101', AID+'|102', 'A_1002_6|103'
        def seed(p):
            p['attrs']['sp'] = [100]*5 + [42]
            p['team'] = [[None]*6, [first, None, other, None, None, None], [None]*6]
            p['avatars'] = {key: dict(aid=key, lv=99, slv=10, hit=2500, crit=1500, tough=400, flee=500)
                            for key in (first, second, other)}
            return p, {}
        store.atomic_update(uid, seed)
        def save(card, form, action):
            return roster.dispatch(uid, 'user.set_battle_form', dict(id=card, form=form, unlock=True, receipt_only=True, actionID=action))
        baseline = roster.battle_attributes(store.profile_raw(uid), first)
        self.assertEqual(baseline['battle_form'], 'ascendant')
        receipt = save(first, 'instant', '1')
        self.assertEqual(receipt['battle_form'], 'instant')
        self.assertNotIn('avatars', receipt)
        self.assertTrue(save(first, 'instant', '1')['replayed'])
        for i, (key, form) in enumerate(((AID, 'hunt'), ('missing', 'hunt'), (other, 'hunt'),
                                         (second, 'fake'), (second, {}), (first, None))):
            with self.assertRaises(GameplayFault):
                save(key, form, 'wrong'+str(i))
        profile = store.state_snapshot(uid)['profile']
        self.assertEqual(profile['attrs']['sp'], [50]*5 + [42])
        self.assertEqual(profile['avatars'][first]['battle_form'], 'instant')
        self.assertNotIn('battle_form', profile['avatars'][second])
        current = roster.battle_attributes(profile, first)
        for stat in PANEL_STATS:
            self.assertEqual(baseline[stat], int(current[stat]*1.1), stat)
        for stat in ('speed', 'range'):
            self.assertEqual(baseline[stat], current[stat])
        save(second, 'hunt', '2')
        profile = store.profile_raw(uid)
        team = serialize_player_team(self.cfg, profile, 1, [[first,0,.1], None, [other,0,.3]], roster.battle_attributes)
        self.assertEqual([u.get('battle_form') for u in team], ['instant','balanced'])
        self.assertEqual(profile['attrs']['sp'], [0]*5+[42])
        # The same family can only be fielded once across A/B/C. The second
        # card can still be edited in storage, then swapped into the lineup.
        self.assertEqual(roster.battle_attributes(profile, second)['battle_form'], 'hunt')
        profile['team'][1][0] = second
        swapped = serialize_player_team(self.cfg, profile, 1, [[second,0,.2]], roster.battle_attributes)
        self.assertEqual(swapped[0]['battle_form'], 'hunt')
        save(first, 'ascendant', '3')
        refreshed = serialize_player_team(self.cfg, store.profile_raw(uid), 1, [[first,0,.1]], roster.battle_attributes)[0]
        self.assertEqual(refreshed['battle_form'], 'ascendant')
        self.assertEqual(team[0]['battle_form'], 'instant')
        self.assertEqual(refreshed['hp_max'], int(team[0]['hp_max']*1.1))
        self.assertEqual(refreshed['new_4attrs']['hit'], int(team[0]['new_4attrs']['hit']*1.1))

    def test_unlock_requires_consent_and_checks_every_color_before_spending(self):
        db = sqlite3.connect(':memory:', check_same_thread=False)
        self.addCleanup(db.close)
        store = PlayerStore(db, self.config)
        uid = store.login('unlock-test')['uid']
        roster = GameplayRosterEquipment.for_config(store, self.config)
        aid = 'A_1228_6'
        card, other = aid+'|101', aid+'|102'

        def seed(p):
            p['team'] = [[card]+[None]*5, [None]*6, [None]*6]
            p['avatars'] = {key: dict(aid=key, lv=99, slv=10) for key in (card, other)}
            p['attrs']['sp'] = [100, 100, 100, 100, 49, 888]
            return p, {}

        store.atomic_update(uid, seed)
        def select(key, form, unlock=False):
            return roster.dispatch(uid, 'user.set_battle_form', dict(id=key, form=form, unlock=unlock,
                                   receipt_only=True, stoneCost=[0]*5, unlocked_forms=[form]))
        # A locked preview cannot be used to spend materials or spoof their cost.
        with self.assertRaises(GameplayFault):
            select(card, 'spec1', True)
        self.assertEqual(store.profile_raw(uid)['attrs']['sp'], [100,100,100,100,49,888])
        def fund(p):
            p['attrs']['sp'][4] = 100
            return p, {}
        store.atomic_update(uid, fund)
        for value in (False, 1, 'yes', [True]):
            with self.assertRaises(GameplayFault):
                select(card, 'spec1', value)
        self.assertEqual(store.profile_raw(uid)['attrs']['sp'], [100]*5+[888])
        select(card, 'spec1', True)
        select(card, 'balanced')
        select(card, 'spec1')
        select(card, 'spec1', True)
        self.assertEqual(store.profile_raw(uid)['attrs']['sp'], [50]*5+[888])
        with self.assertRaises(GameplayFault):
            select(other, 'spec1')
        roster.dispatch(uid, 'user.team_preset_save', dict(slot=1))
        def forged(p):
            p['attrs']['team_presets'][0]['battle_forms'][card] = 'spec2'
            return p, {}
        store.atomic_update(uid, forged)
        roster.dispatch(uid, 'user.team_preset_load', dict(slot=1))
        self.assertEqual(store.profile_raw(uid)['avatars'][card]['battle_form'], 'spec1')
        select(card, 'spec2', True)
        self.assertEqual(store.profile_raw(uid)['attrs']['sp'], [0]*5+[888])
        self.assertEqual(store.profile_raw(uid)['avatars'][card]['unlocked_forms'], ['spec1','spec2'])
        self.assertNotIn('unlocked_forms',store.profile_raw(uid)['avatars'][other])
        select(card, 'spec1')

    def battle(self, form, level=10):
        def unit(team, lane=0):
            return base_unit(self.cfg, 'A_1002_6', 50, 10, lane, .5, False, team)
        archer = base_unit(self.cfg, AID, 50, level, 0, .5, True, 1, overrides={'battle_form': form})
        b = SkillCompleteBattle([archer, unit(1), unit(1), unit(1, 1)],
                                [unit(2), unit(2), unit(2), unit(2, 1)], config=self.cfg)
        for i, foe in enumerate(b.b):
            foe.update(pos=1000-10*i, hp=100000, hp_max=100000)
        for i, ally in enumerate(b.a):
            ally.update(pos=1050, ap=1000*(i+1))
        return b, b.a[0]

    def test_instant_no_channel_or_double_release_and_miss_keeps_marks(self):
        for level in (1, 10):
            b, owner = self.battle('instant', level)
            for target in b.b:
                mark(b, owner, target)
            hits = []
            def hit(source, target, ratio, kind):
                hits.append((ratio, kind))
                b._ability_last_hit = target is not b.b[1]
                if b._ability_last_hit:
                    target['hp'] -= int(100*ratio)
            owner['_skill_cd'] = -1
            with patch.object(b, '_native_damage', side_effect=hit), patch.object(b, '_injured', wraps=b._injured) as actual:
                self.assertTrue(b._use_skill_slot(owner, b.b, 'skill', '_skill_cd'))
                self.assertNotIn('empyrean_channel', b.state(owner))
                self.assertGreater(owner['_skill_cd'], 0)
                self.assertEqual(b._purify_layers(owner), 1)
                self.assertEqual([c.args[1:3] for c in actual.call_args_list], [(24,3), (18,3)])
                b.turn_start(owner)
            self.assertEqual(hits, [(2,1), (1.5,1), (1.5,1)])
            self.assertEqual([len(b.state(u).get('empyrean_marks', ())) for u in b.b], [0,1,0,1])

    def test_hunt_focus_selects_living_lane_hero_and_rearms_by_global_round(self):
        b, owner = self.battle('hunt')
        with patch.object(b, '_basic_attack') as basic:
            for target in [b.b[3], b.b[0], b.b[1]]:
                for _ in range(4):
                    mark(b, owner, target)
            basic.assert_called_once_with(b.a[2], b.b[0], focus=True)
            b.round_index += 1
            b.a[2]['hp'] = 0
            for _ in range(3):
                mark(b, owner, b.b[2])
            self.assertEqual(basic.call_count, 2)
            self.assertIs(basic.call_args.args[0], b.a[1])
        b, owner = self.battle('hunt')
        b.a[2]['pos'] = 3000
        with patch.object(b, '_basic_attack') as basic:
            for _ in range(3):
                mark(b, owner, b.b[0])
            basic.assert_not_called()
            b.a[2]['pos'] = 1050
            for _ in range(3):
                mark(b, owner, b.b[1])
            basic.assert_called_once_with(b.a[2], b.b[1], focus=True)

    def test_hunt_book_burn_only_counts_the_archers_hit(self):
        from empyrean_varus_battle import basic

        b, owner = self.battle('hunt')
        victim = b.b[0]
        for _ in range(2):
            mark(b, owner, victim)

        def hit(source, target, *args, **kwargs):
            target['hp'] -= 100
            b._ability_last_hit = True

        def assist(source, target, focus):
            self.assertTrue(focus)
            self.assertIs(source, b.a[2])
            target['hp'] -= 500

        with patch.object(b, '_native_damage', side_effect=hit), patch.object(
                b, '_basic_attack', side_effect=assist), patch.object(
                b, '_book_bonus', side_effect=lambda unit, key: .25 if key == 'attack_burn' else 0), patch.object(
                b, '_add_book_burn') as burn:
            basic(b, owner, victim)
        self.assertEqual(victim['hp_max'] - victim['hp'], 600)
        burn.assert_called_once_with(victim, 25, 3, owner)

    def test_instant_respects_both_bonds(self):
        b, owner = self.battle('instant')
        owner.update(bonds_104=['varus_darkin_107'], equipment_bonds_104=['E_4024_6'])
        target = b.b[0]
        target['hp'] -= 1000
        mark(b, owner, target)
        def hit(*args):
            b._ability_last_hit = True
        with patch.object(b, '_native_damage', side_effect=hit):
            self.assertTrue(b._apply_native_skill(owner, b.b))
        self.assertEqual(b._purify_layers(owner), 2)
        self.assertEqual(target['hp_max'] - target['hp'], 1150)

    def test_hunt_amplifies_only_other_heroes_physical_and_magic(self):
        b, owner = self.battle('hunt')
        target = b.b[0]
        ally = b.a[1]
        for _ in range(2):
            mark(b, owner, target)
        for source, kind, expected in ((owner,1,1000), (ally,1,1160), (ally,2,1160), (ally,3,1000)):
            before = target['hp']
            b._injured(target, 1000, kind, source=source)
            self.assertEqual(before-target['hp'], expected)

    def test_hunt_half_arrow_preserves_detonation(self):
        b, owner = self.battle('hunt')
        mark(b, owner, b.b[0])
        self.assertTrue(b._apply_native_skill(owner, b.b, 'skill'))
        self.assertEqual(b.state(owner)['empyrean_channel'], 9)
        def hit(source, target, ratio, kind):
            b._ability_last_hit = True
            target['hp'] -= int(100*ratio)
        with patch.object(b, '_native_damage', side_effect=hit) as arrow, patch.object(b, '_injured', wraps=b._injured) as burst:
            b.turn_start(owner)
        self.assertEqual([c.args[2] for c in arrow.call_args_list], [9,4.5,4.5])
        self.assertEqual(burst.call_args.args[1:3], (108,3))
