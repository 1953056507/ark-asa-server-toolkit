#!/usr/bin/env bash
# ARK: Survival Ascended 服务端管理脚本
# 用法: /opt/asa_server/asa.sh {status|start|stop|restart|update|logs|tail|save|rcon <命令>|backup}
# 可用环境变量覆盖: ASA_DIR(默认 /opt/asa_server), ADMIN_PW(默认从 docker-compose.yml 的 SERVER_ADMIN_PASSWORD 读取)
DIR="${ASA_DIR:-/opt/asa_server}"
CFG="$DIR/docker-compose.yml"

if [ -z "${ADMIN_PW:-}" ]; then
  ADMIN_PW="$(grep -E '^[[:space:]]*-[[:space:]]*SERVER_ADMIN_PASSWORD=' "$CFG" 2>/dev/null | head -1 | sed 's/^.*SERVER_ADMIN_PASSWORD=//' | tr -d '\r' | sed 's/^[[:space:]]*//;s/[[:space:]]*$//')"
fi

compose() { docker compose -f "$CFG" "$@"; }

case "${1:-status}" in
  status)
    compose ps
    echo "--- health ---"
    docker inspect --format 'health={{.State.Health.Status}} restarts={{.RestartCount}}' asa_server 2>/dev/null || true
    echo "--- memory ---"
    free -h | head -3
    echo "--- game fps (latest) ---"
    grep -a "ServerPerf" "$DIR/Instance_asa/Saved/Logs/ShooterGame.log" 2>/dev/null | tail -1
    ;;
  start)
    compose up -d
    ;;
  stop)
    compose stop
    ;;
  restart)
    compose restart
    ;;
  update)
    compose up -d --force-recreate
    ;;
  logs)
    docker logs -f --tail 100 asa_server
    ;;
  tail)
    docker logs --tail "${2:-60}" asa_server
    ;;
  save)
    docker exec asa_server timeout 180 /usr/local/bin/rcon-cli -a 127.0.0.1:27020 -p "$ADMIN_PW" SaveWorld
    ;;
  rcon)
    shift
    if [ $# -eq 0 ]; then
      echo "用法: $0 rcon <RCON命令，如 ListPlayers / SaveWorld / Broadcast 你好>"
      exit 1
    fi
    docker exec asa_server timeout 60 /usr/local/bin/rcon-cli -a 127.0.0.1:27020 -p "$ADMIN_PW" "$@"
    ;;
  backup)
    mkdir -p "$DIR/backups"
    stamp=$(date +%Y%m%d_%H%M%S)
    tar -czf "$DIR/backups/asa_save_$stamp.tar.gz" -C "$DIR/Instance_asa/Saved" SavedArks Config
    ls -1t "$DIR/backups"/asa_save_*.tar.gz | tail -n +8 | xargs -r rm -f
    echo "备份完成: $DIR/backups/asa_save_$stamp.tar.gz"
    ls -lh "$DIR/backups"/asa_save_*.tar.gz | tail -7
    ;;
  *)
    echo "用法: $0 {status|start|stop|restart|update|logs|tail|save|rcon <命令>|backup}"
    ;;
esac
