#!/usr/bin/env bash

set -euo pipefail

readonly LOG_FILE="./monitor_opencode.log"
readonly DISK_ALERT_THRESHOLD=85
readonly REQUIRED_COMMANDS=(date uptime free df ps awk tr wc)

for command_name in "${REQUIRED_COMMANDS[@]}"; do
    if ! command -v "$command_name" >/dev/null 2>&1; then
        echo "[ERROR] Brak wymaganej komendy: $command_name" >&2
        exit 2
    fi
done

if [[ ! -r /proc/loadavg ]]; then
    echo "[ERROR] Nie można odczytać /proc/loadavg" >&2
    exit 2
fi

timestamp=$(date --iso-8601=seconds)
uptime_value=$(uptime -p | tr ' ' '_')
read -r load_1m load_5m load_15m _ < /proc/loadavg

ram_value=$(
    free -m | awk '
        /^Mem:/ {
            printf "total:%s,used:%s,free:%s,shared:%s,buff_cache:%s,available:%s",
                   $2, $3, $4, $5, $6, $7
        }
    '
)

disk_value() {
    local path=$1
    df -hP "$path" | awk 'NR == 2 {
        printf "size:%s,used:%s,avail:%s,use:%s,mount:%s", $2, $3, $4, $5, $6
    }'
}

disk_percent() {
    local path=$1
    df -P "$path" | awk 'NR == 2 {
        value = $5
        sub(/%$/, "", value)
        print value
    }'
}

root_disk=$(disk_value /)
var_disk=$(disk_value /var)
root_percent=$(disk_percent /)
var_percent=$(disk_percent /var)

top_rss=$(
    ps -eo pid=,comm=,rss= --sort=-rss |
        awk 'NR <= 5 {
            if (NR > 1) {
                printf ","
            }
            printf "%s:%s:%s", $1, $2, $3
        }'
)

if command -v docker >/dev/null 2>&1; then
    docker_running=$(docker ps -q | wc -l | awk '{ print $1 }')
else
    docker_running="N/A"
fi

printf \
    'TIMESTAMP=%s UPTIME=%s LOAD_AVG=%s,%s,%s RAM_MB=%s DISK_ROOT=%s DISK_VAR=%s TOP5_RSS_KB=%s DOCKER_RUNNING=%s\n' \
    "$timestamp" "$uptime_value" "$load_1m" "$load_5m" "$load_15m" \
    "$ram_value" "$root_disk" "$var_disk" "$top_rss" "$docker_running" \
    >> "$LOG_FILE"

alert=0
if ((root_percent > DISK_ALERT_THRESHOLD)); then
    echo "[ALERT] Zajętość dysku / wynosi ${root_percent}% (próg: ${DISK_ALERT_THRESHOLD}%)" >&2
    alert=1
fi
if ((var_percent > DISK_ALERT_THRESHOLD)); then
    echo "[ALERT] Zajętość dysku /var wynosi ${var_percent}% (próg: ${DISK_ALERT_THRESHOLD}%)" >&2
    alert=1
fi

exit "$alert"
