package com.meng52.game.module.skill
{
   import com.meng52.game.ui.effect.DisplayTools;
   import com.meng52.game.module.avatar.Avatar;
   import starling.display.DisplayObject;

   public class Buff
   {

      public static const BUFF_FPS:int = 10;

      public static const BUFF_STUN:String = "stun";

      public static const BUFF_SILENCE:String = "silence";

      public static const BUFF_WEAK:String = "weak";

      public static const BUFF_SUNDER:String = "sunder";

      public static const BUFF_POISON:String = "poison";

      public static const BUFF_BURN:String = "burn";

      public static const BUFF_EVIL:String = "evil";

      public static const BUFF_CURSE:String = "curse";

      public static const BUFF_SUMMON:String = "summon";

      public static const BUFF_SHIELD:String = "shield";

      public static const BUFF_STRONG:String = "strong";

      public static const BUFF_TAUNT:String = "taunt";

      public static const BUFF_BLESS:String = "bless";

      public static const BUFF_STEEL:String = "steel";

      public static const BUFF_PURIFY:String = "purify";

      public static const BUFF_PULL:String = "pull";

      public static const BUFF_PUSH:String = "push";

      public static const BUFF_HITUP:String = "hitup";

      public static const BUFF_FLEEUP:String = "fleeup";

      public static const BUFF_CRITUP:String = "critup";

      public static const BUFF_TOUGHUP:String = "toughup";

      public static const BUFF_ASUCK:String = "asuck";

      public static const BUFF_BACK:String = "back";

      public static const BUFF_AVENGE:String = "avenge";

      public static const LIST_DEBUFF:Array = ["root","stun","silence","weak","sunder","poison","burn","evil","curse","charm"];

      public static const LIST_BUFF:Array = ["shield","strong","taunt","bless","steel","armor","hitup","fleeup","critup","toughup","purify","book_penetration","rakanDodge","baobaoGift"];

      public var source:Avatar;

      public var type:String;

      public var round:int;

      public var value:Number;

      public var curseLayers106:Array;

      public var poisonHpRate104:Number = 1;

      // Acquisition order: purify cancels the earliest debuff and curse
      // strips the earliest good buff. A refreshed buff keeps its first stamp.
      private static var serial106:int = 0;

      public var seq:int;

      public static function nextSequence106() : int
      {
         return ++serial106;
      }

      private var m_do:DisplayObject;

      public function Buff(param1:String, param2:int, param3:Number = 0)
      {
         super();
         type = param1;
         round = param2;
         value = param3;
         seq = nextSequence106();
      }

      public function get displayObject() : DisplayObject
      {
         var _loc1_:* = undefined;
         if(!m_do)
         {
            _loc1_ = DisplayTools.getAttrs(type == "charm" ? BUFF_STUN : type == "baobaoGift" ? BUFF_STRONG : type);
            // Use the same animated status-effect path as shield and bless.
            m_do = DisplayTools.newDisplayObject(_loc1_);
            if(m_do && type == BUFF_CURSE) m_do.name = "curseSeal";
         }
         return m_do;
      }

   }
}
