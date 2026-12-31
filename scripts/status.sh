#!/bin/bash
echo "=== now $(date '+%F %T %Z') / CST $(TZ=Asia/Shanghai date '+%F %T') ==="
echo "--- host uptime ---"
uptime
echo "--- container ---"
docker ps -a --format '{{.Names}} | {{.Status}} | {{.Image}}'
docker inspect --format 'state={{.State.Status}} started={{.State.StartedAt}} finished={{.State.FinishedAt}} health={{if .State.Health}}{{.State.Health.Status}}{{end}} restarts={{.RestartCount}} image={{.Config.Image}}' asa_server 2>/dev/null
echo "--- docker stats ---"
docker stats --no-stream --format 'CPU={{.CPUPerc}} MEM={{.MemUsage}}' asa_server 2>/dev/null
echo "--- memory/disk ---"
free -h | head -3
df -h / | tail -1
echo "--- players (rcon) ---"
/opt/asa_server/asa.sh rcon ListPlayers 2>&1 | tail -5
echo "--- latest ServerPerf x3 ---"
grep -a "ServerPerf" /opt/asa_server/Instance_asa/Saved/Logs/ShooterGame.log | tail -3 | cut -c1-190
echo "--- advertising / startup markers (docker logs since container start) ---"
T0=$(docker inspect --format '{{.State.StartedAt}}' asa_server 2>/dev/null)
echo "started_at=$T0"
docker logs --since "$T0" asa_server 2>&1 | grep -aE "is now advertising for join. \(|Full Startup:" | tail -3 | cut -c1-170
echo "--- recent non-perf log tail ---"
grep -av "ServerPerf" /opt/asa_server/Instance_asa/Saved/Logs/ShooterGame.log | tail -12 | cut -c1-180
echo "--- save lines tail ---"
grep -aE "Saving world|World Save Complete" /opt/asa_server/Instance_asa/Saved/Logs/ShooterGame.log | tail -4
echo "--- crontab ---"
crontab -l | tail -3
echo "--- panel service ---"
systemctl is-active asa-panel
echo "--- compose session/env quick ---"
grep -nE "SESSION_NAME|MAX_PLAYERS|UPDATE_SERVER|mem_limit" /opt/asa_server/docker-compose.yml
