package {
 import flash.display.Sprite;
 import flash.desktop.NativeApplication;
 import flash.filesystem.*;
 import com.meng52.game.global.GlobalData;
 import com.meng52.game.module.map.GameMap;
 import com.meng52.game.ui.map.GameMapLayer;
 public class Play extends Sprite {
   import flash.utils.setTimeout;
   import flash.utils.getTimer;
   private var jobs:Array;
   private var log:FileStream = new FileStream();
   private var trial:int=0;
   private var current:int=0;
   public function Play(){
     var f:FileStream = new FileStream();
     var output:Object={};
     var gm:GameMap;
     try{
       log.open(new File(File.applicationDirectory.nativePath).parent.resolvePath("native-results.jsonl"),FileMode.WRITE);
       f.open(File.applicationDirectory.resolvePath("sample.json"),FileMode.READ);
       var data:Object=JSON.parse(f.readUTFBytes(f.bytesAvailable)); f.close();
       GlobalData.$mUserData=data.user;
       GlobalData.$mConfig_simple=data.cfg.system_simple;
       GlobalData.$mConfig_avatar=data.cfg.avatar;
       GlobalData.$mConfig_skill=data.cfg.skill;
       GlobalData.$mConfig_talent=data.cfg.talent;
       GlobalData.$mConfig_equip=data.cfg.equip;
       GlobalData.$mConfig_combat_main=data.cfg.combat_main;
       jobs=data.jobs||[{start:data.start,stage:data.stage,seeds:[data.start.seed]}];
       pump();
     } catch(e:Error){trace("BOOT "+e.getStackTrace());NativeApplication.nativeApplication.exit(1);}
   }
   private function pump():void {
     var startTime:int=getTimer();
     while(current<jobs.length) {
       var job:Object=jobs[current];
       var output:Object={job:current,trial:trial};
       var gm:GameMap=null;
       try{
         GameMapLayer.gl.juggler.purge();
         GameMap.currentAvatar=null;
         GameMap.sample=job;
         job.start.seed=job.seeds[trial];
         gm=new GameMap(job.start.cid,job.start.diff);
         gm.startFight(false);
         for(var i:int=0; i<100000 && !gm.captured; i++) GameMapLayer.gl.juggler.advanceTime(.1);
         output.ticks=i;
         if(!gm.captured) throw new Error("No settlement");
         output.stars=gm.captured.combat_star;
         output.winner=gm.captured.sign;
         output.round=Math.min(GameMap.ROUND_MAX,gm.roundNum+1);
         output.rng=gm.rolls();
         if((trial==0 && !job.compact) || job.settle || (!job.hasWin && gm.captured.sign==1))output.request=gm.captured;
         if(gm.captured.sign==1)job.hasWin=true;
       } catch(e:Error){output.error=e.toString();output.stack=e.getStackTrace();}
       if(gm && trial==0 && !job.compact)output.timeline=gm.timeline;
       log.writeUTFBytes(JSON.stringify(output)+"\n");
       trial++;
       if(trial>=job.seeds.length || output.error){ current++; trial=0; }
       if(getTimer()-startTime>1500){setTimeout(pump,1);return;}
     }
     log.close();NativeApplication.nativeApplication.exit();
   }
 }
}
