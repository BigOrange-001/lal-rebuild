import com.jpexs.decompiler.flash.SWF;
import com.jpexs.decompiler.flash.exporters.swf.SwfToSwcExporter;
import java.io.*;
class Swc {
 public static void main(String[]args)throws Exception{
    var swf = new SWF(new FileInputStream(args[0]),false);
    var abcs = new java.util.HashSet<com.jpexs.decompiler.flash.abc.ABC>();
    var packs=swf.getScriptPacksByClassNames(java.util.List.of("com.meng52.game.module.map.GameMap","com.meng52.game.module.avatar.Avatar","com.meng52.game.ui.map.GameMapLayer","com.meng52.game.module.skill.SkillSet"));
    if(packs.size()!=4)throw new RuntimeException("wrong packs");
    for(var pack:packs) {pack.delete(pack.abc,true);abcs.add(pack.abc);}
    for(var abc:abcs){abc.pack();abc.clearPacksCache();((com.jpexs.decompiler.flash.tags.Tag)abc.parentTag).setModified(true);}
    new SwfToSwcExporter().exportSwf(swf,new File(args[1]),false);
    System.exit(0);
 }
}
