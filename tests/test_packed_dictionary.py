"""The packed detail store compresses every page against one shared 32 KB deflate dictionary.

Dec 8 2026: the top-ranked server page grew to 45.9 KB, the dictionary became that page's last 32 KB,
the shared <head>/header fell out of it, and every page compressed 3.4x worse (pages.bin 129 MB on Dec 7,
298 MB on Dec 8: ReleaseError 'Function package byte budget exceeded', so nothing deployed)."""
import contextlib,datetime,io,json,pathlib,shutil,tempfile,unittest
from registry_collect import collect,OFFICIAL
from release_pipeline import build

SOURCE=pathlib.Path(__file__).resolve().parents[1]
RECENT=(datetime.datetime.now(datetime.timezone.utc)-datetime.timedelta(days=1)).isoformat().replace('+00:00','Z')


def server(name,words):
 return {'server':{'name':name,'title':name.split('/')[-1],'description':'Publisher declaration','version':'1.0.0','packages':[],
  'remotes':[{'type':'streamable-http','url':f'https://{name.split("/")[-1]}.example.com/mcp','headers':[{'name':f'X-Header-{i}','description':' '.join(f'w{i}x{j}' for j in range(words)),'isRequired':True} for i in range(40)]}] if words else []},
  '_meta':{OFFICIAL:{'isLatest':True,'status':'active','publishedAt':RECENT}}}


class PackedDictionary(unittest.TestCase):
 def build(self,servers):
  root=pathlib.Path(self.enterContext(tempfile.TemporaryDirectory()));repo=root/'repo';repo.mkdir();capture=root/'capture';out=root/'built'
  page=json.dumps({'servers':servers,'metadata':{'count':len(servers)}}).encode()
  with contextlib.redirect_stdout(io.StringIO()):collect(capture,fetch=lambda _:page,delay=0)
  for f in ['index.source.html','packed_pages.js','vercel.json','style.css','app.js']:shutil.copyfile(SOURCE/f,repo/f)
  (repo/'route-history.json').write_text(json.dumps({'schema_version':1,'routes':{}}))
  with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):build(capture,out,repo)
  func=out/'.vercel/output/functions/details.func'
  return (func/'dictionary.bin').read_bytes(),json.loads((func/'pages.json').read_text())

 def test_dictionary_keeps_the_shared_page_head_when_every_page_is_over_32kb(self):
  dictionary,pages=self.build([server(f'org.example/big-{i}',60) for i in range(3)])
  self.assertTrue(all(p['bytes']>32768 for p in pages.values()),[p['bytes'] for p in pages.values()])
  self.assertLessEqual(len(dictionary),32768)
  self.assertTrue(dictionary.startswith(b'<!DOCTYPE html>'),dictionary[:60])
  self.assertTrue(dictionary.rstrip().endswith(b'</html>'),dictionary[-60:])

 def test_dictionary_is_a_whole_page_when_the_top_page_is_over_32kb(self):
  # Rows render newest first, then by name descending: zz-big is the first page rendered, as io-github-rgdevment-tisty (45.9 KB) was on Dec 8.
  dictionary,pages=self.build([server('org.example/zz-big',60)]+[server(f'org.example/small-{i}',0) for i in range(3)])
  first=min(pages.values(),key=lambda p:p['offset'])
  self.assertGreater(first['bytes'],32768)
  self.assertTrue(dictionary.startswith(b'<!DOCTYPE html>'),dictionary[:60])
  self.assertTrue(dictionary.rstrip().endswith(b'</html>'))
  self.assertIn(len(dictionary),{p['bytes'] for p in pages.values() if p['bytes']<=32768})


if __name__=='__main__':unittest.main()
