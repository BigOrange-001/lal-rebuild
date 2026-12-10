package com.meng52.game.ui.element
{
   import com.meng52.game.global.GlobalData;
   import com.meng52.game.global.GlobalFunction;
   import com.meng52.game.global.GlobalLanguageStr;
   import com.meng52.game.manager.TimeManager;
   import com.meng52.game.ui.screen.PanelBase;
   import com.meng52.utils.StarlingTools;
   import com.meng52.utils.Tools;
   import feathers.controls.List;
   import feathers.data.ListCollection;
   import feathers.layout.HorizontalLayout;
   import flash.geom.Point;
   import starling.display.DisplayObjectContainer;
   import starling.display.Image;
   import starling.display.Sprite;
   import starling.events.Event;

   public class LOL_TeamSet extends PanelBase
   {

      public static const SHOW_TYPE_MAIN:String = "show_type_main";

      public static const SHOW_TYPE_TEAM:String = "show_type_team";

      public static const SHOW_TYPE_DN:String = "show_type_dn";

      public static const SHOW_TYPE_DYNAMIC:String = "show_type_dynamic";

      public static const SHOW_TYPE_INFO:String = "show_type_info";

      public static var $mCurrIndex:int = -1;

      private var _bg1:Image;

      private var _bg2:Image;

      private var _txt_NumTitle:LOL_TextField;

      private var _txt_Num:LOL_TextField;

      private var _txt_PowerTitle:LOL_TextField;

      private var _txt_Power:LOL_TextField;

      private var _ui_Bottom:Sprite;

      private var _ui_Edit:Sprite;

      private var _leftImg:Image;

      private var _rightImg:Image;

      private var _editImg:LOL_Button;

      private var _teamLeader:Image;

      private var _selectBg:Image;

      private var _textPop:LOL_TextPop;

      private var _listX:int = 35;

      private var _listY:int = 15;

      private var mShowType:String = "";

      private var _data:*;

      private var _showSelect:Boolean = false;

      private var isFirst:Boolean = false;

      private var _rollText:Array = [];

      private var _timerDelay:int;

      private var _closePop:int = 5;

      private var _time:int = 0;

      private var _textIndex:int = 0;

      public function LOL_TeamSet(param1:int = 35, param2:int = 15, param3:String = "show_type_team", param4:* = null, param5:Boolean = false)
      {
         super();
         _listX = param1;
         _listY = param2;
         mShowType = param3;
         _data = param4;
         _showSelect = param5;
      }

      override protected function initializeHandler(param1:Event) : void
      {
         this.removeEventListener("addedToStage",initializeHandler);
         _bg1 = GlobalFunction.createImage("UI_bg_0_0000");
         _bg1.blendMode = "none";
         _bg1.x = 0;
         _bg1.y = 0;
         _bg1.touchable = false;
         addChild(_bg1);
         _ui_Edit = new Sprite();
         addChild(_ui_Edit);
         _leftImg = GlobalFunction.createImage("UI_tag_right_0_0000");
         _leftImg.scaleX = -1;
         _ui_Edit.addChild(_leftImg);
         _rightImg = GlobalFunction.createImage("UI_tag_right_0_0000");
         _ui_Edit.addChild(_rightImg);
         _leftImg.x = _leftImg.width;
         _leftImg.touchable = false;
         _leftImg.y = 55;
         _rightImg.x = GlobalData.$mStageWidth - 100;
         _rightImg.y = 55;
         _rightImg.touchable = false;
         _ui_Bottom = new Sprite();
         _ui_Bottom.touchable = false;
         addChild(_ui_Bottom);
         _bg2 = GlobalFunction.createImage("UI_bar_info_base_0000");
         _bg2.x = 0;
         _bg2.y = _bg1.y + _bg1.height - 10;
         _bg2.touchable = false;
         _ui_Bottom.addChild(_bg2);
         _editImg = new LOL_Button("","UI_btn_changeTeam0000");
         _editImg.x = _rightImg.x + _rightImg.width + 5;
         _editImg.y = (_bg1.height - _editImg.height) / 2;
         _ui_Edit.addChild(_editImg);
         _editImg.addEventListener("triggered",edit_Triggered);
         _txt_NumTitle = new LOL_TextField(GlobalLanguageStr.getLanguageStr(20474),MainConfig.$isEA ? 100 : 120,30,false);
         _txt_NumTitle.fontColor = 16777215;
         _txt_NumTitle.hAlign = "right";
         _txt_NumTitle.shadowFilter();
         _txt_NumTitle.touchable = false;
         _txt_NumTitle.x = _bg2.x + 50;
         _txt_NumTitle.y = _bg2.y + 6;
         _ui_Bottom.addChild(_txt_NumTitle);
         if(MainConfig.$isEnglish)
         {
            _txt_NumTitle.x = _bg2.x + 65;
         }
         if(MainConfig.$isEA)
         {
            _txt_NumTitle.x = _bg2.x + 80;
         }
         var _loc2_:Number = 155;
         _txt_Num = new LOL_TextField("",_loc2_,35,false);
         _txt_Num.fontSize = 20;
         _txt_Num.fontColor = 16763904;
         _txt_Num.hAlign = "left";
         _txt_Num.shadowFilter();
         _txt_Num.touchable = false;
         _txt_Num.x = _txt_NumTitle.x + _txt_NumTitle.width;
         _txt_Num.y = _bg2.y + 4;
         _ui_Bottom.addChild(_txt_Num);
         _txt_PowerTitle = new LOL_TextField(GlobalLanguageStr.getLanguageStr(20475),MainConfig.$isEA ? 180 : 120,30,false);
         _txt_PowerTitle.fontColor = 16777215;
         _txt_PowerTitle.hAlign = "right";
         _txt_PowerTitle.shadowFilter();
         _txt_PowerTitle.touchable = false;
         _txt_PowerTitle.x = MainConfig.$isEA ? int(_bg2.x + _bg2.width * 0.5 + 10) - 38 : int(_bg2.x + _bg2.width * 0.5 + 10) - 25;
         _txt_PowerTitle.y = _bg2.y + 5;
         _ui_Bottom.addChild(_txt_PowerTitle);
         _txt_Power = new LOL_TextField("",_loc2_,35,false);
         _txt_Power.fontSize = 20;
         _txt_Power.fontColor = 16763904;
         _txt_Power.hAlign = "left";
         _txt_Power.shadowFilter();
         _txt_Power.touchable = false;
         _txt_Power.x = _txt_PowerTitle.x + _txt_PowerTitle.width;
         _txt_Power.y = _txt_Num.y;
         _ui_Bottom.addChild(_txt_Power);
         if(mShowType == "show_type_main")
         {
            GlobalData.$mGameClassObject.mLayoutUITop.visible = true;
            GlobalData.$tempTeamID = GlobalData.activeSquad();
            GlobalFunction.formateTeamToObj();
            GlobalData.$mEventDispatcher.addEventListener("change_team_member",CHANGE_TEAM_MEMBER);
         }
         else if(mShowType == "show_type_team" || mShowType == "show_type_dn")
         {
            GlobalData.$mGameClassObject.mLayoutUITop.visible = false;
            GlobalData.$tempTeamID = GlobalData.activeSquad();
            GlobalFunction.formateTeamToObj();
            GlobalData.$mEventDispatcher.addEventListener("change_team_member",CHANGE_TEAM_MEMBER);
            GlobalData.$mEventDispatcher.addEventListener("update_team_power",UPDATE_TEAM_POWER);
         }
         else if(mShowType == "show_type_dynamic")
         {
            GlobalData.$tempTeamID_Other = 0;
            GlobalFunction.formateTeamToObj();
            GlobalData.$mEventDispatcher.addEventListener("change_team_member_other",CHANGE_TEAM_MEMBER_OTHER);
         }
         GlobalData.$mEventDispatcher.addEventListener("update_team_item_selected",onUPDATE_TEAM_ITEM_SELECTED);
         isFirst = true;
         setList();
         addList();
         mList.isSelectable = true;
         GlobalData.$tempTeamPowerTemp = GlobalFunction.getTeamPower(GlobalData.$tempTeam);
      }

      public function visibleTxt(param1:Boolean) : void
      {
         if(_txt_PowerTitle)
         {
            _txt_PowerTitle.visible = param1;
         }
         if(_txt_Power)
         {
            _txt_Power.visible = param1;
         }
         if(_txt_NumTitle)
         {
            _txt_NumTitle.visible = param1;
         }
         if(_txt_Num)
         {
            _txt_Num.visible = param1;
         }
      }

      public function show_TextPop() : void
      {
         var _loc1_:Array = GlobalData.$mConfig_simple.radio;
         _timerDelay = _loc1_[4];
         _closePop = _loc1_[5];
         _rollText = GlobalFunction.ROLL_LIST;
         _textPop = new LOL_TextPop(305,105,"textpop_top");
      }

      private function time_Tick(param1:int) : void
      {
         var _loc4_:Object = null;
         var _loc3_:Point = null;
         var _loc2_:uint = uint(Tools.getArrayLength(GlobalData.$userData.team[GlobalData.activeSquad()]));
         if(_loc2_ == 1)
         {
            return;
         }
         if(_rollText)
         {
            if(_time >= _timerDelay)
            {
               _time = 0;
               if(_textIndex >= _rollText.length)
               {
                  _textIndex = 0;
               }
               _loc4_ = randomAvatar();
               _loc3_ = _loc4_.point as Point;
               _textPop.x = _loc3_.x;
               _textPop.y = _loc3_.y;
               if(_loc4_.index == 4)
               {
                  _textPop.show(_rollText[_textIndex],1,_closePop,200);
               }
               else
               {
                  _textPop.show(_rollText[_textIndex],1,_closePop);
               }
               _textIndex = _textIndex + 1;
            }
            else if(!_textPop.isPlaying())
            {
               _time = _time + 1;
            }
         }
      }

      public function getTextPop() : LOL_TextPop
      {
         return _textPop;
      }

      private function randomAvatar() : Object
      {
         var _loc2_:Point = null;
         var _loc1_:int = Math.floor(Math.random() * 4 + 1);
         while(!checkAvatar(_loc1_))
         {
            _loc1_ = Math.floor(Math.random() * 4 + 1);
         }
         _loc2_ = new Point(_bg2.x + 20 + _loc1_ * 100,_bg2.y + _bg2.height - 25);
         return {
            "point":_loc2_,
            "index":_loc1_
         };
      }

      private function checkAvatar(param1:int) : Boolean
      {
         var _loc2_:Array = GlobalData.$userData.team as Array;
         var _loc3_:Array = _loc2_[GlobalData.$tempTeamID];
         if(_loc3_[param1] == "" || _loc3_[param1] == null)
         {
            return false;
         }
         return true;
      }

      private function CHANGE_TEAM_MEMBER_OTHER(param1:Event) : void
      {
      }

      private function UPDATE_TEAM_POWER(param1:Event) : void
      {
         showPower();
      }

      private function CHANGE_TEAM_MEMBER(param1:Event) : void
      {
         setList();
         addList();
      }

      private function edit_Triggered(param1:Event) : void
      {
         GlobalData.$mGameClassObject.mLayoutUICenter.showPanel("panel_editteam",false,true);
      }

      public function set type(param1:String) : void
      {
         mShowType = param1;
      }

      public function clearBottom() : void
      {
         StarlingTools.removeChildrenClear(_ui_Bottom);
      }

      public function clearEdit() : void
      {
         StarlingTools.removeChildrenClear(_ui_Edit);
      }

      public function size(param1:Number, param2:Number, param3:int = 35, param4:int = 15) : void
      {
         _bg1.width = param1;
         _bg1.height = _bg1.height;
         _bg2.width = param1;
         _listX = param3;
         _listY = param4;
      }

      override public function onREMOVED_FROM_STAGE(param1:Event) : void
      {
         GlobalData.$mGameClassObject.mLayoutUITop.visible = true;
         GlobalData.$mEventDispatcher.removeEventListener("change_team_member",CHANGE_TEAM_MEMBER);
         GlobalData.$mEventDispatcher.removeEventListener("change_team_member_other",CHANGE_TEAM_MEMBER_OTHER);
      }

      public function addTick() : void
      {
         TimeManager.instance().regsiter("LOL_TEAMSET",time_Tick);
      }

      public function removeTick() : void
      {
         TimeManager.instance().unregister("LOL_TEAMSET");
      }

      override public function update() : void
      {
         setList();
         addList();
      }

      public function delList() : void
      {
         if(this.mList)
         {
            if(this.mList.dataProvider)
            {
               this.mList.dataProvider.removeAll();
            }
            StarlingTools.removeChildrenClear(this.mList.viewPort as DisplayObjectContainer);
            removeChild(mList,true);
            mList.dispose();
         }
         this.mList = null;
      }

      public function setList() : void
      {
         var _loc1_:HorizontalLayout = null;
         this.delList();
         if(this.mList == null)
         {
            _loc1_ = new HorizontalLayout();
            _loc1_.horizontalAlign = "left";
            _loc1_.verticalAlign = "top";
            _loc1_.manageVisibility = true;
            _loc1_.useVirtualLayout = true;
            _loc1_.hasVariableItemDimensions = true;
            _loc1_.paddingTop = 15;
            this.mList = new List();
            this.mList.isSelectable = false;
            this.mList.width = GlobalData.$mStageWidth - 100;
            this.mList.height = 150;
            this.mList.layout = _loc1_;
            this.addChild(this.mList);
            this.mList.x = _listX;
            this.mList.y = _listY - 15;
            mList.snapScrollPositionsToPixels = true;
            this.mList.dataProvider = new ListCollection();
         }
      }

      public function addList() : void
      {
         var _loc5_:Object = null;
         var _loc8_:int = 0;
         var _loc9_:int = 0;
         var _loc2_:* = null;
         var _loc7_:int = 0;
         var _loc4_:int = 0;
         var _loc3_:Object = null;
         var _loc1_:Array = [];
         var _loc6_:Array = [];
         var _loc10_:Array = [];
         if(mShowType == "show_type_main" || mShowType == "show_type_team" || mShowType == "show_type_dn")
         {
            GlobalData.$tempTeamID = GlobalData.activeSquad();
            _loc1_ = GlobalData.$userData.team as Array;
            _loc6_ = GlobalData.$tempTeam = _loc1_[GlobalData.$tempTeamID];
            _loc8_ = 0;
            _loc9_ = 0;
            while(_loc9_ < 5)
            {
               if(_loc6_[_loc9_] != null)
               {
                  _loc5_ = GlobalData.$userData.avatars[_loc6_[_loc9_]];
                  _loc8_ += 1;
               }
               else
               {
                  _loc5_ = {};
               }
               _loc5_["indexID_s"] = _loc9_;
               _loc5_["index_fight"] = _loc8_;
               _loc5_["id"] = _loc6_[_loc9_];
               _loc5_["type"] = mShowType == "show_type_dn" ? "show_type_team" : mShowType;
               _loc5_["index"] = _loc9_;
               _loc10_.push(_loc5_);
               _loc9_++;
            }
            if(mShowType == "show_type_team" || mShowType == "show_type_dn")
            {
               _loc5_ = {};
               _loc5_["indexID_s"] = 5;
               _loc5_["id"] = null;
               _loc5_["type"] = "show_type_dn";
               _loc5_["index"] = 5;
               _loc10_.push(_loc5_);
               mList.width = 500;
            }
         }
         else if(mShowType == "show_type_dynamic")
         {
            _loc1_ = _data.data != null ? _data.data as Array : _data["data_base"];
            _loc7_ = 0;
            _loc4_ = 0;
            while(_loc4_ < 5)
            {
               if(_loc1_[_loc4_] != null)
               {
                  _loc5_ = _loc1_[_loc4_];
                  _loc5_["id"] = _loc1_[_loc4_][0];
                  _loc5_.lv = _loc1_[_loc4_][1];
                  _loc5_.slv = _loc1_[_loc4_][2];
                  _loc7_ += 1;
               }
               else
               {
                  _loc5_ = {};
                  _loc5_["id"] = "";
               }
               _loc5_["indexID_s"] = _loc4_;
               _loc5_["index_fight"] = _loc7_;
               _loc5_["type"] = mShowType;
               _loc5_["index"] = _loc4_;
               _loc10_.push(_loc5_);
               _loc4_++;
            }
            _loc3_ = _loc1_[_loc1_.length - 1] is Array || _loc1_[_loc1_.length - 1] == null ? null : _loc1_[_loc1_.length - 1];
            _loc5_ = {};
            _loc5_["data_base"] = _loc3_;
            _loc5_["indexID_s"] = 5;
            _loc5_["id"] = null;
            _loc5_["type"] = "show_type_dn";
            _loc5_["index"] = 5;
            _loc10_.push(_loc5_);
            mList.width = 630;
            mList.x = -15;
         }
         this.setListTimer(this.mList,_loc10_,ItemTeam,false);
         GlobalData.$tempTeamSelectLS = GlobalFunction.getTeamLeaderShip(_loc6_);
         GlobalData.$tempUserLS = GlobalFunction.getLeaderShip();
         _txt_Num.text = GlobalLanguageStr.getLanguageStr(20005,GlobalData.$tempTeamSelectLS,GlobalData.$tempUserLS);
         showPower();
         if(isFirst)
         {
            isFirst = false;
            if(mShowType == "show_type_team" || mShowType == "show_type_dn")
            {
               $mCurrIndex = GlobalData.$tempTeamSelect == null ? 5 : GlobalData.$tempTeamSelect["index"];
            }
            else if(mShowType == "show_type_dynamic")
            {
               $mCurrIndex = 0;
            }
         }
         mList.scrollToDisplayIndex($mCurrIndex);
         mList.selectedIndex = $mCurrIndex;
      }

      private function onUPDATE_TEAM_ITEM_SELECTED(param1:Event) : void
      {
         var _loc2_:Object = param1.data;
         mList.selectedIndex = _loc2_.index;
      }

      public function showPower() : void
      {
         var _loc1_:Object = GlobalData.$tempTeam;
         GlobalData.$tempTeamPower = GlobalFunction.getTeamPower(GlobalData.$tempTeam);
         _txt_Power.text = Tools.formateNum(GlobalData.$tempTeamPower);
         _ui_Bottom.flatten();
         _ui_Edit.flatten();
      }
   }
}
