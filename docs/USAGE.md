# 方舟：生存飞升（ARK: Survival Ascended）专用服务器 — 使用说明

服务器 IP：`<服务器IP>`（SSH 用户名 root）

## 〇、信息卡（速查）

| 项目 | 值 |
|---|---|
| 服务器名称 | `<服务器名称>` |
| 直连地址 | `<服务器IP>:7777`（UDP） |
| 玩家密码 | `<玩家密码>` |
| 管理员密码（= RCON 密码） | `<管理员密码>` |
| 地图 / 模式 / 上限 | The Island（孤岛） / PvE / 20 人 / 官方 1x 倍率 |
| 客户端必须设置 | Steam 启动选项 `-NoBattlEye` |
| 网页配置面板 | `http://<服务器IP>:8088/`（账号 `admin` / 密码 `<面板密码>`） |

## 一、服务器信息

| 项目 | 内容 |
|---|---|
| 服务器名称（列表显示） | `<服务器名称>` |
| 地图 | The Island（孤岛） |
| 模式 | PvE（`ServerPVE=True`），官方默认 1x 倍率 |
| 最大人数 | 20 |
| 加入密码（玩家密码） | `<玩家密码>` |
| 管理员密码 / RCON 密码 | `<管理员密码>` |
| 游戏端口 | UDP 7777（直连；7778 已映射但 ASA 只用 7777） |
| RCON | TCP 27020 |
| 存档目录 | `/opt/asa_server/Instance_asa/Saved/` |
| 配置文件 | `/opt/asa_server/Instance_asa/Saved/Config/WindowsServer/GameUserSettings.ini`、`Game.ini` |
| 容器配置 | `/opt/asa_server/docker-compose.yml` |
| 管理脚本 | `/opt/asa_server/asa.sh` |
| 机器配置（2026-12-30 升级后） | 4 核 Xeon 8269CY / 8GB 内存 / 60GB 磁盘（剩约 25GB） |

## 二、如何进服

> ⚠️ 先做这一步：本服运行在 Linux（Proton）上，**BattlEye 无法启用，服务端以 `-NoBattlEye` 运行**。客户端也必须关闭 BattlEye，否则会连不上/提示密码错误。
> 设置方法：Steam 库 → 右键 `ARK: Survival Ascended` → 属性 → 通用 → 启动选项，填入 `-NoBattlEye` → 关闭后**重启游戏**。

**方式 A：服务器列表（推荐）**

1. 启动游戏 →「加入游戏 / Join ARK」→ 切到 **Unofficial（非官方）** 列表，搜索服务器名 `<服务器名称>`。
2. 勾选下方的「显示受密码保护的服务器（Show Password Protected）」和「显示玩家服务器（Show Player Servers）」筛选。
3. 选中服务器点加入，在弹窗里输入玩家密码 `<玩家密码>`（区分大小写）。

**方式 B：控制台直连（必须带密码）**

在游戏内按 `~` 打开控制台，输入（`?` 后面直接跟密码，**没有空格**）：

```
open <服务器IP>:7777?<玩家密码>
```

如果上面的写法仍提示密码错误，可以依次试：

```
open <服务器IP>:7777?Password=<玩家密码>
open <服务器IP>:7777 <玩家密码>
```

> 注意：玩家密码是 `<玩家密码>`（**不是**管理员密码 `<管理员密码>`）。

**管理员权限**：进服后按 `~`，输入 `enablecheats <管理员密码>`。

> 服务器重启后需要加载地图：内存升级后一般几分钟；如果正好赶上 SteamCMD 自更新或游戏更新，可能要更久，请耐心等待。
> 若搜不到服务器：确认客户端已更新到与服务器相同版本；等几分钟再刷新列表；或直接用方式 B 直连。

## 三、服务器在列表里搜不到 / 不显示怎么办

**2026-12-30 的情况说明**：那天服务端其实一直正常运行（容器 18 小时无重启、空载 30fps、每 15 分钟自动存档正常），服务器并没有“关”，而是 ASA 的 **EOS 服务器列表会话掉了**（Epic Online Services 的服务器浏览器不再展示它），所以搜不到。

- 原因：当时只有 4GB 内存，服务端长期跑在 swap 上，日志里出现多次 5–33 秒甚至一次 **57 秒**的卡顿（GC 停顿）。服务端卡住时，EOS 会话的刷新/心跳会超时，列表就会把服务器摘掉（ASA 的 EOS 列表本身也偶尔会掉会话）。
- 修复：内存升级到 8GB 并重新调优后，长时间卡死风险大幅下降；另外已加 **每天 05:30（北京时间）自动重启** 刷新 EOS 列表会话。
- 客户端侧：确认勾选了「Show Password Protected」「Show Player Servers」，重新搜索或点刷新；把服务器加收藏；实在搜不到就用控制台直连（直连不依赖列表）。
- 如果直连能进但列表没有：服务器是好的，只是列表会话/缓存问题，稍等刷新或告诉我重启即可。

## 四、日常管理命令（SSH 到服务器后执行）

```bash
/opt/asa_server/asa.sh status     # 查看容器状态、健康状态、内存、最新 fps
/opt/asa_server/asa.sh tail 100   # 查看最近 100 行日志（logs 为实时跟踪）
/opt/asa_server/asa.sh stop       # 停服（会先存档，最多等 300 秒）
/opt/asa_server/asa.sh start      # 开服
/opt/asa_server/asa.sh restart    # 重启（会触发一次更新检查）
/opt/asa_server/asa.sh update     # 重建容器并强制做一次更新检查
/opt/asa_server/asa.sh save       # 立即存档（通过 RCON）
/opt/asa_server/asa.sh rcon ListPlayers        # RCON 命令
/opt/asa_server/asa.sh rcon "Broadcast 大家好"   # 全服聊天
/opt/asa_server/asa.sh backup     # 备份存档与配置到 /opt/asa_server/backups/（保留最近 7 份）
```

其他常用命令：

```bash
cd /opt/asa_server && docker compose ps      # 容器状态
docker logs -f --tail 100 asa_server         # 实时日志
ls -lh /opt/asa_server/backups/              # 备份列表
crontab -l                                   # 查看定时任务（每日 05:30 自动重启）
```

## 五、修改游戏设置

1. 先停服：`/opt/asa_server/asa.sh stop`
2. 编辑 `/opt/asa_server/Instance_asa/Saved/Config/WindowsServer/GameUserSettings.ini`
   - 改成 PvP：把 `ServerPVE=True` 改为 `ServerPVE=False`
   - 经验/驯养/采集倍率：`XPMultiplier`、`TamingSpeedMultiplier`、`HarvestAmountMultiplier`
   - 其他 `[ServerSettings]` 下的设置项按需修改
3. 编辑 `/opt/asa_server/Instance_asa/Saved/Config/WindowsServer/Game.ini` 可调繁殖、加点等高级参数。
4. 开服：`/opt/asa_server/asa.sh start`
5. 注意：服务器运行时会回写 INI，所以必须在停服状态下修改。

如需修改服务器名称、玩家密码、管理员密码、人数上限、地图等，编辑 `/opt/asa_server/docker-compose.yml` 中 `environment` 部分后执行 `docker compose -f /opt/asa_server/docker-compose.yml up -d` 让配置生效。

## 六、性能、配置与优化（2026-12-30 升级 8GB 后）

- 现在的配置：**4 核 CPU、8GB 物理内存（原 3.8GB）、60GB 磁盘**。
- 已按 8GB 重新调优：
  - 容器内存上限 `mem_limit: 7g`（留约 0.8GB 给系统）；
  - 删掉多余的第二个 8GB swap 文件，只保留 1 个 8GB `/swapfile` 作安全垫，`vm.swappiness=60`；
  - `CPU_OPTIMIZATION=FALSE`（恢复 Proton 默认 esync/fsync 性能）；
  - `MAX_PLAYERS=20`。
- 预期：1–2 人同玩应该稳定在接近 30fps，显示延迟回到 30–50ms 左右，不再有之前几百毫秒的跳变；自动存档约 2 秒完成。
- 8GB 是“两个人能舒服玩”的水平；官方建议 16GB。以后要 4 人以上或长期大基地，仍建议再升到 16GB（届时可把 `mem_limit` 调到 14g 或去掉）。

## 七、自动更新与重启策略

- 自动更新 `UPDATE_SERVER=TRUE`：每天检查一次 Steam 新版本；发现更新会提前 15 分钟游戏内倒计时，存档校验后自动下载更新并重启。
- 每天 **05:30（北京时间）自动重启** 一次（cron：`30 21 * * * UTC`），用于刷新 EOS 列表会话；重启期间约几分钟不可用。不需要可执行 `crontab -e` 删除该行。
- 容器 `restart: unless-stopped`，Docker 开机自启；机器重启后会自动拉起服务端。

## 八、网页配置面板（2026-12-30 更新：300 项全量）

打开 **http://<服务器IP>:8088/** ，用 `admin` / `<面板密码>` 登录（登录 7 天内免密）。密码可在 `/opt/asa_panel/config.json` 改 `password` 后 `systemctl restart asa-panel`。

页面功能：
- 顶部状态条：容器状态/健康、在线人数、fps、服务器名、地图；应用进度条
- **300 个可改 INI 设置**（GameUserSettings.ini [ServerSettings] + Game.ini [ShooterGameMode]），12 个分类标签：通用 39 / 倍率 16 / 玩家 14 / 生物 50 / 繁殖 16 / 建筑 50 / 物品与掉落 25 / PvP 与 PvE 24 / 部落 11 / 世界 24 / 印痕与点数 3 / 服务器 28
  - 支持搜索（中文名/英文名/INI 键名/说明）、「显示高级项」开关（149 项高级）、「只看已改动」、改动高亮
  - 每项显示中文名 + 英文名 + 真实 INI 键名；鼠标悬停看中文说明（附英文原文）——300 项名称与说明已全部中文化
- 不含两类：① 49 项命令行启动参数（-ServerPlatform 等，要改 docker-compose）；② 被 compose 环境变量/启动脚本接管的项（SessionName、ServerPassword、ServerAdminPassword、RCONEnabled、RCONPort、MaxPlayers、MOTD），这些不在面板里（改了会被覆盖）

保存流程（点「💾 保存并应用」后自动执行，约 5–6 分钟不可用）：
1. `docker compose stop`（RCON SaveWorld + DoExit，双重存档校验，最多等 5 分钟）
2. 备份当前两个 INI 到 `/opt/asa_panel/backups/<时间戳>/`
3. 写入有变化的项
4. `docker compose start` —— **同一容器重启，不会触发 SteamCMD 自更新**
5. 轮询日志直到 `Server has completed startup and is now advertising for join` → 页面提示成功
6. 页面实时显示当前步骤与已用时间；失败会自动尝试把服务器拉起来

其他按钮：立即存档、重启服务器（不改配置）、备份存档、退出、重新读取。

面板文件：`/opt/asa_panel/panel.py`（后端）、`index.html`（前端）、`catalog.json`（300 项设置目录，来自 x-labb/ARK-Settings 的 ASA 清单 + 手工补齐）、`config.json`（账号/密码/端口）、`apply.log`（日志）；systemd 服务 `asa-panel`（开机自启）。

当前已应用的参数（2026-12-30）：
- 第一批 22:54 保存（23:00:46 生效）——前两张截图 45 项：昼夜 0.5/0.5/1、腐坏 0、物品分解 0、尸体分解 1、资源禁刷半径 0.38/0.74、采集耐久 2、资源重生 0.7、作物生长/枯萎 1/1、排泄 1、交配 0.5、产蛋 0.7、孵化 7、幼崽成长 10、宝宝食物消耗 1、留痕间隔 0.25、留痕持续/降低/属性 1/1/1、禁用留痕增益 关、允许他人留痕 关、重置野生 关；允许洞穴建筑 开、允许洞穴飞行 开、禁用建筑自动损毁 开、禁用恐龙自动清除 关、飞行宠抓物 开、无疾病 开、非永久疾病 关、禁用调整伽马 关、禁用部落联盟 关、部落宣战/取消宣战 开、使用计时器 关、使用系统时间 关、时间覆盖 关、覆盖时间 0
- 第二批 23:35 / 23:43 保存（23:41:31 / 23:47:56 生效）——第三张截图：允许加移速点数 开（bAllowSpeedLeveling=True，Game.ini）、允许飞行生物加移速 开（bAllowFlyerSpeedLeveling=True，Game.ini）、最高难度 开（MaxDifficulty=True，Game.ini [ShooterGameMode]）、难度等级 1（DifficultyOffset=1，GameUserSettings.ini）；允许多次重置技能点 原本就是开（bAllowUnlimitedRespecs=True）；PVE模式 开、困难模式 关、经验/驯养/收集 1（本来就是 1）

> 注意：`MaxDifficulty` 的生效位置是 `Game.ini` 的 `[ShooterGameMode]`（wiki：True 时难度固定 5.0≈野生最高 150 级，忽略难度等级）；`DifficultyOffset`、`OverrideOfficialDifficulty` 在 GameUserSettings.ini。

## 九、本次部署概要

- 系统：Ubuntu 22.04，内核 5.15，Docker 29.1.3 + Compose 2.40.3
- 镜像：`acekorneya/asa_server:2_1_latest`（内置 GE-Proton10-34 运行 Windows 版 ASA 服务端）
- 服务端版本：build 27643206（ARK 104.13）
- 系统调优：`vm.max_map_count=262144`、`vm.swappiness=60`、8GB swap（`/swapfile`）、Docker 镜像加速
- 2026-12-30：机器升级到 8GB 内存后重新调优（mem_limit 7g、CPU_OPTIMIZATION 关、MAX_PLAYERS 20、删掉 /swapfile2），并新增每日 05:30 自动重启
