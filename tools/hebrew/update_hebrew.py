#!/usr/bin/env python3
"""Update the installed he1 remote preview to he2; retain original rollback."""
import argparse
import datetime
import json
from pathlib import Path
import subprocess
import sys
from install_hebrew import Remote, digest, REMOTE_BACKUP, STOCK_MD5
import hashlib
HERE = Path(__file__).resolve().parent
HE1_SHA = '64c1eb309f854f61fe0c95928f707f438d70bff119ebb27c1a2cf07faa3ad591'

def update(remote, args):
    binary = (HERE / 'remote_ui').read_bytes()
    manifest = json.loads((HERE / 'manifest.json').read_text())
    if digest(binary) != manifest['preview_sha256']:
        raise RuntimeError('Package checksum mismatch')
    current = remote.read('/data/remote_ui')
    if digest(current) != HE1_SHA:
        raise RuntimeError('Expected installed 3.1.2-he1. No update activated.')
    original = remote.read(REMOTE_BACKUP + '/remote_ui')
    if hashlib.md5(original).hexdigest() != STOCK_MD5:
        raise RuntimeError('Original rollback binary failed verification')
    remote.read(REMOTE_BACKUP + '/remote_settings.conf')
    settings = remote.read('/data/remote_settings.conf')
    dest = Path(args.backup_root) / datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    dest.mkdir(parents=True, exist_ok=False)
    for name, data in [('remote_ui', current), ('remote_settings.conf', settings)]:
        (dest/name).write_bytes(data)
        if (dest/name).read_bytes() != data:
            raise RuntimeError('Local backup verification failed')
    print('HE1_BACKUP_VERIFIED:', dest)
    remote.upload('/data/remote_ui.he-new', binary, executable=True)
    remote.upload('/data/remote_settings.conf.he-new', settings)
    if remote.sha('/data/remote_ui') != digest(current) or remote.sha('/data/remote_settings.conf') != digest(settings):
        raise RuntimeError('Remote changed during preparation. No update activated.')
    remote.apply_staged()
    remote.verify_running(digest(binary))
    print('HEBREW_PREVIEW_RUNNING: 3.1.2-he2')
    print('Save a short Hebrew button label on the Hub, then Push settings to the remote.')
    print('Original rollback remains available through install_hebrew.py --restore.')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--ip',default='192.168.2.1')
    p.add_argument('--key',default=str(Path.home()/'.ssh/harmony_owner_ed25519'))
    p.add_argument('--backup-root',default=str(HERE/'backups'))
    args=p.parse_args()
    try:
        remote=Remote(args);remote.check();update(remote,args)
        return 0
    except (RuntimeError,OSError,ValueError,subprocess.TimeoutExpired) as exc:
        print('STOPPED:',exc,file=sys.stderr)
        print('Keep USB connected. Original rollback: install_hebrew.py --restore.',file=sys.stderr)
        return 1
if __name__=='__main__':sys.exit(main())
