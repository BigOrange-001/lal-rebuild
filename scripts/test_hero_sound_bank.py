"""Check that every registered hero timeline can read a complete MP3 from the shipped bank."""
import json
import re
import subprocess
import unittest
from test_nightbringer_yasuo_effects import method
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class HeroSoundBank(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        bank = (ROOT / "client/resources/app/assets/audio/hero_fx106.bank").read_bytes()
        size = int.from_bytes(bank[:4], "big")
        cls.index = json.loads(bank[4:4+size])
        cls.payload = bank[4+size:]

    def test_all_entries_are_contiguous_mp3s(self):
        offset = 0
        for key, (start, size) in self.index.items():
            with self.subTest(key=key):
                self.assertEqual(start, offset)
                self.assertGreater(size, 0)
                self.assertEqual(self.payload[start:start+2], b"\xff\xfb")
            offset += size
        self.assertEqual(offset, len(self.payload))

    def test_visual_timeline_coverage(self):
        avatar = (ROOT / "client/src/stages/137_Avatar.as").read_text("utf8")
        for path in (ROOT / "client/src").glob("*.aspart"):
            for match in re.finditer(r'function heroFxLife([A-Z])106\(.*?\n      }', path.read_text("utf8"), re.S):
                group = match[1].lower()
                for kind in re.findall(r'"(\w+)"', match[0]):
                    key = group + ":" + kind
                    if key in self.index:
                        continue
                    # Some visual variants explicitly share their parent's recording.
                    calls = re.findall(r'heroFx106\("' + re.escape(key) + r'",([^;]+?)\);', avatar)
                    self.assertTrue(calls, key)
                    for args in calls:
                        alias = re.search(r'soundKey:\s*"([^"]+)"', args)
                        self.assertIsNotNone(alias, key)
                        self.assertIn(alias[1], self.index)

    def test_december_sound_dispatch(self):
        avatar = (ROOT / "client/src/stages/137_Avatar.as").read_text("utf8")
        # Exercise the shipping wrapper and the mixer handoff for off-screen targets.
        script = r'''const assert = require("node:assert/strict");
const cues = new Set(CUES), GameMap = {currentMap:{}, actionDelay:.4};
let scheduled = [], played = [];
const GameMapLayer = {isFastest:false, gl:{delayCall(fn, at, ...args){scheduled.push({fn,at,args})}}};
function heroFxLife106(){return .72}
function heroFxReady106(){return true}
function heroFxOrigin106(){return null}
function heroFxGround106(){return null}
function heroSound106(key){assert.ok(cues.has(key),key);played.push(key)}
function heroFxStart106(kind,source,target,extra,battle){START}
function heroFx106(kind,target,extra){QUEUE}
function decemberFx106(kind,target,delay=0,soundKey=null){DECEMBER}
const actor={line:0,pos:80,offset:0};
decemberFx106.call(actor,"b:zed_cut",actor,.18);
decemberFx106.call(actor,"c:kbolt",actor,0,"winter:void_bolt");
assert.deepEqual(scheduled.map(x=>Math.round(x.at*100)), [58,40]);
for(const {fn,args} of scheduled)fn(...args);
assert.deepEqual(played,["b:zed_cut","winter:void_bolt"]);
GameMap.currentMap={};
scheduled[0].fn(...scheduled[0].args);
assert.equal(played.length,2);
GameMapLayer.isFastest=true;
decemberFx106.call(actor,"b:zed_cut",actor);
assert.equal(scheduled.length,2);
'''
        script = script.replace("CUES", json.dumps(list(self.index)))
        script = script.replace("START", method(avatar, "heroFxStart106").split("var holder=")[0])
        queue = method(avatar, "heroFx106").replace("extra.from is Avatar", "extra.from")
        script = script.replace("QUEUE", queue)
        script = script.replace("DECEMBER", "with(this){" + method(avatar, "decemberFx106") + "}")
        subprocess.run(["node"], input=script, text=True, check=True)
        for name in ("zedMarks", "mordeClaim", "fiddleGhost"):
            self.assertIn("mark:" + name, self.index)

    def test_ghost_feedback_matches_resolved_targets(self):
        avatar = (ROOT / "client/src/stages/137_Avatar.as").read_text("utf8")
        script = r'''const assert=require("node:assert/strict");
const events=[];
function foe(id,hpRate,shield,immune=false){
    return {id,hpRate,shield,hp:10,buffs:{},immune,
        shieldValue104(){return this.shield},removeBuff(){this.shield=0},
        addBuff(kind){if(!this.immune)this.buffs[kind]=true}};
}
const foes=[foe("ward",.8,40),foe("bare",.7,0),foe("half",.5,20),foe("immune",.3,0,true)];
const caster={avatarData:{id:"A_1218_6"},abilityState:{fiddleGhost:true},hp:100,
    getDamage:()=>50,abilityAllEnemies:()=>foes,sixNextRaw105(){},
    abilityControl(unit,kind){unit.addBuff(kind)},
    decemberFx106(kind,unit){events.push([kind,unit.id])}};
function winterEvent(event,target,overflow){with(this){BODY}}
winterEvent.call(caster,"turn_start",null,0);
assert.deepEqual(events,[["b:fiddle_break","ward"],["b:fiddle_hex","ward"],
                         ["b:fiddle_hex","bare"],["b:fiddle_silence","half"]]);
winterEvent.call(caster,"turn_start",null,0);
assert.equal(events.length,4);
'''
        script = script.replace("BODY", method(avatar, "winterEvent106"))
        subprocess.run(["node"], input=script, text=True, check=True)

    def test_specialized_state_marks(self):
        for path in (ROOT / "client/src").glob("*.aspart"):
            for body in re.findall(r'function heroFxState[A-Z]106\(.*?\n      }', path.read_text("utf8"), re.S):
                for name in re.findall(r'case "(\w+)"', body):
                    self.assertIn("mark:" + name, self.index)

    def test_cast_routing_matches_authored_slots(self):
        source = (ROOT / "client/src/master_skill_fx_106.aspart").read_text("utf8")
        for hero, normal, captain in re.findall(r'"(\d+)":\[([^,]+),([^\]]+)\]', source):
            for slot, art in (("normal",normal),("captain",captain)):
                self.assertEqual("cast:"+hero+"_"+slot in self.index,art!="null")

    def test_curse_callback_and_saturated_mixer(self):
        avatar = (ROOT / "client/src/stages/137_Avatar.as").read_text("utf8")
        self.assertIn('if(param1=="curse") sixBatchCurse105();', avatar)
        self.assertLess(method(avatar,"heroFxStart106").index("heroSound106("),
                        method(avatar,"heroFxStart106").index("if(!from || !to)"))
        script = r'''const assert=require("node:assert/strict");
const GameMap={actionDelay:.38}, HFX_E_HIT106=.47;
const GameMapLayer={isFastest:false}, SoundManager={isSoundPlay:true};
const flash={media:{SoundTransform:class {constructor(volume){this.volume=volume}}}};
const heroFinisherAudio106={}, hSoundLast106={}, hSoundChannels106=[];let stopped=0;
function heroSoundClip106(){return {length:10000,play:()=>({stop(){stopped++}})}}
function heroSound106(key,quiet=false){MIXER}
for(let i=0;i<8;i++)heroSound106("ordinary:"+i);
let events=[],poison=0,connected=true,finished=0,passive=true,observerHp=100;
let target={hp:100};
function heroQueueSound106(key,at){events.push([key,at]);heroSound106(key)}
function abilityAllEnemies(){return [{hp:observerHp,skillB:{},sixBatchPassive105:()=>passive?[0,0,0,"FX60_MAGIC",1.75,.8]:null,
    sixFollowupHit105:(victim)=>{assert.equal(victim,target);return connected},getDamage:()=>100}]}
function beginAbilityAttack(){return {}}
function endAbilityAttack(response){assert.equal(response.shacoDaggerSound106,true);finished++}
function addBuff(){poison++}
function curse(){with(this){CURSE}}
curse.call(target);
assert.deepEqual(events,[["e:sdagger",.38],["proc:shaco_poison",.38+.47]]);
assert.equal(poison,1);assert.equal(stopped,2);assert.equal(hSoundChannels106.length,8);
events=[];connected=false;curse.call(target);
assert.deepEqual(events,[["e:sdagger",.38]]);assert.equal(poison,1);
events=[];passive=false;curse.call(target);passive=true;observerHp=0;curse.call(target);
assert.deepEqual(events,[]);assert.equal(finished,2);
'''
        mixer = method(avatar,"heroSound106").replace("catch(error:Error)","catch(error)")
        script = script.replace("MIXER",mixer).replace("CURSE",method(avatar,"sixBatchCurse105"))
        subprocess.run(["node"],input=script,text=True,check=True)


if __name__ == "__main__":
    unittest.main()
