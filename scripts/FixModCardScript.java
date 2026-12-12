import java.io.*;
import java.util.*;
import com.jpexs.decompiler.flash.SWF;
import com.jpexs.decompiler.flash.abc.types.*;
import com.jpexs.decompiler.flash.abc.types.traits.*;
import com.jpexs.decompiler.flash.tags.Tag;

/** FFDec can leave the old internal ModCardImage and its script initializer
 * behind when replacing GlobalFunction. AIR rejects that ABC with #1107. */
public class FixModCardScript {
    public static void main(String[] args) throws Exception {
        SWF swf;
        try (var in = new FileInputStream(args[0])) {
            swf = new SWF(in, false);
        }
        if (swf.getAbcList().size() != 1) throw new IOException("Expected a single ABC");
        var tag = swf.getAbcList().get(0);
        var abc = tag.getABC();
        var pool = abc.constants;
        int owner = abc.findClassByName("com.meng52.game.global.GlobalFunction");
        if (owner < 0) throw new IOException("Missing GlobalFunction");
        int name = -1, live = -1;
        for (var script : abc.script_info) {
            var traits = script.traits.traits;
            if (traits.stream().noneMatch(t -> t instanceof TraitClass c && c.class_info == owner)) continue;
            for (var t : traits) {
                if (t instanceof TraitClass current && "ModCardImage".equals(pool.getString(pool.getMultiname(t.name_index).name_index))) {
                    name = t.name_index;
                    live = current.class_info;
                }
            }
        }
        if (name < 0) return;
        var stale = new TreeSet<Integer>(Comparator.reverseOrder());
        for (var script : abc.script_info) {
            var traits = script.traits.traits;
            if (traits.size() != 1 || !(traits.get(0) instanceof TraitClass card) || card.name_index != name) continue;
            if (card.class_info == live || card.class_info == owner || abc.instance_info.get(card.class_info).name_index != name)
                throw new IOException("Unexpected ModCardImage trait");
            stale.add(card.class_info);
            script.deleted = true;
        }
        if (stale.isEmpty()) return;
        for (int index : stale) abc.deleteClass(index, true);
        abc.pack();
        final int cardName = name;
        if (abc.instance_info.stream().filter(c -> c.name_index == cardName).count() != 1)
            throw new IOException("ModCardImage cleanup failed");
        ((Tag)tag).setModified(true);
        try (var out = new FileOutputStream(args[1])) {
            swf.saveTo(out);
        }
        System.out.println("Removed " + stale.size() + " stale ModCardImage script(s)");
    }
}
