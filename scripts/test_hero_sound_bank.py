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

    def test_sampled_hero_cues_match_shipped_recordings(self):
        directory = ROOT / "config/reconstruction/hero-sound/recordings"
        cues = json.loads((directory / "events.json").read_text("utf-8"))
        avatar = (ROOT / "client/src/stages/137_Avatar.as").read_text("utf-8")
        for key in cues:
            with self.subTest(key=key):
                offset, size = self.index[key]
                source = directory / (key.replace(":", "_") + ".mp3")
                self.assertEqual(self.payload[offset:offset+size], source.read_bytes())
                self.assertIn('"' + key + '"', avatar)
        for art, sound in (("bolt", "bolt"), ("charge", "draw"), ("arrow", "pierce"),
                           ("chain", "chain"), ("burst", "burst")):
            call = re.search(r'heroFx106\("x:' + art + r'",([^;]+)\);', avatar)
            self.assertIsNotNone(call, art)
            self.assertIn('soundKey:"empyrean:' + sound + '"', call[1])

    def test_golden_vow_uses_one_slash_one_shield_and_kill_only_chime(self):
        avatar = (ROOT / "client/src/stages/137_Avatar.as").read_text("utf8")
        knight = method(avatar, "skinReworkGaren")
        for key in ("bind", "block", "slash", "shield", "verdict", "triumph"):
            self.assertIn("vow:" + key, self.index)
        self.assertIn('heroFx106("d:gcleave",target,{soundKey:"vow:slash",soundHandled:true})', knight)
        shield = method(avatar, "vowShields")
        self.assertIn('soundKey:"vow:shield",soundHandled:silent', shield)
        self.assertIn('silent = true', shield)
        self.assertLess(knight.index('soundKey:"vow:verdict"'), knight.index('target.hp <= 0'))
        self.assertGreater(knight.index('soundKey:"vow:triumph"'), knight.index('target.hp <= 0'))
        self.assertIn('vowShields(v[8],.45,true)', knight)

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
function decemberFx106(kind,target,delay=0,soundKey=null,variant=null){DECEMBER}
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
const int=Math.trunc, GameMap={actionDelay:0}, parallelVisualBatches=[], currentAbilityAttack=()=>null;
const TIMED_HIT_FX106="timed_hit106", CROW_FLIGHT106=.40, SOUL_RETURN106=.48;
const events=[];
function beginParallelVisualBatch(){BEGIN}
function setParallelVisualWave(batch,wave,step=.15){WAVE}
function endParallelVisualBatch(batch){END}
function record(kind,id,delay=0){events.push([kind,id,Math.round((GameMap.actionDelay+delay)*100)])}
function foe(id,hpRate,shield,immune=false){
    return {id,hpRate,shield,hp:10,buffs:{},immune,
        shieldValue104(){return this.shield},removeBuff(){this.shield=0},
        addBuff(kind){if(!this.immune)this.buffs[kind]=true}};
}
const foes=[foe("ward",.8,40),foe("bare",.7,0),foe("half",.5,20),foe("immune",.3,0,true)];
const caster={id:"caster",avatarData:{id:"A_1218_6"},abilityState:{fiddleGhost:true},hp:100,
    getDamage:()=>50,abilityAllEnemies:()=>foes,
    sixNextRaw105(unit,amount,type,effect){
        assert.equal(effect,TIMED_HIT_FX106);record("hit",unit.id);
        if(!unit.immune)unit.hp-=4;GameMap.actionDelay+=.17;
    },
    rangedHeal106(unit,amount){unit.hp+=amount;record("heal",amount)},
    abilityControl(unit,kind){unit.addBuff(kind)},
    decemberFx106(kind,unit,delay=0,key=null,p=null){record(kind,unit.id,delay);
        if(kind=="d:fdrain")assert.equal(p.drained,!unit.immune)},
    winterReleaseCrows106(){with(this){CROWS}},
    winterSiphonPulse106(){with(this){DRAIN}}};
function winterEvent(event,target,overflow){with(this){BODY}}
winterEvent.call(caster,"turn_start",null,0);
assert.deepEqual(events,[...foes.map(u=>["d:fswarm",u.id,0]),["b:fiddle_break","ward",40],
    ["b:fiddle_hex","ward",40],["b:fiddle_hex","bare",40],["hit","half",40],
    ["b:fiddle_silence","half",40],["hit","immune",40]]);
winterEvent.call(caster,"turn_start",null,0);
assert.equal(events.length,10);
events.length=0;GameMap.actionDelay=0;caster.abilityState.fiddleDrain={damage:1.75,recovery:.5};
winterEvent.call(caster,"turn_end",null,0);
assert.deepEqual(events,[...foes.flatMap(u=>[["hit",u.id,0],["d:fdrain",u.id,0]]),
    ["heal",6,48],["d:fsoul","caster",48]]);
assert.equal(parallelVisualBatches.length,0);
'''
        for marker, name in {"BODY":"winterEvent106", "CROWS":"winterReleaseCrows106",
                              "DRAIN":"winterSiphonPulse106", "BEGIN":"beginParallelVisualBatch",
                              "WAVE":"setParallelVisualWave", "END":"endParallelVisualBatch"}.items():
            script = script.replace(marker, method(avatar, name))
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
function rangedObservers106(allLanes){assert.equal(allLanes,true);return [{hp:observerHp,skillB:{},sixBatchPassive105:()=>passive?[0,0,0,"FX60_MAGIC",1.75,.8]:null,
    skinBondNumber104:(key,value)=>value,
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
heroSound106("u:steel");
assert.equal(stopped,4);
heroSound106("u:steel");
assert.equal(stopped,4);
'''
        mixer = method(avatar,"heroSound106").replace("catch(error:Error)","catch(error)")
        script = script.replace("MIXER",mixer).replace("CURSE",method(avatar,"sixBatchCurse105"))
        subprocess.run(["node"],input=script,text=True,check=True)


if __name__ == "__main__":
    unittest.main()
