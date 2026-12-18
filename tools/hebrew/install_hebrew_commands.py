#!/usr/bin/env python3
"""Remote-only Hebrew device command fix for the verified 3.1.2-he7.1 runtime."""
from __future__ import annotations
import argparse
import datetime as dt
import hashlib
import ipaddress
import json
from pathlib import Path
import shlex
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
BASE_SHA = '67c3bc719119f89be5001a4074973fb638ecc16f285a10c3ebc170f0a7a5182d'
BACKUP = '/data/hng-he7.1-hc1-original'
STAGE = '/data/remote_ui.he7.1-hc1-new'

def digest(data):
    return hashlib.sha256(data).hexdigest()

def validate_binary(data):
    if len(data) < 52 or data[:6] != b'\x7fELF\x01\x01' or int.from_bytes(data[18:20], 'little') != 40:
        raise RuntimeError('Expected a 32-bit little-endian ARM executable')

class Remote:
    def __init__(self, args):
        ipaddress.IPv4Address(args.ip)
        key = Path(args.key).expanduser()
        if not key.is_file(): raise RuntimeError(f'SSH key not found: {key}')
        known = Path.home() / '.ssh/harmony_ng_known_hosts'
        self.options = ['ssh', '-T', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=10',
                        '-o', 'StrictHostKeyChecking=yes', '-o', f'HostKeyAlias={args.ip}',
                        '-o', f'UserKnownHostsFile={known.as_posix()}', '-i', str(key), 'root@'+args.ip]
    def run(self, command, data=None, timeout=45):
        r = subprocess.run(self.options+[command], input=data, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, timeout=timeout)
        if r.returncode:
            raise RuntimeError(r.stderr.decode(errors='replace').strip() or r.stdout.decode(errors='replace').strip() or f'SSH failed ({r.returncode})')
        return r.stdout
    def read(self, path): return self.run('cat '+shlex.quote(path))
    def sha(self, path): return self.run('/data/busybox sha256sum '+shlex.quote(path)).decode().split()[0]
    def upload(self, path, data, executable=False):
        self.run('umask 077; cat > '+shlex.quote(path),data)
        if self.sha(path) != digest(data): raise RuntimeError('Upload verification failed: '+path)
        self.run('chmod '+('755 ' if executable else '600 ')+shlex.quote(path))
    def check(self):
        arch = self.run('uname -m').decode().strip()
        if arch != 'armv5tejl': raise RuntimeError('Expected Harmony remote, found '+arch)
        self.run('test -x /data/busybox && test -x /data/remote_ui && test -x /data/init.sh && test -f /data/remote_settings.conf')
        free = int(self.run("/data/busybox df -k /data | /data/busybox awk 'NR>1 {v=$4} END {print v}'").decode().strip())
        if free < 8192: raise RuntimeError('Need 8 MiB free in /data; found '+str(free)+' KiB')
        print('REMOTE_READY:',arch,free,'KiB free',flush=True)
    def activate(self):
        self.run('''set -e
/data/busybox sync
/data/init.sh stop >/dev/null 2>&1 || true
/data/busybox killall -9 remote_ui elite_ui 2>/dev/null || true
if /data/busybox pidof remote_ui >/dev/null; then echo OLD_RUNTIME_STILL_RUNNING >&2; exit 1; fi
if mv -f /data/remote_ui.he7.1-hc1-new /data/remote_ui; then
    chmod 755 /data/remote_ui
else
    /data/busybox cp /data/hng-he7.1-hc1-original/remote_ui /data/remote_ui
    chmod 755 /data/remote_ui
fi
/data/busybox sync
rm -f /tmp/remote_stop /tmp/elite_stop
(/data/init.sh start >/dev/null 2>&1 </dev/null &)
echo RUNTIME_RESTART_REQUESTED
''')
    def verify(self, expected):
        for _ in range(12):
            try:
                line = self.run('p=$(/data/busybox pidof remote_ui); set -- $p; test "$#" -eq 1 && /data/busybox sha256sum /proc/$1/exe',timeout=10)
                if line.decode().split()[0] == expected: return
            except (RuntimeError,subprocess.TimeoutExpired): pass
            time.sleep(2)
        raise RuntimeError('Requested executable was not verified as the single running remote_ui process')

def install(remote, args):
    manifest = json.loads((HERE/'manifest.json').read_text(encoding='utf-8'))
    binary = (HERE/'remote_ui').read_bytes()
    validate_binary(binary)
    if digest(binary) != manifest['remote_ui_sha256']: raise RuntimeError('Package checksum mismatch')
    old = remote.read('/data/remote_ui')
    if digest(old) == digest(binary):
        remote.verify(digest(binary)); print('ALREADY_INSTALLED: 3.1.2-he7.1-hc1'); return
    if digest(old) != BASE_SHA: raise RuntimeError('Expected installed 3.1.2-he7.1. No update activated; send --check output.')
    settings = remote.read('/data/remote_settings.conf')
    previous_fallback = remote.run('if test -f /data/remote_ui.bak; then cat /data/remote_ui.bak; fi')
    local = Path(args.backup_root).expanduser()/dt.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    local.mkdir(parents=True,exist_ok=False)
    copies={'remote_ui':old,'remote_settings.conf':settings}
    if previous_fallback: copies['previous-remote_ui.bak']=previous_fallback
    for name,data in copies.items():
        (local/name).write_bytes(data)
        if digest((local/name).read_bytes()) != digest(data): raise RuntimeError('Local backup verification failed')
    (local/'backup.json').write_text(json.dumps({n:digest(v) for n,v in copies.items()},indent=2),encoding='utf-8')
    print('LOCAL_BACKUP_VERIFIED:',local,flush=True)
    remote.run('test ! -e '+BACKUP+' || { echo HE7_1_HC1_BACKUP_ALREADY_EXISTS >&2; exit 1; }; mkdir '+BACKUP)
    for name,data in copies.items(): remote.upload(BACKUP+'/'+name,data,name!='remote_settings.conf')
    remote.upload(STAGE,binary,True)
    if remote.sha('/data/remote_ui') != BASE_SHA or remote.sha('/data/remote_settings.conf') != digest(settings):
        raise RuntimeError('Runtime/settings changed during preparation. No update activated; backup retained.')
    remote.run('/data/busybox cp '+BACKUP+'/remote_ui /data/remote_ui.bak && /data/busybox sync')
    try:
        remote.activate()
        remote.verify(digest(binary))
    except (RuntimeError,subprocess.TimeoutExpired) as exc:
        print('ACTIVATION_NOT_VERIFIED:',exc,flush=True)
        print('Attempting rollback to he7.1...',flush=True)
        restore(remote)
        raise RuntimeError('Preview activation failed. he7.1 restored; send this output.')
    print('HEBREW_COMMANDS_RUNNING: 3.1.2-he7.1-hc1',flush=True)
    print('Push settings from the Hub with the remote awake, then test the Hebrew command in Devices. Verify MQTT and the light. Hardware testing is still required.')
    print('Rollback: run this script with --restore. Hub and pairing are unchanged.')

def restore(remote):
    old = remote.read(BACKUP+'/remote_ui')
    if digest(old) != BASE_SHA: raise RuntimeError('he7.1 backup checksum mismatch; refusing restore')
    remote.upload(STAGE,old,True)
    remote.activate(); remote.verify(BASE_SHA)
    # Current settings are kept unchanged.
    previous = remote.run('if test -f '+BACKUP+'/previous-remote_ui.bak; then cat '+BACKUP+'/previous-remote_ui.bak; fi')
    if previous: remote.upload('/data/remote_ui.bak',previous,True)
    print('RESTORED_AND_RUNNING: 3.1.2-he7.1. Current settings and backups retained.',flush=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    m=p.add_mutually_exclusive_group(required=True)
    for name in ('check','install','restore'):m.add_argument('--'+name,action='store_true')
    p.add_argument('--ip',default='192.168.2.1')
    p.add_argument('--key',default=str(Path.home()/'.ssh/harmony_owner_ed25519'))
    p.add_argument('--backup-root',default=str(HERE/'backups'))
    a=p.parse_args()
    try:
        r=Remote(a);r.check()
        if a.check:
            current=r.sha('/data/remote_ui')
            print('CURRENT_REMOTE_SHA256:',current)
            print('HE7_1_BASELINE_MATCH:',current==BASE_SHA)
            print('READ_ONLY_CHECK_COMPLETE')
        elif a.install:install(r,a)
        else:restore(r)
        return 0
    except (OSError,ValueError,RuntimeError,subprocess.TimeoutExpired) as e:
        print('STOPPED:',e,file=sys.stderr)
        print('Keep USB connected. No factory reset. Send this output.',file=sys.stderr)
        return 1
if __name__=='__main__':sys.exit(main())
