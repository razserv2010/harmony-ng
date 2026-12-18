#!/usr/bin/env python3
"""Install only he3's remote_ui and hub_rf, with verified local/on-device backups."""
import argparse
import datetime
import hashlib
import json
from pathlib import Path
import shlex
import subprocess
import sys
import time
from types import SimpleNamespace
from install_hebrew import Remote, digest

HERE=Path(__file__).resolve().parent
HUB_MD5='1597418ddf81422023fa9c30f28f4dbb'
REMOTE_SHA='3505f3167c86c750193d3369a2593159d27f6d302b50d719d1ffd1bbaecf1819'

class Component(Remote):
    def __init__(self,args,kind):
        ip=args.hub_ip if kind=='hub' else args.remote_ip
        super().__init__(SimpleNamespace(ip=ip,key=args.key))
        self.kind=kind
        self.bb='/cache/bin/busybox' if kind=='hub' else '/data/busybox'
        self.path='/data/harmony/bin/hub_rf' if kind=='hub' else '/data/remote_ui'
        self.name='hub_rf' if kind=='hub' else 'remote_ui'
        self.backup='/cache/hng-he3-original' if kind=='hub' else '/data/hng-he3-original'
        self.stage=self.path+'.he3-new'
    def sha(self,name):
        return self.run(self.bb+' sha256sum '+shlex.quote(name)).decode().split()[0]
    def preflight(self):
        arch=self.run('uname -m').decode().strip()
        if (self.kind=='hub' and arch!='mips') or (self.kind=='remote' and arch!='armv5tejl'):
            raise RuntimeError('Wrong architecture for '+self.kind+': '+arch)
        self.run('test -x '+self.bb+' && test -x '+self.path)
        if self.kind=='hub':
            ver=self.read('/data/harmony/VERSION').decode().strip()
            if ver!='3.1.2':raise RuntimeError('Expected Hub 3.1.2, got '+ver)
            self.run('test ! -e /tmp/harmony_stop')
        else:self.run('test -x /data/init.sh')
        print(self.kind.upper()+'_SSH_READY',flush=True)
    def free_space(self,needed):
        for path in ['/data','/cache'] if self.kind=='hub' else ['/data']:
            free=int(self.run(self.bb+" df -k "+path+" | "+self.bb+" tail -n 1 | "+self.bb+" awk '{print $4}'").decode().strip())*1024
            if free<needed+262144:raise RuntimeError(self.kind+' insufficient free space in '+path)
    def activate(self):
        if self.kind=='remote':
            cmd='''set -e
/data/busybox sync
/data/init.sh stop >/dev/null 2>&1 || true
mv -f /data/remote_ui.he3-new /data/remote_ui
chmod 755 /data/remote_ui
/data/busybox sync
rm -f /tmp/remote_stop /tmp/elite_stop
(/data/init.sh start >/dev/null 2>&1 </dev/null &)
'''
        else:
            # Atomic file replacement; existing init.sh supervisor launches the new RF
            # process after the old one releases SPI. SSH/BT/web services remain running.
            cmd='''set -e
p=$(/cache/bin/busybox pidof hub_rf)
test -n "$p"
/cache/bin/busybox sync
mv -f /data/harmony/bin/hub_rf.he3-new /data/harmony/bin/hub_rf
chmod 755 /data/harmony/bin/hub_rf
/cache/bin/busybox sync
kill -TERM $p
'''
        self.run(cmd,timeout=45)
    def verify(self,expected):
        for attempt in range(45):
            try:
                result=self.run('p=$('+self.bb+' pidof '+self.name+'); set -- $p; test -n "$1" && '+self.bb+' sha256sum /proc/$1/exe',timeout=10)
                if result.decode().split()[0]==expected:
                    print(self.kind.upper()+'_RUNNING_VERIFIED',flush=True);return
            except (RuntimeError,subprocess.TimeoutExpired):pass
            time.sleep(2)
        raise RuntimeError(self.kind+' new process not verified. Rollback required.')

def baseline(kind,binary):
    return hashlib.md5(binary).hexdigest()==HUB_MD5 if kind=='hub' else digest(binary)==REMOTE_SHA

def prepare(components,args,manifest):
    plans=[]
    # Validate both devices and both packages before any device write.
    for c in components:
        c.preflight()
        binary=(HERE/c.name).read_bytes()
        if digest(binary)!=manifest[c.name+'_sha256']:raise RuntimeError('Package checksum failed: '+c.name)
        old=c.read(c.path)
        if not baseline(c.kind,old):raise RuntimeError(c.kind+' baseline differs from the expected 3.1.2 / he2; nothing activated')
        c.free_space(max(len(binary),len(old)))
        c.run('test ! -e '+c.backup+' || { echo HE3_BACKUP_ALREADY_EXISTS >&2; exit 1; }')
        plans.append((c,old,binary))
    local=Path(args.backup_root)/datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    local.mkdir(parents=True,exist_ok=False)
    for c,old,binary in plans:
        (local/c.name).write_bytes(old)
        if (local/c.name).read_bytes()!=old:raise RuntimeError('Local backup failed')
    (local/'backup.json').write_text(json.dumps({c.name:digest(old) for c,old,_ in plans},indent=2))
    print('LOCAL_BACKUPS_VERIFIED: '+str(local),flush=True)
    for c,old,binary in plans:
        c.run('mkdir '+c.backup)
        c.upload(c.backup+'/'+c.name,old,executable=True)
        c.upload(c.stage,binary,executable=True)
        if c.sha(c.path)!=digest(old):raise RuntimeError(c.kind+' changed during preparation')
    return plans

def install(components,args,manifest):
    plans=prepare(components,args,manifest)
    touched=[]
    try:
        for c,old,binary in plans: # Hub first, then remote advertises its new capability.
            touched.append((c,old))
            print('ACTIVATING_'+c.kind.upper(),flush=True)
            c.activate();c.verify(digest(binary))
    except Exception:
        for c,old in reversed(touched):
            try:
                c.upload(c.stage,old,executable=True);c.activate();c.verify(digest(old))
                print('ROLLED_BACK_'+c.kind.upper(),flush=True)
            except Exception as exc:print('ROLLBACK_NEEDS_ATTENTION '+c.kind+': '+str(exc),file=sys.stderr,flush=True)
        raise
    print('LONG_LABELS_RTL_HE3_READY',flush=True)
    print('Wake the remote; save the full button name and Push settings from the Hub.',flush=True)

def restore(components):
    plans=[]
    for c in components:
        c.preflight();old=c.read(c.backup+'/'+c.name)
        if not baseline(c.kind,old):raise RuntimeError('Backup verification failed: '+c.kind)
        c.free_space(len(old));plans.append((c,old))
    for c,old in plans:c.upload(c.stage,old,executable=True)
    for c,old in reversed(plans):c.activate();c.verify(digest(old))
    print('RESTORED_HUB_3.1.2_AND_REMOTE_HE2; backups retained',flush=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument('--install',action='store_true');mode.add_argument('--restore',action='store_true');mode.add_argument('--check',action='store_true')
    p.add_argument('--hub-ip',default='192.168.0.106');p.add_argument('--remote-ip',default='192.168.2.1')
    p.add_argument('--key',default=str(Path.home()/'.ssh/harmony_owner_ed25519'))
    p.add_argument('--backup-root',default=str(HERE/'backups'))
    args=p.parse_args()
    try:
        cs=[Component(args,k) for k in ['hub','remote']]
        if args.check:
            for c in cs:
                c.preflight();print(c.kind+'_BASELINE_MATCH:',baseline(c.kind,c.read(c.path)))
        elif args.restore:restore(cs)
        else:install(cs,args,json.loads((HERE/'manifest.json').read_text()))
        return 0
    except (RuntimeError,OSError,ValueError,subprocess.TimeoutExpired) as exc:
        print('STOPPED: '+str(exc),file=sys.stderr,flush=True)
        print('Keep USB connected and share this output. Do not factory-reset.',file=sys.stderr,flush=True)
        return 1
if __name__=='__main__':sys.exit(main())
