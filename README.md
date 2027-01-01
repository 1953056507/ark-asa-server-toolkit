# ARK: Survival Ascended 服务器工具箱（Linux + Docker + Proton）

一套在 Linux 上用 Docker（Proton）跑《方舟：生存飞升》(ARK: Survival Ascended) 私服时用到的**配置面板 + 管理脚本 + 设置目录 + 部署/调优经验**。

最初是为了在一台 4 核 8GB 的小 VPS 上把 ASA 服务端搭起来、并让中文玩家能方便地改设置而写的。面板可以改 **300 项 INI 设置**（全中文、分 12 类、带搜索），保存后**自动完成**「停服存档 → 备份 → 写 INI → 同容器启动 → 等服务器重新广播」全过程。

> 非官方项目，与 Studio Wildcard / Epic 无关；请自行评估使用风险。

---

## 目录结构

| 路径 | 说明 |
|---|---|
| `panel/panel.py` | 面板后端（Python 3 标准库，无第三方依赖） |
| `panel/index.html` | 面板前端（单页，原生 JS） |
| `panel/catalog.json` | 300 项可改 INI 设置目录（键名、文件/节、类型、默认值、范围、分组、中文名/说明、高级标记） |
| `panel/config.example.json` | 面板配置示例（用户名/密码/secret/端口） |
| `panel/asa-panel.service` | systemd 服务单元 |
| `scripts/asa.sh` | 服务器管理：status / start / stop / restart / update / logs / tail / save / rcon / backup |
| `scripts/status.sh` | 一键状态检查（容器/健康/在线/fps/内存/存档/日志标记/cron/面板） |
| `scripts/install_panel_local.sh` | 在服务器本机安装/更新面板 |
| `scripts/ssh_run.py` | 用环境变量凭据远程执行 SSH 命令的小工具（需 `pip install paramiko`） |
| `tools/build_catalog.py` + `tools/xlabb_settings.json` + `tools/zh_map.json` | 生成 `catalog.json` 的工具与数据源（含中文翻译表） |
| `setup/bootstrap_host.sh` | 主机初始化：装 Docker、镜像加速、sysctl、swap、建目录 |
| `setup/docker-compose.example.yml` | docker-compose 示例（把密码/服务器名换成你自己的） |
| `setup/install_daily_restart_cron.sh` | 每天 05:30 自动重启（刷新 EOS 列表会话）的 cron 安装脚本 |
| `docs/USAGE.md` | 详细使用说明（进服、面板、命令、排障经验） |

---

## 面板功能

- 顶部状态：容器状态/健康、在线人数、fps、服务器名、地图、上次存档时间、每日 05:30 自动重启状态；应用进度条
- **300 个可改 INI 设置**（`GameUserSettings.ini [ServerSettings]` + `Game.ini [ShooterGameMode]`）
  - 12 个分组：通用 39 / 倍率 16 / 玩家 14 / 生物 50 / 繁殖 16 / 建筑 50 / 物品与掉落 25 / PvP 与 PvE 24 / 部落 11 / 世界 24 / 印痕与点数 3 / 服务器 28
  - 搜索（中文名/英文名/INI 键名/说明）、「显示高级项」（149 项高级）、「只看已改动」、改动高亮
  - 每项显示中文名 + 英文名 + INI 键名；悬停显示中文说明（附英文原文）
- **保存并应用**：自动完成
  1. `docker compose stop`（服务器优雅退出并保存，最多等 5 分钟）
  2. 备份 `GameUserSettings.ini` / `Game.ini` 到 `/opt/asa_panel/backups/<时间戳>/`
  3. 写入有变化的设置
  4. `docker compose start`（**同一个容器**，不会触发 SteamCMD 自更新）
  5. 轮询日志直到 `Server has completed startup and is now advertising for join` → 页面提示成功
  6. 实时显示进度与已用时间（实测约 5–6 分钟）；失败会自动尝试把服务器拉起来
- **💤 保存存档并关服**：RCON `SaveWorld` → 等日志出现 `World Save Complete` → `docker compose stop` → 暂停每天 05:30 的自动重启（避免服务器被自动拉起）；RCON 没响应时会直接优雅关服（游戏退出时仍会自动再存一次）
- **▶ 加载上次存档启动**：`docker compose start` 加载上次存档（`SavedArks` 里最新的 `*.ark`），轮询到 `advertising for join` 才算成功 → 恢复每天 05:30 自动重启；最多等 30 分钟（有模组时 CurseForge 校验可能失败重试）
- 其他按钮：立即存档、重启服务器（不改配置）、备份存档、重新读取、退出
- 登录：Cookie 会话（HMAC 签名，7 天）；单账号 `admin`，密码在 `config.json`
- 不含两类设置：① 49 项**命令行启动参数**（如 `-ServerPlatform`，需要改 docker-compose 的 `CUSTOM_SERVER_ARGS`）；② 被 compose 环境变量/启动脚本接管的项（`SessionName`、`ServerPassword`、`ServerAdminPassword`、`RCONEnabled`、`RCONPort`、`MaxPlayers`、MOTD）

---

## 快速开始

前提：Ubuntu 22.04/24.04 x86_64、Docker + `docker compose` v2、**至少 8GB 内存 + 60GB 磁盘**（官方建议 16GB 内存；4GB 会严重 swap、卡顿、EOS 列表容易掉线）。

```bash
git clone https://github.com/<你的账号>/ark-asa-server-toolkit.git
cd ark-asa-server-toolkit
sudo bash setup/bootstrap_host.sh            # 1. 装 docker / 镜像加速 / sysctl / swap / 目录

sudo cp setup/docker-compose.example.yml /opt/asa_server/docker-compose.yml
sudo nano /opt/asa_server/docker-compose.yml # 2. 改 SESSION_NAME / SERVER_PASSWORD / SERVER_ADMIN_PASSWORD
sudo chown -R 7777:7777 /opt/asa_server
cd /opt/asa_server && sudo docker compose up -d   # 3. 首次启动：拉镜像 + SteamCMD 下载约 15GB + 加载

cd ~/ark-asa-server-toolkit
sudo bash scripts/install_panel_local.sh     # 4. 安装面板到 /opt/asa_panel 并启动 systemd 服务
sudo nano /opt/asa_panel/config.json         #    ★ 立刻改 password，把 secret 换成 64 位随机 hex
sudo systemctl restart asa-panel

curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8088/   # 5. 200 即正常
```

浏览器打开 `http://<服务器IP>:8088/`，用 `config.json` 里的用户名/密码登录。

**安全提醒**：面板是明文 HTTP + 密码登录，以 root 运行（要调 docker）。建议用 Nginx/Caddy 反代加 HTTPS，或用防火墙只允许自己的 IP 访问 8088；务必修改默认密码和 `secret`，`config.json` 权限设 600。`config.json` 已被 `.gitignore` 排除，**不要提交**。

**客户端**：本服运行在 Linux/Proton，BattlEye 无法启用（示例 `BATTLEEYE=FALSE`），所以玩家 Steam 启动选项也要加 `-NoBattlEye`，否则连不上/提示密码错误。

---

## 服务器上的目录布局

```
/opt/asa_server/
├── docker-compose.yml
├── asa.sh
├── ServerFiles/arkserver/                 # 游戏服务端（SteamCMD 下载，~15GB）
├── Instance_asa/Saved/                    # 存档与配置：Config/WindowsServer/*.ini、SavedArks、Logs
└── Cluster/
/opt/asa_panel/
├── panel.py  index.html  catalog.json
├── config.json                            # 真实密码/secret（不要提交到版本库）
├── apply.log  backups/
```

`docker-compose.yml` 的 `environment` 控制：`SESSION_NAME`、`SERVER_PASSWORD`、`SERVER_ADMIN_PASSWORD`、`MAX_PLAYERS`、`MAP_NAME`、`ASA_PORT`、`RCON_PORT`、`UPDATE_SERVER` 等；修改后需 `docker compose up -d`（重建容器）才生效。`CUSTOM_SERVER_ARGS` 可追加启动参数（如 `-ServerPlatform=PC`）。300 项 INI 设置直接用面板改即可——运行中的服务器会在退出时回写 INI，所以必须先停服，面板保存时会自动处理。

---

## 经验与注意事项

### 内存
ASA 服务端非常吃内存（空载约 11–12GB 提交：7GB 物理内存 + 4–5GB swap；8GB 物理内存+8GB swap 能跑，1–2 人基本可用；16GB 才舒服）。内存不足 → 长时间 GC 卡顿（几秒到几十秒）→ 玩家卡、甚至 EOS 列表会话掉线。可用 `PlayerCharacterStaminaDrainMultiplier` 等面板项减压，但根治是加内存。

### SteamCMD 自更新很慢（重要）
镜像里的 `/opt/steamcmd` 是旧版。**每次重建容器**（`docker compose up -d` / `--force-recreate`）会把它还原成旧版，启动时触发约 47MB 的 SteamCMD 自更新；国内网络下它走 `client-download.steampowered.com`（Fastly 节点），可能只有 10–20KB/s，耗时 30–60 分钟甚至更久。经验：
- 平时用 `asa.sh restart`（=`docker compose restart`，同一容器）或 `start/stop`，SteamCMD 状态保留，启动很快（几分钟）；
- 改 compose 配置需要重建时，尽量在没人玩时做；
- 首次自更新完成后可 `docker commit asa_server my-asa:snapshot`，把 compose 的 `image:` 改为该快照镜像——这样以后重建不再触发自更新（本项目的部署就是这么做的，镜像为 `asa_server_custom:20261230` 之类的本地 tag）。

### EOS 列表掉线
ASA 使用 EOS 服务器列表；服务端长时间卡顿（内存不足/GC）或 EOS 自身抖动会让列表会话掉线，表现是“服务器关了/搜不到”。缓解：内存足量、减少卡顿；`setup/install_daily_restart_cron.sh` 每天 05:30 自动重启刷新；客户端在「非官方」列表勾选 **Show Password Protected** 和 **Show Player Servers** 后搜服务器名；实在搜不到就用控制台 `open <服务器IP>:7777?<玩家密码>` 直连（直连不依赖列表）。服务器刚重启后要等它完成加载才有列表（小机器约 5–10 分钟）。

### 管理 / RCON / 管理员命令
- RCON 端口 27020/TCP，密码 = 管理员密码（`SERVER_ADMIN_PASSWORD`）；`asa.sh rcon "ListPlayers"`。
- 游戏内 `~` 打开控制台：`enablecheats <管理员密码>` 开，`disablecheats <管理员密码>` 或重连关闭。如果服务器的「管理员命令登录」被关了，`enablecheats` 不会生效。
- 常用作弊：`cheat InfiniteStats`（无限属性，仅自己）、`cheat KillAOE Wild 2000`（秒杀周围野生龙）、`cheat GiveWeaponSet 3 999`（品质 999 武器）、`cheat AddEquipmentDurability 99999`（补满手持/护甲耐久，原版没有“永不掉耐久”开关）。

### 存档与更新
- 自动存档 `AutoSavePeriodMinutes=15`；`asa.sh save` 手动 RCON 存档；`asa.sh backup` 打包 `SavedArks`+`Config` 到 `/opt/asa_server/backups/`（保留最近 7 份）。
- `UPDATE_SERVER=TRUE` 时容器每天检查 Steam 新版本，有更新会提前（`RESTART_NOTICE_MINUTES`）在游戏内倒计时，存档后自动更新重启。
- `asa.sh update` = `docker compose up -d --force-recreate` 重建容器并强制做一次更新检查。

---

## 数据来源与致谢

- 设置清单数据：**[x-labb/ARK-Settings](https://github.com/x-labb/ARK-Settings)** 的 ASA settings 清单（约 350 项，来源 [ark.wiki.gg Server configuration](https://ark.wiki.gg/wiki/Server_configuration)）。本项目做了过滤（去掉 49 项命令行与 7 项被启动脚本接管的项）、去重、补缺键、中文名/说明翻译（`tools/zh_map.json`，300 项）。
- Docker 镜像：**[acekorneya/asa_server](https://hub.docker.com/r/acekorneya/asa_server)**（POK ASA Server，内置 GE-Proton 运行 Windows 版服务端）。
- ARK: Survival Ascended © Studio Wildcard。

## License

MIT（见 [LICENSE](LICENSE)）。第三方数据/镜像版权归各自作者；如无特别说明，仓库内原创代码与文档为 MIT。
