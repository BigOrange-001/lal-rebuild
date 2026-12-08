package {
   import flash.desktop.NativeApplication;
   import flash.display.Sprite;
   import flash.events.InvokeEvent;
   import flash.filesystem.File;
   import flash.filesystem.FileMode;
   import flash.filesystem.FileStream;
   import flash.display.BitmapData;
   import flash.display.PNGEncoderOptions;
   import flash.geom.Matrix;
   import flash.geom.ColorTransform;
   import flash.text.TextField;
   import flash.text.TextFormat;

   public class VolleyFixture extends Sprite {
      private var checks:int;
      private var caster:Avatar=new Avatar(1,900,1);
      private var front:Avatar=new Avatar(2,650,1);
      private var rear:Avatar=new Avatar(3,250,1);
      private var flank:Avatar=new Avatar(4,450,0);
      private var sheet:BitmapData=new BitmapData(1000,680,false,0x19242C);
      private var textures:Object={};

      public function VolleyFixture() { NativeApplication.nativeApplication.addEventListener(InvokeEvent.INVOKE,run); }
      private function check(ok:Boolean, msg:String):void { if(!ok) throw new Error(msg);checks++; }
      private function same(a:Number,b:Number):Boolean {return Math.abs(a-b)<.00001;}
      private function events(kind:String):Array {
         var result:Array=[];
         for each(var e:Object in caster.events) if(e.kind==kind) result.push(e);
         return result;
      }
      private function fresh():Object {
         caster.events=[];GameMap.actionDelay=1;caster.foes=[front,rear];
         return {owner:caster,kind:"active"};
      }
      private function hit(c:Object,kind:String,v:Avatar,type:int=1):Number {
         var at:Number=caster.deliver(c,kind,v,type);
         GameMap.actionDelay=Math.max(GameMap.actionDelay,at);
         return at;
      }
      private function renderCell(cell:int, title:String, kind:String):void {
         var x:int=cell%4*250;var y:int=int(cell/4)*340;
         var caption:TextField=new TextField();caption.width=240;caption.height=35;
         caption.defaultTextFormat=new TextFormat("Microsoft YaHei",17,0xF4E5BA,true);
         caption.text=title;sheet.draw(caption,new Matrix(1,0,0,1,x+10,y+6));
         var list:Array=[];
         if(kind=="verdictCard") {
            for(var j:int=0;j<4;j++) Avatar.parts(kind,.25,125,295,27+j*62,70+(j%2)*35,1,list,{flight:.53,spread:(j-1.5)*11,face:j});
         } else {
            var area:Boolean=kind.indexOf("area_")==0;
            Avatar.parts(kind,area ? .17 : .43,125,290,125,area?175:38,1,list,{flight:area ? .45 : .7,spread:0});
         }
         for each(var part:Object in list) {
            var bmp:BitmapData=textures[part.k] as BitmapData;
            if(!bmp) {bmp=Avatar.heroFxPaintV106(part.k);check(bmp!=null,kind+" / "+part.k);textures[part.k]=bmp;}
            var m:Matrix=new Matrix();m.translate(-48,-48);m.scale(part.sx,part.sy);m.rotate(part.r);m.scale(1,part.fy);m.translate(x+part.x,y+part.y);
            var col:uint=part.c;
            sheet.draw(bmp,m,new ColorTransform(((col>>16)&255)/255,((col>>8)&255)/255,(col&255)/255,part.a),part.add?"add":"normal",null,true);
         }
      }
      private function run(e:InvokeEvent):void {
         var dir:File=new File(e.arguments[0]);var log:FileStream=new FileStream();var message:String;var ok:Boolean=false;
         try {
            var c:Object=fresh();var a:Number;var b:Number;var unit:Avatar;var mode:String;var fx:Array;
            var routes:Array=/*ROUTES*/;
            for each(var row:Array in routes)
            {
               var matched:Boolean=false;
               for each(var action:Array in row[2])
                  if(caster.route(row[0],row[1],action,front)==row[3]) matched=true;
               check(matched,row[0]+" "+row[1]+" route missing: "+row[3]);
            }
            check(Avatar.volleyNativeArt106("goldWave")=="e516" && Avatar.volleyNativeArt106("prism")=="e516" && Avatar.volleyNativeArt106("echo")=="e516","shipped native wave bodies");
            for each(mode in ["prism","goldWave","lightning","sunbeam","tide","wall"]) {
               c=fresh();a=hit(c,mode,front);b=hit(c,mode,rear);
               check(b>a && events(mode).length==1,mode+" needs one crossing in rank order");
               if(mode=="prism") {
                  var second:Number=hit(c,mode,rear,3);check(second>b && second-b<.09,"double popup");
                  hit(c,mode,flank);hit(c,mode,flank,3);check(events("echo").length==1 && events("echo")[0].at>b && events("echo")[0].from===rear,"off-lane echo");
               }
            }
            for each(mode in ["venomArrow","frostArrow","spiritArrow","hex","knife"]) {
               c=fresh();for(var r:int=0;r<3;r++){c.volleyRound=r;hit(c,mode,front);hit(c,mode,rear);}
               fx=events(mode=="venomArrow"?mode:mode+"Fan");check(fx.length==3,mode+" repeated volley count");
               check(fx[0].at<fx[1].at && fx[1].at<fx[2].at,mode+" volley order");
               c=fresh();hit(c,mode,front);var single:Object=caster.events[0];
               c=fresh();hit(c,mode,front);hit(c,mode,rear);check(caster.events[0].pos===single.pos && caster.events[0].flight===single.flight && caster.events.length==1,mode+" independent of target count");
            }
            c=fresh();
            for each(unit in [front,rear,flank,new Avatar(5,180,2)]) hit(c,"verdictCard",unit);
            fx=events("verdictCard");check(fx.length==4,"four cards");for each(var card:Object in fx) check(same(card.at,fx[0].at),"simultaneous cards");
            c=fresh();hit(c,"aces",front);hit(c,"aces",rear);check(events("card").length==3 && events("card")[2].target===front,"three aces one target");
            c=fresh();a=hit(c,"orb",front);b=hit(c,"orb",front,3);
            check(a<b && events("orb").length==1 && Math.abs(events("orb")[0].pos-front.pos)<=65,"one target, outbound and return");
            for each(mode in ["glaive","boomerang"]) {
               c=fresh();a=hit(c,mode,front);b=hit(c,mode,rear);var outward:Number=b;
               b=hit(c,mode,rear);var home:Number=hit(c,mode,front);check(a<outward && outward<b && b<home && events(mode).length==1,mode+" return direction");
            }
            var third:Avatar=new Avatar(6,100,1);
            var ro:SkillSet=new SkillSet();ro.avatar=caster;ro.skillSetData={name:"弹射刃雨"};
            for each(row in routes) if(row[0]=="A_1078_6" && row[3]=="ricochetBlade")
               for each(action in row[2]) if(action[0]=="ricochet_bursts") ro.active=action;
            c=fresh();caster.foes=[front,rear,third];caster.avatarData.id="A_1078_6";
            GameMap.currentMap={getAliveList:function(team:int):Array{return caster.foes;}};
            caster.castContext=c;c.skill=ro;ro.cast();
            var blades:Array=events("ricochetBlade");check(blades.length==12,"three complete four-leg throws");
            for(var j:int=0;j<12;j++){
               check(blades[j].from===(j%4==0?caster:blades[j-1].target),"correct blade origin "+j);
               if(j>0){
                  var arrival:Number=blades[j-1].at+blades[j-1].flight;
                  check(j%4 ? same(blades[j].at,arrival) : blades[j].at>=arrival+.14,"continuous ricochet, separate rounds");
                  if(j%4) check(same(blades[j].spin,blades[j-1].spin+13*blades[j-1].flight),"continuous blade rotation");
               }
            }
            c=fresh();caster.foes=[front,rear,third];caster.castContext={owner:caster,kind:"passive",volleyOverride:"ricochetBlade"};
            ro.castBasicRicochet105(front,ro.active);blades=events("ricochetBlade");
            check(blades.length==2 && blades[0].from===front && blades[1].from===blades[0].target,"basic hit never relaunched");
            c=fresh();caster.foes=[front];caster.castContext=c;c.skill=ro;ro.cast();
            check(events("ricochetBlade").length==3,"lone target gets three primary throws");
            c=fresh();caster.foes=[front];caster.castContext={owner:caster,kind:"passive",volleyOverride:"ricochetBlade"};
            ro.castBasicRicochet105(front,ro.active);check(caster.events.length==0,"no phantom basic bounce");
            c=fresh();caster.foes=[front,rear,third];caster.castContext=c;c.skill=ro;caster.dropOnLaunch=rear;
            ro.cast();blades=events("ricochetBlade");check(blades[1].from===front && blades[1].target===third,"skip removed hop without teleporting");rear.hp=100;
            c=fresh();hit(c,"bounce",front);hit(c,"bounce",rear);hit(c,"bounce",front);
            fx=events("bounce");check(fx.length==3 && fx[1].from===front && fx[2].from===rear && fx[1].at>=fx[0].at+fx[0].flight,"bounce source/time");
            for each(mode in ["rocket","deathRocket","bomb","cask","clocks","pillar","growth","magnet","pulse","spores","crows","shark","firework"]) {
               c=fresh();c.volleyCenter=front;hit(c,mode,front);hit(c,mode,rear);
               check(events("area_"+mode).length==1 && events("area_"+mode)[0].target===front || mode=="crows" && events("area_crows")[0].target===caster,mode+" center");
               if(mode=="clocks")check(events("clock").length==2,"double clock");
               if(mode=="spores")check(events("mushroom").length==3 && events("planted").length==2,"three traps, two stay planted");
               if(mode=="rocket" || mode=="deathRocket" || mode=="bomb")check(events(mode).length==1,mode+" splash");
            }
            c=fresh();for(var tickNo:int=0;tickNo<5;tickNo++){hit(c,"crows",front);hit(c,"crows",rear);}
            check(events("area_crows").length==5 && events("fswarm").length==1,"five beats under one crow swarm");
            c=fresh();hit(c,"bait",front);check(events("bait").length==1 && events("area_bait").length==0,"fish attaches before detonation");
            c=fresh();caster.field(c,"shark",front);hit(c,"shark",rear);check(events("master_shark").length==1 && events("area_shark").length==1,"one delayed shark");
            c=fresh();caster.field(c,"firework",front);hit(c,"firework",rear);check(events("area_firework").length==1 && events("area_firework")[0].target===front,"charge bursts on its host");
            c=fresh();c.volleyColor=2;hit(c,"pickCard",front);check(events("blueCard").length==1,"blue card");
            c=fresh();c.volleySource=front;hit(c,"pix",rear);check(events("pix").length==3 && events("pix")[0].from===front,"pix companion");
            c=fresh();caster.field(c,"gem",caster);caster.field(c,"gem",front);hit(c,"gem",rear);
            fx=events("area_gem");check(fx.length==2 && same(fx[0].at,fx[1].at) && fx[0].from===caster && fx[1].from===front,"two gem hosts");
            var names:Array=["寒冰齐射","万能选牌","贯通弩箭","回旋刃","烈焰之柱","双弹共振","禁军之墙","剧毒蘑菇"];
            var kinds:Array=["frostArrowFan","verdictCard","venomArrow","glaive","area_pillar","area_clocks","wall","area_spores"];
            for(var index:int=0;index<names.length;index++)renderCell(index,names[index],kinds[index]);
            // Exercise every advertised painter and every stage of its timeline.
            for each(mode in caster.styles()) {
               for each(var variant:String in [mode,"area_"+mode]) {
                  var frames:int=0;
                  for(var tick:int=1;tick<=8;tick++) {
                     var parts:Array=[];Avatar.parts(variant,tick*.08,20,220,180,40,7,parts,{flight:.65,spread:17});
                     for each(var sprite:Object in parts) {
                        check(isFinite(sprite.x) && isFinite(sprite.y) && sprite.a>0 && sprite.a<=1,variant+" geometry");
                        if(!textures[sprite.k]) textures[sprite.k]=Avatar.heroFxPaintV106(sprite.k);
                        check(textures[sprite.k]!=null,variant+" texture "+sprite.k);
                     }
                     if(parts.length) frames++;
                  }
                  check(frames>=5,variant+" frames");
               }
            }
            log.open(dir.resolvePath("volley-preview.png"),FileMode.WRITE);log.writeBytes(sheet.encode(sheet.rect,new PNGEncoderOptions()));log.close();
            message="PASS "+checks+" assertions";ok=true;
         }catch(err:Error){message=err.getStackTrace() || err.message;}
         log.open(dir.resolvePath("result.txt"),FileMode.WRITE);log.writeUTFBytes(message);log.close();
         NativeApplication.nativeApplication.exit(ok?0:1);
      }
   }
}
import flash.display.Sprite;
import flash.filters.GlowFilter;
import flash.geom.Matrix;
class GameMapConfig {public static const LINE_POS:int=3000;public static const MIN_SPACE_POS:int=100;}
class GameMap { public static var currentMap:Object;public static var actionDelay:Number=0; }
class GameMapLayer {public static var isFastest:Boolean=true;public static var gl:Object={};}
class SkillSet {
   public var skillSetData:Object;public var active:Array;public var avatar:Avatar;
   private var currentActionTargets:Object={},currentTargetGroups:Object={};
   public function getNativeAction():Array{return active;}
   public function getCastRange():int{return 3000;}
   private function getCustomActionTargets(i:int,a:Object,b:Object,ally:Boolean):Vector.<Avatar>{return Vector.<Avatar>(avatar.foes);}
   public function cast():void{castRicochetBursts(0,active);}
   /*RICOCHET*/
}
class Avatar {
   private static const TIMED_HIT_FX106:String="timed_hit106";
   public var pos:int,line:int,team:int,abilityIndex:int,offset:int;public var events:Array,foes:Array,abilityState:Object={},avatarData:Object={};
   public var fightRes:Sprite=null;
   public var id:String,hp:int=100,otherTeam:int=2,castContext:Object,dropOnLaunch:Avatar;
   public static function skillAreaRadius(n:Number):int{return int(n*1.4);}
   public function attackAimList(units:Vector.<Avatar>,type:int,total:Number,aoe:int,fx:String,ban:Boolean,buff:Object,range:int,weight:Number,from:Avatar):int {
      var m:String=volleyMode106(castContext,false,units[0],type,fx);
      if(!m)throw new Error("unclaimed ricochet receipt");
      GameMap.actionDelay=volleyImpact106(castContext,m,units[0],type,false,from);
      if(dropOnLaunch){dropOnLaunch.hp=0;dropOnLaunch=null;}
      return 1;
   }
   public function Avatar(id:int,p:int,l:int){this.id="u"+id;abilityIndex=id;pos=p;line=l;team=id==1?1:2;}
   public function route(id:String,name:String,a:Array,victim:Avatar):String {
      avatarData.id=id;var slot:SkillSet=new SkillSet();slot.skillSetData={name:name};slot.active=a;
      return volleyMode106({owner:this,kind:"active",skill:slot},false,victim,1,a[0]=="manual_ability"?a[3]:a[a.length-1]);
   }
   public function field(c:Object,m:String,u:Avatar):void{volleyField106(c,m,u);}
   public function deliver(c:Object,m:String,u:Avatar,type:int):Number {
      if(m=="orb" || m=="glaive" || m=="boomerang") {
         var group:Vector.<Avatar>=m=="orb" ? Vector.<Avatar>([u]) : Vector.<Avatar>(foes);
         volleyTurn106(c,group,group.length-1);
      }
      return volleyImpact106(c,m,u,type,false);
   }
   private function rangedFoes106(center:Avatar,r:int,n:int,front:Boolean):Array{return foes.slice(0,n);}
   private static function attackTween(...args):void{}
   private function heroFx106(kind:String,dest:Avatar,opt:Object):void{
      events.push({kind:kind.substr(2),at:GameMap.actionDelay+Number(opt.delay||0),target:dest,from:opt.from,pos:opt.pos,spin:opt.p?opt.p.spin:0,flight:opt.p?opt.p.flight:0});
   }
   public function styles():Array{var result:Array=[];for(var k:String in VOLLEY_COLORS106)result.push(k);return result;}
   public static function parts(k:String,t:Number,sx:Number,sy:Number,tx:Number,ty:Number,seed:int,o:Array,p:Object):void{heroFxSpritesV106(k,t,sx,sy,tx,ty,seed,o,p);}
   /*PRODUCTION*/
}
