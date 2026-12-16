import contextlib,datetime,gzip,io,json,pathlib,shutil,subprocess,tempfile,unittest
from registry_collect import collect,OFFICIAL
from release_pipeline import build,verify_package,ReleaseError,stable_slugs,MAX_PACKAGE_BYTES
from build_data import generate_details

SOURCE=pathlib.Path(__file__).resolve().parents[1]
RECENT=(datetime.datetime.now(datetime.timezone.utc)-datetime.timedelta(days=1)).isoformat().replace('+00:00','Z')
def source_page():
 return json.dumps({'servers':[{'server':{'name':'org.example/current','title':'Current </script><script>alert(1)</script>','description':'Publisher declaration of a documented server that runs read-only queries','version':'1.0.0','packages':[]},'_meta':{OFFICIAL:{'isLatest':True,'status':'active','publishedAt':RECENT}}},{'server':{'name':'org.example/removed','version':'1.0.0'},'_meta':{OFFICIAL:{'isLatest':True,'status':'deleted'}}}],'metadata':{'count':2}}).encode()
class ReviewedRelease(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=pathlib.Path(self.temp.name);self.repo=self.root/'repo';self.repo.mkdir();self.capture=self.root/'capture';self.out=self.root/'built'
  with contextlib.redirect_stdout(io.StringIO()):collect(self.capture,fetch=lambda _:source_page(),delay=0)
  for f in ['index.source.html','packed_pages.js','vercel.json','style.css','app.js']:shutil.copyfile(SOURCE/f,self.repo/f)
  (self.repo/'route-history.json').write_text(json.dumps({'schema_version':1,'routes':{'original-current':{'name':'org.example/current','title':'Original current'},'removed':{'name':'org.example/removed','title':'Removed'},'missing':{'name':'org.example/absent','title':'Absent'}}}))
 def build(self):
  # org.example/current is in the high-value index tier; the tier policy itself is tests/test_index_tier_policy.py.
  signals=self.root/'signals.json.gz';signals.write_bytes(gzip.compress(json.dumps({'schema_version':1,'servers':{'org.example/current':{'npm_weekly':5000}}}).encode()))
  with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):return build(self.capture,self.out,self.repo,signals=signals)
 def test_full_union_is_retained_with_explicit_status(self):
  m=self.build();self.assertEqual(m['routes'],3);self.assertEqual(m['historical_routes_missing'],[]);self.assertEqual(m['snapshot']['search_records'],1);self.assertEqual(m['snapshot']['deleted_records'],1)
  pages=json.loads((self.out/'.vercel/output/functions/details.func/pages.json').read_text());self.assertEqual(pages['missing']['state'],'unobserved_reference');self.assertEqual(pages['removed']['state'],'deleted_reference');self.assertEqual(pages['original-current']['identity'],'org.example/current')
 def test_current_identity_keeps_old_slug_and_new_collision_gets_distinct_slug(self):
  history={'routes':{'org-example-current':{'name':'some/other'},'original-current':{'name':'org.example/current'}}};rows=[{'name':'org.example/current'},{'name':'org/example/current'}];r=stable_slugs(rows,history);self.assertEqual(r['org.example/current'],'original-current');self.assertNotEqual(r['org/example/current'],'org-example-current');self.assertEqual(len(set(r.values())),2)
 def test_output_is_new_and_no_private_asset_is_included(self):
  (self.repo/'.env').write_text('SECRET=private-test');(self.repo/'private.json').write_text('private-test');m=self.build();self.assertNotIn('private-test',''.join(p.read_text(errors='ignore') for p in (self.out/'.vercel/output/static').rglob('*') if p.is_file()))
  with self.assertRaises(ReleaseError):self.build()
 def test_package_detects_static_mutation_and_unlisted_file(self):
  self.build();p=self.out/'.vercel/output/static/app.js';original=p.read_bytes();p.write_text('changed')
  with self.assertRaises(ReleaseError):verify_package(self.out)
  p.write_bytes(original);(p.parent/'private.json').write_text('private')
  with self.assertRaises(ReleaseError):verify_package(self.out)
 def test_changed_route_state_and_duplicate_prior_inventory_are_rejected(self):
  import hashlib
  self.build()
  for name,body in [('route-history.json',b'{"schema_version":1,"routes":{}}'),('previous-route-slugs.json',b'["removed","removed","removed"]')]:
   p=self.out/name;original=p.read_bytes();p.write_bytes(body)
   with self.assertRaisesRegex(ReleaseError,'state hash mismatch'):verify_package(self.out)
   manifest=json.loads((self.out/'package-manifest.json').read_text());old=manifest['state_files'][name]
   manifest['state_files'][name]={'sha256':hashlib.sha256(body).hexdigest(),'bytes':len(body)};(self.out/'package-manifest.json').write_text(json.dumps(manifest))
   with self.assertRaisesRegex(ReleaseError,'identities differ|duplicates'):verify_package(self.out)
   p.write_bytes(original);manifest['state_files'][name]=old;(self.out/'package-manifest.json').write_text(json.dumps(manifest))
 def test_ai_page_lists_only_files_the_package_ships(self):
  import ai_page,re
  self.build();static=self.out/'.vercel/output/static'
  page=(static/'ai/index.html').read_text()
  for path,_ in ai_page.files('2026-12-01'):
   if '{' in path:continue
   self.assertTrue((static/path.lstrip('/')).is_file(),path)
   self.assertIn('>'+path+'<',page)
  ai=json.loads((static/'.well-known/ai.json').read_text())
  self.assertEqual({f['path'] for f in ai['files']},{p for p,_ in ai_page.files('x')})
  robots=(static/'robots.txt').read_text()
  self.assertNotIn('Disallow',robots);self.assertIn('Sitemap: https://getmcpindex.com/sitemap.xml',robots)
  for bot in ('GPTBot','ClaudeBot','PerplexityBot','Google-Extended'):self.assertIn('User-agent: '+bot,robots)
  self.assertTrue((static/'llms-full/index.txt').read_text().count('/llms-full/')>=1)
  self.assertIn('getmcpindex.com',(static/'.well-known/security.txt').read_text())
  routes=json.loads((self.out/'.vercel/output/config.json').read_text())['routes']
  self.assertIn({'src':'/ai/?','dest':'/ai/index.html'},routes)
  for h in ('mcp.kymatalabs.com','mcp-index-steel.vercel.app'):self.assertIn({'src':'/(.*)','has':[{'type':'host','value':h}],'status':308,'headers':{'Location':'https://getmcpindex.com/$1'}},routes[:2])
  self.assertFalse(any('techtalevisions' in json.dumps(r) for r in routes))
 def test_current_discovery_targets_match_canonicals_and_exclude_noindex(self):
  import re,zlib,xml.etree.ElementTree as ET
  self.build();root=self.out/'.vercel/output';static=root/'static'
  urls=[e.text for e in ET.parse(static/'sitemap.xml').iter('{http://www.sitemaps.org/schemas/sitemap/0.9}loc')]
  hub_urls={'https://getmcpindex.com/'+p+'/' for p in ('categories','servers','remote','stats','ai','about','contact','editorial-policy','terms','advertising','corrections','privacy','best-mcp-servers','claude-code','cursor','codex','chatgpt','gemini','top-mcp-servers','new-mcp-servers','mcp-clients','model-context-protocol','what-is-webmcp','state-of-mcp','badge')}
  hub_urls|={u for u in urls if '/guides/' in u or '/state-of-mcp/' in u}
  # Only high-value-tier servers are in the sitemap. Deleted and noindex references stay out.
  self.assertEqual(set(urls),{'https://getmcpindex.com/','https://getmcpindex.com/s/original-current'}|hub_urls)
  for u in hub_urls:
   page=(static/(u.split('.com/')[1]+'index.html')).read_text();self.assertIn('<link rel="canonical" href="'+u+'">',page);self.assertNotIn('noindex',page)
  hub=(static/'categories/index.html').read_text();self.assertIn('<link rel="canonical" href="https://getmcpindex.com/categories/">',hub);self.assertNotIn('noindex',hub)
  self.assertNotIn('https://getmcpindex.com/privacy.html',urls)
  self.assertIn('href="/s/original-current"',(static/'index.html').read_text())
  func=root/'functions/details.func';pages=json.loads((func/'pages.json').read_text());pack=(func/'pages.bin').read_bytes();dictionary=(func/'dictionary.bin').read_bytes()
  for slug,row in pages.items():
   dec=zlib.decompressobj(-15,zdict=dictionary);body=dec.decompress(pack[row['offset']:row['offset']+row['length']]).decode()
   canonical=re.search(r'<link rel="canonical" href="([^"]+)"',body).group(1)
   if row['state']=='historical_alias':
    self.assertNotIn('noindex',body); self.assertIn(canonical,urls)
   elif row['state'] in ('current','extended') and 'noindex' not in body: self.assertIn(canonical,urls)
   else: self.assertNotIn(canonical,urls);self.assertIn('noindex,follow',body)
  self.assertIn('original-current',pages)
 def test_streamed_renderer_matches_file_renderer_without_temporary_html(self):
  self.build();static=self.out/'.vercel/output/static';data=json.loads((static/'data.json').read_text());disk=self.root/'disk-render';stream=self.root/'stream-render';seen={}
  with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
   generate_details(data,str(disk),set())
   generate_details(data,str(stream),set(),page_sink=lambda slug,body:seen.setdefault(slug,body))
  self.assertEqual(set(seen),{'original-current'})
  for slug,body in seen.items(): self.assertEqual(body,(disk/'s'/slug/'index.html').read_bytes())
  self.assertFalse(stream.exists());self.assertFalse(list(self.out.glob('mcp-html-*')))
 def test_streamed_alias_retains_exact_current_body(self):
  import zlib
  p=self.repo/'route-history.json';history=json.loads(p.read_text());history['routes']['zz-alias']={'name':'org.example/current','title':'Old alias'};p.write_text(json.dumps(history));self.build()
  func=self.out/'.vercel/output/functions/details.func';pages=json.loads((func/'pages.json').read_text());raw=(func/'pages.bin').read_bytes();dictionary=(func/'dictionary.bin').read_bytes()
  def decode(slug):
   row=pages[slug];d=zlib.decompressobj(-15,zdict=dictionary);return d.decompress(raw[row['offset']:row['offset']+row['length']])
  self.assertEqual(pages['zz-alias']['state'],'historical_alias');self.assertEqual(decode('zz-alias'),decode('original-current'));verify_package(self.out)
 def test_incomplete_capture_cannot_create_package(self):
  p=self.capture/'receipt.json';j=json.loads(p.read_text());j['complete']=False;p.write_text(json.dumps(j))
  with self.assertRaises(ValueError):self.build()
  self.assertFalse(self.out.exists())
 def test_real_node_handler_preserves_html_and_rejects_unknown_input(self):
  self.build();script=SOURCE/'tests/packed-pages.test.cjs'
  run=subprocess.run(['node',str(script),str(self.out/'.vercel/output/functions/details.func/index.js')],capture_output=True,text=True,timeout=20)
  self.assertEqual(run.returncode,0,run.stdout+run.stderr)
 def test_client_and_static_snapshot_are_bound(self):
  m=self.build();html=(self.out/'.vercel/output/static/index.html').read_text();self.assertIn(m['snapshot']['data_sha256'],html);self.assertIn('cursor traversal completed',html.lower());self.assertNotIn('Completeness unverified; refresh paused',html)
 def test_provider_function_and_package_are_bounded(self):
  m=self.build();self.assertLess(len(m['files']),1600);self.assertLess(sum(x['bytes'] for x in m['files']),MAX_PACKAGE_BYTES);self.assertEqual(json.loads((self.out/'.vercel/output/functions/details.func/.vc-config.json').read_text())['maxDuration'],5)
 def test_live_verifier_rejects_noindex_even_when_bytes_match(self):
  import hashlib
  from verify_release import verify
  self.build();root=self.out/'.vercel/output/static'
  def response(url,method):
   raw=(root/'index.html').read_bytes()
   return 200,{'X-Content-Type-Options':'nosniff','Content-Security-Policy':"frame-ancestors 'none'",'X-Robots-Tag':'noindex'},raw
  with self.assertRaisesRegex(ReleaseError,'noindex'):verify(self.out,'https://getmcpindex.com',self.root/'verify.json',fetcher=response,delay=0)
  self.assertEqual(json.loads((self.root/'verify.json').read_text())['status'],'failed')
 def test_live_verifier_rejects_wrong_target_before_network(self):
  from verify_release import verify
  self.build()
  with self.assertRaisesRegex(ReleaseError,'host'):verify(self.out,'https://example.com',self.root/'verify.json',fetcher=lambda *a: self.fail('network'))
 def test_publisher_never_promotes_failed_candidate(self):
  from publish_release import publish
  self.build();calls=[]
  def runner(args,*rest):
   calls.append(args[0])
   return {'status':'ok','deployment':{'id':'dpl_fixture','url':'https://mcp-index-fixture-techtalevisions-projects.vercel.app'}} if args[0]=='deploy' else {'id':'dpl_fixture','name':'mcp-index','target':'production','readyState':'READY','url':'old.vercel.app'}
  def checker(*args):raise ReleaseError('fixture response mismatch')
  with self.assertRaisesRegex(ReleaseError,'fixture'):publish(self.out,self.root/'receipts',True,runner=runner,checker=checker,root=self.repo,state_checker=lambda *a:None)
  self.assertEqual(calls,['inspect','deploy','inspect'])
 def test_publisher_rolls_back_failed_production_verification(self):
  from publish_release import publish
  self.build();calls=[]
  def runner(args,*rest):
   calls.append(args[0])
   return {'status':'ok','deployment':{'id':'dpl_fixture','url':'https://mcp-index-fixture-techtalevisions-projects.vercel.app'}} if args[0]=='deploy' else {'id':'dpl_fixture','name':'mcp-index','target':'production','readyState':'READY','url':'old.vercel.app'}
  def checker(package,origin,*rest):
   if origin=='https://getmcpindex.com':raise ReleaseError('fixture public mismatch')
   return {'status':'passed'}
  with self.assertRaisesRegex(ReleaseError,'fixture'):publish(self.out,self.root/'receipts',True,runner=runner,checker=checker,root=self.repo,state_checker=lambda *a:None,state_writer=lambda *a:{'durable_revision':'fixture'})
  self.assertEqual(calls,['inspect','deploy','inspect','inspect','promote','inspect','rollback'])
 def test_publisher_default_preserves_production(self):
  from publish_release import publish
  self.build();calls=[]
  def runner(args,*rest):
   calls.append(args[0]);return {'status':'ok','deployment':{'id':'dpl_fixture','url':'https://mcp-index-fixture-techtalevisions-projects.vercel.app'}} if args[0]=='deploy' else {'id':'dpl_fixture','name':'mcp-index','target':'production','readyState':'READY','url':'old.vercel.app'}
  r=publish(self.out,self.root/'receipts',runner=runner,checker=lambda *a:{'status':'passed'},root=self.repo)
  self.assertFalse(r['promoted']);self.assertEqual(calls,['inspect','deploy','inspect'])
 def test_changed_stylesheet_cannot_publish(self):
  from publish_release import publish
  self.build();(self.repo/'style.css').write_text('different')
  with self.assertRaisesRegex(ReleaseError,'source inputs'):publish(self.out,self.root/'receipts',root=self.repo,runner=lambda *a:self.fail('network'))
 def test_first_promotion_checks_all_old_routes_and_stops_on_state_push_failure(self):
  from publish_release import publish
  from publication_state import BOOTSTRAP_DEPLOYMENT
  self.build();calls=[];checks=[]
  def runner(args,*rest):
   calls.append(args[0]);identity=BOOTSTRAP_DEPLOYMENT if args[1]=='https://getmcpindex.com' else 'dpl_fixture'
   return {'deployment':{'id':'dpl_fixture','url':'https://mcp-index-fixture-techtalevisions-projects.vercel.app'}} if args[0]=='deploy' else {'id':identity,'name':'mcp-index','target':'production','readyState':'READY','url':'old.vercel.app'}
  def persist(*a):raise ReleaseError('state push failed')
  for i,prior in enumerate([None,{'status':'candidate_verified_pending_promotion'}]):
   with self.assertRaisesRegex(ReleaseError,'state push'):publish(self.out,self.root/('receipts-'+str(i)),True,root=self.repo,runner=runner,checker=lambda *a:checks.append(a[3]),state_checker=lambda *a:prior,state_writer=persist)
  self.assertEqual(checks,[True,True]);self.assertNotIn('promote',calls)
 def test_promote_and_rollback_name_the_team_scope(self):
  # vercel promote/rollback ignore .vercel/project.json; without --scope the CLI
  # answers "Deployment belongs to a different team" (2026-11-07, -08, -25 runs).
  from publish_release import publish
  self.build();calls=[]
  def runner(args,*rest):
   calls.append(args);return {'deployment':{'id':'dpl_fixture','url':'https://mcp-index-fixture-techtalevisions-projects.vercel.app'}} if args[0]=='deploy' else {'id':'dpl_fixture','name':'mcp-index','target':'production','readyState':'READY','url':'old.vercel.app'}
  def checker(package,origin,*a):
   if origin=='https://getmcpindex.com':raise ReleaseError('public mismatch')
  with self.assertRaisesRegex(ReleaseError,'public mismatch'):publish(self.out,self.root/'receipts',True,root=self.repo,runner=runner,checker=checker,state_checker=lambda *a:None,state_writer=lambda *a:{'durable_revision':'fixture'})
  team=json.loads((self.out/'package-manifest.json').read_text())['target_team']
  for verb in ('promote','rollback'):
   args=[a for a in calls if a[0]==verb][0];self.assertEqual(args[args.index('--scope')+1],team)
 def test_rollback_cannot_replace_a_newer_production(self):
  from publish_release import publish
  self.build();calls=[]
  def runner(args,*rest):
   calls.append(args[0]);identity='dpl_other' if 'promote' in calls and args[0]=='inspect' else 'dpl_fixture'
   return {'deployment':{'id':'dpl_fixture','url':'https://mcp-index-fixture-techtalevisions-projects.vercel.app'}} if args[0]=='deploy' else {'id':identity,'name':'mcp-index','target':'production','readyState':'READY','url':'old.vercel.app'}
  def checker(package,origin,*a):
   if origin=='https://getmcpindex.com':raise ReleaseError('public mismatch')
  with self.assertRaisesRegex(ReleaseError,'public mismatch'):publish(self.out,self.root/'receipts',True,root=self.repo,runner=runner,checker=checker,state_checker=lambda *a:None,state_writer=lambda *a:{'durable_revision':'fixture'})
  self.assertNotIn('rollback',calls)
  self.assertEqual(json.loads((self.root/'receipts/release.json').read_text())['status'],'production_changed_requires_reconciliation')
 def test_large_static_catalog_has_bounded_sequential_navigation(self):
  from render_catalog import render
  data={'generated_at':'2026-11-06T00:00:00Z','servers':[{'name':'test/'+str(i),'title':'Test','slug':'test-'+str(i)} for i in range(1201)]}
  root=self.root/'navigation';root.mkdir();(root/'data.json').write_text(json.dumps(data));render(root,(self.repo/'index.source.html').read_text())
  import re
  html=(root/'catalog/5/index.html').read_text();nav=re.search(r'<nav aria-label="Catalog pages".*?</nav>',html).group()
  self.assertIn('/catalog/4/',nav);self.assertIn('/catalog/6/',nav);self.assertIn('/catalog/11/',nav);self.assertLess(nav.count('<a '),10)
  self.assertIn('position:static',nav);self.assertIn('z-index:auto',nav)
if __name__=='__main__':unittest.main()
