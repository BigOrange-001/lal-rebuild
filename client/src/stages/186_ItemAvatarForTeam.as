package com.meng52.game.ui.element
{
   import com.meng52.game.global.GlobalData;
   import com.meng52.game.global.GlobalFunction;
   import com.meng52.game.global.GlobalLanguageStr;
   import com.meng52.game.module.avatar.Avatar;
   import com.meng52.game.ui.panel.PanelTeamAvatar;
   import com.meng52.game.ui.screen.PanelCenterDNTeam;
   import com.meng52.utils.StarlingTools;
   import com.meng52.utils.Tools;
   import feathers.controls.renderers.IListItemRenderer;
   import starling.display.Image;
   import starling.display.Quad;
   import starling.events.Event;
   import starling.text.TextField;

   public class ItemAvatarForTeam extends ItemBase implements IListItemRenderer
   {

      public static const W_H_MAX:Number = 104;

      private static const SQUAD_COLORS:Array = [0x7CB5A8,0x93A2D8,0xD193AE];

      private var mTLS:int = 0;

      private var _type:int = 0;

      public function ItemAvatarForTeam(param1:int = -1)
      {
         this.mStatus = param1;
         super();
      }

      override public function layoutWH() : void
      {
         this.width = 104;
         this.height = 104;
      }

      override public function init(param1:Object) : void
      {
         var _loc4_:Array = null;
         var _loc6_:int = 0;
         var _loc7_:Boolean = false;
         var _loc3_:Avatar = null;
         var _loc5_:int = 0;
         var _loc2_:Boolean = false;
         _type = 0;
         mTLS = 0;
         if(Tools.strIsNull(this.data.id))
         {
            this.mBg = new Image(GlobalFunction.getTexture("UI_bg_card_2_0000"));
            this.addChild(this.mBg);
         }
         else
         {
            this.mTLS = GlobalData.$tempTeamSelectLS;
            this.setAvatar(this.data.id,3);
            this.addChild(this.mAvatar);
            this.visibleMask(false);
            this.visibleTeam(0);
            _loc4_ = GlobalData.$tempTeam;
            _loc6_ = -1;
            if(_loc4_ && this.mStatus == -1)
            {
               _loc6_ = _loc4_.indexOf(this.data.id);
               _loc7_ = false;
               if(_loc6_ > -1)
               {
                  if(_loc6_ == 0)
                  {
                     if(Tools.strIsNull(GlobalData.$tempTeamSelect.id))
                     {
                        _loc7_ = true;
                     }
                  }
                  this.visibleMask(_loc7_);
                  _type = 1;
               }
               else
               {
                  if(!Tools.strIsNull(GlobalData.$tempTeamSelect.id))
                  {
                     _loc3_ = new Avatar(GlobalData.$tempTeamSelect.id,GlobalData.$tempTeamSelect);
                     this.mTLS -= _loc3_.getLeadership();
                     _loc3_.clear();
                     _loc3_ = null;
                  }
                  this.mTLS += this.mAvatarData.getLeadership();
                  _loc5_ = GlobalData.$tempUserLS;
                  _loc2_ = this.mTLS > _loc5_;
                  if(this.mAvatarData.avatarData.actionType == 3 && PanelTeamAvatar.$mTypeFun != "dn")
                  {
                     _type = 3;
                     this.visibleMask(true);
                  }
                  else if(_loc2_ && PanelTeamAvatar.$mTypeFun != "dn")
                  {
                     _type = 2;
                     this.visibleMask(true);
                  }
                  else if(PanelCenterDNTeam.checkIsInDn(this.data.id) != null)
                  {
                     _type = 5;
                  }
               }
               this.visibleTeam(_type,_loc6_);
               this.visibleLock(GlobalFunction.checkLock(this.data.id));
            }
            var squad:int = GlobalData.heroSquadIndex(String(this.data.id));
            if(squad >= 0) showSquadBadge(squad);
            _loc4_ = null;
         }
      }

      private function showSquadBadge(squad:int) : void
      {
         var background:Quad = new Quad(28,28,0x252630);
         background.x = W_H_MAX - background.width - 4;
         background.y = 3;
         background.alpha = 0.9;
         background.touchable = false;
         addChild(background);
         var label:TextField = GlobalFunction.uiText("ABC".charAt(squad),22,SQUAD_COLORS[squad],
            "center",background.width,background.height,this,background.x,background.y);
         label.vAlign = "center";
         label.bold = true;
      }

      override public function onTRIGGERED(param1:Event) : void
      {
         var _loc4_:Object = null;
         if(_type == 3)
         {
            GlobalFunction.popError(GlobalLanguageStr.getLanguageStr(90511));
            return;
         }
         var _loc3_:Array = GlobalData.$tempTeam;
         var _loc2_:int = _loc3_.indexOf(this.data.id);
         if(_loc2_ == 0 && GlobalData.$tempTeamSelect.id == null)
         {
            GlobalFunction.popAlert("",GlobalLanguageStr.getLanguageStr(10132));
            return;
         }
         if(_type == 2)
         {
            GlobalFunction.popAlert("",GlobalLanguageStr.getLanguageStr(10015));
            return;
         }
         if(Tools.strIsNull(this.data.id))
         {
            GlobalData.$isUpdateMazeTeam = true;
            GlobalData.$isUpdateTeamInfo = true;
            if(PanelTeamAvatar.$mTypeFun == "team")
            {
               if(GlobalFunction.changeTeam(GlobalData.$tempTeamID,GlobalData.$tempTeamSelect["indexID_s"],""))
               {
                  _loc4_ = {};
                  _loc4_.id = "";
                  _loc4_["indexID_s"] = GlobalData.$tempTeamSelect["indexID_s"];
                  GlobalData.$mEventDispatcher.dispatchEventWith("update_team_dn_change_only",false,{
                     "index":_loc4_["indexID_s"],
                     "type":"show_type_team",
                     "data":_loc4_
                  });
                  GlobalData.$mEventDispatcher.dispatchEventWith("change_team_member",false,_loc4_);
               }
            }
            else if(GlobalFunction.changeDNteam(GlobalData.$tempTeamSelect["indexID_s"],null))
            {
               GlobalData.$mEventDispatcher.dispatchEventWith("change_team_member",false,data);
            }
         }
         else
         {
            GlobalData.$isUpdateMazeTeam = true;
            GlobalData.$isUpdateTeamInfo = true;
            if(PanelTeamAvatar.$mTypeFun == "team")
            {
               if(GlobalFunction.changeTeam(GlobalData.$tempTeamID,GlobalData.$tempTeamSelect["indexID_s"],data.id))
               {
                  GlobalData.$mEventDispatcher.dispatchEventWith("update_team_dn_change_only",false,{
                     "index":data["indexID_s"],
                     "type":"show_type_team",
                     "data":data
                  });
                  GlobalData.$mEventDispatcher.dispatchEventWith("change_team_member",false,data);
               }
            }
            else if(GlobalFunction.changeDNteam(GlobalData.$tempTeamSelect["indexID_s"],data.id))
            {
               GlobalData.$mEventDispatcher.dispatchEventWith("change_team_member",false,data);
            }
         }
      }

      override public function onREMOVED_FROM_STAGE(param1:Event) : void
      {
         StarlingTools.removeChildrenClear(this);
         this.clear();
      }

      override public function checkLock() : void
      {
         this.visibleLock(GlobalFunction.checkLock(this.data.id));
      }
   }
}
