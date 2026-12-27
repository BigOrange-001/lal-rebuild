"""Run the maintained AS skin methods in a deterministic combat fixture.

Only AS syntax is translated; the skill/event method bodies are not reimplemented.
AIR damage/visual primitives are fixture stubs. FFDec compilation is separate.
"""
import re, json, subprocess, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def balanced(s,start):
 depth=0;quote=None;escape=False
 for i in range(start,len(s)):
  c=s[i]
  if quote:
   if escape:escape=False
   elif c=='\\':escape=True
   elif c==quote:quote=None
   continue
  if c in ('"',"'"):quote=c;continue
  if c in '({[':depth+=1
  if c in ')}]':
   depth-=1
   if depth==0:return i
 raise ValueError('unbalanced')

def translate():
 from test_avatar_passive import skill_effect_methods
 source=(ROOT/'client/src/skin_revision_v2.aspart').read_text('utf8');out=[]
 pattern=re.compile(r'(?:private|public) function (\w+)\((.*?)\)\s*:\s*[\w.<>]+\s*\{',re.S)
 for m in pattern.finditer(source):
  start=m.end()-1;body=source[start+1:balanced(source,start)]
  params=re.sub(r':(?:Vector\.<\w+>|\w+|\*)','',m[2])
  body=re.sub(r'\bvar (\w+)\s*:(?:Vector\.<\w+>|\w+|\*)',r'var \1',body)
  body=re.sub(r'\s+as\s+(?:Array|Avatar|Object|Vector\.<Avatar>)','',body)
  body=body.replace('new Vector.<Avatar>()','[]')
  while 'for each(' in body:
   a=body.index('for each(');b=balanced(body,a+8)
   left,right=body[a+9:b].split(' in ',1)
   body=body[:a]+'for ('+left+' of '+right+')'+body[b+1:]
  body=re.sub(r'function\((.*?)\):Number',lambda m:'function('+re.sub(r':\w+','',m[1])+')',body)
  out.append('methods.'+m[1]+'=function('+params+'){with(this){'+body+'}};')
 return skill_effect_methods() + '\n'.join(out)

_runtime_data=None
def runtime_data():
 global _runtime_data
 if _runtime_data is None:
  from gateway import Backend
  from native_skill_snapshot import _native_skill_snapshot
  b=Backend(':memory:',ROOT/'config/reconstruction/full-config.json')
  try:
   cfg=b.config['cfg']
   avatars={}
   for aid,h in cfg['avatar'].items():
    family=h.get('skin_revision_v2_104')
    if not family or not (aid.endswith('_6') or aid=='A_1140_5'):continue
    # This fixture translates the retained legacy implementation.
    ids=[]
    for i,slot in enumerate((10,11,13)):
     key=f'skin2_{family}_{i}'
     options=[h['pl'][slot],f'S_985{family}{slot}_6',f'S_985{family}{slot}_5']
     ids.append(next((sid for sid in options if sid in cfg['skill'] and
                      cfg['skill'][sid]['skill'][0][:2]==['manual_ability',key]),h['pl'][slot]))
    avatars[aid]=dict(family=family,skills=[_native_skill_snapshot(cfg,sid,rank)
                                           for sid,rank in zip(ids,(10,1,1))])
   from equipment_bonds_104 import equipped_bonds,skill_id
   aid='A_1221_6';source=cfg['avatar'][aid]['pl'][13]
   sid=skill_id(cfg,aid,source,equipped_bonds(cfg,aid,['E_4999_6']))
   _runtime_data=dict(avatar=avatars,skill=cfg['skill'],annie_core=_native_skill_snapshot(cfg,sid,1))
  finally:b.clock.close();b.db.close()
 return _runtime_data

class NativeRevisionTests(unittest.TestCase):
 def test_native_runtime_scenarios(self):
  script=(ROOT/'scripts/skin_revision_fixture.js').read_text('utf8').replace('/*METHODS*/',translate()).replace('/*RUNTIME_DATA*/',json.dumps(runtime_data(),ensure_ascii=False))
  result=subprocess.run(['node'],input=script,cwd=ROOT,capture_output=True,text=True,encoding='utf8')
  self.assertEqual(result.returncode,0,result.stdout+'\n'+result.stderr)
  print(result.stdout)

if __name__=='__main__':unittest.main()
