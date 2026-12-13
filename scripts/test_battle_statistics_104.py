"""Execute the actual AS statistics reducer with summon and lifecycle cases."""
import re
import unittest
from pathlib import Path
from test_avatar_passive import method_body
import test_playtest_client as harness

ROOT = Path(__file__).resolve().parents[1]

class BattleStatisticsTests(unittest.TestCase):
    run_js = harness.PlaytestClientTests.run_js

    def test_summons_share_owner_without_merging_duplicate_cards(self):
        source = (ROOT/'client/src/stages/137_Avatar.as').read_text('utf8')
        code = 'let statisticsRows104=[],statisticsRunning104=false; function clearEffects104() {}\n'
        for name, args in [('resetStatistics104',''),('statisticsRow104','unit'),('recordStatistics104','source,target,damage,healing')]:
            body = method_body(source,name)
            body = re.sub(r'for each\(var (\w+) in ([^)]+)\)',r'for(var \1 of \2)',body)
            code += 'function '+name+'('+args+'){'+body+'}\n'
        code += '''
const hero=()=>({abilityState:{},team:1,avatarData:{name:'相同卡'}});
const a=hero(), b=hero(), enemy={abilityState:{},team:2,avatarData:{name:'敌人'}};
const summon={team:1,statisticsOwner104:a};
const nested={team:1,statisticsOwner104:summon};
recordStatistics104(a,enemy,999,0);
if(statisticsRows104.length) throw Error('prebattle counted');
statisticsRunning104=true;
statisticsRow104(b);
recordStatistics104(nested,enemy,120,0);
recordStatistics104(enemy,summon,80,0);
recordStatistics104(nested,a,0,30);
recordStatistics104(a,enemy,NaN,Infinity);
const result=statisticsRows104.map(({name,team,damage,healing,taken})=>({name,team,damage,healing,taken}));
statisticsRunning104=false;
recordStatistics104(a,enemy,1000,0);
if(statisticsRow104(a).damage!==120) throw Error('postbattle counted');
resetStatistics104();
console.log(JSON.stringify({result,empty:statisticsRows104.length===0&&!statisticsRunning104}));
'''
        result=self.run_js(code)
        self.assertTrue(result['empty'])
        self.assertEqual(result['result'],[
            dict(name='相同卡',team=1,damage=0,healing=0,taken=0),
            dict(name='敌人',team=2,damage=80,healing=0,taken=120),
            dict(name='相同卡',team=1,damage=120,healing=30,taken=80)])

    def test_rank_before_paging_and_unique_mvp(self):
        source = (ROOT/'client/src/stages/176_PanelGameEndAward.as').read_text('utf8')
        body = method_body(source,'rankStatistics108').replace('for each(var row in rows)','for(var row of rows)')
        script = """
Array.prototype.sortOn=function(keys,order){
  this.sort((a,b)=>{for(let i=0;i<keys.length;i++){
    let d=a[keys[i]]-b[keys[i]]; if(d)return order[i]===18?-d:d;}return 0;});
};
function rank(rows){""" + body + """
return rows.map(r=>[r.name,r.mvp]);}
const r=(name,damage,healing=0,taken=0)=>({name,damage,healing,taken});
console.log(JSON.stringify([
 rank([r('heal',5,200),r('low',100),r('tank',100,0,100)]),
 rank([r('none',0,30),r('zero',0)]),
 rank([r('tied',20,100),r('damage',100),r('copy',100)])]));
"""
        self.assertEqual(self.run_js(script), [
            [['tank',False],['low',False],['heal',True]],
            [['none',False],['zero',False]],
            [['damage',True],['copy',False],['tied',False]]])
        show = method_body(source,'showStatistics104')
        self.assertLess(show.index('rankStatistics108'),show.index('Math.ceil'))

    def test_shared_entrances_and_snapshot(self):
        def src(name):
            return (ROOT/'client/src/stages'/name).read_text('utf8')
        ui = src('163_UiLayer.as')
        result = method_body(ui, 'addWinSign').split('if(param2 != 0)')[1]
        self.assertLess(result.index('showResults108'),result.index('if(GameMapLayer.isAuto)'))
        handler = method_body(ui,'showResults108')
        self.assertIn('event.stopPropagation()',handler)
        self.assertIn('GameMapLayer.setAuto(false)',handler)
        self.assertIn('PanelGameEndAward.openStatisticsModal',handler)
        game = src('175_GameMap.as')
        self.assertIn('captureStatisticsSnapshot()',method_body(game,'submitBattleFinish'))
        self.assertIn('openStatisticsModal(null,campaignStats,int(wave.index))',method_body(game,'showCampaignTransition'))
        award = src('176_PanelGameEndAward.as')
        icon = method_body(award,'statisticsRes104')
        self.assertLess(icon.index('avatarData.res'),icon.index('unit.resId'))
        self.assertIn('openStatistics104', method_body(award,'setUIFriend'))

    def test_injury_uses_capped_actuals_and_summon_sources(self):
        source=(ROOT/'client/src/stages/137_Avatar.as').read_text('utf8')
        body=method_body(source,'injured')
        self.assertIn('Math.min(Math.max(0,param1),Math.max(0,abilityHpBefore))',body)
        self.assertLess(body.index('param1 = Math.min(param1,hpMax - hp)'),body.index('recordStatistics104(bookHealer'))
        self.assertIn('abilityDamageTaken+statisticsShield104',body)
        self.assertIn('statisticsOwner104 = owner',method_body(source,'inheritSummonPanel'))
        skill=(ROOT/'client/src/stages/139_SkillSet.as').read_text('utf8')
        self.assertIn('unit.statisticsOwner104 = avatar',skill)

if __name__=='__main__': unittest.main()
