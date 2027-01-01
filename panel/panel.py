#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ASA (ARK: Survival Ascended) 服务器配置面板后端 v2
- 仅用 Python 标准库；设置目录来自 catalog.json（300 项 INI 设置）
- 保存时自动：停服(存档) -> 备份 -> 写 INI -> 启动(同一容器) -> 等 advertising -> 完成
"""
import datetime
import hashlib
import hmac
import json
import math
import os
import re
import shutil
import subprocess
import threading
import time
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

BASE = "/opt/asa_panel"
SERVER_DIR = "/opt/asa_server"
GUS = os.path.join(SERVER_DIR, "Instance_asa/Saved/Config/WindowsServer/GameUserSettings.ini")
GINI = os.path.join(SERVER_DIR, "Instance_asa/Saved/Config/WindowsServer/Game.ini")
COMPOSE = os.path.join(SERVER_DIR, "docker-compose.yml")
GAME_LOG = os.path.join(SERVER_DIR, "Instance_asa/Saved/Logs/ShooterGame.log")
CONFIG_PATH = os.path.join(BASE, "config.json")
CATALOG_PATH = os.path.join(BASE, "catalog.json")
APPLY_LOG = os.path.join(BASE, "apply.log")
BACKUP_DIR = os.path.join(BASE, "backups")

SECTION_GUS = "ServerSettings"
SECTION_GAME = "/Script/ShooterGame.ShooterGameMode"

_cat = json.load(open(CATALOG_PATH, "r", encoding="utf-8"))
GROUPS = _cat["groups"]
GROUP_COUNTS = _cat.get("group_counts", {})
SETTINGS = _cat["settings"]
for _s in SETTINGS:
    if not _s.get("keys"):
        _s["keys"] = [_s["key"]]
    if _s.get("file") == "game":
        _s["section"] = SECTION_GAME
    elif not _s.get("section"):
        _s["section"] = SECTION_GUS
    _s.setdefault("default", False if _s.get("type") == "bool" else ("" if _s.get("type") in ("str", "enum") else 0))
SETTING_BY_ID = {s["id"]: s for s in SETTINGS}


def log(msg):
    line = "[%s] %s" % (cst_now(), msg)
    try:
        with open(APPLY_LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def cst_now():
    return (datetime.datetime.utcnow() + datetime.timedelta(hours=8)).strftime("%Y-%m-%d %H:%M:%S")


# ----------------------------------------------------------------------------
# INI 读写
# ----------------------------------------------------------------------------
def read_text(path):
    with open(path, "r", encoding="utf-8-sig", errors="replace", newline="") as f:
        return f.read()


def write_text(path, content):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        f.write(content)
    os.replace(tmp, path)


def _section_bounds(lines, section):
    target = section.strip().lower()
    start = None
    for i, line in enumerate(lines):
        st = line.strip()
        if st.startswith("[") and st.endswith("]"):
            if start is not None:
                return start, i
            if st[1:-1].strip().lower() == target:
                start = i
    if start is not None:
        return start, len(lines)
    return None


def _find_key(lines, start, end, key):
    pat = re.compile(r"^\s*" + re.escape(key) + r"\s*=", re.IGNORECASE)
    for i in range(start + 1, end):
        if pat.match(lines[i]):
            return i
    return None


def ini_set(path, section, key, value):
    content = read_text(path)
    eol = "\r\n" if "\r\n" in content else "\n"
    lines = content.splitlines(keepends=True)
    newline = "%s=%s%s" % (key, value, eol)
    b = _section_bounds(lines, section)
    if b is None:
        if lines and not lines[-1].endswith(("\n", "\r")):
            lines[-1] += eol
        lines.append("[%s]%s" % (section, eol))
        lines.append(newline)
        write_text(path, "".join(lines))
        return
    start, end = b
    idx = _find_key(lines, start, end, key)
    if idx is not None:
        lines[idx] = newline
    else:
        ins = end
        if ins > 0 and not lines[ins - 1].endswith(("\n", "\r")):
            lines[ins - 1] += eol
        lines.insert(ins, newline)
    write_text(path, "".join(lines))


def parse_bool(v):
    return str(v).strip().lower() in ("true", "1", "yes", "on", "开")


def fmt_num(v):
    f = float(v)
    if f == int(f):
        return str(int(f))
    return ("%.6f" % f).rstrip("0").rstrip(".")


def load_all_values():
    """一次读取两个 INI，返回 {(file, section_lower, key_lower): raw}"""
    out = {}
    for fname, path in (("gus", GUS), ("game", GINI)):
        try:
            lines = read_text(path).splitlines(keepends=True)
        except Exception:
            continue
        cur = None
        for line in lines:
            st = line.strip()
            if st.startswith("[") and st.endswith("]"):
                cur = st[1:-1].strip().lower()
            elif cur is not None and "=" in line:
                k, v = line.split("=", 1)
                key = k.strip().lower()
                if key:
                    out[(fname, cur, key)] = v.strip()
    return out


def parse_by_type(s, raw):
    if raw is None:
        return s.get("default", False if s.get("type") == "bool" else ("" if s.get("type") in ("str", "enum") else 0))
    if s.get("type") == "bool":
        return parse_bool(raw)
    if s.get("type") == "num":
        try:
            return float(raw)
        except Exception:
            return s.get("default", 0)
    return raw


def current_values(vals_map=None):
    vals = vals_map if vals_map is not None else load_all_values()
    out = {}
    for s in SETTINGS:
        raw = None
        sec = s["section"].lower()
        for key in s["keys"]:
            raw = vals.get((s["file"], sec, key.lower()))
            if raw is not None:
                break
        out[s["id"]] = parse_by_type(s, raw)
    return out


def validate_values(values):
    out = {}
    for sid, v in (values or {}).items():
        s = SETTING_BY_ID.get(sid)
        if not s:
            continue
        t = s.get("type")
        if t == "bool":
            if isinstance(v, bool):
                out[sid] = v
            else:
                sv = str(v).strip().lower()
                if sv in ("true", "1", "开", "on", "yes"):
                    out[sid] = True
                elif sv in ("false", "0", "关", "off", "no"):
                    out[sid] = False
                else:
                    raise ValueError("%s 需要 开/关" % s["label"])
        elif t == "num":
            try:
                f = float(v)
            except Exception:
                raise ValueError("%s 需要数字" % s["label"])
            if not math.isfinite(f):
                raise ValueError("%s 需要有效数字" % s["label"])
            mn, mx = s.get("min", 0), s.get("max", 1000)
            if f < mn or f > mx:
                raise ValueError("%s 超出范围（%s ~ %s）" % (s["label"], mn, mx))
            out[sid] = f
        elif t == "enum":
            sv = str(v)
            opts = [str(o.get("value")) for o in s.get("options", [])]
            if opts and sv not in opts:
                raise ValueError("%s 的选项无效" % s["label"])
            out[sid] = sv
        else:  # str
            sv = "" if v is None else str(v)
            if len(sv) > 2000:
                raise ValueError("%s 太长（最多 2000 字符）" % s["label"])
            if "\n" in sv or "\r" in sv:
                raise ValueError("%s 不能包含换行" % s["label"])
            out[sid] = sv
    return out


def values_equal(a, b):
    if isinstance(a, bool) or isinstance(b, bool):
        return bool(a) == bool(b)
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(float(a) - float(b)) < 1e-9
    return str(a) == str(b)


def diff_values(current, wanted, vals_map):
    out = {}
    for k, v in wanted.items():
        s = SETTING_BY_ID.get(k)
        if not s:
            continue
        sec = s["section"].lower()
        present = any((s["file"], sec, kk.lower()) in vals_map for kk in s["keys"])
        if not present or not values_equal(current.get(k), v):
            out[k] = v
    return out


def apply_changes(changes):
    for sid, v in changes.items():
        s = SETTING_BY_ID.get(sid)
        if not s:
            continue
        path = GUS if s["file"] == "gus" else GINI
        for key in s["keys"]:
            t = s.get("type")
            if t == "bool":
                ini_set(path, s["section"], key, "True" if v else "False")
            elif t == "num":
                ini_set(path, s["section"], key, fmt_num(v))
            else:
                ini_set(path, s["section"], key, str(v))
        log("set %s (%s) = %s" % (sid, ",".join(s["keys"]), v))


def run_cmd(args, timeout=60):
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except subprocess.TimeoutExpired as e:
        return 124, "timeout after %ss: %s" % (timeout, e)
    except Exception as e:
        return 1, "%s: %s" % (type(e).__name__, e)


def compose(*args, timeout=60):
    return run_cmd(["docker", "compose", "-f", COMPOSE] + list(args), timeout=timeout)


def utc_iso(ts=None):
    d = datetime.datetime.utcfromtimestamp(ts if ts else time.time())
    return d.strftime("%Y-%m-%dT%H:%M:%SZ")


# ----------------------------------------------------------------------------
# 任务状态
# ----------------------------------------------------------------------------
JOB = {"running": False, "step": "", "kind": "", "message": "空闲", "started_at": None, "finished_at": None, "ok": None}
JOB_STATE_LOCK = threading.Lock()


def set_job(**kw):
    with JOB_STATE_LOCK:
        JOB.update(kw)


def job_snapshot():
    with JOB_STATE_LOCK:
        return dict(JOB)


def apply_job(changes, note=""):
    try:
        started = time.time()
        set_job(running=True, step="stop", kind="apply", ok=None, finished_at=None, started_at=started,
                message="正在停止服务器并保存存档（最长约 5 分钟）…")
        log("apply start %d changes" % len(changes))
        rc, out = compose("stop", timeout=420)
        log("compose stop rc=%s %s" % (rc, out[-200:].replace("\n", " ")))
        if rc != 0:
            raise RuntimeError("停服失败（rc=%s）：%s" % (rc, out[-300:]))

        set_job(step="write", message="服务器已停止，正在备份并写入新配置…")
        stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        bk = os.path.join(BACKUP_DIR, stamp)
        os.makedirs(bk, exist_ok=True)
        shutil.copy2(GUS, os.path.join(bk, "GameUserSettings.ini"))
        shutil.copy2(GINI, os.path.join(bk, "Game.ini"))
        if changes:
            apply_changes(changes)

        t0 = time.time()
        since = utc_iso(t0 - 5)
        set_job(step="start", message="配置已写入，正在启动服务器（约 4–8 分钟）…")
        rc, out = compose("start", timeout=180)
        log("compose start rc=%s %s" % (rc, out[-200:].replace("\n", " ")))
        if rc != 0:
            raise RuntimeError("启动失败（rc=%s）：%s" % (rc, out[-300:]))

        ready = False
        last_note = 0
        while time.time() - t0 < 1200:
            time.sleep(5)
            rc, out = run_cmd(["docker", "logs", "--since", since, "asa_server"], timeout=60)
            if "is now advertising for join. (" in out:
                ready = True
                break
            el = int(time.time() - t0)
            if el - last_note >= 20:
                last_note = el
                set_job(message="服务器启动中… 已等待 %d 秒（加载地图）" % el)
        if not ready:
            raise RuntimeError("等待服务器就绪超时（20 分钟）")
        set_job(running=False, step="done", ok=True, finished_at=time.time(),
                message="✅ 应用成功：服务器已重新启动并开始广播（可进服）")
        log("apply done ok in %.0fs" % (time.time() - started))
    except Exception as e:
        log("apply error: %s" % e)
        try:
            compose("start", timeout=180)
        except Exception:
            pass
        set_job(running=False, step="error", ok=False, finished_at=time.time(),
                message="❌ 失败：%s" % e)


# ----------------------------------------------------------------------------
# 运行状态
# ----------------------------------------------------------------------------
def read_compose_env(key):
    try:
        for line in read_text(COMPOSE).splitlines():
            m = re.match(r"^\s*-\s*" + re.escape(key) + r"=(.*)$", line.strip())
            if m:
                return m.group(1).strip()
    except Exception:
        pass
    return ""


def server_state():
    st = {"container": "unknown", "health": "", "players": 0, "player_list": [],
          "fps": None, "name": read_compose_env("SESSION_NAME"), "map": read_compose_env("MAP_NAME"),
          "save": {}}
    rc, out = run_cmd(["docker", "inspect", "-f", "{{.State.Status}}|{{if .State.Health}}{{.State.Health.Status}}{{end}}", "asa_server"], timeout=10)
    if rc == 0 and out.strip():
        parts = out.strip().split("|")
        st["container"] = parts[0]
        st["health"] = parts[1] if len(parts) > 1 else ""
    if st["container"] == "running" and not job_snapshot().get("running"):
        admin_pw = read_compose_env("SERVER_ADMIN_PASSWORD")
        rc, out = run_cmd(["docker", "exec", "asa_server", "/usr/local/bin/rcon-cli", "-a", "127.0.0.1:27020", "-p", admin_pw, "ListPlayers"], timeout=15)
        if rc == 0:
            names = []
            for line in out.splitlines():
                m = re.match(r"^\s*\d+\.\s*(.+?)\s*$", line)
                if m:
                    names.append(m.group(1))
            st["players"] = len(names)
            st["player_list"] = names
    try:
        content = read_text(GAME_LOG)
        fps = re.findall(r"ServerPerf: fps=([0-9.]+)", content)
        if fps:
            st["fps"] = float(fps[-1])
    except Exception:
        pass
    st["save"] = save_info()
    return st


# ----------------------------------------------------------------------------
# 存档并关服 / 加载上次存档启动
# ----------------------------------------------------------------------------
DAILY_CRON_CMD = "30 21 * * * /opt/asa_server/asa.sh restart >> /var/log/asa_daily_restart.log 2>&1"
SAVED_ARKS_DIR = os.path.join(SERVER_DIR, "Instance_asa/Saved/SavedArks")


def container_status():
    rc, out = run_cmd(["docker", "inspect", "-f", "{{.State.Status}}", "asa_server"], timeout=10)
    return out.strip() if rc == 0 else ""


def daily_cron_state():
    """每日 05:30 自动重启：enabled / disabled / missing"""
    rc, out = run_cmd(["crontab", "-l"], timeout=15)
    if rc != 0:
        return "missing"
    for line in out.splitlines():
        if "asa.sh restart" in line:
            return "disabled" if line.lstrip().startswith("#") else "enabled"
    return "missing"


def set_daily_cron(enabled):
    """启用/暂停每天 05:30 的自动重启（按 asa.sh restart 那一行识别并写成规范形式）。"""
    rc, out = run_cmd(["crontab", "-l"], timeout=15)
    if rc != 0:
        return False, "crontab -l 失败：%s" % out.strip()[-200:]
    new, found = [], False
    for line in out.splitlines():
        if "asa.sh restart" in line:
            found = True
            new.append(DAILY_CRON_CMD if enabled else ("# " + DAILY_CRON_CMD))
        else:
            new.append(line)
    if not found:
        new.append("# daily ASA restart to refresh EOS listing (05:30 Asia/Shanghai = 21:30 UTC)")
        new.append(DAILY_CRON_CMD if enabled else ("# " + DAILY_CRON_CMD))
    tmp = "/tmp/.asa_panel_crontab"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            f.write("\n".join(new) + "\n")
    except Exception as e:
        return False, "写临时文件失败：%s" % e
    rc, out = run_cmd(["crontab", tmp], timeout=15)
    return rc == 0, (out or "").strip()[-200:]


def save_info():
    """最近一次世界存档（SavedArks 下最新的 *.ark）和每日自动重启状态。"""
    info = {"file": "", "mtime": "", "ts": 0, "size": 0, "cron": daily_cron_state()}
    best = None
    try:
        for dirpath, _dirs, files in os.walk(SAVED_ARKS_DIR):
            for fn in files:
                if not fn.lower().endswith(".ark"):
                    continue
                p = os.path.join(dirpath, fn)
                try:
                    st = os.stat(p)
                except OSError:
                    continue
                if best is None or st.st_mtime > best[0]:
                    best = (st.st_mtime, fn, st.st_size)
    except Exception:
        pass
    if best:
        info["ts"] = int(best[0])
        info["file"] = best[1]
        info["size"] = best[2]
        info["mtime"] = (datetime.datetime.utcfromtimestamp(best[0] + 8 * 3600)).strftime("%Y-%m-%d %H:%M:%S")
    return info


def save_stop_job():
    """RCON 存档 -> 等 World Save Complete -> docker compose stop -> 暂停每日自动重启"""
    try:
        started = time.time()
        set_job(running=True, step="save", kind="save_stop", ok=None, finished_at=None, started_at=started,
                message="正在保存存档（RCON SaveWorld）…")
        log("save_stop begin")
        if container_status() != "running":
            set_daily_cron(False)
            set_job(running=False, step="done", ok=True, finished_at=time.time(),
                    message="服务器本来就没有在运行（每日自动重启已处于暂停状态）")
            log("save_stop: server not running, skip")
            return

        admin_pw = read_compose_env("SERVER_ADMIN_PASSWORD")
        try:
            before = read_text(GAME_LOG).count("World Save Complete")
        except Exception:
            before = 0
        rc, out = run_cmd(["docker", "exec", "asa_server", "/usr/local/bin/rcon-cli", "-a", "127.0.0.1:27020",
                           "-p", admin_pw, "SaveWorld"], timeout=120)
        log("save_stop saveworld rc=%s %s" % (rc, out.strip()[-150:].replace("\n", " ")))
        rcon_ok = rc == 0
        saved = False
        if rcon_ok:
            for _ in range(45):
                time.sleep(2)
                try:
                    if read_text(GAME_LOG).count("World Save Complete") > before:
                        saved = True
                        break
                except Exception:
                    pass

        set_job(step="stop", message="正在关闭服务器…（停服时游戏会再自动保存一次）")
        rc, out = compose("stop", timeout=420)
        log("save_stop compose stop rc=%s %s" % (rc, out[-200:].replace("\n", " ")))
        if rc != 0:
            raise RuntimeError("停服失败（rc=%s）：%s" % (rc, out[-300:]))

        okc, msgc = set_daily_cron(False)
        log("save_stop cron disable ok=%s %s" % (okc, msgc))
        info = save_info()
        if saved:
            msg = "✅ 已保存存档并关闭服务器（存档时间 %s）；每日 05:30 自动重启已暂停" % (info.get("mtime") or "")
        elif rcon_ok:
            msg = "⚠️ 已关闭服务器，但 90 秒内没等到 World Save Complete 日志（停服时游戏已再自动保存）；每日自动重启已暂停"
        else:
            msg = "⚠️ RCON 存档命令没成功，已直接关服（停服时游戏会自动保存）；每日自动重启已暂停"
        if not okc:
            msg += "（注意：修改 crontab 失败，请手动确认：%s）" % msgc
        set_job(running=False, step="done", ok=True, finished_at=time.time(), message=msg)
        log("save_stop done in %.0fs" % (time.time() - started))
    except Exception as e:
        log("save_stop error: %s" % e)
        set_job(running=False, step="error", ok=False, finished_at=time.time(),
                message="❌ 保存并关服失败：%s" % e)


def start_job():
    """加载上次存档启动（docker compose start），等服务器开始广播；成功后恢复每日自动重启"""
    try:
        started = time.time()
        if container_status() == "running":
            set_job(running=False, step="done", kind="start", ok=True, finished_at=time.time(),
                    message="服务器已经在运行，无需重复启动")
            return
        set_job(running=True, step="start", kind="start", ok=None, finished_at=None, started_at=started,
                message="正在启动服务器并加载上次存档（约 4–8 分钟）…")
        log("start begin")
        t0 = time.time()
        since = utc_iso(t0 - 5)
        rc, out = compose("start", timeout=180)
        log("start compose start rc=%s %s" % (rc, out[-200:].replace("\n", " ")))
        if rc != 0:
            raise RuntimeError("启动失败（rc=%s）：%s" % (rc, out[-300:]))

        ready = False
        last_note = 0
        while time.time() - t0 < 1800:
            time.sleep(5)
            rc, out = run_cmd(["docker", "logs", "--since", since, "asa_server"], timeout=60)
            if "is now advertising for join. (" in out:
                ready = True
                break
            el = int(time.time() - t0)
            if el - last_note >= 20:
                last_note = el
                set_job(message="服务器启动中… 已等待 %d 秒（加载地图；有模组时 CurseForge 校验偶尔会失败重试）" % el)

        if not ready:
            set_job(running=False, step="timeout", ok=False, finished_at=time.time(),
                    message="⚠️ 已等待 30 分钟还没开始广播。服务器会自动重试或仍在加载，请稍后刷新状态；每日自动重启保持暂停。")
            log("start timeout after 30min")
            return

        okc, msgc = set_daily_cron(True)
        log("start cron enable ok=%s %s" % (okc, msgc))
        msg = "✅ 已加载上次存档并启动：服务器开始广播，可以进服了（每日 05:30 自动重启已恢复）"
        if not okc:
            msg += "（注意：修改 crontab 失败：%s）" % msgc
        set_job(running=False, step="done", ok=True, finished_at=time.time(), message=msg)
        log("start done ok in %.0fs" % (time.time() - started))
    except Exception as e:
        log("start error: %s" % e)
        set_job(running=False, step="error", ok=False, finished_at=time.time(),
                message="❌ 启动失败：%s" % e)


# ----------------------------------------------------------------------------
# HTTP
# ----------------------------------------------------------------------------
CFG = json.load(open(CONFIG_PATH, "r", encoding="utf-8"))
COOKIE_NAME = "asa_panel_session"
INDEX_HTML = os.path.join(BASE, "index.html")


def make_token(exp):
    msg = ("%s|%d" % (CFG["username"], exp)).encode()
    sig = hmac.new(CFG["secret"].encode(), msg, hashlib.sha256).hexdigest()
    return "%d.%s" % (exp, sig)


def check_token(tok):
    try:
        exp_s, sig = tok.split(".", 1)
        exp = int(exp_s)
    except Exception:
        return False
    if exp < time.time():
        return False
    good = hmac.new(CFG["secret"].encode(), ("%s|%d" % (CFG["username"], exp)).encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(sig, good)


class Handler(BaseHTTPRequestHandler):
    server_version = "ASAPanel/2.0"
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        pass

    def _send(self, code, body, ctype="application/json; charset=utf-8", headers=None):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (headers or []):
            self.send_header(k, v)
        self.end_headers()
        try:
            self.wfile.write(body)
        except Exception:
            pass

    def _json(self, obj, code=200, headers=None):
        self._send(code, json.dumps(obj, ensure_ascii=False), headers=headers)

    def _authed(self):
        raw = self.headers.get("Cookie", "")
        for part in raw.split(";"):
            if "=" in part:
                k, v = part.strip().split("=", 1)
                if k == COOKIE_NAME and check_token(v):
                    return True
        return False

    def _body_json(self):
        ln = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(ln) if ln else b"{}"
        try:
            return json.loads(raw.decode("utf-8") or "{}")
        except Exception:
            return None

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in ("/", "/index.html"):
            try:
                self._send(200, read_text(INDEX_HTML), "text/html; charset=utf-8")
            except Exception as e:
                self._send(500, "index missing: %s" % e, "text/plain; charset=utf-8")
            return
        if path == "/api/state":
            if not self._authed():
                self._json({"ok": False, "error": "unauthorized"}, 401)
                return
            vals_map = load_all_values()
            self._json({"ok": True, "server": server_state(), "apply": job_snapshot(),
                        "values": current_values(vals_map),
                        "settings": SETTINGS, "groups": GROUPS, "group_counts": GROUP_COUNTS,
                        "applied": job_snapshot(),
                        "panel_user": CFG["username"]})
            return
        self._json({"ok": False, "error": "not found"}, 404)

    def do_POST(self):
        path = self.path.split("?")[0]
        data = self._body_json()
        if data is None:
            self._json({"ok": False, "error": "bad json"}, 400)
            return

        if path == "/api/login":
            user = str(data.get("username", ""))
            pw = str(data.get("password", ""))
            if user == CFG["username"] and hmac.compare_digest(pw.encode("utf-8"), CFG["password"].encode("utf-8")):
                exp = int(time.time() + 7 * 86400)
                tok = make_token(exp)
                self._json({"ok": True}, headers=[("Set-Cookie", "%s=%s; Path=/; HttpOnly; SameSite=Lax; Max-Age=604800" % (COOKIE_NAME, tok))])
            else:
                self._json({"ok": False, "error": "用户名或密码错误"}, 401)
            return

        if path == "/api/logout":
            self._json({"ok": True}, headers=[("Set-Cookie", "%s=; Path=/; Max-Age=0" % COOKIE_NAME)])
            return

        if not self._authed():
            self._json({"ok": False, "error": "unauthorized"}, 401)
            return

        if path == "/api/save":
            if job_snapshot().get("running"):
                self._json({"ok": False, "error": "正在应用中，请等待当前操作完成"}, 409)
                return
            try:
                wanted = validate_values(data.get("values") or {})
            except ValueError as e:
                self._json({"ok": False, "error": str(e)}, 400)
                return
            vals_map = load_all_values()
            cur = current_values(vals_map)
            changes = diff_values(cur, wanted, vals_map)
            if not changes:
                self._json({"ok": True, "nochange": True, "message": "设置没有变化，无需重启"})
                return
            set_job(running=True, step="queued", ok=None, finished_at=None, started_at=time.time(),
                    message="已收到保存请求，准备执行…")
            threading.Thread(target=apply_job, args=(changes,), daemon=True).start()
            self._json({"ok": True, "changes": list(changes.keys())})
            return

        if path == "/api/action":
            act = data.get("action")
            if act == "restart":
                if job_snapshot().get("running"):
                    self._json({"ok": False, "error": "正在应用中"}, 409)
                    return
                set_job(running=True, step="queued", ok=None, finished_at=None, started_at=time.time(),
                        message="已收到重启请求，准备执行…")
                threading.Thread(target=apply_job, args=({},), daemon=True).start()
                self._json({"ok": True})
                return
            if act == "save_stop":
                if job_snapshot().get("running"):
                    self._json({"ok": False, "error": "正在执行其他操作，请等待完成"}, 409)
                    return
                set_job(running=True, step="queued", kind="save_stop", ok=None, finished_at=None,
                        started_at=time.time(), message="已收到「保存存档并关服」请求，准备执行…")
                threading.Thread(target=save_stop_job, daemon=True).start()
                self._json({"ok": True})
                return
            if act == "start":
                if job_snapshot().get("running"):
                    self._json({"ok": False, "error": "正在执行其他操作，请等待完成"}, 409)
                    return
                if container_status() == "running":
                    self._json({"ok": True, "message": "服务器已经在运行"})
                    return
                set_job(running=True, step="queued", kind="start", ok=None, finished_at=None,
                        started_at=time.time(), message="已收到「启动服务器」请求，准备执行…")
                threading.Thread(target=start_job, daemon=True).start()
                self._json({"ok": True})
                return
            if act == "saveworld":
                admin_pw = read_compose_env("SERVER_ADMIN_PASSWORD")
                rc, out = run_cmd(["docker", "exec", "asa_server", "/usr/local/bin/rcon-cli", "-a", "127.0.0.1:27020", "-p", admin_pw, "SaveWorld"], timeout=180)
                self._json({"ok": rc == 0, "output": out.strip()[-300:]})
                return
            if act == "backup":
                rc, out = run_cmd(["/opt/asa_server/asa.sh", "backup"], timeout=300)
                self._json({"ok": rc == 0, "output": out.strip()[-400:]})
                return
            self._json({"ok": False, "error": "unknown action"}, 400)
            return

        self._json({"ok": False, "error": "not found"}, 404)


def main():
    os.makedirs(BASE, exist_ok=True)
    host = CFG.get("host", "0.0.0.0")
    port = int(CFG.get("port", 8088))
    httpd = ThreadingHTTPServer((host, port), Handler)
    log("panel v2 listening on %s:%d (%d settings, %d groups)" % (host, port, len(SETTINGS), len(GROUPS)))
    httpd.serve_forever()


if __name__ == "__main__":
    main()
