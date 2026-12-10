package com.meng52.game.ui.panel
{
   import com.meng52.game.global.GlobalConfig;
   import com.meng52.game.global.GlobalData;
   import com.meng52.game.global.GlobalFunction;
   import com.meng52.game.module.equip.Equip;
   import com.meng52.game.module.guide.Guide;
   import com.meng52.game.module.guide.GuideMaster;
   import com.meng52.game.ui.element.LOL_DetailAvatar;
   import com.meng52.game.ui.element.LOL_TeamSet;
   import com.meng52.game.ui.screen.PanelCenterDNTeam;
   import com.meng52.game.ui.screen.PanelCenterMainAvatar;
   import com.meng52.game.ui.stage.GuideTools;
   import com.meng52.game.ui.stage.LayoutUIAnimation;
   import com.meng52.utils.StarlingTools;
   import flash.geom.Point;
   import flash.geom.Rectangle;
   import starling.core.Starling;
   import starling.events.Event;
   import starling.events.Touch;
   import starling.events.TouchEvent;

   public class PanelTeamListInfo extends PanelCenterMainAvatar
   {

      public static var isTeamListInfo:Boolean = false;

      public static var dressEquip:Boolean = false;

      private var _teamSet:LOL_TeamSet;

      private var _detailAvatar:*;

      private var mPanelCenterDNTeam:PanelCenterDNTeam;

      private var mShowType:String = "";

      private var mType_curr:String = "";

      private var _left:LOL_DetailAvatar;

      private var _right:*;

      private var _leftX:int;

      private var _rightX:int;

      private var _index:int;

      private var _beginPoint:Point;

      public function PanelTeamListInfo(param1:String = "show_type_team")
      {
         mShowType = param1;
         super();
      }

      override protected function initializeHandler(param1:Event) : void
      {
         isTeamListInfo = true;
         this.removeEventListener("addedToStage",initializeHandler);
         GlobalData.$mEventDispatcher.addEventListener("update_team_dn_change",onUPDATE_TEAM_DN_CHANGE);
         GlobalData.$mEventDispatcher.addEventListener("update_team_dn_change_only",UPDATE_TEAM_DN_CHANGE_ONLY);
         GlobalData.$mEventDispatcher.addEventListener("update_avatar_foster",UPDATE_AVATAR_FOSTER);
         this.y = -110;
         _teamSet = new LOL_TeamSet(35,15,mShowType,null,true);
         _teamSet.clearBottom();
         setUIs(mShowType);
      }

      private function UPDATE_AVATAR_FOSTER(param1:Event) : void
      {
         if(_detailAvatar && _detailAvatar is LOL_DetailAvatar)
         {
            _detailAvatar.bind(getTeamData(_index));
            _detailAvatar.updatePower();
         }
      }

      private function onUPDATE_TEAM_DN_CHANGE(param1:Event) : void
      {
         if(param1.data.type == mType_curr)
         {
            delUIs();
            setUIs(param1.data.type);
         }
         else
         {
            delUIs();
            setUIs(param1.data.type);
         }
      }

      private function UPDATE_TEAM_DN_CHANGE_ONLY(param1:Event) : void
      {
         if(param1.data.type != mType_curr)
         {
            delUIs();
            setUIs(param1.data.type);
         }
      }

      private function getTeamData(param1:int) : Object
      {
         var _loc3_:Object = null;
         var _loc6_:int = 0;
         var _loc2_:Array = GlobalData.$userData.team as Array;
         var _loc4_:Array = _loc2_[GlobalData.activeSquad()];
         var _loc5_:int = 0;
         var _loc7_:Array = [];
         _loc6_ = 0;
         while(_loc6_ < 5)
         {
            if(_loc4_[_loc6_] != null)
            {
               _loc3_ = GlobalData.$userData.avatars[_loc4_[_loc6_]];
               _loc5_ += 1;
            }
            else
            {
               _loc3_ = {};
            }
            _loc3_["indexID_s"] = _loc6_;
            _loc3_["index_fight"] = _loc5_;
            _loc3_["id"] = _loc4_[_loc6_];
            _loc3_["type"] = "show_type_team";
            _loc3_["index"] = _loc6_;
            _loc7_.push(_loc3_);
            _loc6_++;
         }
         return _loc7_[param1];
      }

      private function setUIs(param1:String) : void
      {
         mType_curr = param1;
         if(param1 == "show_type_team")
         {
            addChild(_teamSet);
            updateAvatar();
            GlobalData.$tempTeamSelect = getTeamData(_index);
            _detailAvatar = new LOL_DetailAvatar(GlobalData.$tempTeamSelect,GlobalData.$mStageWidth,GlobalData.$center_height_curr - 121,"show_type_team",true,true);
            _detailAvatar.y = 105;
            addChild(_detailAvatar);
            GlobalData.$mEventDispatcher.addEventListener("update_equip_list_data",UPDATE_EQUIP_LIST_DATA);
            GlobalData.$mEventDispatcher.addEventListener("update_avatar_starup",UPDATE_AVATAR_STARUP);
            GlobalData.$mEventDispatcher.addEventListener("change_team_member",UPDATE_PANELINFO);
            GlobalData.$mEventDispatcher.addEventListener("change_team_member_lock",CHANGE_TEAM_MEMBER_LOCK);
            GlobalData.$mEventDispatcher.addEventListener("update_panelequip",UPDATE_PANELEQUIP);
            GlobalData.$mEventDispatcher.addEventListener("panel_detailall_close",PANEL_DETAILALL_CLOSE);
            _teamSet.visibleTxt(true);
            checkGuideDN();
            checkGuide();
         }
         else if(param1 == "show_type_dn")
         {
            updateAvatar("dn",5);
            checkGuideDN();
            checkGuide();
         }
      }

      private function this_Touch(param1:TouchEvent) : void
      {
         var _loc6_:Rectangle = null;
         var _loc3_:int = 0;
         var _loc2_:Rectangle = null;
         var _loc4_:int = 0;
         var _loc5_:Touch = param1.getTouch(this);
         if(!_loc5_)
         {
            return;
         }
         if(_loc5_.phase == "began")
         {
            _beginPoint = new Point(_loc5_.globalX,_loc5_.globalY);
         }
         else if(_loc5_.phase == "moved")
         {
            if(_detailAvatar is LOL_DetailAvatar)
            {
               if(!_detailAvatar.getRoleRect(0,_teamSet.y + _teamSet.height).containsPoint(_beginPoint))
               {
                  return;
               }
            }
            else
            {
               _loc6_ = new Rectangle(0,_teamSet.y + _teamSet.height + 80,585,665);
               if(!_loc6_.containsPoint(_beginPoint))
               {
                  return;
               }
            }
            _loc3_ = -(_beginPoint.x - _loc5_.globalX);
            if(!checkMove(_loc5_.globalX))
            {
               return;
            }
            if(_detailAvatar)
            {
               if(_loc3_ < 0 && _index == 5)
               {
                  return;
               }
               if(_right)
               {
                  _right.x = _rightX + _loc3_;
               }
               if(_loc3_ > 0 && _index == 0)
               {
                  return;
               }
               if(_left)
               {
                  _left.x = _leftX + _loc3_;
               }
               _detailAvatar.x = _loc3_;
            }
            checkVisible();
         }
         else if(_loc5_.phase == "ended")
         {
            if(!_beginPoint)
            {
               return;
            }
            if(_detailAvatar is LOL_DetailAvatar)
            {
               if(!_detailAvatar.getRoleRect(0,_teamSet.y + _teamSet.height).containsPoint(_beginPoint))
               {
                  return;
               }
            }
            else
            {
               _loc2_ = new Rectangle(0,_teamSet.y + _teamSet.height + 80,585,665);
               if(!_loc2_.containsPoint(_beginPoint))
               {
                  return;
               }
            }
            if(!checkMove(_loc5_.globalX))
            {
               return;
            }
            if(Math.abs(_beginPoint.y - _loc5_.globalY) > GlobalConfig.PAGE_NEXT_RECT.height)
            {
               if(_detailAvatar.x < 0)
               {
                  nextFun(1);
               }
               else if(_detailAvatar.x > 0)
               {
                  nextFun(-1);
               }
               return;
            }
            if(_beginPoint.x - _loc5_.globalX > GlobalConfig.PAGE_NEXT_RECT.width)
            {
               nextFun(1);
            }
            else if(_beginPoint.x - _loc5_.globalX < -GlobalConfig.PAGE_NEXT_RECT.width)
            {
               nextFun(-1);
            }
            else
            {
               _loc4_ = _beginPoint.x - _loc5_.globalX;
               recover(_loc4_);
            }
         }
      }

      private function checkMove(param1:Number) : Boolean
      {
         var _loc4_:int = 0;
         var _loc2_:int = -(_beginPoint.x - param1);
         if(_loc2_ < 0)
         {
            _loc4_ = _index + 1;
         }
         else
         {
            _loc4_ = _index - 1;
         }
         var _loc3_:Boolean = GlobalFunction.isTeamItemUnlock(_loc4_);
         if(_loc4_ >= 5)
         {
            return GlobalData.$userData.lv >= GlobalData.$mConfig_simple.dn["1"][2];
         }
         return _loc3_;
      }

      private function recover(param1:int) : void
      {
         var value:int = param1;
         var complete:* = function():void
         {
            checkGuideDN();
            checkGuide();
            checkEnable(true);
         };
         if(value == 0)
         {
            return;
         }
         this.removeEventListener("touch",this_Touch);
         checkEnable(false);
         if(value > 0)
         {
            Starling.juggler.tween(_detailAvatar,0.5,{
               "x":0,
               "onComplete":complete
            });
            if(_right)
            {
               Starling.juggler.tween(_right,0.5,{"x":GlobalData.$mStageWidth});
            }
         }
         else
         {
            Starling.juggler.tween(_detailAvatar,0.5,{
               "x":0,
               "onComplete":complete
            });
            if(_left)
            {
               Starling.juggler.tween(_left,0.5,{"x":-GlobalData.$mStageWidth});
            }
         }
      }

      private function nextFun(param1:int) : void
      {
         var tag:int = param1;
         var leftComplete:* = function():void
         {
            if(_detailAvatar)
            {
               _detailAvatar.removeFromParent(false);
               _detailAvatar = null;
            }
            _detailAvatar = _left;
            _detailAvatar.touchable = false;
            _detailAvatar.name = "main";
            if(_detailAvatar is PanelCenterDNTeam)
            {
               if(GuideMaster.getOnlyExample().checkGuide("M13_1") == -1)
               {
                  LayoutUIAnimation.getOnlyExample().clearIfNoGuide();
               }
            }
            _left = null;
            updateAvatar("left",0);
            if(_detailAvatar is LOL_DetailAvatar)
            {
               GlobalData.$mEventDispatcher.addEventListener("update_equip_list_data",UPDATE_EQUIP_LIST_DATA);
               GlobalData.$mEventDispatcher.addEventListener("update_avatar_starup",UPDATE_AVATAR_STARUP);
               GlobalData.$mEventDispatcher.addEventListener("change_team_member",UPDATE_PANELINFO);
               GlobalData.$mEventDispatcher.addEventListener("update_panelequip",UPDATE_PANELEQUIP);
               GlobalData.$mEventDispatcher.addEventListener("panel_detailall_close",PANEL_DETAILALL_CLOSE);
            }
            else
            {
               GlobalData.$mEventDispatcher.removeEventListener("update_equip_list_data",UPDATE_EQUIP_LIST_DATA);
               GlobalData.$mEventDispatcher.removeEventListener("update_avatar_starup",UPDATE_AVATAR_STARUP);
               GlobalData.$mEventDispatcher.removeEventListener("change_team_member",UPDATE_PANELINFO);
               GlobalData.$mEventDispatcher.removeEventListener("update_panelequip",UPDATE_PANELEQUIP);
               GlobalData.$mEventDispatcher.removeEventListener("panel_detailall_close",PANEL_DETAILALL_CLOSE);
            }
            checkGuideDN();
            checkGuide();
            checkEnable(true);
         };
         var rightComplete:* = function():void
         {
            if(_detailAvatar)
            {
               _detailAvatar.removeFromParent(false);
               _detailAvatar = null;
            }
            _detailAvatar = _right;
            _detailAvatar.touchable = false;
            _detailAvatar.name = "main";
            if(_detailAvatar is PanelCenterDNTeam)
            {
               if(GuideMaster.getOnlyExample().checkGuide("M13_1") == -1)
               {
                  LayoutUIAnimation.getOnlyExample().clearIfNoGuide();
               }
            }
            _right = null;
            updateAvatar("right",0);
            if(_detailAvatar is LOL_DetailAvatar)
            {
               GlobalData.$mEventDispatcher.addEventListener("update_equip_list_data",UPDATE_EQUIP_LIST_DATA);
               GlobalData.$mEventDispatcher.addEventListener("update_avatar_starup",UPDATE_AVATAR_STARUP);
               GlobalData.$mEventDispatcher.addEventListener("change_team_member",UPDATE_PANELINFO);
               GlobalData.$mEventDispatcher.addEventListener("update_panelequip",UPDATE_PANELEQUIP);
            }
            else
            {
               GlobalData.$mEventDispatcher.removeEventListener("update_equip_list_data",UPDATE_EQUIP_LIST_DATA);
               GlobalData.$mEventDispatcher.removeEventListener("update_avatar_starup",UPDATE_AVATAR_STARUP);
               GlobalData.$mEventDispatcher.removeEventListener("change_team_member",UPDATE_PANELINFO);
               GlobalData.$mEventDispatcher.removeEventListener("update_panelequip",UPDATE_PANELEQUIP);
            }
            checkGuideDN();
            checkGuide();
            checkEnable(true);
         };
         var index:int = _index + tag;
         if(index < 0)
         {
            index = 0;
         }
         else if(index > 5)
         {
            index = 5;
         }
         else
         {
            this.removeEventListener("touch",this_Touch);
            if(_index < index && _right)
            {
               checkEnable(false);
               Starling.juggler.tween(_right,0.5,{
                  "x":0,
                  "onComplete":rightComplete
               });
               Starling.juggler.tween(_detailAvatar,0.5,{"x":-GlobalData.$mStageWidth});
               _index = index;
            }
            else if(_index > index && _left)
            {
               checkEnable(false);
               Starling.juggler.tween(_left,0.5,{
                  "x":0,
                  "onComplete":leftComplete
               });
               Starling.juggler.tween(_detailAvatar,0.5,{"x":GlobalData.$mStageWidth});
               _index = index;
            }
         }
      }

      private function checkEnable(param1:Boolean) : void
      {
         if(_left)
         {
            _left.touchable = param1;
         }
         if(_right)
         {
            _right.touchable = param1;
         }
         if(_detailAvatar)
         {
            _detailAvatar.touchable = param1;
         }
      }

      private function checkGuideDN() : void
      {
         var _loc1_:Guide = GuideMaster.getOnlyExample().currentGuide;
         if(_loc1_ && _loc1_.group == "A" && (_loc1_.XMLid == "id3" || _loc1_.XMLid == "id5"))
         {
            if(_teamSet)
            {
               _teamSet.touchable = false;
               this.removeEventListener("touch",this_Touch);
            }
         }
         else
         {
            this.addEventListener("touch",this_Touch);
         }
      }

      private function updateAvatar(param1:String = "none", param2:int = -1) : void
      {
         var _loc3_:Boolean = false;
         if(param1 == "dn")
         {
            _detailAvatar = new PanelCenterDNTeam();
            _detailAvatar.y = 110;
            addChild(_detailAvatar);
            addChild(_teamSet);
            _teamSet.visibleTxt(true);
            _teamSet.mList.scrollToDisplayIndex(param2);
            _teamSet.mList.selectedIndex = param2;
            _index = param2;
            param1 = "right";
         }
         else if(param2 == -1)
         {
            _index = GlobalData.$tempTeamSelect["indexID_s"];
         }
         else
         {
            _teamSet.mList.scrollToDisplayIndex(_index);
            _teamSet.mList.selectedIndex = _index;
         }
         if(_left && param1 != "left")
         {
            _left.removeFromParent();
            _left = null;
         }
         if(_right && param1 != "right")
         {
            _right.removeFromParent();
            _right = null;
         }
         LOL_TeamSet.$mCurrIndex = _index;
         if(_index > 0 && _index <= 5)
         {
            GlobalData.$tempTeamSelect = getTeamData(_index - 1);
            _left = new LOL_DetailAvatar(getTeamData(_index - 1),GlobalData.$mStageWidth,GlobalData.$center_height_curr - 121,"show_type_team",true,false);
            _left.x = -GlobalData.$mStageWidth;
            _left.y = 105;
            _left.name = "left";
            _left.touchable = false;
            addChild(_left);
            _leftX = _left.x;
         }
         if(_index < 4)
         {
            _loc3_ = GlobalFunction.isTeamItemUnlock(_index + 1);
            if(_loc3_)
            {
               GlobalData.$tempTeamSelect = getTeamData(_index + 1);
               _right = new LOL_DetailAvatar(getTeamData(_index + 1),GlobalData.$mStageWidth,GlobalData.$center_height_curr - 121,"show_type_team",true,false);
               _right.x = GlobalData.$mStageWidth;
               _right.y = 105;
               _right.name = "right";
               _right.touchable = false;
               addChild(_right);
               _rightX = _right.x;
            }
         }
         if(_index == 4)
         {
            if(GlobalData.$userData.lv >= GlobalData.$mConfig_simple.dn["1"][2])
            {
               _right = new PanelCenterDNTeam(null,false);
               _right.x = GlobalData.$mStageWidth;
               _right.y = 110;
               _right.name = "dn";
               _right.touchable = false;
               addChild(_right);
               _rightX = _right.x;
            }
         }
         if(_index < 5)
         {
            GlobalData.$tempTeamSelect = getTeamData(_index);
         }
         checkVisible();
      }

      private function checkVisible() : void
      {
         if(_left && _left.x == -GlobalData.$mStageWidth)
         {
            _left.visible = false;
         }
         else if(_left)
         {
            _left.visible = true;
         }
         if(_right && _right.x == GlobalData.$mStageWidth)
         {
            _right.visible = false;
         }
         else if(_right)
         {
            _right.visible = true;
         }
      }

      private function delUIs() : void
      {
         GlobalData.$mEventDispatcher.removeEventListener("update_equip_list_data",UPDATE_EQUIP_LIST_DATA);
         GlobalData.$mEventDispatcher.removeEventListener("update_avatar_starup",UPDATE_AVATAR_STARUP);
         GlobalData.$mEventDispatcher.removeEventListener("change_team_member",UPDATE_PANELINFO);
         GlobalData.$mEventDispatcher.removeEventListener("update_panelequip",UPDATE_PANELEQUIP);
         if(_detailAvatar)
         {
            StarlingTools.removeChildrenClear(_detailAvatar);
         }
         if(mPanelCenterDNTeam)
         {
            StarlingTools.removeChildrenClear(mPanelCenterDNTeam);
         }
         _detailAvatar = null;
         mPanelCenterDNTeam = null;
      }

      private function UPDATE_AVATAR_STARUP(param1:Event) : void
      {
         UPDATE_EQUIP_LIST_DATA(param1);
         _teamSet.update();
      }

      private function UPDATE_EQUIP_LIST_DATA(param1:Event) : void
      {
         GlobalData.$tempTeamSelect = getTeamData(_index);
         var _loc3_:Object = GlobalData.$tempTeamSelect;
         var _loc2_:Object = null;
         if(GlobalData.$userData.avatars[_loc3_.id] != null)
         {
            _loc2_ = GlobalData.$userData.avatars[_loc3_.id];
         }
         else
         {
            _loc2_ = {};
         }
         _loc2_["index_fight"] = _loc3_["index_fight"];
         _loc2_["indexID_s"] = _loc3_["indexID_s"];
         _loc2_["id"] = _loc3_["id"];
         _loc2_["type"] = _loc3_.type;
         _loc2_["index"] = _loc3_.index;
         if(_detailAvatar)
         {
            _detailAvatar.bind(_loc2_,false);
         }
      }

      private function UPDATE_PANELINFO(param1:Event) : void
      {
         _index = GlobalData.$tempTeamSelect["indexID_s"];
         GlobalData.$tempTeamSelect = getTeamData(_index);
         _detailAvatar.bind(GlobalData.$tempTeamSelect,true);
         _detailAvatar.updatePower();
         checkGuide();
         updateAvatar();
      }

      private function CHANGE_TEAM_MEMBER_LOCK(param1:Event) : void
      {
         if(_detailAvatar)
         {
            _detailAvatar.update_Lock();
         }
      }

      private function UPDATE_PANELEQUIP(param1:Event) : void
      {
         GlobalData.$tempTeamSelect = getTeamData(_index);
         _detailAvatar.bind(GlobalData.$tempTeamSelect);
         _detailAvatar.updateEquip();
         _detailAvatar.updatePower();
         checkGuide();
      }

      private function PANEL_DETAILALL_CLOSE(param1:Event) : void
      {
         if(param1.data.isGuide)
         {
            checkGuide();
         }
      }

      override public function onREMOVED_FROM_STAGE(param1:Event) : void
      {
         isTeamListInfo = false;
         GlobalData.$mEventDispatcher.removeEventListener("update_team_dn_change",onUPDATE_TEAM_DN_CHANGE);
         GlobalData.$mEventDispatcher.removeEventListener("update_team_dn_change_only",UPDATE_TEAM_DN_CHANGE_ONLY);
         delUIs();
         if(_teamSet)
         {
            StarlingTools.removeChildrenClear(_teamSet);
            _teamSet = null;
         }
      }

      public function checkGuide() : void
      {
         var _loc6_:Equip = null;
         var _loc4_:Point = null;
         var _loc1_:int = 0;
         var _loc2_:* = undefined;
         var _loc3_:int = 0;
         if(!GlobalData.$mGameClassObject.mLayoutUICenter.checkPanelIsCurrentScreen())
         {
            return;
         }
         if(dressEquip)
         {
            if(GuideMaster.getOnlyExample().checkGuide("M3_2",checkGuide) != -1)
            {
               GuideTools.doModuleGuide("3",25);
               dressEquip = false;
               return;
            }
         }
         var _loc5_:String = GuideTools.checkGuideType();
         if(_loc5_ == "3")
         {
            GuideMaster.getOnlyExample().checkGuide("M3_1",checkGuide);
            _loc6_ = GuideTools.getUnusedEquip();
            _loc1_ = _loc6_.getType();
            if(!_detailAvatar || _detailAvatar is PanelCenterDNTeam)
            {
               return;
            }
            _loc2_ = _detailAvatar.data;
            _loc3_ = GuideTools.checkCanEquipTeamIndex(_loc2_.index,_loc1_);
            if(_loc3_ > -1)
            {
               _loc4_ = GuideTools.getEquipIndexPos(_loc3_,_loc1_);
               LayoutUIAnimation.getOnlyExample().addArrowhead(_loc4_.x,_loc4_.y,50);
            }
            else
            {
               _loc3_ = GuideTools.getCanEquipTeamIndex(_loc1_);
               if(_loc3_ > -1)
               {
                  _loc4_ = GuideTools.getEquipTeamIndexPos(_loc3_,_loc1_);
                  LayoutUIAnimation.getOnlyExample().addArrowhead(_loc4_.x,_loc4_.y,0);
               }
            }
         }
      }
   }
}
