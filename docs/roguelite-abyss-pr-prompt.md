# 给 GPT 的提示词：深渊回廊第二批改动整合并开 PR

你负责把深渊回廊（肉鸽模式）的第二批改动整合成一个分支，推送后向 `main` 开一个 PR。只开 PR，不要合并。

## 背景

- 仓库：`https://github.com/BigOrange-001/lal-rebuild`。本地根目录是 `E:\My Project\lal-rebuild`，每个分支各有一个 git worktree。
- 第一批（PR #37，`feat/roguelite-abyss-release`）已经合入 `main`，合并提交是 `b3dc0fb`。下列分支的基线提交 `dc9d84d`、`4907632` 都已在 `main` 里。
- 分工：后端（`server/`、`config/`、存档、校准）由你负责；前端（`client/`，以及 `scripts/test_abyss_*ui*`）由 Claude 负责。本任务中，前端代码除了解决合并冲突以外不要改。
- 提交身份沿用仓库已有的：`BigOrange-001 <BigOrange-001@users.noreply.github.com>`。用 `git -c user.name=... -c user.email=...` 指定，不要改 git 全局配置。
- 本机目前没有 `gh` 命令行。开 PR 用你可用的方式；如果没有，就推送分支，然后把 PR 标题和正文交给用户手动创建。

## 要整合的三块改动

| # | 内容 | worktree | 分支 | 状态 |
|---|---|---|---|---|
| 1 | 实测后界面打磨（前端） | `lal-abyss-client` | `feat/roguelite-abyss-client` | **已提交** `bdc556e`，未推送 |
| 2 | 玩法改动（后端） | `lal-abyss-gameplay` | `feat/roguelite-abyss-gameplay` | **未提交**，基于 `dc9d84d`，改了约 33 个文件 |
| 3 | 玩法改动（前端） | `lal-abyss-gameplay-client` | `feat/roguelite-abyss-gameplay-client` | **未提交**，基于 `4907632`，工作区里叠着第 1 块的全部内容 |

第 2、3 块的说明见：
`C:\Users\Administrator\AppData\Local\Claude-Data\claude_pzs8sxrjxfjjc\side-session-notes\local_a880d700-d6c2-4011-8686-6b323fab3c03\abyss-gameplay-backend-20261116.md`
同一文件夹下的 `frontend-reply.md` 写了第 1 块改了哪些面板、函数，以及和第 3 块的分界。

各块改了什么：

- **第 1 块**：
  - 统一的金色四角选中标记。
  - 遗物卡片改为深色字，提高对比度。
  - 结算页显示新开放橙卡的头像和遗物卡片。
  - 阵容池画满 20 格，并汇总羁绊。
  - 出战至少 3 人即可开始。
  - 难度页显示起始卡组名。
- **第 2、3 块**：地图、选人、敌方随机、卡池排除、图鉴、副本页签入口；深渊遗物改用原生装备界面（第 7 格），删除了 `AbyssRelicBagPanel104` 和 `AbyssRelicDetailPanel104`。

## 步骤

1. **先看清楚再动手。** 在三个 worktree 里分别运行 `git status` 和 `git diff --stat`，并读上面两份说明。如果第 2、3 块的实际文件和说明对不上，先停下来问用户。

2. **提交第 2 块（后端）。** 在 `lal-abyss-gameplay` 里提交全部改动（包括新增的 `server/test_roguelite_abyss_gameplay.py` 和 `docs/roguelite-abyss-calibration-data/map-v2-20261116.json`）。提交信息写 `feat(abyss): ...` 加一段中文摘要。

3. **提交第 3 块（前端），并让它只包含它自己的改动。**
   - 这个工作区是在 `4907632` 上叠了第 1 块（树 `ba47bdd`），再加上它自己的改动。第 1 块提交 `bdc556e` 的树正好是 `ba47bdd`，内容完全相同。
   - 做法：先把当前工作区提交，然后把这个提交 rebase 到 `bdc556e` 上：
     ```bash
     git rebase --onto bdc556e 4907632 feat/roguelite-abyss-gameplay-client
     ```
     rebase 后，这个提交里只剩第 3 块自己的 diff。
   - 检查：`git diff bdc556e feat/roguelite-abyss-gameplay-client --stat` 不应包含第 1 块改过的内容。
   - 如果出现冲突，以第 3 块的版本为准：它删除了遗物列表/详情面板，也改了结算页的“去装备”按钮。

4. **【可选】羁绊规则（后端，需用户确认后再做）。**
   - 用户已决定：深渊回廊里，羁绊改为“阵容池中集齐全部成员即生效”，品质规则不变（全部同为紫卡或全部同为橙卡）。
   - 前端已经按这个规则显示，但后端还没改。
   - 改法：`server/roguelite_abyss.py` 的 `standard_team` 里有一行 `aids = [u['aid'] for u in result]`，把它换成本局阵容池全部英雄的 aid。客户端战斗只读快照里的 `bonds_104`，前端不用改。
   - 补测试：某个羁绊有成员不在出战队伍、但在阵容池里时，战斗快照里的 `bonds_104` 仍包含这个羁绊；紫橙混搭时不生效。
   - 用户确认要做的话，单独提交 `feat(abyss): 羁绊按阵容池集齐生效`，放在第 2 块之后。

5. **建整合分支。** 从最新的 `origin/main` 拉出 `feat/roguelite-abyss-gameplay-release`，依次合入：
   - `feat/roguelite-abyss-client`（第 1 块）
   - `feat/roguelite-abyss-gameplay`（第 2 块，以及第 4 步的可选提交）
   - `feat/roguelite-abyss-gameplay-client`（第 3 块）

   用 `--no-ff` 合并。不要 force push `main`，不要改写已推送的历史。

6. **验证。** 在整合分支的 worktree 里运行，把输出摘要写进 PR 正文：
   - **后端**：深渊相关测试（`server/test_roguelite_abyss*.py`）全部通过。其他测试如果失败，要用 `origin/main` 跑一遍对比，确认是原来就有的失败，并在 PR 里写明。
   - **前端同步可重复**：运行 `toolchain\python311\python.exe scripts\sync_abyss_client_104.py` 两次后，`git status` 干净。
   - **前端界面测试**：先把 `toolchain\node` 加进 PATH，再运行：
     - `scripts\test_abyss_ui_104.py`
     - `scripts\test_abyss_gameplay_ui_104.py`
   - **编译**：能做的话，用 `03-build-client.ps1` 或 `scripts\build_client.py` 做一次冷编译。做不了就在 PR 里写明“未做整包编译”。
   - 不要安装到手机，也不要动玩家存档。

7. **推送并开 PR。**
   - 推送 `feat/roguelite-abyss-client`、`feat/roguelite-abyss-gameplay`、`feat/roguelite-abyss-gameplay-client`、`feat/roguelite-abyss-gameplay-release`。
   - PR：`feat/roguelite-abyss-gameplay-release` → `main`，标题如 `深渊回廊：玩法改动与实测后界面打磨`。
   - 正文写：
     - 三块（或四块）改动各做了什么、对应的提交。
     - 验证结果。
     - 已知问题和未验证项。
   - 已知问题至少写这些：
     - 用户反馈旧版本“英雄装备栏整体加载错误”，原因一直没查到。第 3 块已经把第 7 格换成原生装备界面，需要真机确认问题是否消失。
     - 还没有真机验收。
     - 如果没做第 4 步：阵容池里显示“已生效”的羁绊，实际战斗中仍按出战队伍计算。
   - 开完 PR 后把链接交给用户。不要合并，也不要开启自动合并。

## 不要做

- 不要改前端界面的逻辑和文案（冲突解决除外）。
- 不要改 `main`，不要 force push，不要删除别的分支或 worktree。
- 不要碰 `private/` 下的签名密钥，不要提交 APK、SWF 等构建产物。
- 遇到上面没有覆盖的判断，先停下来问用户。
