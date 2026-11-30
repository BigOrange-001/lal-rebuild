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
        for path in (ROOT / "client/src").glob("*.aspart"):
            for match in re.finditer(r'function heroFxLife([A-Z])106\(.*?\n      }', path.read_text("utf8"), re.S):
                group = match[1].lower()
                for kind in re.findall(r'"(\w+)"', match[0]):
                    self.assertIn(group + ":" + kind, self.index)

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
