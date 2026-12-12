"""Run the playtest Avatar methods with the server's real skill arrays."""

import json
import subprocess
import unittest

from test_avatar_passive import NODE, ROOT
from test_summon_panel_103_client import translated


HARNESS = r'''
const {methods, actions, bombID} = JSON.parse(require("fs").readFileSync(0, "utf8"));
const assert = require("node:assert/strict");
const int = Math.trunc;
const Buff = {LIST_DEBUFF:["stun", "curse"]};
const GameMapConfig = {LINE_POS:3000, SUMMON_POS:100};
const GameMapLayer = {isFastest:false};
const DisplayTools = {getAttrs:()=>null};
const roster = [[],[],[]], hits=[];
const GameMap = {actionDelay:0,currentMap:{
    getAliveList(t){return roster[t].filter(u=>u.hp>0);},
    addAvatar(u,t,line,pos){u.pos=pos; roster[t].push(u);}
}};
function skill(i) {return {skills:[actions[i]], cd:2, cooldown(){this.cd=Math.max(-1,this.cd-1);}};}
function Avatar(id){
    Object.assign(this,{id,lv:99,team:1,otherTeam:2,line:0,pos:2000,offset:0,ap:50,hp:6000,hpMax:10000,
        buffs:{},abilityState:{},camilleWild:false,abyssDots104:[],ftMoveInterrupted106:false,
        skill0:skill(id===bombID ? 3:0),skillB:skill(2),
        goFight(t,l){this.team=t;this.line=l;},
        inheritSummonPanel(hero,ap,hp,ph,ma){
            assert.deepEqual([ap,hp,ph,ma],[.7,1.5,1,1]);
            this.statisticsOwner104=hero;
            this.hp=this.hpMax=hero.hpMax*hp;
            this.ap=hero.ap*ap;
            return true;
        },
        injured(n,scale,effect,type){assert.equal(type,4);this.hp+=n;},
        addBuff(name,round,value){this.buffs[name]=[round,value];},
        getDamage(){return this.ap;},
        reline(l,p,side,x,y,forced,duration,through){assert.equal(through,true);this.pos=p;},
        resolveAreaImpact106(list,resolve){list.forEach(resolve);},
        ftHit106(foe,ratio,type,fx,extra,raw,base,noCrit){
            hits.push([foe.id,type,raw,base,noCrit]); this.hp--;
        },
        dead(){this.deaths=(this.deaths||0)+1;}
    });
}
for(const [name,[args,body]] of Object.entries(methods))
    Avatar.prototype[name]=Function(...args,"with(this){"+body+"\n}");
const owner=new Avatar("hero");
roster[1].push(owner);
const cast=(unit,i)=>unit.baobaoCast(actions[i][1],skill(i));
assert.ok(cast(owner,0));
assert.ok(cast(owner,0));
const [,first,second]=roster[1];
assert.equal(owner.hp,8000);
owner.baobaoGuard();
assert.equal(first.skill0.cd,2);
owner.buffs.stun=true;
owner.baobaoGuard();
for(const u of roster[1]){
    assert.deepEqual(u.buffs.shield,[2,2000]);
    assert.deepEqual(u.buffs.purify,[0,1]);
}
assert.equal(first.skill0.cd,1);
assert.equal(second.skill0.cd,1);
assert.equal(cast(first,3),false);
for(const [id,p,ap,line] of [["front",1301,10,0],["rear",1000,200,0],["edge",1300,50,0],["other",1000,500,1]]){
    roster[2].push(Object.assign(new Avatar(id),{pos:p,ap,line,team:2}));
}
assert.ok(cast(owner,1));
for(const foe of roster[2]) assert.deepEqual(foe.buffs.baobaoGift,[2,.5]);
first.buffs.root=true;
assert.equal(cast(first,3),false);
delete first.buffs.root;
first.hp=5000;
assert.ok(cast(first,3));
assert.equal(first.pos,1125);
assert.deepEqual(hits,[["rear",2,4000,-1,true],["edge",2,4000,-1,true]]);
assert.equal(first.deaths,1);
assert.equal(cast(first,3),false);
assert.equal(second.hp,15000);
'''


@unittest.skipUnless(NODE, 'Node is required to execute Avatar methods')
class BaobaoClientTests(unittest.TestCase):
    def test_summon_guard_gift_and_dive(self):
        from baobao import BOMB, SKILLS
        from gateway import load_game_config
        from prepared_config import SOURCE
        cfg = load_game_config(SOURCE)['cfg']
        src = (ROOT / 'client/src/stages/137_Avatar.as').read_text('utf8')
        args = {
            'baobaoAction': ['skill', 'kind'], 'baobaoCast': ['kind', 'skill'],
            'baobaoGuard': [], 'baobaoTarget': [], 'abilityAllEnemies': [],
            'sixStarLane105': ['distance=3000', 'front=false', 'forward=false'],
            'abilityCandidates': ['whichTeam', 'lane', 'position', 'distance', 'maximum',
                                  'heroOnly=false', 'order="nearest"', 'excluded=null', 'forward=false'],
        }
        methods = {k: (v, translated(src, k).replace('function(a:Avatar,b:Avatar)', 'function(a,b)'))
                   for k, v in args.items()}
        data = dict(methods=methods, bombID=BOMB, actions=[cfg['skill'][s]['skill'][0] for s in SKILLS])
        result = subprocess.run([NODE, '-e', HARNESS], input=json.dumps(data), capture_output=True,
                                encoding='utf8', timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)
