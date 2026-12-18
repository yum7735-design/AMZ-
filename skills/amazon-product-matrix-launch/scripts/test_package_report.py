#!/usr/bin/env python3
from pathlib import Path
from base64 import b64decode
from hashlib import sha256
from bs4 import BeautifulSoup
import json,unittest,tempfile
from package_report import build,PackageError,validate_text

PNG=b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jYt0AAAAASUVORK5CYII=')
class PackagingTests(unittest.TestCase):
 def setUp(self):
  parent=Path.cwd()/'.skill-validation';parent.mkdir(exist_ok=True);self.temp=tempfile.TemporaryDirectory(dir=parent);self.root=Path(self.temp.name);self.project=self.root/'项目';self.project.mkdir();self.manifest=self.root/'manifest.json';self.output=self.root/'offline.html'
  (self.project/'pic.png').write_bytes(PNG)
  (self.project/'theme.css').write_text('body{background-image:url("pic.png")}',encoding='utf-8')
  (self.project/'main.html').write_text('<!doctype html><html><head><title>测试方案</title><link rel="stylesheet" href="theme.css"></head><body><main><h1>新品方案</h1><a href="listing.html#spec">Listing</a><a href="raw.json">原始数据</a><img src="pic.png" alt="合成图"></main></body></html>',encoding='utf-8')
  (self.project/'listing.html').write_text('<!doctype html><html><head><title>Listing</title></head><body><h1 id="spec">适配规格</h1><a href="main.html#modules">返回</a><img src="pic.png"></body></html>',encoding='utf-8')
  (self.project/'model.xlsx').write_bytes(b'PK\x03\x04synthetic-download-payload')
  (self.project/'raw.json').write_text('{"not_for_delivery":true}',encoding='utf-8')
  self.config={'root':'项目','source':'项目/main.html','title':'离线方案','attachments':[{'path':'项目/listing.html','title':'附件 </script> 标题'},{'path':'项目/model.xlsx'},{'path':'项目/raw.json'}],'exclude_names':['raw.json']}
 def tearDown(self):self.temp.cleanup()
 def write(self):self.manifest.write_text(json.dumps(self.config,ensure_ascii=False),encoding='utf-8')
 def test_exact_attachments_bytes_and_navigation(self):
  self.write();r=build(self.manifest,self.output);self.assertEqual(r['embedded_files'],2);self.assertEqual(r['embedded_html_documents'],1)
  text=self.output.read_text(encoding='utf-8');self.assertNotIn(chr(92)+'n',text[:60])
  d=BeautifulSoup(text,'html.parser');reg=json.loads(d.select_one('#offline-file-data').string);self.assertEqual({x['name'] for x in reg.values()},{'listing.html','model.xlsx'})
  l=next(x for x in reg.values() if x['name']=='listing.html');self.assertEqual(l['title'],'附件 </script> 标题');self.assertIn('data:image/png;base64,',b64decode(l['data']).decode());self.assertIn('data:image/png;base64,',str(d.find('style')))
  file=next(x for x in reg.values() if x['name']=='model.xlsx');self.assertEqual(b64decode(file['data']),(self.project/'model.xlsx').read_bytes());self.assertEqual(validate_text(text)['validation'],'passed')
  raw=next(a for a in d.find_all('a') if a.get_text()=='原始数据');self.assertFalse(raw.has_attr('href'))
 def test_outside_root_automatic_resource_fails(self):
  (self.root/'outside.png').write_bytes(PNG);f=self.project/'main.html';f.write_text(f.read_text(encoding='utf-8').replace('src="pic.png"','src="../outside.png"'),encoding='utf-8');self.write()
  with self.assertRaises(PackageError):build(self.manifest,self.output)
  self.assertFalse(self.output.exists())
 def test_remote_automatic_resource_fails(self):
  f=self.project/'main.html';f.write_text(f.read_text(encoding='utf-8').replace('src="pic.png"','src="https://example.com/pic.png"'),encoding='utf-8');self.write()
  with self.assertRaises(PackageError):build(self.manifest,self.output)
 def test_bad_fragment_fails(self):
  f=self.project/'main.html';f.write_text(f.read_text(encoding='utf-8').replace('#spec','#missing'),encoding='utf-8');self.write()
  with self.assertRaises(PackageError):build(self.manifest,self.output)
 def test_cannot_overwrite_input(self):
  self.write();original=(self.project/'main.html').read_bytes()
  with self.assertRaises(PackageError):build(self.manifest,self.project/'main.html')
  self.assertEqual((self.project/'main.html').read_bytes(),original)
if __name__=='__main__':unittest.main()
