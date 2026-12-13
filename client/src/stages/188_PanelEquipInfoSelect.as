package com.meng52.game.ui.panel
{
   import com.meng52.game.global.GlobalData;
   import com.meng52.game.global.GlobalFunction;
   import com.meng52.game.global.GlobalLanguageStr;
   import com.meng52.game.ui.element.ItemEquipSelect;
   import com.meng52.game.ui.element.LOL_TeamSet;
   import com.meng52.utils.Tools;
   import com.meng52.game.ui.element.LOL_TextField;
   import com.meng52.game.ui.screen.PanelCenterMainAvatar;
   import com.meng52.game.ui.stage.GuideTools;
   import com.meng52.game.ui.stage.LayoutUIAnimation;
   import feathers.controls.List;
   import feathers.data.ListCollection;
   import feathers.layout.VerticalLayout;
   import starling.display.Sprite;
   import starling.events.Event;

   public class PanelEquipInfoSelect extends PanelCenterMainAvatar
   {

      private var _text:LOL_TextField;

      private var mBox_score:Sprite;

      public function PanelEquipInfoSelect()
      {
         super();
      }

      override protected function initializeHandler(param1:Event) : void
      {
         var _loc3_:Number = NaN;
         this.removeEventListener("addedToStage",initializeHandler);
         var _loc2_:int = GlobalData.$tempEquipChangeIndex;
         if(_loc2_ == 0 || _loc2_ == 1)
         {
            _loc3_ = 20263;
         }
         else if(_loc2_ == 2)
         {
            _loc3_ = 20264;
         }
         else if(_loc2_ == 3)
         {
            _loc3_ = 20265;
         }
         else if(_loc2_ == 4)
         {
            _loc3_ = 20266;
         }
         else
         {
            _loc3_ = 90410;
         }
         this.setPopPanelBg(GlobalLanguageStr.getLanguageStr(25025) + GlobalLanguageStr.getLanguageStr(_loc3_),GlobalData.$center_height);
         _text = new LOL_TextField(GlobalLanguageStr.getLanguageStr(10128),330,100);
         _text.x = (_width - _text.width) / 2;
         _text.y = (_height - _text.height) / 2;
         _text.hAlign = "center";
         _text.visible = false;
         _text.fontColor = 16777215;
         _text.fontSize = 25;
         addChild(_text);
         setList();
         addList();
         checkGuide();
      }

      override public function onREMOVED_FROM_STAGE(param1:Event) : void
      {
         GlobalData.$mGameClassObject.mLayoutUICenter.reSetLastPanel_ID();
         super.onREMOVED_FROM_STAGE(param1);
         LayoutUIAnimation.getOnlyExample().clearIfNoGuide();
         var _loc2_:PanelTeamListInfo = GlobalData.$mGameClassObject.mLayoutUICenter.mPanelTeamList;
         if(_loc2_)
         {
            _loc2_.checkGuide();
         }
      }

      public function checkGuide() : void
      {
         var _loc1_:String = GuideTools.checkGuideType();
         if(_loc1_ == "3")
         {
            if(GlobalData.$userData.as_equips[GlobalData.$tempEquipIndex][GlobalData.$tempEquipChangeIndex] == null)
            {
               if(mList.dataProvider.length > 0)
               {
                  LayoutUIAnimation.getOnlyExample().addArrowhead(555,258,0);
               }
               else
               {
                  LayoutUIAnimation.getOnlyExample().clearIfNoGuide();
               }
            }
         }
      }

      private function getTitle(param1:int) : String
      {
         var _loc2_:String = "";
         if(param1 == 0 || param1 == 1)
         {
            _loc2_ = GlobalLanguageStr.getLanguageStr(20263);
         }
         else if(param1 == 2)
         {
            _loc2_ = GlobalLanguageStr.getLanguageStr(20264);
         }
         else if(param1 == 3)
         {
            _loc2_ = GlobalLanguageStr.getLanguageStr(20265);
         }
         else if(param1 == 4)
         {
            _loc2_ = GlobalLanguageStr.getLanguageStr(20266);
         }
         else if(param1 == 5)
         {
            _loc2_ = GlobalLanguageStr.getLanguageStr(20267);
         }
         return _loc2_;
      }

      override public function setList() : void
      {
         var _rulerH:Number;
         var settings:Object;
         var _layout:VerticalLayout;
         var tweenComplete:* = function():void
         {
            isReady = true;
         };
         isReady = false;
         isOut = true;
         GlobalData.$mStarling.juggler.tween(this,0.4,{"onComplete":tweenComplete});
         this.delList();
         if(this.mList == null)
         {
            _rulerH = 120;
            settings = {
               "paging":0,
               "gap":0,
               "horizontalGap":20,
               "verticalGap":20,
               "paddingTop":0,
               "paddingRight":0,
               "paddingBottom":0,
               "paddingLeft":0,
               "horizontalAlign":"center",
               "verticalAlign":"top"
            };
            _layout = new VerticalLayout();
            _layout.paddingTop = settings.paddingTop;
            _layout.paddingRight = settings.paddingRight;
            _layout.paddingBottom = settings.paddingBottom;
            _layout.paddingLeft = settings.paddingLeft;
            _layout.horizontalAlign = settings.horizontalAlign;
            _layout.verticalAlign = settings.verticalAlign;
            _layout.hasVariableItemDimensions = true;
            this.mList = new List();
            this.mList.isSelectable = false;
            this.mList.width = GlobalData.$mStageWidth - 20;
            this.mList.height = mListH = GlobalData.$center_height_curr - 121 - _rulerH;
            this.mList.layout = _layout;
            this.mList.verticalScrollBarFactory = GlobalData.verticalScrollBarFactory;
            this.mList.x = int((GlobalData.$mStageWidth - this.mList.width) * 0.5);
            this.mList.y = mListY = _rulerH;
            this.mList.snapScrollPositionsToPixels = true;
            this.addChild(this.mList);
            settings = null;
            _layout = null;
            this.mList.dataProvider = new ListCollection();
         }
      }

      override public function addList() : void
      {
         var squad:int = GlobalData.activeSquad();
         var position:int = LOL_TeamSet.$mCurrIndex;
         var slot:int = GlobalData.$tempEquipChangeIndex;
         var profile:Object = GlobalData.$userData;
         var hero:Object = profile.avatars[profile.team[squad][position]];
         var bonds:Object = GlobalData.$mConfig_simple.equipment_bonds_104;
         var matches:Object = {};
         if(hero && bonds)
         {
            for each(var bond:Object in bonds[String(hero.aid).split("|")[0]])
               matches[String(bond.equipment)] = true;
         }
         var rows:Array = GlobalData.squadEquipment(squad);
         var current:String = rows[position] ? rows[position][slot] : null;
         var type:String = GlobalFunction.checkEquipType(slot);
         var choices:Array = [];
         for(var id:String in profile.my_equips)
         {
            var source:Object = profile.my_equips[id];
            if(!source || !source.eid || String(source.eid).indexOf(type) < 0) continue;
            var entry:Object = Tools.clone(source);
            var owner:int = GlobalData.equippedSquadIndex(id);
            entry.id = id;
            entry.tag = 1;
            entry.index = GlobalFunction.checkEquipIsBook(entry.eid) ? Math.max(1,int(entry.slv)) : int(entry.lv);
            entry.isHad = current == id ? 0 : 2;
            entry.bond108 = matches[entry.eid] ? 1 : 0;
            entry.group108 = entry.isHad == 0 ? 0 : (owner >= 0 || (entry.squad_owner != null && entry.squad_owner !== "") || GlobalFunction.checkEquipHasUsed(id) >= 0 ? 2 : 1);
            entry.quality108 = int(String(entry.eid).split("_")[2]) + (entry.alchemy ? int(entry.alchemy[1]) : 0);
            choices.push(entry);
         }
         choices.sortOn(["group108","bond108","quality108","index","id"],[16,18,18,18,0]);
         mList.y = 80;
         mList.height = mListH = GlobalData.$center_height - 110;
         _text.visible = choices.length == 0;
         if(choices.length) this.setListTimer(mList,choices,ItemEquipSelect,false);
      }
   }
}
