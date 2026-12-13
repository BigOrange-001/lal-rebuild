'''Run the shipped ActionScript handlers with native UI and RPC boundaries stubbed.'''
import re
import shutil
import unittest

import test_playtest_client as harness
from test_avatar_passive import method_body


def method(stage, name, args=''):
    source = next(harness.STAGES.glob(f'{stage:03}_*.as')).read_text(encoding='utf-8-sig')
    body = method_body(source, name)
    body = body.replace('function(reply:Object)', 'function(reply)')
    body = body.replace('catch(error:Error)', 'catch(error)')
    body = re.sub(r'for each\((?:var )?(\w+) in ([\w.]+)\)', r'for(let \1 of \2)', body)
    return f'function {name}({args}) {{ {body}\n}}\n'


SORT = '''
const int=Number;
Array.prototype.sortOn=function(keys,flags){
  this.sort((a,b)=>{
    for (let i=0;i<keys.length;i++) {
      const x=a[keys[i]], y=b[keys[i]];
      if (x!==y) return (x<y?-1:1)*(flags[i]&2?-1:1);
    }
    return 0;
  });
};
'''


@unittest.skipUnless(shutil.which('node'), 'Node required for AS behavior tests')
class QolClientTests(unittest.TestCase):
    run_js = harness.PlaytestClientTests.run_js

    def test_equipment_order_and_no_owned_item_mutation(self):
        script = SORT + '''
const profile={avatars:{h:{aid:"A_1_6|99"}},team:[["h"]],my_equips:{}};
for(let [id,eid] of Object.entries({team:"E_1001_6",ordinary:"E_1002_6",cross:"E_1003_6",
    current:"E_1002_3",bond:"E_1001_6",wrong:"E_2001_6",other:"E_1002_4"}))
    profile.my_equips[id]={eid, lv:20};
const GlobalData={$userData:profile,activeSquad:()=>0,$tempEquipChangeIndex:0,$center_height:729,
  equippedSquadIndex:id=>({current:0,team:0,cross:2}[id]??-1),squadEquipment:()=>[["current"]],
  $mConfig_simple:{equipment_bonds_104:{A_1_6:[{equipment:"E_1001_6"}]}}};
const GlobalFunction={checkEquipType:()=>"E_1",checkEquipIsBook:()=>false,checkEquipHasUsed:()=>-1},
  Tools={clone:structuredClone},LOL_TeamSet={$mCurrIndex:0},mList={},_text={},ItemEquipSelect={};
let mListH,choices;
''' + method(188, 'addList').replace('for each(var bond in bonds[String(hero.aid).split("|")[0]])',
                                     'for(let bond of bonds[String(hero.aid).split("|")[0]])') + '''
addList.call({setListTimer:(list,data)=>choices=data});
console.log(JSON.stringify([choices.map(x=>x.id), choices.filter(x=>x.bond108).map(x=>x.id),
                            "group108" in profile.my_equips.team]));
'''
        self.assertEqual(self.run_js(script), [['current','bond','ordinary','other','team','cross'],
                                                 ['bond','team'], False])

    def test_relic_order(self):
        script = SORT + '''
const AbyssCore104={relics:{cross:6,free:3,rare:6,current:1,other:4},relicFrameQuality:x=>x,
  relicSlotOf:id=>({current:1,other:2}[id]??-1)};
const GlobalData={equippedSquadIndex:id=>id=="cross"?2:-1};
''' + method(102, 'sortedIds', 'slot') + 'console.log(JSON.stringify(sortedIds(1)));'
        self.assertEqual(self.run_js(script), ['current','rare','free','cross','other'])

    def test_dress_clears_seven_slots_and_waits_for_sync(self):
        script = '''
const rows=Array.from({length:6},(_,i)=>Array(7).fill(String(i))), int=Number, stage=true;
const _data={id:"h",indexID_s:3}, events=[], requests=[], callbacks=[];
const GlobalData={activeSquad:()=>1,squadEquipment:()=>rows,$userData:{team:[[],[0,0,0,"h"]]},
  $mEventDispatcher:{dispatchEventWith:x=>events.push(x)}};
const SendAndSelect={checkRepeat:()=>false},GlobalFunction={didApplyProfileStateSync:x=>x,
  getSquadPower:()=>25,popToast:()=>{}};
const SendServiceAMFFun={send_user_equip_dress:(cb,d)=>{requests.push(d);callbacks.push(cb)}};
''' + method(143,'removeGear','all=false') + '''
removeGear();removeGear(true);callbacks[0](false);callbacks[1](true);
console.log(JSON.stringify([requests,events,rows[3][6],GlobalData.$tempTeamPowerTemp]));
'''
        (one, all_rows), events, old, power = self.run_js(script)
        self.assertEqual(one['data'], [[str(i) if i != 3 else None]*7 for i in range(6)])
        self.assertEqual(all_rows, {'data': [[None]*7]*6, 'squad_index':1})
        self.assertEqual((old,power), ('3',25))
        self.assertEqual(events,['update_panelequip','abyss_relic_changed_104','update_team_power'])

    def test_pause_eligibility_and_speed_clamp(self):
        script = '''
const m_black={}, GlobalData={}, GameMap={currentMap:{isFight:true,re:{data:{fight_kind:"main"}}}};
const int=Number, prefs={data:{},flush:()=>{}},SharedObject={getLocal:()=>prefs};
let fpsLv=5,canFpsLv=2;
''' + method(163,'canPause108') + method(177,'rememberSpeed108') + method(177,'restoreSpeed108') + '''
let checks=[canPause108()];
for(const k of ["$isForceGuide","$isPVP","$isFragment","$isExtreme","$isBattleOfThePeak"]){
  GlobalData[k]=true;checks.push(canPause108());GlobalData[k]=false;
}
GameMap.isLoad=true;checks.push(canPause108());GameMap.isLoad=false;
GameMap.currentMap.winner=1;checks.push(canPause108());
rememberSpeed108();fpsLv=0;restoreSpeed108();checks.push(fpsLv);canFpsLv=7;restoreSpeed108();
checks.push(fpsLv);prefs.data.fpsLv=-1;restoreSpeed108();checks.push(fpsLv);
console.log(JSON.stringify(checks));
'''
        self.assertEqual(self.run_js(script), [True]+[False]*7+[2,5,0])

    def test_wave_buttons_and_score_fit_between_header_and_map(self):
        script = '''
const GlobalData={$isNoFriendToPVE:true,squadName:i=>'ABC'[i]+'队',$diff:0},
  Tools={formateNum:String},m9x9_bg={x:25,y:85,width:590},mTxt_sign={height:35};
let boxes=[],mWaveBar=null,mCampaign,mAssistWave=0,mWaveIndex=1;
const addChild=()=>{},onWaveSelected=()=>{},GlobalFunction={getSquadPower:()=>1,
 uiButton:(text,w,h,skin,parent,x,y)=>{boxes.push([x,y,w,h]);return {addEventListener:()=>{}}}};
function Sprite(){this.removeChildren=()=>{};}
''' + method(180,'refreshWaveBar') + '''
let cases=[];
for(let teams of [[0,1],[0,1,2]])for(let helper of [true,false]){
 GlobalData.$isNoFriendToPVE=!helper;
 mCampaign={order:teams,stage:{waves:teams.map(i=>({title:'第50章·天梯的起点',recommended_power_by_diff:{0:1000}}))}};
 boxes=[];refreshWaveBar.call({changeStr_header:s=>{if(s.length>16 || !s.includes('1000'))throw Error(s)}});
 boxes.push([mTxt_sign.x-mWaveBar.x,mTxt_sign.y-mWaveBar.y,mTxt_sign.width,mTxt_sign.height]);
 cases.push([mWaveBar.y,boxes]);
}
console.log(JSON.stringify(cases));
'''
        for top, boxes in self.run_js(script):
            right = 0
            for x, y, width, height in sorted(boxes):
                self.assertGreaterEqual(top+y, 85)
                self.assertLessEqual(top+y+height, 142)
                self.assertGreaterEqual(x, right+4)
                self.assertGreaterEqual(width, 84)
                right = x+width
            self.assertLessEqual(right, 590)

    def test_stop_while_wash_in_flight(self):
        script = '''
let autoTimer,autoRunning=false,autoPending=false,autoCount,autoKind,mWashOperationToken=0,
    mWashViewEpoch=1,mCurr_eid="eq",stage=true,autoButton={},callback,queued=0,chosen;
const mCurr_selectPrice={type:"mark"},int=Number,checkBtns=()=>{},isCurrentWashView=()=>true;
const GlobalData={activeSquad:()=>0,$mEventDispatcher:{dispatchEventWith:()=>{}}};
const GlobalFunction={didApplyProfileStateSync:()=>true,getSquadPower:()=>100,popToast:()=>{}};
const setTimeout=()=>queued++,clearTimeout=()=>{};
const SendAndSelect={checkRepeat:()=>false,sendAndSelectService:(m,p,cb)=>{chosen=p;callback=cb}};
''' + method(68,'toggleWash') + method(68,'stopAutoWash','reason=""') + method(68,'autoWashStep') + '''
toggleWash();toggleWash();callback({data:{num:10}});
console.log(JSON.stringify([chosen,autoRunning,autoPending,autoCount,queued]));
'''
        self.assertEqual(self.run_js(script),
                         [{'eqid':'eq','auto_accept':True,'preferred_type':'mark'},False,False,10,0])

    def test_claim_across_tabs_updates_badges_and_does_not_repeat(self):
        script = '''
let adventureReady=0,adventureData={daily:[],milestones:[{claimable:true}],repeat:{claimable:true}},
  adventureTab=0,adventureTabCounts,adventureClaiming=false,adventureRequest=0,callback,calls=0;
const stage=true,claimAllButton={},adventureStatus={},mList={validate:()=>{}},zhuabaoBox=null;
const GlobalData={$mStageWidth:640,$mEventDispatcher:{dispatchEventWith:()=>{}}};
const styleAdventureTabs=()=>{},renderZhuabao=()=>{},setListTimer=()=>{},ItemTaskAward={},ListCollection=class {};
const SendAndSelect={sendAndSelectService:(m,p,cb)=>{calls++;callback=cb}};
const GlobalFunction={didApplyProfileStateSync:()=>true,popRewards105:()=>{},popToast:()=>{}};
''' + method(9,'addList') + method(9,'claimAll') + '''
addList();let result=[adventureTabCounts,claimAllButton.enabled];claimAll();claimAll();
result.push(calls,claimAllButton.enabled);callback({data:{claimed_count:2,tasks:{daily:[],milestones:[]}}});
result.push(adventureReady,claimAllButton.enabled);
adventureTab=3;addList();result.push(claimAllButton.visible);console.log(JSON.stringify(result));
'''
        self.assertEqual(self.run_js(script), [[0,1,1],True,1,False,0,False,False])
