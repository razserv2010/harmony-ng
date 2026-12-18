import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

spec = importlib.util.spec_from_file_location('installer', Path(__file__).resolve().parents[1] / 'tools/hebrew/install_hebrew.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

class FakeRemote:
    def __init__(self):
        self.files={'/data/remote_ui':b'original runtime','/data/remote_settings.conf':b'brightness=4\ntouch=1\nlanguage=en\ntz=IST-2\n'}
        self.activated=False
        self.fail_upload=False
    def read(self,path): return self.files[path]
    def sha(self,path): return m.digest(self.files[path])
    def upload(self,path,data,executable=False):
        if self.fail_upload: raise RuntimeError('Simulated upload error')
        self.files[path]=data
    def run(self,cmd,**kwargs): return b''
    def apply_staged(self):
        self.activated=True
        self.files['/data/remote_ui']=self.files.pop('/data/remote_ui.he-new')
        self.files['/data/remote_settings.conf']=self.files.pop('/data/remote_settings.conf.he-new')
    def verify_running(self,expected): assert self.sha('/data/remote_ui')==expected

class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.old_here,self.old_md5=m.HERE,m.STOCK_MD5
        m.HERE=Path(self.tmp.name)
        (m.HERE/'remote_ui').write_bytes(b'preview runtime')
        m.STOCK_MD5=hashlib.md5(b'original runtime').hexdigest()
        self.args=SimpleNamespace(ip='192.168.2.1',backup_root=str(m.HERE/'backups'))
        self.manifest={'preview_sha256':m.digest(b'preview runtime')}
    def tearDown(self):
        m.HERE,m.STOCK_MD5=self.old_here,self.old_md5
        self.tmp.cleanup()
    def test_install_and_restore(self):
        r=FakeRemote(); original_settings=r.files['/data/remote_settings.conf']
        m.install(r,self.args,self.manifest)
        self.assertTrue(r.activated)
        self.assertIn(b'language=he',r.files['/data/remote_settings.conf'])
        self.assertIn(b'tz=IST-2',r.files['/data/remote_settings.conf'])
        backups=list((m.HERE/'backups').glob('*/backup.json'))
        self.assertEqual(len(backups),1)
        record=json.loads(backups[0].read_text())
        self.assertEqual(record['settings_sha256'],m.digest(original_settings))
        m.restore(r)
        self.assertEqual(r.files['/data/remote_ui'],b'original runtime')
        self.assertEqual(r.files['/data/remote_settings.conf'],original_settings)
    def test_wrong_baseline_aborts(self):
        r=FakeRemote();r.files['/data/remote_ui']=b'other version'
        with self.assertRaises(RuntimeError):m.install(r,self.args,self.manifest)
        self.assertFalse(r.activated)
    def test_corrupt_package_aborts(self):
        r=FakeRemote();self.manifest['preview_sha256']='0'*64
        with self.assertRaises(RuntimeError):m.install(r,self.args,self.manifest)
        self.assertFalse(r.activated)
    def test_upload_failure_aborts(self):
        r=FakeRemote();r.fail_upload=True
        with self.assertRaises(RuntimeError):m.install(r,self.args,self.manifest)
        self.assertFalse(r.activated)
        self.assertEqual(r.files['/data/remote_ui'],b'original runtime')
    def test_settings_only_language_changes(self):
        s=b'touch=1\r\nlang=de\r\nlanguage=en\r\n# keep this\r\ntz=IST-2\r\n'
        result=m.language_settings(s)
        self.assertEqual(result,b'touch=1\n# keep this\ntz=IST-2\nlanguage=he\n')

if __name__=='__main__': unittest.main()
