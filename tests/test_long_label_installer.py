import sys,json,hashlib,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools/hebrew'))
import install_long_labels as m
class Fake:
    def __init__(self,kind):
        self.kind=kind;self.name='hub_rf' if kind=='hub' else 'remote_ui';self.path='/'+self.name
        self.backup='/backup';self.stage=self.path+'.new';self.old=(kind+' old').encode()
        self.files={self.path:self.old};self.activations=0;self.writes=0;self.fail=False;self.bad_verify=False
    def preflight(self):pass
    def free_space(self,size):pass
    def read(self,p):return self.files[p]
    def sha(self,p):return m.digest(self.read(p))
    def run(self,c):return b''
    def upload(self,p,data,executable=False):
        if self.fail:raise RuntimeError('upload failed')
        self.writes+=1;self.files[p]=data
    def activate(self):self.files[self.path]=self.files.pop(self.stage);self.activations+=1
    def verify(self,expected):
        if self.bad_verify and self.files[self.path]!=self.old:raise RuntimeError('new process failed')
        assert m.digest(self.files[self.path])==expected
class Tests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.saved=(m.HERE,m.HUB_MD5,m.REMOTE_SHA)
        m.HERE=Path(self.temp.name);self.cs=[Fake('hub'),Fake('remote')]
        m.HUB_MD5=hashlib.md5(self.cs[0].old).hexdigest();m.REMOTE_SHA=m.digest(self.cs[1].old)
        self.manifest={}
        for c in self.cs:
            data=(c.kind+' new').encode();(m.HERE/c.name).write_bytes(data);self.manifest[c.name+'_sha256']=m.digest(data)
        self.args=SimpleNamespace(backup_root=str(m.HERE/'backups'))
    def tearDown(self):m.HERE,m.HUB_MD5,m.REMOTE_SHA=self.saved;self.temp.cleanup()
    def test_install_restore(self):
        m.install(self.cs,self.args,self.manifest)
        for c in self.cs:self.assertEqual(c.activations,1)
        m.restore(self.cs)
        for c in self.cs:self.assertEqual(c.read(c.path),c.old)
    def test_second_baseline_rejected_before_first_write(self):
        self.cs[1].files[self.cs[1].path]=b'wrong'
        with self.assertRaises(RuntimeError):m.install(self.cs,self.args,self.manifest)
        self.assertTrue(all(c.writes==0 for c in self.cs))
    def test_corrupt_binary(self):
        self.manifest['remote_ui_sha256']='bad'
        with self.assertRaises(RuntimeError):m.install(self.cs,self.args,self.manifest)
        self.assertTrue(all(c.writes==0 for c in self.cs))
    def test_second_upload_failed_no_activation(self):
        self.cs[1].fail=True
        with self.assertRaises(RuntimeError):m.install(self.cs,self.args,self.manifest)
        self.assertTrue(all(c.activations==0 for c in self.cs))
    def test_second_process_failed_both_rolled_back(self):
        self.cs[1].bad_verify=True
        with self.assertRaises(RuntimeError):m.install(self.cs,self.args,self.manifest)
        for c in self.cs:self.assertEqual(c.read(c.path),c.old)
if __name__=='__main__':unittest.main()
