# Läuft nur in der virtuellen Maschine von test/laufwerke_in_maschine, als erstes Programm.
[ $$ = 1 ] || exit 1
export PATH=/usr/sbin:/usr/bin:/sbin:/bin LC_ALL=C.UTF-8 HOME=/root
mount -t tmpfs run /run; mount -t tmpfs tmp /tmp; mkdir -p /dev/pts /dev/shm /run/dbus /run/lock /run/udev; mount -t devpts pts /dev/pts
rm -rf /etc/polkit-1/rules.d; mkdir -p /etc/polkit-1/rules.d
# Niemand kann hier ein Passwort eintippen. Die Regel gilt nur im Arbeitsspeicher der Maschine.
echo 'polkit.addRule(function(a, s) { if (s.user == "rastonaprobe") return polkit.Result.YES; });' > /etc/polkit-1/rules.d/00-probe.rules
useradd -m -u 1234 rastonaprobe
dbus-daemon --system --fork
$(ls /usr/lib/systemd/systemd-udevd /sbin/udevd 2>/dev/null | head -1) --daemon
udevadm trigger; udevadm settle
/usr/lib/polkit-1/polkitd --no-debug >/dev/null 2>&1 &
sleep 2
/usr/libexec/udisks2/udisksd >/run/udisksd.log 2>&1 &
sleep 4
# Hängt etwas, zeigt die Maschine nach einer Weile, worauf es wartet.
(sleep ${WARTE:-150}; ps axwwo pid,etimes,wchan:20,args | grep -v '\]$') &
[ -x /usr/bin/python3.12 ] && export PYTHON=/usr/bin/python3.12     # im Container ist python3 manchmal ein fremdes
su rastonaprobe -s /bin/sh -c "cd /tmp && exec ${PYTHON:-python3} -B $1/test/laufwerke_probe.py $2" && echo "LAUFWERKE OK" || { echo "LAUFWERKE FEHLER"; tail -5 /run/udisksd.log; }
sync
echo b > /proc/sysrq-trigger
sleep 5
