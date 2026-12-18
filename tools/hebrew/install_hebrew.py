#!/usr/bin/env python3
"""Install/restore the remote-only 3.1.2 Hebrew preview over existing USB SSH.
No rooting, firmware partitions, Hub files, resources or pairing data are modified.
"""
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
REMOTE_BACKUP = '/data/hebrew-preview-original'
STOCK_MD5 = '94fb0e75c61947f39baa52080d1bcf2d'  # user's installed official 3.1.2 remote_ui


def digest(data):
    return hashlib.sha256(data).hexdigest()


def language_settings(data, language='he'):
    text = data.decode('utf-8', errors='strict')
    lines = [line for line in text.splitlines()
             if line.split('=', 1)[0].strip() not in ('language', 'lang')]
    return ('\n'.join(lines) + '\nlanguage=' + language + '\n').encode('utf-8')


class Remote:
    def __init__(self, args):
        ipaddress.IPv4Address(args.ip)
        key = Path(args.key).expanduser()
        if not key.is_file():
            raise RuntimeError(f'SSH key not found: {key}')
        known = Path.home() / '.ssh' / 'harmony_ng_known_hosts'
        self.target = 'root@' + args.ip
        self.options = ['ssh', '-T', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=10',
                        '-o', 'StrictHostKeyChecking=yes', '-o', f'HostKeyAlias={args.ip}',
                        '-o', f'UserKnownHostsFile={known.as_posix()}', '-i', str(key)]

    def run(self, command, data=None, timeout=60):
        result = subprocess.run(self.options + [self.target, command], input=data,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
        if result.returncode:
            raise RuntimeError(result.stderr.decode('utf-8', errors='replace').strip()
                               or result.stdout.decode('utf-8', errors='replace').strip()
                               or f'SSH command failed ({result.returncode})')
        return result.stdout

    def read(self, name):
        return self.run('cat ' + shlex.quote(name))

    def sha(self, name):
        return self.run('/data/busybox sha256sum ' + shlex.quote(name)).decode().split()[0]

    def upload(self, name, data, executable=False):
        # Upload into a staging file, never overwrite a running executable in-place.
        self.run('umask 077; cat > ' + shlex.quote(name), data)
        if self.sha(name) != digest(data):
            raise RuntimeError('Uploaded checksum mismatch: ' + name)
        self.run('chmod ' + ('755 ' if executable else '600 ') + shlex.quote(name))

    def check(self):
        arch = self.run('uname -m').decode().strip()
        if arch != 'armv5tejl':
            raise RuntimeError(f'Expected the ARM Harmony remote, found {arch}. Do not target the Hub.')
        self.run('test -x /data/busybox && test -x /data/remote_ui && test -x /data/init.sh && test -f /data/remote_settings.conf')
        free_kb = int(self.run("/data/busybox df -k /data | /data/busybox tail -n 1 | /data/busybox awk '{print $4}'").decode().strip())
        if free_kb < 8192:
            raise RuntimeError(f'Need 8 MiB free in /data for staging/backups; available {free_kb} KiB')
        print(f'REMOTE_READY: {arch}, {free_kb} KiB free, existing SSH verified')

    def apply_staged(self):
        # Same stop/start pattern as upstream deploy_remote.py. Work is staged before stopping
        # the runtime; do not perform network round trips while the 10s watchdog is unfed.
        command = r'''set -e
/data/busybox sync
/data/init.sh stop >/dev/null 2>&1 || true
if mv -f /data/remote_ui.he-new /data/remote_ui && mv -f /data/remote_settings.conf.he-new /data/remote_settings.conf; then
    chmod 755 /data/remote_ui
else
    /data/busybox cp /data/hebrew-preview-original/remote_ui /data/remote_ui
    /data/busybox cp /data/hebrew-preview-original/remote_settings.conf /data/remote_settings.conf
    echo APPLY_FAILED_RESTORED
fi
/data/busybox sync
rm -f /tmp/remote_stop /tmp/elite_stop
(/data/init.sh start >/dev/null 2>&1 </dev/null &)
echo RUNTIME_RESTART_REQUESTED
'''
        print(self.run(command, timeout=45).decode().strip())

    def verify_running(self, expected):
        time.sleep(2)
        for _ in range(6):
            try:
                # Verify the executable in memory, not just the filename on flash. This
                # catches the supervisor falling back to .bak after a failed preview start.
                line = self.run("p=$(/data/busybox pidof remote_ui); set -- $p; test -n \"$1\" && /data/busybox sha256sum /proc/$1/exe", timeout=15)
                if line.decode().split()[0] == expected:
                    return
            except (RuntimeError, subprocess.TimeoutExpired):
                pass
            time.sleep(2)
        raise RuntimeError('The requested runtime was not verified running. Keep USB connected; use --restore.')


def install(remote, args, manifest):
    binary = (HERE / 'remote_ui').read_bytes()
    if digest(binary) != manifest['preview_sha256']:
        raise RuntimeError('Package binary checksum mismatch. Nothing installed.')
    original = remote.read('/data/remote_ui')
    if hashlib.md5(original).hexdigest() != STOCK_MD5:
        raise RuntimeError('Installed remote_ui is not the expected original 3.1.2 binary. Nothing installed; send the --check output.')
    # Snapshot while the runtime is alive. The old settings are restored verbatim on rollback.
    settings = remote.read('/data/remote_settings.conf')
    updated = language_settings(settings)
    backup_dir = Path(args.backup_root).expanduser() / dt.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    backup_dir.mkdir(parents=True, exist_ok=False)
    (backup_dir / 'remote_ui').write_bytes(original)
    (backup_dir / 'remote_settings.conf').write_bytes(settings)
    record = {'remote_ip': args.ip, 'remote_ui_sha256': digest(original),
              'settings_sha256': digest(settings), 'preview_sha256': digest(binary)}
    (backup_dir / 'backup.json').write_text(json.dumps(record, indent=2), encoding='utf-8')
    for name, expected in [('remote_ui', digest(original)), ('remote_settings.conf', digest(settings))]:
        if digest((backup_dir / name).read_bytes()) != expected:
            raise RuntimeError('Local backup verification failed; nothing installed')
    print(f'LOCAL_BACKUP_VERIFIED: {backup_dir}')
    remote.run('test ! -e ' + REMOTE_BACKUP + ' || { echo REMOTE_BACKUP_ALREADY_EXISTS >&2; exit 1; }; mkdir ' + REMOTE_BACKUP)
    remote.upload(REMOTE_BACKUP + '/remote_ui', original, executable=True)
    remote.upload(REMOTE_BACKUP + '/remote_settings.conf', settings)
    # Preserve the previous supervisor fallback if one existed.
    remote.run('if test -f /data/remote_ui.bak; then /data/busybox cp /data/remote_ui.bak ' + REMOTE_BACKUP + '/previous-remote_ui.bak; fi')
    remote.upload('/data/remote_ui.he-new', binary, executable=True)
    remote.upload('/data/remote_settings.conf.he-new', updated)
    # Ensure there was no concurrent version/settings change before replacing anything.
    if remote.sha('/data/remote_ui') != digest(original) or remote.sha('/data/remote_settings.conf') != digest(settings):
        raise RuntimeError('Remote changed during preparation. Nothing activated; keep the backup and send this output.')
    remote.run('/data/busybox cp ' + REMOTE_BACKUP + '/remote_ui /data/remote_ui.bak && /data/busybox sync')
    remote.apply_staged()
    remote.verify_running(digest(binary))
    print('HEBREW_PREVIEW_RUNNING: 3.1.2-he1')
    print('Check the physical display, buttons, wake and a Hub sync. Host tests cannot verify hardware.')
    print('Rollback at any time with this same script and --restore.')


def restore(remote):
    original = remote.read(REMOTE_BACKUP + '/remote_ui')
    settings = remote.read(REMOTE_BACKUP + '/remote_settings.conf')
    if hashlib.md5(original).hexdigest() != STOCK_MD5:
        raise RuntimeError('Saved original runtime checksum does not match the expected 3.1.2 binary')
    remote.upload('/data/remote_ui.he-new', original, executable=True)
    remote.upload('/data/remote_settings.conf.he-new', settings)
    remote.apply_staged()
    remote.verify_running(digest(original))
    # Keep the remote backup for recovery; restore the old supervisor fallback when present.
    remote.run('if test -f ' + REMOTE_BACKUP + '/previous-remote_ui.bak; then /data/busybox cp ' + REMOTE_BACKUP + '/previous-remote_ui.bak /data/remote_ui.bak; fi')
    print('ORIGINAL_3.1.2_RUNNING: original settings restored. Backups retained.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument('--check', action='store_true')
    modes.add_argument('--install', action='store_true')
    modes.add_argument('--restore', action='store_true')
    parser.add_argument('--ip', default='192.168.2.1')
    parser.add_argument('--key', default=str(Path.home() / '.ssh/harmony_owner_ed25519'))
    parser.add_argument('--backup-root', default=str(HERE / 'backups'))
    args = parser.parse_args()
    try:
        remote = Remote(args)
        remote.check()
        if args.check:
            md5 = remote.run('/data/busybox md5sum /data/remote_ui').decode().split()[0]
            print('CURRENT_REMOTE_UI_MD5:', md5)
            print('BASELINE_MATCH:', md5 == STOCK_MD5)
            print('READ_ONLY_CHECK_COMPLETE')
        elif args.install:
            manifest = json.loads((HERE / 'manifest.json').read_text(encoding='utf-8'))
            install(remote, args, manifest)
        else:
            restore(remote)
        return 0
    except (RuntimeError, OSError, ValueError, subprocess.TimeoutExpired) as exc:
        print('STOPPED:', exc, file=sys.stderr)
        print('Keep USB connected. No factory reset is needed.', file=sys.stderr)
        return 1

if __name__ == '__main__':
    sys.exit(main())
