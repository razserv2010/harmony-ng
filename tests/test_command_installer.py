import importlib.util,json,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
spec=importlib.util.spec_from_file_location('key_wake',Path(__file__).resolve().parents[1]/'tools/hebrew/install_hebrew_commands.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class Fake:
    def __init__(self):
        self.files={'/data/remote_ui':b'he7.1','/data/remote_settings.conf':b'language=he\nbrightness=3\n'}
        self.activated=0;self.fail_upload=False;self.fail_verify=False
    def read(self,p):return self.files[p]
    def sha(self,p):return m.digest(self.files[p])
    def run(self,c,**kw):return b''
    def upload(self,p,d,executable=False):
        if self.fail_upload:raise RuntimeError('upload failed')
        self.files[p]=d
    def activate(self):self.activated+=1;self.files['/data/remote_ui']=self.files[m.STAGE]
    def verify(self,expected):
        if self.fail_verify and expected!=m.BASE_SHA:raise RuntimeError('startup failed')
        assert self.sha('/data/remote_ui')==expected
class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.old=m.HERE,m.BASE_SHA
        m.HERE=Path(self.tmp.name);m.BASE_SHA=m.digest(b'he7.1')
        data=bytearray(100);data[:6]=b'\x7fELF\x01\x01';data[18]=40
        (m.HERE/'remote_ui').write_bytes(data)
        (m.HERE/'manifest.json').write_text(json.dumps({'remote_ui_sha256':m.digest(data)}))
        self.args=SimpleNamespace(backup_root=str(m.HERE/'backups'))
    def tearDown(self):m.HERE,m.BASE_SHA=self.old;self.tmp.cleanup()
    def test_install_restore(self):
        r=Fake();s=r.read('/data/remote_settings.conf');m.install(r,self.args)
        self.assertEqual(r.read('/data/remote_settings.conf'),s)
        self.assertEqual(len(list((m.HERE/'backups').glob('*/backup.json'))),1)
        m.restore(r);self.assertEqual(r.read('/data/remote_ui'),b'he7.1')
    def test_wrong_baseline(self):
        r=Fake();r.files['/data/remote_ui']=b'other'
        with self.assertRaises(RuntimeError):m.install(r,self.args)
        self.assertEqual(r.activated,0)
    def test_bad_package(self):
        r=Fake();(m.HERE/'remote_ui').write_bytes(b'wrong')
        with self.assertRaises(RuntimeError):m.install(r,self.args)
        self.assertEqual(r.activated,0)
    def test_upload_failure(self):
        r=Fake();r.fail_upload=True
        with self.assertRaises(RuntimeError):m.install(r,self.args)
        self.assertEqual(r.activated,0)
    def test_failed_start_rolls_back(self):
        r=Fake();r.fail_verify=True
        with self.assertRaises(RuntimeError):m.install(r,self.args)
        self.assertEqual(r.read('/data/remote_ui'),b'he7.1');self.assertEqual(r.activated,2)
    def test_bad_backup(self):
        r=Fake();r.files[m.BACKUP+'/remote_ui']=b'corrupt'
        with self.assertRaises(RuntimeError):m.restore(r)
        self.assertEqual(r.activated,0)
    def test_repeated_install(self):
        r=Fake();m.install(r,self.args);m.install(r,self.args);self.assertEqual(r.activated,1)
if __name__=='__main__':unittest.main()
