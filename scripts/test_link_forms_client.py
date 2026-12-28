"""Exercise linked combat forms through the AS3 methods used in battle."""
import json
import subprocess
import unittest

from test_avatar_passive import NODE, ROOT
from test_summon_panel_103_client import translated


HARNESS = r'''
const assert = require("node:assert/strict");
const src = JSON.parse(require("node:fs").readFileSync(0, "utf8"));
const int = Math.trunc, Avatar = a => a, noop = () => {};
const GameMapConfig = {LINE_POS:3000, offsetToPixel:n=>n*2, posToPixel:n=>n*3};
const attach = (host, table) => {
    for (const [key,[args,body]] of Object.entries(table))
        host[key] = new Function(args,"with(this){"+body+"}");
    return host;
};
const map = attach({alive1List:[],alive2List:[]},src.map);
const GameMap = {currentMap:map};
function hero(id, kind, base={}) {
    const u = attach(Object.assign({
        hp:1000,hpMax:1000,ap:100,dePh:200,deMa:180,crit:40,tough:30,flee:0,hit:0,
        abilityIndex:id,abilityState:{},buffs:{},team:1,otherTeam:2,line:0,pos:500,offset:0,
        getType:()=>1,hasSpecialization:n=>n===2,rangedKind106:()=>kind,
        isManualSummonUnit:false,camilleWild:false,fightRes:{visible:true},getScale:()=>1,
        getDamage(){return this.ap;}, rangedHealthDisplay106:noop,heroFxB106:noop,
        addBuff(key,rounds,value){this.buffs[key]={rounds,value};},
        removeBuff(key){delete this.buffs[key];},
        removeAllDebuff:noop,rangedShield106:noop,rangedRepeat106(){this.repeated=true;},
        rangedHit106(t){this.lastHit=t;return true;},rangedStatus106:noop,rangedHeal106:noop,
    },base),src.avatar);
    map.getAliveList(u.team).push(u);
    return u;
}
const host=hero(1,'tahm'),guest=hero(2,'other',{ap:500,offset:7,pos:9}),enemy=hero(3,'foe',{team:2,otherTeam:1});
const normal=[null,null,null,null,2.5];
assert.equal(host.linkCarrier107(false,normal,""),true);
assert.equal(guest.fightRes.visible,false);
assert.equal(host.dePh,260);
assert.deepEqual(map.getAliveList(1,true),[host]);
assert.deepEqual(map.getAliveList(1),[host,guest]);
assert.deepEqual(host.rangedFriends106(true),[guest]);
assert.deepEqual(enemy.rangedFoes106(),[host]);
assert.deepEqual(enemy.rangedObservers106(),[host,guest]);
const icons=[];
host.linkBadges107(icons);guest.linkBadges107(icons);
assert.deepEqual(icons,["tahmHost","tahmGuest"]);
host.linkCarrier107(true,normal,"");
assert.ok(guest.repeated && guest.buffs.critup);
host.linkEndRound107();assert.ok(guest.linkHidden107());
host.linkEndRound107();assert.ok(!guest.linkHidden107());
assert.equal(guest.fightRes.visible,true);
assert.equal(guest.fightRes.y,1500);
assert.equal(guest.fightRes.x,14);
assert.equal(host.dePh,200);
assert.ok(!guest.buffs.critup);
assert.deepEqual(map.getAliveList(1,true),[host,guest]);
host.linkCarrier107(false,normal,"");host.hp=0;host.linkExit107();
assert.ok(!guest.linkHidden107() && guest.fightRes.visible);
host.hp=1000;guest.hp=0;
host.linkCarrier107(false,normal,"");
assert.equal(host.lastHit,enemy);
map.alive1List=[];
const taric=hero(4,'taric'),ally=hero(5,'other',{ap:400,dePh:20,crit:300});
assert.equal(taric.linkTwin107(),ally);
assert.equal(taric.ap,400);assert.equal(ally.dePh,200);assert.equal(taric.crit,300);
taric.linkTwinCast107(true,normal,"");
let attacks=0;
ally.attackAimList=taric.attackAimList=function(list){++attacks;this.linkTwinAttack107(list[0]);};
taric.linkTwinAttack107(enemy);
assert.equal(attacks,1);
taric.ap+=10;ally.line++;ally.linkExit107();
assert.equal(taric.ap,110);assert.equal(ally.dePh,20);assert.equal(taric.crit,40);
map.alive1List=[];
const vlad=hero(6,"vladimir",{hp:300}),friend=hero(7,"other",{hp:1200,hpMax:2000});
const summon=hero(8,"other",{hp:5,isManualSummonUnit:true}),dead=hero(9,"other",{hp:0});
const remote=hero(10,"other",{hp:100,line:1});
vlad.linkEndRound107();
assert.deepEqual([vlad.hp,friend.hp,summon.hp,dead.hp,remote.hp],[500,1000,5,0,100]);
vlad.linkBlood107(true);
assert.deepEqual([vlad.hp,friend.hp,summon.hp,dead.hp,remote.hp],[400,800,5,0,400]);
'''


@unittest.skipUnless(NODE, 'Node is required for actual ActionScript methods')
class LinkFormsClientTests(unittest.TestCase):
    def test_links(self):
        stage = ROOT / 'client/src/stages'
        avatar = (stage / '137_Avatar.as').read_text('utf-8')
        game_map = (stage / '175_GameMap.as').read_text('utf-8')
        methods = {
            'linkBadges107':'list', 'linkHidden107':'', 'linkEndRound107':'', 'linkBlood107':'allLanes',
            'linkClearTwin107':'', 'linkTwin107':'', 'linkTwinCast107':'captain,action,effect',
            'linkTwinAttack107':'target', 'linkRelease107':'', 'linkExit107':'',
            'linkCarrier107':'captain,action,effect', 'rangedFriends106':'exclude=false',
            'rangedFoes106':'center=null,radius=3000,maximum=-1,forward=false',
            'rangedPick106':'units,order,heroOnly=false', 'rangedObservers106':'allLanes=false',
            'abilityCandidates':'whichTeam,lane,position,distance,maximum,heroOnly=false,order="nearest",excluded=null,forward=false',
        }
        data = dict(
            avatar={name: (args, translated(avatar,name).replace('function(a:Avatar,b:Avatar)','function(a,b)'))
                    for name,args in methods.items()},
            map={'getAliveList':('param1,targetsOnly=false',translated(game_map,'getAliveList'))},
        )
        result = subprocess.run([NODE,'-e',HARNESS], input=json.dumps(data), capture_output=True,
                                text=True, encoding='utf-8', timeout=15)
        self.assertEqual(result.returncode,0,result.stderr)


if __name__ == '__main__':
    unittest.main()
