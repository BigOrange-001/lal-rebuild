package com.meng52.game.global
{
   import com.meng52.game.Game;
   import com.meng52.game.module.skill.SkillSet;
   import com.meng52.game.ui.element.ItemExplorationSelectTeam;
   import com.meng52.game.ui.element.ItemPVPBattleOfThePeak;
   import com.meng52.game.ui.element.ItemPVPBattleOfThePeakDefense;
   import com.meng52.game.ui.element.ItemTeamEmbattle;
   import com.meng52.global.GlobalStaticConst;
   import com.meng52.utils.StageWebViewBase;
   import feathers.controls.SimpleScrollBar;
   import feathers.display.Scale3Image;
   import feathers.textures.Scale3Textures;
   import flash.display.MovieClip;
   import flash.display.Bitmap;
   import flash.display.BitmapData;
   import flash.display.Loader;
   import flash.events.Event;
   import flash.events.IOErrorEvent;
   import flash.events.SecurityErrorEvent;
   import flash.media.Sound;
   import flash.net.URLLoader;
   import flash.net.URLLoaderDataFormat;
   import flash.net.URLRequest;
   import flash.system.LoaderContext;
   import flash.text.TextFormat;
   import flash.utils.ByteArray;
   import flash.utils.setTimeout;
   import flash.utils.clearTimeout;
   import flash.geom.Rectangle;
   import flash.utils.Dictionary;
   import starling.core.Starling;
   import starling.events.EventDispatcher;
   import starling.utils.AssetManager;
   import starling.textures.Texture;
   
   public class GlobalData
   {
      public static var $formationShare104:Object = {};
      public static var $arenaRaid105:Object = {};
      // Non-null only while an Abyss Corridor battle is being prepared or fought.
      // Fields: heroes (pool id -> display data), team (slot order), node_id,
      // pending (saved combat result to resume), finish (last finish reply), resume.
      public static var $abyss104:Object = null;
      
      public static var First_Get_5Star_Avatar:String = "first_get_5star_avatar";
      
      public static var First_Get_6Star_Avatar:String = "first_get_6star_avatar";
      
      public static var skillB:SkillSet;
      
      public static var skillBoo:Boolean;
      
      public static var sensitiveWords:String;
      
      public static var $notificationsIOS_token:String = "";
      
      public static var $gameLanguage:String = "";
      
      public static const $service_area_star:int = 999;
      
      public static var $pfUserInfo:Object;
      
      public static var $fullScreenWidth:Number = 0;
      
      public static var $fullScreenHeight:Number = 0;
      
      public static var $isNotFullScreen:Boolean = false;
      
      public static var $isNotFullScreenX:Number = 0;
      
      public static var $mConfigIcon:XML;
      
      public static var $mConfigInitLoader:XML;
      
      public static var $mConfigInitWord:XML;
      
      public static var $mStarlingStageWidth:Number = 0;
      
      public static var $mStarlingStageHeight:Number = 0;
      
      public static var $mStage$Starling_w:Number = 0;
      
      public static var $mStage$Starling_h:Number = 0;
      
      public static var $mStageWidth:Number = 0;
      
      public static var $mStageHeight:Number = 0;
      
      public static var $logStr:String = "";
      
      public static var $assetManager:AssetManager;
      
      public static var $mStarling:Starling;
      
      public static var $mEventDispatcher:EventDispatcher;
      
      public static var $mGameClassObject:Game;
      
      public static var $pf_init:Boolean = false;
      
      public static var $sound_lol_theme_end:Boolean = false;
      
      public static var $fragment_data:Object = null;
      
      public static var $tempKFbattle:Boolean = false;
      
      public static var $extreme_groupIndex:int = 0;
      
      public static var isShow_ShareBtn:Boolean = true;
      
      public static var $mUI_loading_clip_:MovieClip = null;
      
      public static var $center_height_curr:uint = 0;
      
      public static var $verticalScrollBarThumbSkinTextures:Scale3Textures;
      
      public static var $_scrollBar:SimpleScrollBar;
      
      public static var $center_height:uint = 0;
      
      public static var $isFightReplay:Boolean = false;
      
      public static var $isFightAwardIndex:int = -1;
      
      public static var $mConfig:Object = null;

      public static var $modRuntime:Object = {};
      public static var $modUid:String = "";
      public static var $modRevision:Number = -1;
      public static var $modDigest:String = "";
      public static var $modReady:Boolean = true;
      public static var $modError:String = "";
      private static var $modGeneration:uint = 0;
      private static var $modAssets:Array = [];
      private static var $modBitmaps:Array = [];

      // Aliases belong to the logged-in save. Nothing from the previous save
      // is allowed to satisfy the next save's resource manifest.
      public static function resetModResources() : uint
      {
         $modGeneration++;
         for each(var asset:Object in $modAssets)
         {
            if(asset.kind == "sound") $assetManager.removeSound(String(asset.alias));
            else $assetManager.removeTexture(String(asset.alias),true);
         }
         for each(var bitmap:BitmapData in $modBitmaps) bitmap.dispose();
         $modAssets = [];
         $modBitmaps = [];
         $modRuntime = {};
         $modUid = "";
         $modRevision = -1;
         $modDigest = "";
         $modReady = false;
         $modError = "";
         return $modGeneration;
      }

      public static function resolveModTexture(name:String) : String
      {
         var aliases:Object = $modRuntime == null ? null : $modRuntime.textureAliases;
         var seen:Object = {};
         for(var i:int = 0; i < 8 && aliases != null && aliases[name] != null; i++)
         {
            if(seen[name]) return "__modMissingHero";
            seen[name] = true;
            name = String(aliases[name]);
         }
         return name;
      }

      public static function modCardFrame(name:String) : Array
      {
         name = resolveModTexture(name);
         var assets:Array = $modRuntime == null ? null : $modRuntime.assets as Array;
         if(assets) for each(var asset:Object in assets)
         {
            if(asset.alias != name || !(asset.cardFrame is Array)) continue;
            var f:Array = asset.cardFrame;
            if(f.length != 4) return null;
            for(var i:int = 0; i < 4; i++) if(typeof f[i] != "number" || !isFinite(Number(f[i]))) return null;
            if(f[0] < 0 || f[1] < 0 || f[2] < 8 || f[3] < 8 || f[0]+f[2] > asset.width || f[1]+f[3] > asset.height) return null;
            return f;
         }
         return null;
      }

      public static function isMissingModHero(id:String) : Boolean
      {
         var base:String = id == null ? "" : id.split("|")[0].split("-")[0];
         var heroes:Object = $modRuntime == null ? null : $modRuntime.heroes;
         return heroes != null && heroes[base] != null && heroes[base].available === false;
      }

      public static function baseModHeroId(id:String) : String
      {
         var base:String = id == null ? "" : id.split("|")[0].split("-")[0];
         var aliases:Object = $modRuntime == null ? null : $modRuntime.aliasBaseIds;
         return aliases != null && aliases[base] != null ? String(aliases[base]) : base;
      }

      public static function modDefinitionId(id:String, scope:String) : String
      {
         var base:String = baseModHeroId(id);
         var scopes:Object = $modRuntime == null ? null : $modRuntime.scopedAvatarIds;
         return scopes != null && scopes[scope] != null && scopes[scope][base] != null ? String(scopes[scope][base]) : base;
      }

      public static function modChannelAllowed(id:String, channel:String) : Boolean
      {
         var heroes:Object = $modRuntime == null ? null : $modRuntime.heroes;
         var metadata:Object = heroes == null ? null : heroes[baseModHeroId(id)];
         return metadata == null || metadata.available !== false && (metadata.channels == null || metadata.channels[channel] !== false);
      }

      public static function canonicalModInstanceId(id:String) : String
      {
         if(id == null) return null;
         var base:String = id.split("|")[0].split("-")[0];
         return baseModHeroId(base) + id.substr(base.length);
      }

      // Adobe as3corelib SHA256/IntUtil byte hashing implementation (BSD-3-Clause).
      // Source: https://github.com/mikechambers/as3corelib
      // Full copyright, license and adaptation notes ship in assets/licenses/as3corelib-SHA256.txt.
      public static function modAssetSha256(bytes:ByteArray) : String
      {
         var position:uint = bytes.position;
         var result:String = "";
         try
         {
            var hash:ByteArray = modShaBlocks(modShaCreateBlocks(bytes));
            for(var i:int = 0; i < hash.length; i++) result += ("0" + hash[i].toString(16)).substr(-2);
         }
         finally { bytes.position = position; }
         return result;
      }

      private static function modShaBlocks( blocks:Array ):ByteArray {
               var h0:int = 0x6a09e667;
               var h1:int = 0xbb67ae85;
               var h2:int = 0x3c6ef372;
               var h3:int = 0xa54ff53a;
               var h4:int = 0x510e527f;
               var h5:int = 0x9b05688c;
               var h6:int = 0x1f83d9ab;
               var h7:int = 0x5be0cd19;

               var k:Array = new Array(0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5, 0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174, 0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da, 0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967, 0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85, 0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070, 0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3, 0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2);

               var len:int = blocks.length;
               var w:Array = new Array( 64 );

               // loop over all of the blocks
               for ( var i:int = 0; i < len; i += 16 ) {

                  var a:int = h0;
                  var b:int = h1;
                  var c:int = h2;
                  var d:int = h3;
                  var e:int = h4;
                  var f:int = h5;
                  var g:int = h6;
                  var h:int = h7;

                  for(var t:int = 0; t < 64; t++) {

                     if ( t < 16 ) {
                        w[t] = blocks[ i + t ];
                        if(isNaN(w[t])) { w[t] = 0; }
                     } else {
                        var ws0:int = modShaRor(w[t-15], 7) ^ modShaRor(w[t-15], 18) ^ (w[t-15] >>> 3);
                        var ws1:int = modShaRor(w[t-2], 17) ^ modShaRor(w[t-2], 19) ^ (w[t-2] >>> 10);
                        w[t] = w[t-16] + ws0 + w[t-7] + ws1;
                     }

                     var s0:int = modShaRor(a, 2) ^ modShaRor(a, 13) ^ modShaRor(a, 22);
                     var maj:int = (a & b) ^ (a & c) ^ (b & c);
                     var t2:int = s0 + maj;
                     var s1:int = modShaRor(e, 6) ^ modShaRor(e, 11) ^ modShaRor(e, 25);
                     var ch:int = (e & f) ^ ((~e) & g);
                     var t1:int = h + s1 + ch + k[t] + w[t];

                     h = g;
                     g = f;
                     f = e;
                     e = d + t1;
                     d = c;
                     c = b;
                     b = a;
                     a = t1 + t2;
                  }

                  //Add this chunk's hash to result so far:
                  h0 += a;
                  h1 += b;
                  h2 += c;
                  h3 += d;
                  h4 += e;
                  h5 += f;
                  h6 += g;
                  h7 += h;
               }

               var byteArray:ByteArray = new ByteArray();
               byteArray.writeInt(h0);
               byteArray.writeInt(h1);
               byteArray.writeInt(h2);
               byteArray.writeInt(h3);
               byteArray.writeInt(h4);
               byteArray.writeInt(h5);
               byteArray.writeInt(h6);
               byteArray.writeInt(h7);
               byteArray.position = 0;
               return byteArray;
            }

      private static function modShaCreateBlocks( data:ByteArray ):Array
            {
               var oldPosition:int = data.position;
               data.position = 0;

               var blocks:Array = new Array();
               var len:int = data.length * 8;
               var mask:int = 0xFF; // ignore hi byte of characters > 0xFF
               for( var i:int = 0; i < len; i += 8 )
               {
                  blocks[ i >> 5 ] |= ( data.readByte() & mask ) << ( 24 - i % 32 );
               }

               // append padding and length
               blocks[ len >> 5 ] |= 0x80 << ( 24 - len % 32 );
               blocks[ ( ( ( len + 64 ) >> 9 ) << 4 ) + 15 ] = len;

               data.position = oldPosition;

               return blocks;
            }

      private static function modShaRor ( x:int, n:int ):uint {
               var nn:int = 32 - n;
               return ( x << nn ) | ( x >>> ( 32 - nn ) );
            }

      public static function modAssetMatches(bytes:ByteArray, row:Object) : Boolean
      {
         if(bytes == null || row == null || typeof row.bytes != "number" || Number(row.bytes) != bytes.length ||
            typeof row.sha256 != "string" || !/^[a-f0-9]{64}$/.test(String(row.sha256))) return false;
         return modAssetSha256(bytes) == String(row.sha256);
      }

      public static function loadModResources(envelope:Object, done:Function) : void
      {
         var generation:uint = resetModResources();
         if(envelope == null || envelope.uid == null || envelope.cfg == null || envelope.digest == null)
         {
            $modError = "存档 Mod 配置不完整，请重新登录。";
            done(false);
            return;
         }
         $modUid = String(envelope.uid);
         $modRevision = Number(envelope.revision);
         $modDigest = String(envelope.digest);
         $modRuntime = envelope.mod_runtime == null ? {} : envelope.mod_runtime;
         var queue:Array = $modRuntime.assets is Array ? $modRuntime.assets.concat() : [];
         var completed:Boolean = false;
         var timeout:uint = 0;
         var decodedBytes:Number = 0;
         var fail:Function = function(message:String):void
         {
            if(generation != $modGeneration || completed) return;
            completed = true;
            clearTimeout(timeout);
            $modError = message;
            $modReady = false;
            done(false);
         };
         var next:Function = function():void
         {
            if(generation != $modGeneration || completed) return;
            clearTimeout(timeout);
            if(queue.length == 0)
            {
               $modReady = true;
               completed = true;
               done(true);
               return;
            }
            var row:Object = queue.shift();
            timeout = setTimeout(function():void { fail("读取 Mod 资源超时，请检查英雄包后重新登录。"); },20000);
            var path:String = String(row.path);
            var digest:String = String(row.contentDigest);
            if(!/^[a-f0-9]{64}$/.test(digest) || path.length == 0 || path.indexOf("..") >= 0 || path.charAt(0) == "/" || path.indexOf("\\") >= 0 || String(row.alias).indexOf("MOD_") != 0)
            {
               fail("Mod 资源索引无效：" + path);
               return;
            }
            var segments:Array = path.split("/");
            for(var i:int = 0; i < segments.length; i++) segments[i] = encodeURIComponent(String(segments[i]));
            var request:URLRequest = new URLRequest(MainConfig.$SERVER_ADDRESS.replace(/\/$/,"") + "/mods/assets/" + digest + "/" + segments.join("/"));
            var reader:URLLoader = new URLLoader();
            reader.dataFormat = URLLoaderDataFormat.BINARY;
            var error:Function = function(event:Object):void { fail("无法读取 Mod 资源：" + path); };
            reader.addEventListener(IOErrorEvent.IO_ERROR,error);
            reader.addEventListener(SecurityErrorEvent.SECURITY_ERROR,error);
            reader.addEventListener(flash.events.Event.COMPLETE,function(event:flash.events.Event):void
            {
               if(generation != $modGeneration || completed) return;
               var bytes:ByteArray = reader.data as ByteArray;
               if(bytes == null || bytes.length == 0 || bytes.length > 33554432)
               {
                  fail("Mod 资源大小无效：" + path);
                  return;
               }
               try
               {
                  if(!modAssetMatches(bytes,row))
                  {
                     fail("Mod 资源大小或 SHA-256 校验失败：" + path);
                     return;
                  }
               }
               catch(integrityError:Error)
               {
                  fail("无法校验 Mod 资源完整性，请重新登录：" + path);
                  return;
               }
               // Hashing is synchronous in this SWF33-compatible implementation.
               // Give decoding its own budget after a verified download, even
               // when hashing ran past the original network deadline.
               clearTimeout(timeout);
               timeout = setTimeout(function():void { fail("解码 Mod 资源超时，请检查英雄包后重新登录。"); },20000);
               if(row.kind == "sound")
               {
                  try
                  {
                     var sound:Sound = new Sound();
                     sound.loadCompressedDataFromByteArray(bytes,bytes.length);
                     $assetManager.addSound(String(row.alias),sound);
                     $modAssets.push(row);
                     next();
                  }
                  catch(soundError:Error) { fail("Mod 音频解码失败：" + path); }
                  return;
               }
               // loadBytes cannot execute a SWF, including one disguised as an
               // image: reject its signature before touching the decoder.
               if(row.kind != "image" || bytes.length < 4 || !((bytes[0] == 137 && bytes[1] == 80 && bytes[2] == 78 && bytes[3] == 71) || (bytes[0] == 255 && bytes[1] == 216)))
               {
                  fail("Mod 图像格式不受支持：" + path);
                  return;
               }
               var loader:Loader = new Loader();
               loader.contentLoaderInfo.addEventListener(IOErrorEvent.IO_ERROR,error);
               loader.contentLoaderInfo.addEventListener(SecurityErrorEvent.SECURITY_ERROR,error);
               loader.contentLoaderInfo.addEventListener(flash.events.Event.COMPLETE,function(loaded:flash.events.Event):void
               {
                  if(generation != $modGeneration || completed) { loader.unloadAndStop(true); return; }
                  var content:Bitmap = loader.content as Bitmap;
                  if(content == null || content.bitmapData.width > 4096 || content.bitmapData.height > 4096 || decodedBytes + content.bitmapData.width * content.bitmapData.height * 4 > 134217728)
                  {
                     loader.unloadAndStop(true);
                     fail("Mod 图像尺寸或类型无效：" + path);
                     return;
                  }
                  try
                  {
                     var bitmap:BitmapData = content.bitmapData.clone();
                     $modBitmaps.push(bitmap);
                     var texture:Texture = Texture.fromBitmapData(bitmap,false,false);
                     texture.root.onRestore = function():void { texture.root.uploadBitmapData(bitmap); };
                     decodedBytes += bitmap.width * bitmap.height * 4;
                     $assetManager.addTexture(String(row.alias),texture);
                     $modAssets.push(row);
                     loader.unloadAndStop(true);
                     next();
                  }
                  catch(textureError:Error)
                  {
                     loader.unloadAndStop(true);
                     fail("Mod 图像上传失败，请减少素材大小或数量：" + path);
                  }
               });
               var context:LoaderContext = new LoaderContext();
               context.allowCodeImport = false;
               try { loader.loadBytes(bytes,context); }
               catch(imageError:Error) { fail("Mod 图像解码失败：" + path); }
            });
            try { reader.load(request); }
            catch(requestError:Error) { fail("无法读取 Mod 资源：" + path); }
         };
         next();
      }

      public static function missingModTexture() : Texture
      {
         // Prefer the native empty-slot card art so missing Mod heroes match the game's own placeholders.
         var nativeSlot:Texture = $assetManager.getTexture("UI_bg_card_2_0003");
         if(nativeSlot != null) return nativeSlot;
         var texture:Texture = $assetManager.getTexture("__modMissingHero");
         if(texture == null)
         {
            var bitmap:BitmapData = new BitmapData(160,160,false,0x403846);
            var label:flash.text.TextField = new flash.text.TextField();
            label.defaultTextFormat = new TextFormat("Arial",94,0xDDC8D8,true,null,null,null,null,"center");
            label.width = 160;
            label.height = 145;
            label.text = "?";
            bitmap.draw(label);
            texture = Texture.fromBitmapData(bitmap,false,false);
            texture.root.onRestore = function():void { texture.root.uploadBitmapData(bitmap); };
            $assetManager.addTexture("__modMissingHero",texture);
         }
         return texture;
      }
      
      public static var $mConfig_simple:Object = null;
      
      public static var $mConfig_ploy_system_simple:Object = null;
      
      public static var $mConfig_dn:Object = null;
      
      public static var $mConfig_pvp_robot:Object = null;
      
      public static var $mConfig_exchange:Object = null;
      
      public static var $mConfig_festival:Object = null;
      
      public static var $mConfig_wager_festival:Object = null;
      
      public static var $mConfig_ploy_cycle:Object = null;
      
      public static var $mConfig_zones:Object = null;
      
      public static var $mConfig_skill:Object = null;
      
      public static var $mConfig_book_skill:Object = null;
      
      public static var $mConfig_avatar:Object = null;
      
      public static var $mConfig_talent:Object = null;
      
      public static var $mConfig_equip:Object = null;
      
      public static var $mConfig_destiny:Object = null;
      
      public static var $mConfig_effect:Object = null;
      
      public static var $mConfig_guide:Object = null;
      
      public static var $mConfig_guide_new:Object = null;
      
      public static var $mConfig_msg:Object = null;
      
      public static var $mConfig_vip:Object = null;
      
      public static var $mConfig_pay:Object = null;
      
      public static var $mConfig_client:Object = null;
      
      public static var $lastLoginZone:Array;
      
      public static var $recommendLoginZone:String;
      
      public static var $mGuild_simple:Object = null;
      
      public static var $m15v15FightData:Object = null;
      
      public static var $config_pvp_robot:Array = null;
      
      public static var $config_pvp_title:Array = null;
      
      public static var $pvp_rival:Object = null;
      
      public static var $gameIsOut:Boolean = false;
      
      public static var $gameGetTimer:int = 0;
      
      public static var $gambleReportTimer:int = 0;
      
      public static var $gambleReportStr:String = "";
      
      public static var $gConfig_battle_main:Object = null;
      
      public static var $gConfig_combat_main:Object = null;
      
      public static var $mConfig_battle_main:Object = null;
      
      public static var $mConfig_combat_main:Object = null;
      
      public static var $mConfig_battle_association:Object = null;
      
      public static var $mConfig_combat_association:Object = null;
      
      public static var $mConfig_battle_ploy:Object = null;
      
      public static var $mConfig_combat_ploy:Object = null;
      
      public static var $mConfig_check_in:Object = null;
      
      public static var $stageWebViewBase:StageWebViewBase;
      
      public static var $weiboType:String = "";
      
      public static var $weiboBinding:Boolean = false;
      
      public static var $currentGuide:String = null;
      
      public static var $reLoginGame:Boolean = false;
      
      public static var $gUserData:Object = null;
      
      public static var $mUserData:Object = null;
      
      public static var $mUserExtremeData:Object = null;
      
      public static var $gUserData_avatarNum:int = 0;
      
      public static var $mUserData_avatarNum:int = 0;
      
      public static var $mConfigVersion:String = "1";
      
      public static var $mServiceID:String = "";
      
      public static var $mServiceID_obj:Object = null;
      
      public static var $mInitAvatarID:String = "";
      
      public static var $mUserName:String = "";
      
      public static var $isAssets:Boolean = false;
      
      public static var $isService:Boolean = false;
      
      public static var $isGameing:Boolean = false;
      
      public static var $tempTeamID:int = 0;
      
      public static var $tempTeam:Array;
      
      public static var $tempTeamSelect:Object;
      
      public static var $tempChangeAvatarTitle:String;
      
      public static var $tempEditTeamSelect:Object = null;
      
      public static var $tempTeamSelectLS:Number = 0;
      
      public static var $tempTeamPower:Number = 0;
      
      public static var $tempTeamPowerTemp:Number = 0;
      
      public static var $tempUserLS:Number = 0;
      
      public static var $tempTeamSelect_member:Object;
      
      public static var $tempTeamID_Other:int = 0;
      
      public static var $tempTeamSelect_Other:Object;
      
      public static var $isUpdateMazeTeam:Boolean = false;
      
      public static var $isUpdateTeamEquip:Boolean = false;
      
      public static var $isUpdateTeamInfo:Boolean = false;
      
      public static var $tempMazeSelect:String;
      
      public static var $tempPVE_battleID:String = "";
      
      public static var $tempPVE_battleID_normal:String = "";
      
      public static var $tempPVE_battleID_hard:String = "";
      
      public static var $tempPVE_battleID_ACTIVITIES:String = "";
      
      public static var $tempPVE_battleID_GUILD:String = "";
      
      public static var $tempPVE_battleID_isFirstWin:Boolean = false;
      
      public static var $tempPVE_battleStyle:int = 0;
      
      public static var $tempPVE_combatID:String = "";
      
      public static var $tempPVE_type:String = "";
      
      public static var $tempPVE_type_id:int = 0;
      
      public static var $tempPVP_Elite_award_tab_id:int = 0;
      
      public static var $tempPVP_Elite_fans_tab_id:int = 0;
      
      public static var $tempPVE_drag:ItemTeamEmbattle;
      
      public static var $tempSocial_friend:Object;
      
      public static var $tempExpeditionDnStone:int = -1;
      
      public static var $tempMorphItem:Object = null;
      
      public static var $tempEquipFragment:Array = null;
      
      public static var $tempAvatarFragment:Array = null;
      
      public static var $tempAvatarBetter:Object;
      
      public static var $tempAvatarStarUp:Object;
      
      public static var $tempLockItem:Object = null;
      
      public static var $tempItemTeamEmbattle:Object = null;
      
      public static var $tempFriend:Array = null;
      
      public static var $tempFriendRequest:Array = null;
      
      public static var $tempOnline:Array = null;
      
      public static var $tempHelpAvatar:Object = null;
      
      public static var $isNoFriendToPVE:Boolean = false;
      
      public static var $tempCasinoResult:Object;
      
      public static var $typeCasinoResult:String = "";
      
      public static var $traceRollInfoB:Boolean = true;
      
      public static var $isGameEndAward:Boolean = false;
      
      public static var $test:*;
      
      public static var $load2Status:int = 0;
      
      public static var $mEnqueue_isLoading:Boolean = false;
      
      public static var $msg_new_num:int = 0;
      
      public static var $friendReques_new_num:int = 0;
      
      public static var $shopAppleGetList:Boolean = false;
      
      public static var $localService:String = "";
      
      public static var $localUID:String = "";
      
      public static var $localUID_lastLogin:String = "";
      
      public static var $searchTypeFun:Function = null;
      
      public static var $gameEndAwardObj:Object = null;
      
      public static var $avatarStoreObj:Object = null;
      
      public static var $panelCasinoClipB:Boolean = false;
      
      public static var $avatarsTypeNumArr:Array;
      
      public static var $tempEquipIndex:int = 0;
      
      public static var $tempEquipFunId:int = 0;
      
      public static var $tempAlchemyIndex:int = 0;
      
      public static var $tempAlchemyFunId:int = 0;
      
      public static var $tempEquipChangeIndex:int = 0;
      
      public static var $tempEquipChangeId:String;
      
      public static var $tempEquipCurrSelected:String = "";
      
      public static var $tempAvatarCurrSeleted:String = "";
      
      private static var $combatType:int = 0;
      
      public static var $PVPupClip:Boolean = false;
      
      public static var $shopType:int = 0;
      
      public static var $shopInByMain:Boolean = false;
      
      public static var $vipGiftData:Object;
      
      public static var $tempChatRoomIndex:int = 0;
      
      public static var $pro_send_time_server:Number = 0;
      
      public static var $pro_send_time_world:Number = 0;
      
      public static var $pro_send_time_private:Number = 0;
      
      public static var $pro_send_time_guild:Number = 0;
      
      public static var $mPrivateChatUserData:Object;
      
      public static var $chatBtnTouchable:Boolean = true;
      
      public static var $hasChatWords:Boolean = false;
      
      public static var $InfoLookFromChat:Boolean = false;
      
      public static var $BattleOfThePeakTeamSelect:int;
      
      public static var $BattleOfThePeakTeam:Dictionary;
      
      public static var $BattleOfThePeakItem:ItemPVPBattleOfThePeak;
      
      public static var $BattleOfThePeakTure:Boolean = false;
      
      public static var $BattleOfThePeakDefenseSelect:int;
      
      public static var $BattleOfThePeakDefenseTeam:Dictionary;
      
      public static var $BattleOfThePeakDefenseItem:ItemPVPBattleOfThePeakDefense;
      
      public static var $exploration_data:Object;
      // Transient formation selection flags belong to the client, not the
      // server-owned exploration snapshot which is replaced on state_sync.
      public static var $explorationArmyTeam:Object = {};
      
      public static var $exploration_select_avatar:Object;
      
      public static var $exploration_drag:ItemExplorationSelectTeam;
      
      public static var $exploration_team_avatar:Array;
      
      public static var $exploration_team_avtId_arr:Array;
      
      public static var $poke_Data:Object;
      
      public static var $maze_BattleId:String = "";
      
      public static var $maze_CombatId:String = "";
      
      public static var $pvp_Embattle:String = "";
      
      public static var $tempExtremeBetLevel:int = -1;
      
      public static var $tempIsApplyorChangeTeam:Boolean = false;
      
      public static var $tempScreenToFans:String;
      
      public static var backFromExploration:Boolean = false;
      
      public static const $iconRec:Rectangle = new Rectangle(0,0,90,90);
      
      public static const $iconRec90:Rectangle = new Rectangle(0,0,90,90);
      
      public static const $iconRec92:Rectangle = new Rectangle(0,0,92,92);
      
      public static const $VIPWidth:Rectangle = new Rectangle(0,0,640,90);
      
      public static var $gambleReportArr:Array = [];
      
      public static var $tempSell:Array = [];
      
      public static var $tempSellItem:Object = {};
      
      public static var $tempAvatarBetterArr:Array = [];
      
      public static var $tempAvatarBetterItem:Object = {};
      
      public static var $tempFoodForBook:Array = [];
      
      public static var $tempObjectFoodForBook:Object = {};
      
      public static var $tempExpeditionArr:Array = [];
      
      public static var $tempExpeditionItem:Object = {};
      
      public static var $tempExpeditionElements:Object = {};
      
      public static var $tempEquipSellArr:Array = [];
      
      public static var $tempEquipSellItem:Object = {};
      
      public static var $tempBetterElements:Object = {};
      
      public static var $tempAvatarChoose:Array = [];
      
      public static var $tempAvatarLock:Object = {};
      
      public static var $localUser:Object = {
         "uid":"",
         "sessionid":"",
         "avatarLock":{}
      };
      
      public static var $localMusic:Object = {
         "music":1,
         "sound":1
      };
      
      public static var $searchType:Array = [0,0,0];
      
      public static var $mSYS:Object = {
         "uid":"sys",
         "name":"",
         "lv":1,
         "login_time":new Date()
      };
      
      public static var $tempExtremeBetTeam:Array = [];
      
      public static var $tempExtremeBetTeamDate:Object = {};
      
      public static var $tempExtremeBetUser:Array = [];
      
      public static var $tempExtreme32Users:Array = [];
      
      public static var $panelSortArr:Array = [];
      
      public static var $userGuild:Object = {};
      
      public function GlobalData()
      {
         super();
      }
      
      public static function get $config_battle_main() : Object
      {
         if($currentGuide == "A")
         {
            return $gConfig_battle_main;
         }
         return $mConfig_battle_main;
      }
      
      public static function get $config_combat_main() : Object
      {
         if($currentGuide == "A")
         {
            return $gConfig_combat_main;
         }
         return $mConfig_combat_main;
      }
      
      public static function get $config_battle_association() : Object
      {
         return $mConfig_battle_association;
      }
      
      public static function get $config_combat_association() : Object
      {
         return $mConfig_combat_association;
      }
      
      public static function get $isForceGuide() : Boolean
      {
         return $currentGuide == "A" || $currentGuide == "B";
      }
      
      public static var $campaignDraft:Object;
      public static var $campaignMap:Object;

      public static function activeSquad() : int
      {
         var profile:Object = $userData;
         var index:int = profile && profile.attrs ? int(profile.attrs.team_num) : 0;
         return index >= 0 && index < 3 ? index : 0;
      }

      public static function squadEquipment(index:int) : Array
      {
         var profile:Object = $userData;
         if(!profile) return [];
         var squads:Array = profile.squad_equips as Array;
         return squads && squads[index] is Array ? squads[index] as Array : (profile.as_equips as Array) || [];
      }

      public static function heroSquadIndex(id:String) : int
      {
         var teams:Array = $userData ? $userData.team as Array : null;
         if(!id || !teams) return -1;
         for(var i:int = 0; i < teams.length; i++)
         {
            if(teams[i] is Array && teams[i].indexOf(id) >= 0) return i;
         }
         return -1;
      }

      public static function equippedSquadIndex(id:String) : int
      {
         var squads:Array = $userData ? $userData.squad_equips as Array : null;
         if(!id || !squads) return -1;
         for(var i:int = 0; i < squads.length; i++)
         {
            for each(var row:Array in squads[i])
            {
               if(row.indexOf(id) >= 0) return i;
            }
         }
         return -1;
      }

      public static function squadName(index:int) : String
      {
         return "ABC".charAt(index) + "队";
      }

      // The server stores the Abyss relic as the 7th column of each as_equips row.
      // Every legacy equipment loop indexes my_equips by each column, so keep
      // as_equips at six columns on the client and expose the 7th separately.
      public static function normalizeAbyssSlots104(param1:Object) : void
      {
         if(param1 == null) return;
         var squads:Array = param1.squad_equips as Array;
         if(squads && squads.length == 3)
         {
            var index:int = param1.attrs ? int(param1.attrs.team_num) : 0;
            if(index < 0 || index >= squads.length) index = 0;
            var nativeRows:Array = [];
            for each(var group:Array in squads[index]) nativeRows.push(group.concat());
            param1.as_equips = nativeRows;
            param1.abyss_relic_slots = [null,null,null,null,null,null];
         }
         if(!(param1.as_equips is Array)) return;
         var rows:Array = param1.as_equips as Array;
         var relics:Array = param1.abyss_relic_slots is Array ? param1.abyss_relic_slots as Array : [null,null,null,null,null,null];
         while(relics.length < 6) relics.push(null);
         for(var i:int = 0; i < rows.length; i++)
         {
            var row:Array = rows[i] as Array;
            if(row == null) continue;
            if(row.length > 6)
            {
               if(i < 6) relics[i] = row[6];
               rows[i] = row.slice(0,6);
            }
         }
         param1.abyss_relic_slots = relics;
      }

      public static function set $userData(param1:Object) : void
      {
         normalizeAbyssSlots104(param1);
         if($currentGuide == "A")
         {
            $gUserData = param1;
         }
         else
         {
            $mUserData = param1;
         }
      }
      
      public static function get $userData() : Object
      {
         if($currentGuide == "A")
         {
            return $gUserData;
         }
         return $mUserData;
      }

      private static var $profileSyncUid:String = "";
      private static var $profileSyncRevision:Number = -1;
      private static var $profileSyncAppliedEnvelope:Object = null;

      // Retain the last server fields separately from the mutable UI. The
      // inventory and equipment panels edit objects and split off relic slots.
      private static var profileFields:Object = null;

      public static function clientProfileRevision(uid:String) : Number
      {
         return profileFields && uid == $profileSyncUid && $userData && String($userData.uid) == uid ? $profileSyncRevision : -1;
      }

      private static function expandProfileDelta(sync:Object) : Boolean
      {
         if(!profileFields || sync.base_revision !== $profileSyncRevision || sync.profile != null) return false;
         var profile:Object = {};
         var key:String;
         for(key in profileFields)
         {
            if(sync.changes.hasOwnProperty(key) || sync.removed.indexOf(key) >= 0) continue;
            var bytes:ByteArray = profileFields[key];
            bytes.position = 0;
            profile[key] = bytes.readObject();
         }
         for(key in sync.patches)
         {
            var patch:Object = sync.patches[key];
            if(!profile[key] || !patch || !patch.rows || !(patch.deleted is Array)) return false;
            var iid:String;
            for each(iid in patch.deleted) delete profile[key][iid];
            for(iid in patch.rows) profile[key][iid] = patch.rows[iid];
            sync.changes[key] = profile[key];
         }
         for(key in sync.changes) profile[key] = sync.changes[key];
         sync.profile = profile;
         sync.expanded = true;
         return true;
      }

      private static function rememberProfileFields(sync:Object) : void
      {
         var delta:Boolean = sync.hasOwnProperty("base_revision");
         var fields:Object = {};
         var powerKeys:Array = ["avatars","my_equips","team","attrs","as_equips","squad_equips","abyss_relics","mod_state","lv","vip_lv","association"];
         sync.rosterChanged = !delta || sync.changes.hasOwnProperty("avatars");
         sync.powerChanged = !delta;
         if(delta)
         {
            for each(var name:String in powerKeys)
            {
               if(sync.changes.hasOwnProperty(name) || sync.removed.indexOf(name) >= 0) sync.powerChanged = true;
            }
         }
         for(var key:String in sync.profile)
         {
            if(delta && !sync.changes.hasOwnProperty(key))
            {
               fields[key] = profileFields[key];
               continue;
            }
            var bytes:ByteArray = new ByteArray();
            bytes.writeObject(sync.profile[key]);
            fields[key] = bytes;
         }
         profileFields = fields;
      }

      public static function isValidProfileSyncEnvelope(param1:Object, param2:String = null) : Boolean
      {
         var _profile:Object = param1 == null ? null : param1.profile;
         var _revisionValue:Object = param1 == null ? null : param1.revision;
         var _revision:Number = param1 == null ? NaN : Number(param1.revision);
         var _expectedUid:String = param2;
         var _required:Array = ["uid","name","exploration","cid","hid","lv","exp","gold","coin","score","medal","mark","vip_lv","vip_exp","vip_time","catena","energy","fragment_energy","attrs","records","avatars","my_equips","avatar_soul","equip_soul","team","fragment","pf_info","login_time","create_time","add_time","friends","combat_main","combat_score","ploy_cids","tasks","association","check_in","title","zone"];
         if(_expectedUid == null)
         {
            if($userData == null || $userData.uid == null)
            {
               return false;
            }
            _expectedUid = String($userData.uid);
         }
         if(param1 == null || param1.uid == null || String(param1.uid) != _expectedUid
            || (!(_revisionValue is int) && !(_revisionValue is uint) && !(_revisionValue is Number))
            || isNaN(_revision) || !isFinite(_revision) || _revision < 0 || _revision != Math.floor(_revision))
         {
            return false;
         }
         if(param1.unchanged === true || param1.hasOwnProperty("base_revision"))
         {
            // Login always needs a complete snapshot. Late receipts can
            // complete their callbacks but must never rewind the active save.
            if(param2 != null || _expectedUid != $profileSyncUid) return false;
            if(param1.unchanged === true) return _profile == null && _revision <= $profileSyncRevision;
            if(!param1.changes || !param1.patches || !(param1.removed is Array) ||
               !(param1.base_revision is Number) || !(param1.base_revision >= 0 && param1.base_revision < _revision)) return false;
            if(_revision <= $profileSyncRevision) return true;
            if(param1.expanded !== true && !expandProfileDelta(param1)) return false;
            _profile = param1.profile;
         }
         if(!_profile || String(_profile.uid) != _expectedUid) return false;
         for each(var _field:String in _required)
         {
            if(!_profile.hasOwnProperty(_field))
            {
               return false;
            }
         }
         return true;
      }
      
      public static function seedProfileSync(param1:Object) : void
      {
         $profileSyncAppliedEnvelope = null;
         profileFields = null;
         // Login may switch accounts (or re-enter the same account). Never
         // carry a previous user's temporary exploration formation selection.
         $explorationArmyTeam = {};
         $campaignDraft = $campaignMap = null;
         if(!isValidProfileSyncEnvelope(param1))
         {
            $profileSyncUid = "";
            $profileSyncRevision = -1;
            return;
         }
         $profileSyncUid = String(param1.uid);
         $profileSyncRevision = -1;
         applyProfileSnapshot(param1);
      }

      public static function applyProfileSnapshot(param1:Object) : Boolean
      {
         var _profile:Object = param1 == null ? null : param1.profile;
         var _revision:Number = param1 == null ? NaN : Number(param1.revision);
         var _data:Object = $userData;
         if(_data == null || String(param1 == null ? "" : param1.uid) != $profileSyncUid
            || !isValidProfileSyncEnvelope(param1) || isNaN(_revision) || _revision <= $profileSyncRevision)
         {
            return false;
         }

         _profile = param1.profile;
         if(param1.delta_ready === true || param1.hasOwnProperty("base_revision")) rememberProfileFields(param1);
         else profileFields = null;
         // This is the explicit persisted-profile projection. Do not replace
         // $userData: keys owned by the client (for example GameMap/BMtype),
         // mail counters, sessionid, and panel temp state are not in this list.
         _data.uid = _profile.uid;
         _data.name = _profile.name;
         _data.exploration = _profile.exploration;
         _data.cid = _profile.cid;
         _data.hid = _profile.hid;
         _data.lv = _profile.lv;
         _data.exp = _profile.exp;
         _data.gold = _profile.gold;
         _data.coin = _profile.coin;
         if(_profile.hasOwnProperty("mod_state")) _data.mod_state = _profile.mod_state;
         else delete _data.mod_state;
         if(_profile.hasOwnProperty("spending"))
         {
            _data.spending = _profile.spending;
         }
         else
         {
            delete _data.spending;
         }
         _data.score = _profile.score;
         _data.medal = _profile.medal;
         _data.mark = _profile.mark;
         _data.vip_lv = _profile.vip_lv;
         _data.vip_exp = _profile.vip_exp;
         _data.vip_time = _profile.vip_time;
         _data.catena = _profile.catena;
         _data.energy = _profile.energy;
         _data.fragment_energy = _profile.fragment_energy;
         _data.attrs = _profile.attrs;
         _data.records = _profile.records;
         _data.avatars = _profile.avatars;
         _data.my_equips = _profile.my_equips;
         if(_profile.hasOwnProperty("squad_equips")) _data.squad_equips = _profile.squad_equips;
         else delete _data.squad_equips;
         if(_profile.hasOwnProperty("as_equips"))
         {
            _data.as_equips = _profile.as_equips;
            delete _data.abyss_relic_slots;
            normalizeAbyssSlots104(_data);
         }
         else
         {
            delete _data.as_equips;
            delete _data.abyss_relic_slots;
         }
         if(_profile.hasOwnProperty("abyss_relics")) _data.abyss_relics = _profile.abyss_relics;
         else delete _data.abyss_relics;
         if(_profile.hasOwnProperty("abyss_account")) _data.abyss_account = _profile.abyss_account;
         else delete _data.abyss_account;
         _data.avatar_soul = _profile.avatar_soul;
         _data.equip_soul = _profile.equip_soul;
         var committedTempIndex:int = -1;
         if(_data.team is Array)
         {
            for(var teamIndex:int = 0; teamIndex < _data.team.length; teamIndex++)
            {
               if($tempTeam === _data.team[teamIndex]) committedTempIndex = teamIndex;
            }
         }
         _data.team = _profile.team;
         if(committedTempIndex >= 0 && committedTempIndex < _data.team.length) $tempTeam = _data.team[committedTempIndex];
         _data.fragment = _profile.fragment;
         if(_profile.hasOwnProperty("pending_pve"))
         {
            _data.pending_pve = _profile.pending_pve;
         }
         else
         {
            delete _data.pending_pve;
         }
         if(_profile.hasOwnProperty("pending_limit_break"))
         {
            _data.pending_limit_break = _profile.pending_limit_break;
         }
         else
         {
            delete _data.pending_limit_break;
         }
         _data.pf_info = _profile.pf_info;
         _data.login_time = _profile.login_time;
         _data.create_time = _profile.create_time;
         _data.add_time = _profile.add_time;
         _data.friends = _profile.friends;
         _data.combat_main = _profile.combat_main;
         _data.combat_score = _profile.combat_score;
         _data.ploy_cids = _profile.ploy_cids;
         _data.tasks = _profile.tasks;
         if(_profile.hasOwnProperty("task"))
         {
            _data.task = _profile.task;
         }
         else
         {
            delete _data.task;
         }
         _data.association = _profile.association;
         if(_profile.hasOwnProperty("boss_state"))
         {
            _data.boss_state = _profile.boss_state;
         }
         else
         {
            delete _data.boss_state;
         }
         _data.check_in = _profile.check_in;
         _data.title = _profile.title;
         _data.zone = _profile.zone;
         $profileSyncRevision = _revision;
         $profileSyncAppliedEnvelope = param1;
         return true;
      }

      public static function isCurrentProfileSyncEnvelope(param1:Object) : Boolean
      {
         return isValidProfileSyncEnvelope(param1) && String(param1.uid) == $profileSyncUid
            && Number(param1.revision) == $profileSyncRevision;
      }

      public static function wasProfileSyncApplied(param1:Object) : Boolean
      {
         return param1 != null && param1 === $profileSyncAppliedEnvelope;
      }
      
      // BEGIN MATERIAL STACKS 106
      // Mirrors server/material_stacks.py; scripts/test_material_stacks_client.py
      // runs these bodies against the server rule. Untouched copies of a
      // material card, and spare untouched skill books, share one warehouse
      // slot (up to STACK_LIMIT copies). Storage still keeps every instance,
      // so feeding, selling and upgrades keep working by instance id.
      public static const STACK_LIMIT:int = 999;

      public static function stackFieldRules() : Object
      {
         return {
            "avatarNumbers":{"lv":[0,1],"slv":[0,1],"exp":[0],"hp":[0],"ap":[0],"de_ph":[0],"de_ma":[0],"phase":[0],"morph":[0],"love_exp":[0],"limit_break":[0],"pith_max":[0],"inherit_count":[0]},
            "avatarBlank":["equips","talent","battle_form","unlocked_forms","lock","locked","culture_legacy_raw","culture_roll_raw","worship_info"],
            "bookNumbers":{"lv":[0,1],"slv":[0,1],"sexp":[0],"haloLv":[0],"haloExp":[0],"rune_lv":[0],"magic_stage5":[0],"inherit_count":[0]},
            "bookAllZero":["new_4attrs","halo","alchemy","magic"],
            "bookBlank":["lock","locked"]
         };
      }

      public static function stackBlank(value:*) : Boolean
      {
         if(value == null || value === false)
         {
            return true;
         }
         if(value === true)
         {
            return false;
         }
         if(typeof value == "number")
         {
            return Number(value) == 0;
         }
         if(typeof value == "string")
         {
            return String(value).length == 0;
         }
         if(value is Array)
         {
            return value.length == 0;
         }
         if(typeof value == "object" && !(value is Date))
         {
            for(var key:String in value)
            {
               return false;
            }
            return true;
         }
         return false;
      }

      public static function stackNumbersFresh(row:Object, fields:Object) : Boolean
      {
         for(var key:String in fields)
         {
            var value:* = row[key];
            if(value == null)
            {
               continue;
            }
            if(typeof value != "number")
            {
               return false;
            }
            var allowed:Array = fields[key];
            var fresh:Boolean = false;
            for(var i:int = 0; i < allowed.length; i++)
            {
               if(Number(value) == Number(allowed[i]))
               {
                  fresh = true;
               }
            }
            if(!fresh)
            {
               return false;
            }
         }
         return true;
      }

      public static function stackAllZero(value:*) : Boolean
      {
         if(value != null && typeof value == "object" && !(value is Date))
         {
            for(var key:String in value)
            {
               if(!stackBlank(value[key]))
               {
                  return false;
               }
            }
            return true;
         }
         return stackBlank(value);
      }

      /** The material id when this card is an untouched copy, otherwise "". */
      public static function avatarStackKey(id:String, row:Object) : String
      {
         if(row == null || typeof row != "object")
         {
            return "";
         }
         var source:String = typeof row.aid == "string" ? String(row.aid) : String(id);
         var aid:String = source.split("|")[0];
         if(aid.indexOf("A_") != 0 || aid.indexOf("A_1") == 0)
         {
            return "";
         }
         var rules:Object = stackFieldRules();
         if(!stackNumbersFresh(row,rules.avatarNumbers))
         {
            return "";
         }
         var blank:Array = rules.avatarBlank;
         for(var i:int = 0; i < blank.length; i++)
         {
            if(!stackBlank(row[blank[i]]))
            {
               return "";
            }
         }
         return aid;
      }

      /** eid|roll when this is a spare untouched skill book, otherwise "". */
      public static function bookStackKey(eqid:String, row:Object, used:Object) : String
      {
         if(row == null || typeof row != "object" || (used != null && used[eqid]))
         {
            return "";
         }
         var definition:Object = GlobalData.$mConfig_equip == null ? null : GlobalData.$mConfig_equip[row.eid];
         if(definition == null || int(definition.type) != 6)
         {
            return "";
         }
         var rules:Object = stackFieldRules();
         if(!stackNumbersFresh(row,rules.bookNumbers))
         {
            return "";
         }
         var zero:Array = rules.bookAllZero;
         for(var i:int = 0; i < zero.length; i++)
         {
            if(!stackAllZero(row[zero[i]]))
            {
               return "";
            }
         }
         var blank:Array = rules.bookBlank;
         for(var j:int = 0; j < blank.length; j++)
         {
            if(!stackBlank(row[blank[j]]))
            {
               return "";
            }
         }
         var roll:* = row.stat_roll_ppm;
         return String(row.eid) + "|" + (typeof roll == "number" ? String(int(roll)) : "0");
      }

      /** Equipment ids worn by a squad or hero, or waiting on a wash result. */
      public static function stackUsedEquips() : Object
      {
         var used:Object = {};
         var data:Object = GlobalData.$userData;
         if(data == null)
         {
            return used;
         }
         var squads:Array = data.squad_equips as Array;
         if(!squads) squads = [data.as_equips || []];
         for each(var group:Array in squads)
         {
            for each(var row:Array in group)
            {
               if(row)
                  for each(var item:* in row) if(item) used[String(item)] = true;
            }
         }
         for(var hid:String in data.avatars)
         {
            var worn:Array = data.avatars[hid] == null ? null : data.avatars[hid].equips as Array;
            if(worn != null)
            {
               for(var k:int = 0; k < worn.length; k++)
               {
                  if(worn[k])
                  {
                     used[String(worn[k])] = true;
                  }
               }
            }
         }
         var wash:Object = data.attrs == null ? null : data.attrs.equip_wash;
         if(wash != null && wash.eqid)
         {
            used[String(wash.eqid)] = true;
         }
         return used;
      }

      /** Non-hero cards: minions, monsters, towers, EXP books, skill cookies. */
      public static function isMaterialCard(id:String) : Boolean
      {
         var aid:String = String(id).split("|")[0];
         return aid.indexOf("A_") == 0 && aid.indexOf("A_1") != 0;
      }

      public static function stackSlotCount(keys:Array) : int
      {
         var counts:Object = {};
         var total:int = 0;
         for(var i:int = 0; i < keys.length; i++)
         {
            var key:String = keys[i];
            if(key)
            {
               counts[key] = int(counts[key]) + 1;
            }
            else
            {
               total++;
            }
         }
         for(var stack:String in counts)
         {
            total += int((int(counts[stack]) + STACK_LIMIT - 1) / STACK_LIMIT);
         }
         return total;
      }

      /** Hero warehouse slots in use: a material stack counts once. */
      public static function rosterSlotCount() : int
      {
         var data:Object = GlobalData.$userData;
         if(data == null || data.avatars == null)
         {
            return 0;
         }
         var keys:Array = [];
         for(var id:String in data.avatars)
         {
            keys.push(avatarStackKey(id,data.avatars[id]));
         }
         return stackSlotCount(keys);
      }

      /** Equipment slots in use: a stack of spare skill books counts once. */
      public static function equipSlotCount() : int
      {
         var data:Object = GlobalData.$userData;
         if(data == null || data.my_equips == null)
         {
            return 0;
         }
         var used:Object = stackUsedEquips();
         var keys:Array = [];
         for(var id:String in data.my_equips)
         {
            keys.push(bookStackKey(id,data.my_equips[id],used));
         }
         return stackSlotCount(keys);
      }

      /**
       * Collapse display rows (clones, in list order) into stack rows. The first
       * copy of each stack stands for it and carries stack_count and stack_ids;
       * rows whose key is "" stay as they are.
       */
      public static function collapseStacks(rows:Array, keys:Array) : Array
      {
         var result:Array = [];
         var heads:Object = {};
         for(var i:int = 0; i < rows.length; i++)
         {
            var row:Object = rows[i];
            var key:String = keys[i];
            if(!key)
            {
               result.push(row);
               continue;
            }
            var head:Object = heads[key];
            if(head == null || head.stack_ids.length >= STACK_LIMIT)
            {
               head = row;
               head.stack_ids = [String(row.id)];
               head.stack_count = 1;
               heads[key] = head;
               result.push(head);
            }
            else
            {
               head.stack_ids.push(String(row.id));
               head.stack_count = head.stack_ids.length;
            }
         }
         return result;
      }
      // END MATERIAL STACKS 106

      // BEGIN STAGE SWEEP 106
      // Same game day as server game_day (Tools.getGameDayKey compiles later
      // than the stage cards, so the rule is repeated here).
      public static function gameDayKey(milliseconds:Number) : String
      {
         var settings:Object = GlobalData.$mConfig_simple;
         var resetHour:Number = settings && settings.daily_reset_hour !== undefined ? Number(settings.daily_reset_hour) : 0;
         var timezoneHours:Number = settings && settings.daily_timezone_offset_hours !== undefined ? Number(settings.daily_timezone_offset_hours) : 8;
         var day:Date = new Date(Math.floor((milliseconds + (timezoneHours - resetHour) * 3600000) / 86400000) * 86400000);
         var month:String = day.monthUTC + 1 < 10 ? "0" + (day.monthUTC + 1) : String(day.monthUTC + 1);
         var date:String = day.dateUTC < 10 ? "0" + day.dateUTC : String(day.dateUTC);
         return day.fullYearUTC + "-" + month + "-" + date;
      }

      /** system_simple.stage_sweep, with the shipped defaults. */
      public static function stageSweepPolicy() : Object
      {
         var policy:Object = GlobalData.$mConfig_simple == null ? null : GlobalData.$mConfig_simple.stage_sweep;
         return {
            "free":policy ? int(policy.free) : 20,
            "vip_bonus":policy ? int(policy.vip_bonus) : 5,
            "extra_cost":policy ? int(policy.extra_cost) : 20,
            "stars":policy ? int(policy.stars) : 3,
            "max_times":policy ? int(policy.max_times) : 100
         };
      }

      /** Today's free sweeps and the gold-brick cost of `times` more (server stage_sweep.quote). */
      public static function stageSweepQuote(times:int, nowSecond:Number) : Object
      {
         var policy:Object = stageSweepPolicy();
         var data:Object = GlobalData.$userData;
         var vip:int = Math.max(0,int(data.vip_lv));
         var limit:int = policy.free + policy.vip_bonus * vip;
         var state:Object = data.records == null ? null : data.records.stage_sweep;
         var used:int = state != null && String(state.day) == gameDayKey(nowSecond * 1000) ? int(state.used) : 0;
         var freeLeft:int = Math.max(0,limit - used);
         var free:int = Math.min(times,freeLeft);
         var paid:int = Math.max(0,times - free);
         return {"limit":limit,"freeLeft":freeLeft,"free":free,"paid":paid,"cost":paid * policy.extra_cost,"price":policy.extra_cost};
      }
      // END STAGE SWEEP 106


      public static function set $userData_avatarNum(param1:int) : void
      {
         if($currentGuide == "A")
         {
            $gUserData_avatarNum = param1;
         }
         else
         {
            $mUserData_avatarNum = param1;
         }
      }
      
      public static function get $userData_avatarNum() : int
      {
         if($currentGuide == "A")
         {
            return $gUserData_avatarNum;
         }
         return $mUserData_avatarNum;
      }
      
      public static function set $useExtreme(param1:Object) : void
      {
         $mUserExtremeData = param1;
      }
      
      public static function get $useExtreme() : Object
      {
         return $mUserExtremeData;
      }
      
      public static function get $diff() : int
      {
         if($tempPVE_type == "status_pve_hard")
         {
            return 1;
         }
         return 0;
      }
      
      public static function get $isPVE() : Boolean
      {
         return $combatType == 0;
      }
      
      public static function $setPVE() : void
      {
         $combatType = 0;
      }
      
      public static function get $isPVP() : Boolean
      {
         return $combatType == 1;
      }
      
      public static function $setPVP() : void
      {
         $combatType = 1;
      }
      
      public static function get $isFragment() : Boolean
      {
         return $combatType == 2;
      }
      
      public static function $setFragment() : void
      {
         $combatType = 2;
      }
      
      public static function get $isExtreme() : Boolean
      {
         return $combatType == 3;
      }
      
      public static function $setExtreme() : void
      {
         $combatType = 3;
      }
      
      public static function get $isExploration() : Boolean
      {
         return $combatType == 4;
      }
      
      public static function $setExploration() : void
      {
         $combatType = 4;
      }
      
      public static function get $isBattleOfThePeak() : Boolean
      {
         return $combatType == 5;
      }
      
      public static function $setBattleOfThePeak() : void
      {
         $combatType = 5;
      }
      
      public static function formatVScaleY_center(param1:Number) : int
      {
         return int(param1 / 850 * GlobalData.$center_height_curr);
      }
      
      public static function formatVScaleY(param1:Number) : int
      {
         return int(param1 / 960 * GlobalData.$mStageHeight);
      }
      
      public static function formatVScaleY_centerB(param1:Number, param2:Number = 200) : int
      {
         return int(param1 / (960 - 121 - 110 - param2) * (centerRealHeight() - param2));
      }
      
      public static function centerRealHeight() : int
      {
         return GlobalData.$mStageHeight - 121 - 110 - 10;
      }
      
      public static function getUI_ICON_BOTTOM_Name(param1:int) : String
      {
         return "UI_icon_bottom_" + param1 + "_0000";
      }
      
      public static function verticalScrollBarFactory() : SimpleScrollBar
      {
         var _loc1_:SimpleScrollBar = null;
         var _loc2_:Scale3Image = null;
         if($verticalScrollBarThumbSkinTextures == null)
         {
            $verticalScrollBarThumbSkinTextures = new Scale3Textures($assetManager.getTexture("UI_bar_0_0000"),5,10,"vertical");
         }
         if(_loc1_ == null)
         {
            _loc1_ = new SimpleScrollBar();
            _loc1_.direction = "vertical";
            _loc2_ = new Scale3Image($verticalScrollBarThumbSkinTextures,GlobalStaticConst.$scaleFactor);
            _loc2_.height = 10 * GlobalStaticConst.$scaleFactor;
            _loc1_.thumbProperties.defaultSkin = _loc2_;
            _loc1_.paddingTop = _loc1_.paddingRight = _loc1_.paddingBottom = 4 * GlobalStaticConst.$scaleFactor;
         }
         return _loc1_;
      }
   }
}
