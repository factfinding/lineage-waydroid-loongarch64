O=/root/gb-prof
DB=/home/noctis/.local/share/waydroid/data/data/com.primatelabs.parkdale/files/history.db
for i in $(seq 1 150); do
    n=$(python3 -c "
import sqlite3,shutil
shutil.copy('$DB','/root/gb-prof/h.db')
print(sqlite3.connect('/root/gb-prof/h.db').execute('select max(id) from documents').fetchone()[0])" 2>/dev/null)
    if [ "${n:-0}" -ge 18 ]; then
        date +%s.%N > $O/end
        kill -INT $(cat $O/perf.pid); sleep 20
        echo "finished: record $n"; tail -3 $O/perf.log; ls -la $O/gb.data
        exit 0
    fi
    sleep 60
done
echo timeout
