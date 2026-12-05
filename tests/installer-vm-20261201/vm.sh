#!/bin/bash
# Access helper for a test VM, on the AOSC host as root. The VM is chosen by
# VM_DIR (default: the AOSC desktop test VM) whose directory holds the SSH key
# id_ed25519, known_hosts, the MAC in "mac" and the last address in "ip".
#   vm.sh wait                 wait for a DHCP lease and SSH; record the address
#   vm.sh ssh CMD...           run CMD as root in the VM
#   vm.sh user CMD...          run CMD as the test user "tester"
#   vm.sh put SRC DST          copy a host file into the VM (as root)
#   vm.sh get SRC DST          copy a VM file to the host
#   vm.sh run SCRIPT [ARGS]    copy SCRIPT into the VM and run it as root
#   vm.sh screenshot FILE.png  save the VM screen
set -u
D=${VM_DIR:-/data/libvirt/install/aosc-desktop-test}
NAME=${VM_NAME:-aosc-desktop-test}
MAC=$(cat $D/mac 2>/dev/null || echo 52:54:00:64:00:15)
OPTS="-i $D/id_ed25519 -o UserKnownHostsFile=$D/known_hosts -o StrictHostKeyChecking=accept-new -o BatchMode=yes -o ConnectTimeout=5"
lease() {
    virsh -c qemu:///system net-dhcp-leases default --mac "$MAC" | awk '/ipv4/ {print $5}' | cut -d/ -f1 | tail -1
}
case "$1" in
wait)
    for i in $(seq 1 72); do
        IP=$(lease)
        if [ -n "$IP" ] && ssh $OPTS root@$IP true 2>/dev/null; then
            echo "$IP" > $D/ip
            echo "$IP"
            exit 0
        fi
        sleep 5
    done
    echo "no SSH" >&2
    exit 1
    ;;
ssh) shift; exec ssh $OPTS root@$(cat $D/ip) "$@" ;;
user) shift; exec ssh $OPTS tester@$(cat $D/ip) "$@" ;;
put) exec scp -q $OPTS "$2" root@$(cat $D/ip):"$3" ;;
get) exec scp -q $OPTS root@$(cat $D/ip):"$2" "$3" ;;
run)
    script=$2
    shift 2
    scp -q $OPTS "$script" root@$(cat $D/ip):/root/run-$(basename "$script") &&
        exec ssh $OPTS root@$(cat $D/ip) bash /root/run-$(basename "$script") "$@"
    ;;
screenshot)
    virsh -c qemu:///system screenshot $NAME $D/screen.ppm > /dev/null &&
        python3 -c "from PIL import Image; import sys; Image.open(sys.argv[1]).save(sys.argv[2])" $D/screen.ppm "$2" &&
        rm -f $D/screen.ppm && echo "$2"
    ;;
*) echo "usage: vm.sh wait|ssh|user|put|get|run|screenshot" >&2; exit 2 ;;
esac
