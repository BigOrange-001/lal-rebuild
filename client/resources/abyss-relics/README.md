# 深渊遗物中心图

40 张原创插画使用 ImageGen 生成，参考从 `equip.atf` 提取的 12 件原版装备拼图。每张源图为 256×256 满幅不透明 PNG。主体保留大色块、深炭轮廓、适量的切面与镶边细节，以及贴合轮廓的彩色光晕。游戏用 `Equip.createQualityFrame104` 绘制外框。

`manifest.json` 记录 #01～#40 的名称、源图 SHA256 和区域。512×1024 的 `atlas.png` 按 5 列 × 8 行排列，步进 100px。每张源图用 Lanczos 居中缩放到 88×89，贴在 92×93 槽位的 (2, 2) 处，四个角各留一个透明像素。品质边框覆盖内图边缘。运行时使用一张共享纹理，支持 Stage3D 上下文恢复。

在项目 Python 环境运行 `python scripts/build_abyss_relic_art_104.py` 和 `python scripts/sync_abyss_client_104.py`，即可重建图集和客户端源文件指纹。
