import copy
import unittest

from abyss_equip_passives import tick_dots, initialize, on_event, shield
from abyss_relics import A_TYPES, apply_relic_config, variant_id
from battle_engine import _native_skill_snapshot
from player_store import GameplayFault
import test_team_presets as presets
import test_roguelite_abyss_passives as passives
import test_mod_packages as mods
from mod_packages import ModCatalog
import test_nightbringer_yasuo as night


class PresetRelicTests(unittest.TestCase):
    setUp=presets.TeamPresetTests.setUp
    call=presets.TeamPresetTests.call
    change=presets.TeamPresetTests.change

    def test_new_seven_column_preset_roundtrips_owned_relic(self):
        def equip(p):
            p['abyss_relics']={'relic-owned':{'id':'relic-owned'}}
            p['squad_equips'][0][0][6]='relic-owned'
        self.change(equip)
        saved=self.call('save',1)
        self.change(lambda p:p['squad_equips'][0][0].__setitem__(6,None))
        restored=self.call('load',1)
        self.assertEqual(restored['as_equips'],saved['as_equips'])

    def test_old_six_column_preset_preserves_current_relic_and_missing_relic_rolls_back(self):
        self.call('save',1)
        def legacy(p):
            preset=p['attrs']['team_presets'][0]
            preset['schema']=1
            preset.pop('squad_equips')
            for row in preset['as_equips']:del row[6:]
            p['abyss_relics']={'relic-owned':{'id':'relic-owned'}}
            p['squad_equips'][0][0][6]='relic-owned'
        self.change(legacy)
        self.assertEqual(self.call('load',1)['as_equips'][0][6],'relic-owned')
        self.call('save',2)
        self.change(lambda p:p['abyss_relics'].pop('relic-owned'))
        before=self.store.profile_raw(self.uid)
        with self.assertRaises(GameplayFault) as caught:self.call('load',2)
        self.assertEqual(caught.exception.code,'PresetMissingAssets')
        self.assertEqual(before,self.store.profile_raw(self.uid))


class CleansedDotTests(unittest.TestCase):
    setUpClass=classmethod(passives.PassiveTests.setUpClass.__func__)
    battle=passives.PassiveTests.battle

    def test_triggered_shields_ignore_foreign_effect_factor_and_preserve_amplification(self):
        for factor in (.37,2.5):
            b,owner,enemy=self.battle(3,True)
            with b.context(enemy,effect=factor) as context:
                b._injured(owner,600,1,source=enemy)
                self.assertEqual(b._buff_value(owner,'shield'),250)
                self.assertEqual(context['effect_factor'],factor)
                b._add_buff(b.a[1],'shield',3,100,source=enemy)
                self.assertEqual(b._buff_value(b.a[1],'shield'),100*factor)
            b,owner,enemy=self.battle(6,True)
            with b.context(enemy,effect=factor):on_event(b,owner,'dodge')
            self.assertEqual(b._buff_value(owner,'shield'),125)
            b,owner,enemy=self.battle(14)
            with b.context(enemy,effect=factor):shield(b,owner,owner,100,3,'test')
            self.assertEqual(b._buff_value(owner,'shield'),150)

    def test_reflection_bypasses_actual_yasuo_night_but_ordinary_damage_does_not(self):
        from abyss_relics import main_effect
        b,yasuo,enemies=night.NightbringerYasuoTests.battle(self)
        wearer=enemies[0];wearer['equip_passives']=[main_effect(5)]
        initialize(b);yasuo['_yasuo_night_rounds']=2
        before=yasuo['hp']
        b._injured(wearer,100,1,source=yasuo)
        self.assertEqual(before-yasuo['hp'],20)
        self.assertEqual([e['amount'] for e in b.equip_events if e['event']=='reflect'],[20])
        before=yasuo['hp'];b._injured(yasuo,100,3,source=wearer)
        self.assertEqual(before-yasuo['hp'],20)

    def test_revive_cleansing_stops_other_attackers_dot_ticks(self):
        for ancient in (False,True):
            b,owner,enemy=self.battle(4,ancient)
            owner.update(hp=10,hp_max=100)
            owner['_relic_dots']=[{'kind':'burn','source':source,'amount':20,'left':2}
                                  for source in (enemy,b.a[1])]
            tick_dots(b,owner)
            self.assertEqual(owner['hp'],62 if ancient else 50)
            self.assertFalse(owner.get('_relic_dots'))
            self.assertEqual(sum(e['event']=='dot_tick' for e in b.equip_events),1)


class ModRelicTests(unittest.TestCase):
    package=mods.ModPackageTest.package
    install=mods.ModPackageTest.install
    selection=mods.ModPackageTest.selection
    compile=mods.ModPackageTest.compile
    patch=mods.ModPackageTest.patch

    def setUp(self):
        mods.ModPackageTest.setUp(self)
        apply_relic_config(self.base)
        self.catalog=ModCatalog(self.root/'mods-with-relics',self.base)

    def test_effective_mod_normal_skill_gets_variants_without_mutating_base(self):
        row=self.patch('skills.normal.cooldown',7)
        before=copy.deepcopy(self.base)
        compiled=self.compile(self.selection(row))
        cfg=compiled.document['cfg'];source=cfg['avatar']['A_1001_5']['pl'][10]
        self.assertNotEqual(source,'S_201001_5')
        for kind in A_TYPES:
            for ancient in (False,True):
                sid=variant_id(source,kind,ancient)
                variant=cfg['skill'][sid]
                self.assertEqual(variant['pl'],cfg['skill'][source]['pl'])
                self.assertEqual(variant['skill'],cfg['skill'][source]['skill'])
                self.assertEqual(variant['relic_source_skill'],source)
                self.assertIn(sid,compiled.roster['skills'])
                self.assertEqual(_native_skill_snapshot(cfg,sid,1)['skid'],sid)
        self.assertEqual(self.base,before)
        self.assertEqual(self.compile().document,self.base)


if __name__=='__main__':unittest.main()
