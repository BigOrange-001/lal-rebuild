package com.meng52.game.module.map
{
   public class Random
   {
      public static var seed:int = 82684;
      public static var seed2:int = 82684;
      public static var seedNum:int = 0;

      public static const NUM_1:int = 239641;
      public static const NUM_2:int = 6700417;
      public static const NUM_3:int = 9991;

      private static const STATE_COUNT:Number = 4294967295;
      private static const ZERO_SEED:uint = 0x6d2b79f5;

      public static function getRandom(param1:int = 100) : int
      {
         if(param1 <= 0) throw new ArgumentError("maximum must be a positive integer");
         var state:uint = uint(seed) || ZERO_SEED;
         var limit:Number = STATE_COUNT - STATE_COUNT % param1;
         var sample:Number;
         // Xorshift32 visits every nonzero state. Reject the incomplete last bucket.
         do
         {
            state ^= state << 13;
            state ^= state >>> 17;
            state ^= state << 5;
            sample = Number(state) - 1;
         }
         while(sample >= limit);
         seed = int(state);
         ++seedNum;
         var result:int = int(sample % param1);
         trace(seedNum,seed,result);
         GameMapTools.gameTrace("第" + seedNum + "次種子：" + seed);
         return result;
      }

      public static function getRandom2(param1:int = 100) : int
      {
         // The separate drop stream keeps the results associated with existing seeds.
         seed2 = ((seed2 + NUM_3 << 3) + NUM_2) % NUM_1;
         return seed2 % param1;
      }
   }
}
