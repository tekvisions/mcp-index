"""Reviewed MCP build path. Never deploys, commits, or removes a prior release.

Produces immutable Build Output API v3 artifacts from a hash-bound completed
registry traversal. Pre-rendered detail HTML is packed behind a read-only
function to bound provider upload count without dropping public routes.
"""
import argparse, collections, datetime, gzip, hashlib, html, json, pathlib, re, shlex, shutil, sys, tempfile, zlib
import build_data as legacy
import mirror
import registry_collect
from render_catalog import render
import hubs, ai_page, trust_pages, intent_pages, sitemap_pages, ranking_pages
import guides
import state_report, badge_page

ROOT=pathlib.Path(__file__).resolve().parent
SITE='https://getmcpindex.com'
MAX_RECORDS=60000
# Publication filter (owner decision 2026-11-25): list only servers the registry
# marks active AND whose latest version was updated within RECENCY_DAYS of the
# completed capture. Deleted, deprecated and older records are not listed; any
# of their URLs that were already published stay as labelled noindex references.
RECENCY_DAYS=30
HEADROOM_WARNING=0.85
# Indexable-page policy (2026-12-01): active servers last updated within
# INDEXABLE_DAYS that link a source repository, declare a package or remote and
# carry a real description get a full, indexable page and a sitemap entry even
# though only the RECENCY_DAYS window is listed in search. Everything else
# outside the window stays a labelled noindex reference.
INDEXABLE_DAYS=120
MAX_EXTENDED=25000
MIN_DESCRIPTION=40
# Total Build Output size. Ours, not Vercel's: build output has no total file
# cap (https://vercel.com/docs/limits). A Node.js function is limited to 250 MB
# uncompressed, including runtime layers (https://vercel.com/docs/functions/limitations).
# Promote run 47252230312 measured 232,384,367 package bytes and 137,270,669 in
# details.func. Run 51121711942 then packed 103,398 routes into one function:
# pages.bin 200,533,018 + pages.json 23,149,527 = 223,717,410 function bytes and
# 304,044,831 package bytes. Gzip cuts that index to 7,402,490 bytes. Eight
# prefix shards split pages.bin so the largest shard of that release is
# 33,886,639 bytes. Rebuild of the same capture: 288,465,580 package bytes,
# 1,584 files, largest function details-6.func 35,437,982 bytes, 103,398 routes.
# 400 MB package headroom covers catalog growth; Vercel has no total
# build-output cap while each function stays under 250 MB.
# 220 MB stays 30 MB under the 250 MB function limit.
MAX_PACKAGE_BYTES=400_000_000
MAX_FUNCTION_BYTES=220_000_000
DETAIL_SHARD_COUNT=8
# io-github-* is ~60% of packed bytes, so those slugs split on the next character.
# Groups are a fixed partition of [a-z0-9-]; routing regexes must match detail_shard.
_IGH_SHARDS=(('139imvy-',0),('25bdfhnsz',1),('0467cgjktuw',2),('8aelopqrx',3))
DICT_BYTES=32768  # zlib zdict and deflate window
DICT_SCAN=64  # rendered pages to look through for one that fits the dictionary whole
# The dictionary page must leave window room for each page's own shared <head>/header (~7 KB): a 32,413-byte
# dictionary on Dec 14 packed pages ~40% larger and overflowed the function budget. 28 KB keeps 4 KB of headroom.
DICT_PAGE_MAX=28_672
MAX_FILES=1600
# Reviewed successor redirects (Dec 13, 2026): a deprecated registry identity whose
# publisher named its active successor. The retained /s/<slug> URL stays in route
# history and in the package, stays out of the sitemap, and answers 301 to the
# successor's current page. Applied only while the old record is deprecated and the
# successor has a listed page in the same build.
DEPRECATED_SUCCESSORS={'io.github.Super-Artifacts/super-artifacts':'io.github.super-agent-os/super-artifacts',
 'io.github.Superbelt/super-artifacts':'io.github.super-agent-os/super-artifacts'}
# Former production hosts: every path 308s to the same path on the canonical host (site move).
# Per-deployment *-techtalevisions-projects.vercel.app URLs are untouched so candidates stay verifiable.
OLD_HOSTS=('mcp.kymatalabs.com','mcp-index-steel.vercel.app')
ASSETS=('style.css','app.js','site.js','terrain.js','gl.js','fonts/schibsted-grotesk-latin.woff2','fonts/fragment-mono-latin.woff2','fonts/instrument-serif-latin.woff2','fonts/instrument-serif-italic-latin.woff2','fonts/jetbrains-mono-latin.woff2','advertising.js','favicon.svg','favicon.ico','ads.txt','og.png','og-20261030.png','061be3a140873a0279322a63c48f10ef.txt')
class ReleaseError(ValueError): pass
def sha(b):return hashlib.sha256(b).hexdigest()
def encoded(x):return json.dumps(x,ensure_ascii=False,separators=(',',':')).encode()
def writejson(path,x):path.write_bytes(encoded(x))
def writegzjson(path,x):path.write_bytes(gzip.compress(encoded(x),mtime=0,compresslevel=9))
def detail_shard(slug):
 """Stable prefix shard for a public /s/<slug> route. Must match detail_shard_routes."""
 slug=clean_slug(slug)
 if slug.startswith('io-github-') and len(slug)>10:
  ch=slug[10]
  for chars,idx in _IGH_SHARDS:
   if ch in chars:return idx
  return 0
 if slug.startswith('com-'):
  return 4 if len(slug)>4 and slug[4] in '0123456789abcdefghijklm' else 5
 return 6 if slug[0]<='m' else 7
def detail_func_name(shard):
 if type(shard) is not int or not 0<=shard<DETAIL_SHARD_COUNT:raise ReleaseError('Invalid detail shard')
 return f'details-{shard}.func'
def detail_shard_routes():
 routes=[{'src':f'/s/(io-github-[{chars}][a-z0-9-]*)/?','dest':f'/details-{idx}?route=$1'} for chars,idx in _IGH_SHARDS]
 routes.append({'src':'/s/(io-github-[a-z0-9-]+)/?','dest':'/details-0?route=$1'})
 routes.append({'src':'/s/(com-[0-9a-m][a-z0-9-]*)/?','dest':'/details-4?route=$1'})
 routes.append({'src':'/s/(com-[n-z-][a-z0-9-]*)/?','dest':'/details-5?route=$1'})
 routes.append({'src':'/s/(com-)/?','dest':'/details-5?route=$1'})
 routes.append({'src':'/s/([a-m][a-z0-9-]*)/?','dest':'/details-6?route=$1'})
 routes.append({'src':'/s/([n-z0-9-][a-z0-9-]*)/?','dest':'/details-7?route=$1'})
 return routes
def detail_functions(root):
 root=pathlib.Path(root)
 functions=root/'functions' if (root/'functions').is_dir() else root
 found=sorted(p for p in functions.glob('details-*.func') if p.is_dir())
 legacy=functions/'details.func'
 if legacy.is_dir():found.append(legacy)
 if not found:raise ReleaseError('Missing detail functions')
 return found
def read_page_index(func):
 func=pathlib.Path(func)
 gz=func/'pages.json.gz'
 if gz.is_file():
  try:return json.loads(gzip.decompress(gz.read_bytes()))
  except (OSError,EOFError,json.JSONDecodeError) as error:raise ReleaseError('Unreadable detail index') from error
 path=func/'pages.json'
 if path.is_file():return json.loads(path.read_text())
 raise ReleaseError('Missing detail index')
def load_pages(output):
 pages={}
 for func in detail_functions(output):
  chunk=read_page_index(func)
  if not isinstance(chunk,dict):raise ReleaseError('Invalid detail index')
  overlap=set(pages)&set(chunk)
  if overlap:raise ReleaseError('Duplicate detail routes')
  pages.update(chunk)
 return pages
def dir_bytes(func):
 return sum(p.stat().st_size for p in pathlib.Path(func).iterdir() if p.is_file())
def source_binding(root):
 root=pathlib.Path(root)
 names=set(ASSETS)|{'index.source.html','vercel.json','.catalog-state.json.gz','publication-state.json'}
 names.update(p.name for p in root.iterdir() if p.is_file() and p.suffix in ('.py','.js'))
 files={name:sha((root/name).read_bytes()) for name in sorted(names) if (root/name).is_file()}
 files['route_identity_manifest']=sha(encoded(identity_manifest(root)))
 files['historical_badge_paths']=sha(encoded(sorted(p.name for p in (root/'badge').glob('*.svg'))))
 import subprocess
 revision=subprocess.run(['git','rev-parse','HEAD'],cwd=root,capture_output=True,text=True)
 return {'files':files,'revision':revision.stdout.strip() if revision.returncode==0 else None}
def clean_slug(s):
 if not isinstance(s,str) or not re.fullmatch('[a-z0-9-]{1,300}',s):raise ReleaseError('Invalid route slug')
 return s
def identity_manifest(root=ROOT):
 """Recover exact server identities from existing published HTML, not slugs."""
 saved=root/'route-history.json'
 if saved.exists():
  result=json.loads(saved.read_text())
  if result.get('schema_version')!=1:raise ReleaseError('Unknown route history schema')
  for slug,row in result['routes'].items():
   clean_slug(slug)
   if not isinstance(row.get('name'),str) or not row['name']:raise ReleaseError('Missing route identity')
  return result
 routes={}
 for p in sorted((root/'s').glob('*/index.html')):
  clean_slug(p.parent.name);raw=p.read_bytes();text=raw.decode()
  scripts=re.findall(r'<script type="application/ld\+json">(.*?)</script>',text,re.S)
  apps=[a for s in scripts for a in (json.loads(s) if s.lstrip().startswith('[') else [json.loads(s)]) if a.get('@type')=='SoftwareApplication']
  if len(apps)!=1 or not isinstance(apps[0].get('identifier'),str):raise ReleaseError('Cannot prove historical route identity: '+str(p))
  app=apps[0];routes[p.parent.name]={'name':app['identifier'],'title':app.get('name') or app['identifier'],'original_sha256':sha(raw),'observed_source':'ea77c400973804d67d826755ff51fcacf02fec99'}
 if not routes:raise ReleaseError('No historical route inventory')
 return {'schema_version':1,'routes':routes}

def stable_slugs(records,history):
 by_name=collections.defaultdict(list)
 for slug,row in history['routes'].items():by_name[row['name']].append(slug)
 used=set(history['routes']);result={}
 for row in sorted(records,key=lambda x:x['name']):
  name=row['name']
  if by_name[name]:slug=sorted(by_name[name])[0]
  else:
   slug=legacy.slugify(name)
   if slug in used:slug+='-'+sha(name.encode())[:12]
   if slug in used:raise ReleaseError('Unresolved stable identity collision')
  used.add(slug);row['slug']=clean_slug(slug);result[name]=slug
 return result

def exclusion(meta,now):
 """None when the record is listed, otherwise why it is not (deleted, deprecated, dormant)."""
 if meta['status']!='active':return meta['status']
 updated=meta.get('updatedAt') or meta.get('publishedAt')
 if not updated:return 'dormant'
 try:days=(now-datetime.datetime.fromisoformat(updated.replace('Z','+00:00'))).total_seconds()/86400
 except (ValueError,TypeError):raise ReleaseError('Invalid registry timestamp')
 return 'dormant' if days>RECENCY_DAYS else None

def make_row(server,meta,now):
 name=server['name'];title=server.get('title') or name.split('/')[-1];desc=server.get('description') or ''
 if not isinstance(title,str) or not isinstance(desc,str) or len(title)>2000 or len(desc)>20000:raise ReleaseError('Unbounded or invalid publisher text')
 packages=server.get('packages') or [];remotes=server.get('remotes') or []
 if not isinstance(packages,list) or not isinstance(remotes,list) or not all(isinstance(x,dict) for x in packages+remotes):raise ReleaseError('Invalid connection declarations')
 updated=meta.get('updatedAt') or meta.get('publishedAt');days=None
 if updated:
  try:days=(now-datetime.datetime.fromisoformat(updated.replace('Z','+00:00'))).total_seconds()/86400
  except (ValueError,TypeError):raise ReleaseError('Invalid registry timestamp')
  if days < -1/288:raise ReleaseError('Future registry timestamp')
 published=meta.get('publishedAt');pd=None
 if published:
  try:pd=(now-datetime.datetime.fromisoformat(published.replace('Z','+00:00'))).total_seconds()/86400
  except (ValueError,TypeError):raise ReleaseError('Invalid publication timestamp')
 row={'name':name,'title':legacy.display_name(title,name),'description':desc,'version':server.get('version'),'registry_status':meta['status'],'status_message':meta.get('statusMessage'),
      'transport':legacy.transport_of(server),'registries':legacy.registries(server),
      'pkg_ids':{x['registryType']:x['identifier'] for x in packages if isinstance(x.get('registryType'),str) and isinstance(x.get('identifier'),str)},
      'packages':packages,'remotes':remotes,'repository':legacy.repository_for(name,server.get('repository')),
      'website':legacy.website_for(name,server.get('websiteUrl')),'published_at':published,'updated_at':updated,'is_latest':True,'updated_days':round(max(0,days),1) if days is not None else None,
      'health':'unknown' if days is None else 'active' if days<=30 else 'maintained' if days<=120 else 'stale','is_new':pd is not None and 0<=pd<=7,
      'category':legacy.category_for(name,title,desc)}
 legacy.apply_listing_overrides(row)
 return row

def indexable_extra(server,meta,now):
 """True for an active, outside-window record that still earns an indexable page."""
 if meta.get('status')!='active':return False
 updated=meta.get('updatedAt') or meta.get('publishedAt')
 if not updated:return False
 try:days=(now-datetime.datetime.fromisoformat(updated.replace('Z','+00:00'))).total_seconds()/86400
 except (ValueError,TypeError):return False
 if not RECENCY_DAYS<days<=INDEXABLE_DAYS:return False
 repo=server.get('repository');desc=server.get('description')
 return bool(isinstance(repo,dict) and legacy.safe_url(repo.get('url')) and (server.get('packages') or server.get('remotes')) and isinstance(desc,str) and len(desc.strip())>=MIN_DESCRIPTION)

def normalized(source,receipt,history,prior):
 rows=[];extended=[];now=datetime.datetime.fromisoformat(receipt['finished_at']);today=now.date().isoformat();excluded=collections.Counter()
 prior_rows={x['name']:x for x in prior.get('servers',[])} if prior.get('collection_scope')=='official-v0.1-latest-including-deleted' else {}
 for item in source:
  server=item['server'];meta=item['_meta'][registry_collect.OFFICIAL]
  reason=exclusion(meta,now)
  if reason:
   excluded[reason]+=1
   if reason=='dormant' and indexable_extra(server,meta,now):extended.append(make_row(server,meta,now))
   continue
  rows.append(make_row(server,meta,now))
 if not rows:raise ReleaseError('Empty catalog after the publication filter; keeping the previous release')
 if len(rows)>MAX_RECORDS:raise ReleaseError('Record budget exceeded by the publication filter: '+str(len(rows))+' > '+str(MAX_RECORDS))
 if len(rows)>HEADROOM_WARNING*MAX_RECORDS:print('::warning::Listed records '+str(len(rows))+' exceed '+str(int(HEADROOM_WARNING*100))+'% of the record budget '+str(MAX_RECORDS),flush=True)
 extended.sort(key=lambda x:(x['updated_at'] or '',x['name']),reverse=True);extended=extended[:MAX_EXTENDED]
 stable_slugs(rows+extended,history);rows.sort(key=lambda x:(x['updated_at'] or '',x['name']),reverse=True)
 for rank,row in enumerate(rows,1):
  rh=[p for p in prior_rows.get(row['name'],{}).get('rank_history',[]) if isinstance(p,dict) and type(p.get('rank')) is int and p.get('date','')<today][-89:]
  row.update(rank=rank,rank_prev=rh[-1]['rank'] if rh else None,rank_delta=rh[-1]['rank']-rank if rh else None,peak_rank=min([rank]+[p['rank'] for p in rh]),tracked_days=len(rh)+1,rank_history=rh+[{'date':today,'rank':rank}])
 cats=collections.Counter(x['category'] for x in rows)
 return {'generated_at':receipt['finished_at'],'generated_date':today,'source':'Official MCP Registry v0.1; publisher declarations','collection_complete':True,'collection_scope':'official-v0.1-latest-including-deleted',
         'collection_receipt_sha256':sha(encoded(receipt)),'server_count':len(rows),'registry_records':len(source),'deleted_count':excluded['deleted'],'deprecated_count':excluded['deprecated'],'outside_window_count':excluded['dormant'],
         'publication_filter':{'registry_status':'active','updated_within_days':RECENCY_DAYS},
         'new_this_week':sum(x['is_new'] for x in rows),'active_count':sum(x['health']=='active' for x in rows),'categories':sorted(cats),'category_counts':dict(cats),
         'new_names':[x['name'] for x in rows if x['is_new']][:12],'movers':[{'name':x['name'],'title':x['title'],'slug':x['slug'],'category':x['category'],'rank':x['rank'],'rank_delta':x['rank_delta'],'is_new':x['is_new']} for x in sorted(rows,key=lambda x:x['rank_delta'] or 0,reverse=True) if (x['rank_delta'] or 0)>0][:5],
         'servers':rows,'extended':extended}

def retained_page(slug,row,reason,date):
 e=lambda x:html.escape(str(x),quote=True)
 url=SITE+'/s/'+slug+'/'
 body=('<h1>'+e(row['title'])+'</h1><p class="d-name">'+e(row['name'])+'</p><section class="d-card"><h2 class="d-h">Historical registry reference</h2><p>'+e(reason)+'</p>'
  '<p>Current traversal completed <time datetime="'+e(date)+'">'+e(hubs.shell.human_at(date))+'</time>. This retained URL preserves the original server identity; it is not a recommendation or a working connection.</p>'
  '<p>Old install commands are withheld. Verify publisher identity, safety, availability and current documentation before using any server.</p><p><a href="/">Browse the current registry snapshot</a></p></section>')
 page=hubs.page(row['title']+' — historical registry reference | getmcpindex','Dated reference for a server no longer listed in the current official MCP registry snapshot.',url,[('Home',SITE+'/'),(row['title'],url)],body)
 return page.replace('<meta name="viewport"','<meta name="robots" content="noindex,follow"><meta name="viewport"',1).encode()

def updated_template(text):
 replacements={
  'Health · updated':'Registry freshness',
  'This legacy snapshot has no verified cursor-exhaustion receipt, so source completeness is unknown. Updates remain paused while the replacement publishing pipeline is validated.':'The snapshot is built only after the official latest-version cursor traversal completes. Only servers the registry marks active and updated within the last '+str(RECENCY_DAYS)+' days are listed; deleted, deprecated and older records are excluded, and their previously published URLs stay as labeled references. A moving registry is not an atomic census; listings are not independently tested.',
  'Completeness and current server availability are unverified.':'The declared latest-version traversal is complete; endpoint availability and safety are not independently verified.',
  'current availability and completeness are unverified.':'current availability and safety are not independently verified.',
  'completeness is unverified.':'latest-version traversal completed; runtime availability is unverified.',
  'Saved official-registry snapshot · source completeness unverified':'Official latest-version snapshot · cursor traversal verified',
  'Source completeness and current endpoint availability remain unverified. The daily refresh is paused pending validation of the replacement pipeline.':'The declared latest-version cursor traversal completed. Current endpoint availability and safety are not independently verified. Refresh is scheduled daily; the last successful snapshot date is shown.',
  'Saved snapshot; refresh paused':'Last successful snapshot shown · refresh scheduled daily'}
 for a,b in replacements.items():text=text.replace(a,b)
 return text

def write_llms(static,data):
 """llms.txt (summary, routes, limits) and llms-full.txt (one dated line per listed server)."""
 cats=sorted((data.get('category_counts') or {}).items(),key=lambda x:-x[1]);day=data['generated_date']
 head=('# getmcpindex\n\n> The searchable official MCP registry: every server the official Model Context Protocol registry marks active and updated within the last '+str(RECENCY_DAYS)+' days, with install commands, transports and dated registry facts. Published by Kymata Labs; refreshed daily. Listed servers in this snapshot: '+format(data['server_count'],',')+' (35,406+ on the 2026-12-03 read; the number below is this build).\n\n'
  'Snapshot: cursor traversal of registry.modelcontextprotocol.io completed '+data['generated_at']+'. Listed servers: '+format(data['server_count'],',')+' of '+format(data['registry_records'],',')+' registry records ('+format(data['deleted_count'],',')+' deleted, '+format(data['deprecated_count'],',')+' deprecated and '+format(data['outside_window_count'],',')+' not updated within '+str(RECENCY_DAYS)+' days are not listed). New this week: '+format(data['new_this_week'],',')+'.\n\n'
  '## How to use and cite\n- Each server page states its registry name, transport (local stdio or remote), publisher-declared package or endpoint, version, and published/updated dates.\n- Cite a server as: <title> (registry name), getmcpindex, '+SITE+'/s/<slug>, snapshot '+day+'.\n- Facts are publisher declarations from the official registry. Freshness is the registry timestamp, not GitHub adoption, safety review or tested availability. Nothing is executed or connected.\n\n'
  '## Routes\n- [Home and search]('+SITE+'/): the searchable official MCP registry. Full-text search with ?q=<term>, category and transport filters\n- [Best MCP servers]('+SITE+'/best-mcp-servers/): ranked by weekly npm downloads only, never a made-up score\n- [Claude Code]('+SITE+'/claude-code/), [Cursor]('+SITE+'/cursor/), [Codex]('+SITE+'/codex/), [ChatGPT]('+SITE+'/chatgpt/), [Gemini]('+SITE+'/gemini/): install hubs\n- [Search API]('+SITE+'/api/search?q={query}): read-only JSON for agents. POST /api/ai/stack and /api/ai/config answer from this catalog, or from Fireworks (FIREWORKS_API_KEY, default model accounts/fireworks/routers/glm-5p3-flash-us) when that key is set\n- [Catalog pages]('+SITE+'/catalog/2/): static, newest first, 120 servers per page\n- [Categories]('+SITE+'/categories/): one page per category at /category/<slug>/, dated counts, newest first\n- [Servers by product]('+SITE+'/servers/): /servers/<product>/ (e.g. github, postgres, playwright), marking vendor-namespace entries\n- [Remote servers]('+SITE+'/remote/): hosted MCP servers with declared endpoints\n- [Guides]('+SITE+'/guides/): add an MCP server to Claude Code, Claude Desktop, Cursor, Codex, Gemini CLI, OpenCode or ChatGPT; config JSON; MCP basics\n- [Registry statistics]('+SITE+'/stats/): dated counts by status, transport, package registry, category and day; JSON at /stats.json. The constellation reads those category counts\n- [State of the MCP registry]('+SITE+'/state-of-mcp/): weekly report with a dated permalink per week (/state-of-mcp/<yyyy>-w<ww>/): registry size, new server identities per week, categories, transports, package types, most downloaded and fastest-growing servers. Every week as JSON (/state-of-mcp/state-of-mcp.json) and CSV (/state-of-mcp/state-of-mcp.csv)\n- [README badge]('+SITE+'/badge/): "Listed on getmcpindex" badge for maintainers at /badge/listed/<slug>.svg (dark: /badge/listed-dark/<slug>.svg), linking to /s/<slug>\n- Server pages: '+SITE+'/s/<slug> (slug = lowercase registry name, non-alphanumerics collapsed to "-")\n- [Every listed server, one line each]('+SITE+'/llms-full.txt)\n- [Sitemap]('+SITE+'/sitemap.xml) index, demand-ordered, one chunk per 10,000 URLs, scaling to every listed server\n- [Snapshot provenance]('+SITE+'/snapshot.json) · [JSON feed]('+SITE+'/feed.json)\n\n'
  '## Categories (keyword-inferred)\n'+''.join('- '+c+': '+format(n,',')+'\n' for c,n in cats)+'\n'
  '## More from Kymata Labs\nOther products from the same publisher. They are not part of this index.\n- [Keyspoken](https://keyspoken.com/): On-device dictation for iPhone\n- [Kymata Health](https://kymatahealth.com/): Evidence-based health guides and calculators\n- [CrowLingo](https://crowlingo.org/): American crow call atlas\n- [Verse Made Simple](https://www.versemadesimple.com/): Bible verses in three reading styles\n- [PercentEase](https://percentease.com/): Percentage calculator\n- [Enzo Adventures](https://enzoadventures.com/): Comic stories and coloring books\n')
 (static/'llms.txt').write_text(head)
 clean=lambda s:' '.join(str(s or '').split())
 lines=[]
 for x in data['servers']:
  if not legacy.indexable(x):continue
  facts=[x.get('transport') or 'Unknown']
  facts+=[k+' '+clean(v) for k,v in sorted((x.get('pkg_ids') or {}).items())][:2]
  if x.get('version'):facts.append('v'+clean(x['version']))
  if x.get('updated_at'):facts.append('updated '+x['updated_at'][:10])
  lines.append('- ['+clean(x['title']).replace(']',')')+']('+SITE+'/s/'+x['slug']+'): '+clean(x['name'])+' — '+clean(x.get('description'))+' ('+'; '.join(facts)+')')
 (static/'llms-full.txt').write_text('# getmcpindex: every indexable MCP server page\n\nSnapshot '+data['generated_at']+' from the official MCP registry; '+format(len(lines),',')+' servers, newest registry update first. Format: [title](page): registry name — publisher description (transport; package; version; registry update date). Publisher declarations, not independently tested. Summary: '+SITE+'/llms.txt\n\n'+'\n'.join(lines)+'\n')

def load_signals(path):
 """Optional popularity signals (signals.py). Invalid or missing input means none."""
 if not path:return None,None
 try:
  raw=pathlib.Path(path).read_bytes();body=json.loads(gzip.decompress(raw))
  if body.get('schema_version')!=1 or not isinstance(body.get('servers'),dict):return None,None
  return body,sha(raw)
 except (OSError,ValueError,EOFError):return None,None

def attach_signals(rows,body):
 per=(body or {}).get('servers') or {}
 for row in rows:
  s=per.get(row['name'])
  if not isinstance(s,dict):continue
  g=s.get('github')
  if isinstance(g,dict) and isinstance(g.get('stars'),int):row['github']={k:g.get(k) for k in ('stars','forks','pushed_at','archived','license','fetched')}
  if isinstance(s.get('npm_weekly'),int):row['npm_weekly']=s['npm_weekly'];row['npm_fetched']=s.get('npm_fetched')
  if isinstance(s.get('npm_weeks'),list) and len(s['npm_weeks'])==12 and all(type(n) is int and n>=0 for n in s['npm_weeks']):row['npm_weeks']=s['npm_weeks'];row['npm_through']=s.get('npm_through')

def top_installed(rows,n=5):
 """The home page ranking: listed servers with the most npm downloads last week, with their Claude Code install line."""
 out=[]
 seen=set()
 for x in sorted((r for r in rows if isinstance(r.get('npm_weekly'),int)),key=lambda r:-r['npm_weekly']):
  pkg=(x.get('pkg_ids') or {}).get('npm') or x['name']
  if pkg in seen:continue  # one package, one row: never count the same downloads twice
  seen.add(pkg)
  if len(out)==n:break
  setup=legacy.client_setup(x) or {}
  cmd=next((c for label,c in setup.get('blocks') or [] if label=='Claude Code'),None)
  out.append({'slug':x['slug'],'name':x['name'],'title':legacy.display_name(x.get('title'),x['name']),'description':(x.get('description') or '')[:140],'category':x.get('category'),'transport':x.get('transport'),'npm_weekly':x['npm_weekly'],'npm_fetched':x.get('npm_fetched'),'claude_code':cmd})
 return out
def npm_args(x):
 """What follows npx -y for the npm package when its registry arguments add to the bare identifier, as the server page shows it; else None.
 Built by build_data.package_argv, the same token builder as the one-line card and client blocks."""
 pkg=(x.get('pkg_ids') or {}).get('npm')
 for p in x.get('packages') or []:
  if isinstance(p,dict) and p.get('registryType')=='npm' and p.get('identifier')==pkg:
   built=legacy.package_argv(p)
   if not built or built.get('blocked'):return None
   toks=built['args'][1:]  # drop -y
   if toks==[pkg]:return None
   return [legacy._q(t) for t in toks]
 return None
def _ship_api(output, servers):
 """One function serves /api/search, /api/ai/stack and /api/ai/config. The catalog is stored once, gzipped, and inflated on cold start."""
 slim=[]
 for x in servers:
  remotes=[]
  for r in x.get('remotes') or []:
   if isinstance(r,dict) and isinstance(r.get('url'),str) and r['url'].startswith('https://'): remotes.append(r['url'])
  slim.append({'slug':x.get('slug'),'name':x.get('name'),'title':x.get('title'),'description':(x.get('description') or '')[:240],'category':x.get('category'),'transport':x.get('transport'),'npm_weekly':x.get('npm_weekly') if isinstance(x.get('npm_weekly'),int) else None,'pkg':(x.get('pkg_ids') or {}).get('npm'),'npx_args':npm_args(x),'remotes':remotes[:2]})
 raw=json.dumps(slim,separators=(',',':')).encode()
 dest=pathlib.Path(output)/'functions'/'api.func'; dest.mkdir(parents=True,exist_ok=True)
 for name,src in (('index.js',ROOT/'api'/'index.js'),('lib.js',ROOT/'api'/'lib.js'),('search.js',ROOT/'api'/'search.js'),('stack.js',ROOT/'api'/'ai'/'stack.js'),('config.js',ROOT/'api'/'ai'/'config.js'),('badge.js',ROOT/'api'/'badge.js')):
  (dest/name).write_text(src.read_text().replace('require("../lib")','require("./lib")'))
 (dest/'catalog.json.gz').write_bytes(gzip.compress(raw,mtime=0))
 writejson(dest/'.vc-config.json',{'runtime':'nodejs22.x','handler':'index.js','launcherType':'Nodejs','shouldAddHelpers':False,'maxDuration':10})
def _stamp(value):
 if not isinstance(value, str) or not value: raise ReleaseError('Invalid mirror timestamp')
 text=value[:-1]+'+00:00' if value.endswith('Z') else value
 try: parsed=datetime.datetime.fromisoformat(text)
 except ValueError as error: raise ReleaseError('Invalid mirror timestamp') from error
 if parsed.tzinfo is None: parsed=parsed.replace(tzinfo=datetime.timezone.utc)
 return parsed.astimezone(datetime.timezone.utc)

def verify_mirror_export(capture, receipt):
 """Accept a mirror.py v2 export. Does not call registry_collect.verify."""
 capture=pathlib.Path(capture)
 if receipt.get('complete') is not True: raise ReleaseError('Mirror export is incomplete')
 if receipt.get('mirror_schema_version')!=mirror.SCHEMA_VERSION: raise ReleaseError('Unknown mirror schema')
 digest=receipt.get('sha256')
 if not isinstance(digest, str) or len(digest)!=64: raise ReleaseError('Mirror export has no payload hash')
 payload=None
 for name in ('data.json','records.json'):
  path=capture/name
  if path.is_file():
   raw=path.read_bytes()
   if sha(raw)==digest: payload=raw; break
 if payload is None: raise ReleaseError('Mirror export payload does not match its hash')
 try: body=json.loads(payload)
 except json.JSONDecodeError as error: raise ReleaseError('Mirror export payload is not JSON') from error
 servers=body.get('servers') if isinstance(body, dict) else None
 if not isinstance(servers, list) or not servers: raise ReleaseError('Mirror export has no servers')
 total, active=receipt.get('total_count'), receipt.get('active_count')
 if type(total) is not int or total!=len(servers): raise ReleaseError('Mirror export count does not match the payload')
 if type(active) is not int or not 0<=active<=total: raise ReleaseError('Mirror export active count is invalid')
 names=[]
 for item in servers:
  if not isinstance(item, dict): raise ReleaseError('Mirror export record is incomplete')
  server, meta_root=item.get('server'), item.get('_meta')
  meta=meta_root.get(registry_collect.OFFICIAL) if isinstance(meta_root, dict) else None
  if not isinstance(server, dict) or not isinstance(server.get('name'), str) or not server['name']: raise ReleaseError('Mirror export record is incomplete')
  if not isinstance(meta, dict) or meta.get('status') not in ('active','deprecated','deleted'): raise ReleaseError('Mirror export record is incomplete')
  names.append(server['name'])
 if len(names)!=len(set(names)): raise ReleaseError('Mirror export repeats a server identity')
 reconcile=_stamp(receipt.get('last_reconcile_at'))
 stamps=[reconcile]
 if receipt.get('last_incremental_at') is not None: stamps.append(_stamp(receipt.get('last_incremental_at')))
 walk=max(stamps); now=datetime.datetime.now(datetime.timezone.utc)
 if (now-walk).total_seconds()>mirror.INC_FAIL: raise ReleaseError('Mirror export is stale')
 if (now-reconcile).total_seconds()>mirror.RECONCILE_FAIL: raise ReleaseError('Mirror reconcile is stale')
 normalized=dict(receipt)
 normalized['finished_at']=walk.isoformat(); normalized['pages']=[]; normalized['total_records']=total; normalized['records_sha256']=digest
 return normalized, servers

def load_capture(capture):
 """Verified registry rows. A v1 capture still goes through registry_collect.verify unchanged."""
 capture=pathlib.Path(capture)
 try: receipt=json.loads((capture/'receipt.json').read_text())
 except (OSError, json.JSONDecodeError) as error: raise ReleaseError('Unreadable capture receipt') from error
 if not isinstance(receipt, dict): raise ReleaseError('Unreadable capture receipt')
 version=receipt.get('schema_version')
 if version==1:
  verified=registry_collect.verify(capture)
  return verified, json.loads((capture/'records.json').read_text())['servers']
 if version==2: return verify_mirror_export(capture, receipt)
 raise ReleaseError('Unknown capture receipt')

def build(capture,out,root=ROOT,signals=None):
 capture=pathlib.Path(capture);out=pathlib.Path(out)
 if out.exists() or out.is_symlink():raise ReleaseError('Build destination must be new')
 if shutil.disk_usage(out.parent).free<2_000_000_000:raise ReleaseError('Insufficient safe temporary disk headroom')
 receipt,source=load_capture(capture)
 age=(datetime.datetime.now(datetime.timezone.utc)-datetime.datetime.fromisoformat(receipt['finished_at'])).total_seconds()
 if not 0<=age<=36*3600:raise ReleaseError('Complete source capture is stale')
 history=identity_manifest(root)
 prior_path=root/'.catalog-state.json.gz';prior=json.loads(gzip.decompress(prior_path.read_bytes())) if prior_path.exists() else {}
 data=normalized(source,receipt,history,prior);sig_body,sig_sha=load_signals(signals);attach_signals(data['servers']+data['extended'],sig_body);legacy.mark_index_tier(data['servers']+data['extended']);current={x['name']:x for x in data['servers']};listed={x['name']:x for x in data['servers']+data['extended']};now=datetime.datetime.fromisoformat(receipt['finished_at']);metas={x['server']['name']:x['_meta'][registry_collect.OFFICIAL] for x in source}
 original=set(history['routes'])
 for row in data['servers']+data['extended']:
  history['routes'].setdefault(row['slug'],{'name':row['name'],'title':row['title'],'first_complete_capture':receipt['finished_at']})
 # Weekly report: this build replaces its own ISO week; earlier weeks stay as cited (persisted in .catalog-state.json.gz).
 data['state_reports']=state_report.merge(prior.get('state_reports'),state_report.compute(data,history['routes']))
 out.mkdir(mode=0o700,parents=True);output=out/'.vercel/output';static=output/'static';static.mkdir(parents=True)
 funcs=[]
 for shard in range(DETAIL_SHARD_COUNT):
  dest=output/'functions'/detail_func_name(shard);dest.mkdir(parents=True);funcs.append(dest)
 for name in ASSETS:
  p=root/name
  if p.is_file():(static/name).parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,static/name)
 if (root/'gen_og.py').is_file():
  import gen_og
  gen_og.render(data,static/'og.png');gen_og.render(data,static/'og-20261030.png')
 # Long history belongs in the detail output/state, not every browser's search download.
 public=dict(data);public.pop('extended',None);public.pop('state_reports',None);public['top']=top_installed(data['servers']);public['servers']=[dict({k:v for k,v in x.items() if k not in ('rank_history','packages','remotes','github','npm_weekly','npm_fetched','npm_weeks','npm_through','index_tier')},**({'stars':x['github']['stars']} if x.get('github') else {})) for x in data['servers']]
 writejson(static/'data.json',public)
 # Stream rendered HTML into the bounded compressed package. Do not materialize
 # tens of thousands of temporary pages on the publisher's disk.
 hub_made,topic_map=hubs.topic_index(data['servers'],data['extended']);hubs.shell.set_hubs(s for s,_,_ in hub_made)
 badges=legacy.generate_badges(data['servers'],str(static));offered={**data,'servers':[x for x in data['servers'] if legacy.indexable(x)]};legacy.generate_feed(offered,badges,str(static));legacy.generate_rss(offered,str(static))
 pages={};route_status={};dictionary=None
 shard_pages=[{} for _ in range(DETAIL_SHARD_COUNT)];shard_offset=[0]*DETAIL_SHARD_COUNT
 by_slug={x['slug']:x for x in data['servers']}
 pending=[]
 packed_files=[(dest/'pages.bin').open('w+b') for dest in funcs]
 try:
  def append_page(slug,body,row,state):
   nonlocal dictionary
   if not isinstance(body,bytes) or len(body)>1_000_000:raise ReleaseError('Detail page exceeds bound')
   if dictionary is None:
    if not pending and slug!=data['servers'][0]['slug']:raise ReleaseError('Unexpected first rendered identity')
    # Deflate reaches back only 32 KB, so the shared dictionary must be one whole page: a long top page's
    # last 32 KB drops the shared <head>/header and every page packs ~3x larger (Dec 8: 129 MB -> 298 MB).
    pending.append((slug,body,row,state))
    if len(body)<=DICT_PAGE_MAX or len(pending)>=DICT_SCAN:settle()
    return
   pack_page(slug,body,row,state)
  def settle():
   nonlocal dictionary
   dictionary=next((b for _,b,_,_ in pending if len(b)<=DICT_PAGE_MAX),None) or pending[0][1][:DICT_PAGE_MAX//2]+pending[0][1][-DICT_PAGE_MAX//2:]
   for dest in funcs:(dest/'dictionary.bin').write_bytes(dictionary)
   for item in pending:pack_page(*item)
   pending.clear()
  def pack_page(slug,body,row,state):
   body=body.replace(b'checks freshness.',b'checks recorded update timestamps, not runtime health.')
   body=body.replace(b'Updated daily from the official registry',b'Last successful snapshot: '+data['generated_at'].encode())
   encoder=zlib.compressobj(9,zlib.DEFLATED,-15,zdict=dictionary);zipped=encoder.compress(body)+encoder.flush()
   shard=detail_shard(slug);offset=shard_offset[shard]
   packed_files[shard].write(zipped)
   record={'offset':offset,'length':len(zipped),'bytes':len(body),'sha256':sha(body),'identity':row['name'],'state':state}
   pages[slug]=record;shard_pages[shard][slug]=record;route_status[slug]=state;shard_offset[shard]=offset+len(zipped)
   if shard_offset[shard]>MAX_FUNCTION_BYTES-10_000_000:raise ReleaseError('Function package byte budget exceeded')
  titles=legacy.unique_titles(data['servers']+data['extended']);descs=legacy.unique_descriptions(data['servers']+data['extended'])
  legacy.generate_details(data,str(out),badges,page_sink=lambda slug,body:append_page(slug,body,by_slug[slug],'current'),titles=titles,descriptions=descs,pool=data['servers']+data['extended'],day=data['generated_date'],topics=topic_map)
  if pending:settle()
  ext_by_slug={x['slug']:x for x in data['extended']}
  if ext_by_slug:legacy.generate_details({'servers':data['extended']},str(out),set(),page_sink=lambda slug,body:append_page(slug,body,ext_by_slug[slug],'extended'),titles=titles,descriptions=descs,pool=data['servers']+data['extended'],day=data['generated_date'],topics=topic_map)
  for slug,row in sorted(history['routes'].items()):
   if slug in pages:continue
   active=current.get(row['name'])
   if active:
    # Historical aliases retain the exact current HTML and canonical identity.
    original_page=pages[active['slug']];src=packed_files[detail_shard(active['slug'])];dst_shard=detail_shard(slug);dst=packed_files[dst_shard]
    src.flush();src.seek(original_page['offset']);zipped=src.read(original_page['length']);offset=shard_offset[dst_shard];dst.seek(offset)
    dst.write(zipped);record={**original_page,'offset':offset,'state':'historical_alias'}
    pages[slug]=record;shard_pages[dst_shard][slug]=record;route_status[slug]='historical_alias';shard_offset[dst_shard]=offset+len(zipped)
    if shard_offset[dst_shard]>MAX_FUNCTION_BYTES-10_000_000:raise ReleaseError('Function package byte budget exceeded')
   else:
    meta=metas.get(row['name']);state=exclusion(meta,now) if meta else 'unobserved'
    if state=='deleted':reason='The official registry marks this server as deleted.'
    elif state=='deprecated':reason='The official registry marks this server as deprecated'+(' with the publisher message: '+meta['statusMessage'].strip().rstrip('.')+'.' if isinstance(meta.get('statusMessage'),str) and meta['statusMessage'].strip() else '.')+' getmcpindex lists only servers the registry marks active.'
    elif state=='dormant':reason='The official registry lists this server as active, but its latest version was last updated '+(meta.get('updatedAt') or meta.get('publishedAt') or 'at an unrecorded date')[:10]+'. getmcpindex lists only active servers updated within the last '+str(RECENCY_DAYS)+' days, so this earlier page is kept as a dated reference.'
    else:reason='This identity was absent from the completed latest-version traversal. Absence alone does not establish why it is unavailable.'
    before=len(pages)
    append_page(slug,retained_page(slug,row,reason,data['generated_at']),row,state+'_reference')
    successor=DEPRECATED_SUCCESSORS.get(row['name'])
    target=listed.get(successor) if successor and state=='deprecated' else None
    if target and len(pages)>before and target['slug']!=slug and target['slug'] in pages:
     pages[slug]['redirect']=target['slug'];pages[slug]['state']=route_status[slug]='deprecated_redirect'
 finally:
  for packed in packed_files:packed.close()
 if dictionary is None:raise ReleaseError('Missing shared dictionary')
 for shard,dest in enumerate(funcs):
  if not (dest/'dictionary.bin').is_file():(dest/'dictionary.bin').write_bytes(dictionary)
  writegzjson(dest/'pages.json.gz',shard_pages[shard])
  shutil.copyfile(root/'packed_pages.js',dest/'index.js')
  writejson(dest/'.vc-config.json',{'runtime':'nodejs22.x','handler':'index.js','launcherType':'Nodejs','shouldAddHelpers':True,'maxDuration':5})
 presentation=render(static,updated_template((root/'index.source.html').read_text()),{x['slug'] for x in data['servers']+data['extended'] if legacy.indexable(x)})
 missing=hubs.not_found(data);(static/'404.html').write_text(missing)
 for dest in funcs:(dest/'404.html').write_text(missing)
 hub_urls=hubs.write(static,data)+hubs.write_topics(static,data)+hubs.write_stats(static,data)+guides.write(static,data)+intent_pages.write(static,data)+ranking_pages.write(static,data)
 write_llms(static,data)
 hub_urls+=state_report.write(static,data,data['state_reports'])+badge_page.write(static,data)
 hub_urls+=trust_pages.write(static,data,RECENCY_DAYS,INDEXABLE_DAYS,MIN_DESCRIPTION)
 hub_urls+=ai_page.write(static,data,hub_urls,RECENCY_DAYS,INDEXABLE_DAYS,MIN_DESCRIPTION)
 # Preserve previously published badge paths without misrepresenting old ranks as current.
 # Every historical badge has identical content, so ship one file and rewrite the known URLs to it.
 historical_badges=[]
 for p in sorted((root/'badge').glob('*.svg')):
  clean_slug(p.stem)
  if not (static/'badge'/p.name).exists():
   historical_badges.append(p.stem)
 historical_badge_routes=[]
 if historical_badges:
  (static/'badge/historical').mkdir(exist_ok=True)
  (static/'badge/historical/reference.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg" width="170" height="20"><title>Historical getmcpindex badge; current registry rank is not asserted</title><rect width="170" height="20" fill="#555"/><text x="8" y="14" fill="white" font-size="11">MCP Index · historical reference</text></svg>')
  for i in range(0,len(historical_badges),25):
   chunk='|'.join(historical_badges[i:i+25])
   historical_badge_routes.append({'src':'/badge/(?:'+chunk+')[.]svg','dest':'/badge/historical/reference.svg'})
 day=data['generated_date']
 urls=[(SITE+'/',day)]+[(SITE+'/s/'+x['slug'],(x.get('updated_at') or day)[:10]) for x in data['servers']+data['extended'] if legacy.indexable(x)]+hub_urls
 sitemap_pages.write(static,sitemap_pages.prioritize(urls,data['servers']+data['extended']),day)
 _ship_api(output,data['servers']+data['extended'])
 (static/'ai.txt').write_text('getmcpindex is a Kymata Labs directory of publisher-declared official MCP registry records. See /snapshot.json for dated collection scope and /llms.txt for limitations. No safety or availability certification is implied.\n')
 snapshot={'schema_version':1,'captured_at':data['generated_at'],'source_endpoint':registry_collect.ENDPOINT,'filters':registry_collect.FILTERS,'traversal_complete':True,'atomic_snapshot':False,'source_pages':len(receipt['pages']),'source_records':receipt['total_records'],'records_sha256':receipt['records_sha256'],'search_records':data['server_count'],'deleted_records':data['deleted_count'],'deprecated_records':data['deprecated_count'],'outside_window_records':data['outside_window_count'],'indexable_outside_window_records':len(data['extended']),'indexable_policy':{'registry_status':'active','updated_within_days':INDEXABLE_DAYS,'requires':['description of at least '+str(legacy.INDEX_DESCRIPTION)+' characters','repository not archived','at least '+str(legacy.INDEX_NPM)+' npm downloads last week, or a repository with at least '+str(legacy.INDEX_STARS)+' GitHub stars (credited to one server per repository)'],'indexable_pages':sum(1 for x in data['servers']+data['extended'] if legacy.indexable(x))},'publication_filter':data['publication_filter'],'promotion_metrics':{'head_count':sum(1 for x in data['servers']+data['extended'] if legacy.indexable(x)),'listed_count':data['server_count'],'confirmed_repositories':{x['name']:x['repository'] for x in data['servers']+data['extended'] if isinstance(x.get('repository'),str) and x['repository']}},'data_sha256':sha((static/'data.json').read_bytes()),'route_states':dict(collections.Counter(route_status.values())),'limits':['Publisher declarations, not independently verified functionality, safety or licensing.','Historical routes are retained; missing identities are not guessed to be deleted.','Only registry-active servers updated within the last '+str(RECENCY_DAYS)+' days are listed.','Freshness is the recorded registry timestamp.']}
 writejson(static/'snapshot.json',snapshot)
 security=json.loads((root/'vercel.json').read_text())['headers'][0]['headers']
 config={'version':3,'routes':[*[{'src':'/(.*)','has':[{'type':'host','value':h}],'status':308,'headers':{'Location':'https://getmcpindex.com/$1'}} for h in OLD_HOSTS],{'src':'/(.*)','headers':{x['key']:x['value'] for x in security},'continue':True},*detail_shard_routes(),{'src':'/catalog/([0-9]+)/?','dest':'/catalog/$1/index.html'},{'src':'/category/([a-z0-9-]+)/?','dest':'/category/$1/index.html'},{'src':'/categories/?','dest':'/categories/index.html'},{'src':'/servers/([a-z0-9-]+)/?','dest':'/servers/$1/index.html'},{'src':'/servers/?','dest':'/servers/index.html'},{'src':'/remote/?','dest':'/remote/index.html'},{'src':'/stats/?','dest':'/stats/index.html'},{'src':'/guides/([a-z0-9-]+)/?','dest':'/guides/$1/index.html'},{'src':'/guides/?','dest':'/guides/index.html'},{'src':'/ai/?','dest':'/ai/index.html'},{'src':'/best-mcp-servers/?','dest':'/best-mcp-servers/index.html'},{'src':'/(claude-code|cursor|codex|chatgpt|gemini)/?','dest':'/$1/index.html'},{'src':'/(top-mcp-servers|new-mcp-servers|mcp-clients|model-context-protocol|what-is-webmcp)/?','dest':'/$1/index.html'},{'src':'/api/search','dest':'/api?mcp_route=search'},{'src':'/badge/listed/([a-z0-9-]+)\\.svg','dest':'/api?mcp_route=badge&slug=$1'},{'src':'/badge/listed-dark/([a-z0-9-]+)\\.svg','dest':'/api?mcp_route=badge&slug=$1&theme=dark'},*historical_badge_routes,{'src':'/badge/?','dest':'/badge/index.html'},{'src':'/state-of-mcp/?','dest':'/state-of-mcp/index.html'},{'src':'/state-of-mcp/([0-9]{4}-w[0-9]{2})/?','dest':'/state-of-mcp/$1/index.html'},{'src':'/api/ai/stack','dest':'/api?mcp_route=stack'},{'src':'/api/ai/config','dest':'/api?mcp_route=config'},{'src':'/(about|contact|editorial-policy|terms|advertising|corrections|privacy)/?','dest':'/$1/index.html'},{'src':'/openapi.yaml','headers':{'Content-Type':'application/yaml; charset=utf-8'},'continue':True},{'src':'/manifest.webmanifest','headers':{'Content-Type':'application/manifest+json'},'continue':True},{'src':'/.well-known/security.txt','headers':{'Content-Type':'text/plain; charset=utf-8'},'continue':True},{'handle':'filesystem'},{'handle':'error'},{'status':404,'src':'/(.*)','dest':'/404.html'}]}
 writejson(output/'config.json',config)
 writejson(out/'previous-route-slugs.json',sorted(original));writejson(out/'route-history.json',history)
 state=dict(data);state.pop('extended',None);state['servers']=[{k:v for k,v in x.items() if k in ('name','rank','rank_history','first_seen','last_seen','slug')} for x in data['servers']]
 (out/'.catalog-state.json.gz').write_bytes(gzip.compress(encoded(state),mtime=0))
 files=[]
 for p in sorted(output.rglob('*')):
  if p.is_symlink():raise ReleaseError('Symlink in deployment package')
  if p.is_file():files.append({'path':str(p.relative_to(output)),'bytes':p.stat().st_size,'sha256':sha(p.read_bytes())})
 package_bytes=sum(x['bytes'] for x in files); function_bytes=max(dir_bytes(p) for p in (output/'functions').glob('*.func'))
 def _against(actual, cap): return f'{actual} > {cap}' if actual>cap else f'{actual} <= {cap}'
 largest=', '.join(f"{x['path']} ({x['bytes']})" for x in sorted(files, key=lambda x: (x['bytes'], x['path']), reverse=True)[:5])
 if len(files)>MAX_FILES or package_bytes>MAX_PACKAGE_BYTES or function_bytes>MAX_FUNCTION_BYTES:raise ReleaseError('Deployment file/byte budget exceeded: bytes '+_against(package_bytes, MAX_PACKAGE_BYTES)+'; files '+_against(len(files), MAX_FILES)+'; function bytes '+_against(function_bytes, MAX_FUNCTION_BYTES)+'; largest: '+largest)
 manifest={'schema_version':1,'created_at':data['generated_at'],'target_host':'getmcpindex.com','target_project':'prj_SAGAzK3ApYyopzV82TdMlS6vNXqO','target_team':'team_L6hpqgg8pEHznOzrnU66JuoW','source_records_sha256':receipt['records_sha256'],'snapshot':snapshot,'historical_routes_before':len(original),'historical_routes_missing':sorted(original-set(pages)),'routes':len(pages),'files':files,'static_pagination':presentation,'source_binding':source_binding(root),'release_status':'candidate_not_deployed'}
 manifest['signals']={'sha256':sig_sha,'generated_at':sig_body.get('generated_at'),'servers_with_github':sum(1 for x in data['servers']+data['extended'] if x.get('github')),'servers_with_npm':sum(1 for x in data['servers']+data['extended'] if 'npm_weekly' in x)} if sig_body else None
 manifest['state_files']={name:{'sha256':sha((out/name).read_bytes()),'bytes':(out/name).stat().st_size} for name in ('route-history.json','.catalog-state.json.gz','previous-route-slugs.json')}
 writejson(out/'package-manifest.json',manifest);verify_package(out)
 return manifest

def verify_package(out):
 out=pathlib.Path(out);manifest=json.loads((out/'package-manifest.json').read_text());root=out/'.vercel/output'
 if manifest.get('schema_version')!=1 or manifest.get('target_host')!='getmcpindex.com' or manifest.get('historical_routes_missing'):raise ReleaseError('Invalid candidate target or missing routes')
 expected={x['path']:x for x in manifest['files']}
 actual={str(p.relative_to(root)) for p in root.rglob('*') if p.is_file()}
 if set(expected)!=actual or len(actual)>MAX_FILES:raise ReleaseError('Package file set differs')
 for rel,row in expected.items():
  path=pathlib.PurePosixPath(rel)
  if path.is_absolute() or '..' in path.parts or (root/path).is_symlink():raise ReleaseError('Unsafe package path')
  raw=(root/path).read_bytes()
  if sha(raw)!=row['sha256'] or len(raw)!=row['bytes']:raise ReleaseError('Package file hash mismatch: '+rel)
 if sum(x['bytes'] for x in expected.values())>MAX_PACKAGE_BYTES:raise ReleaseError('Package byte bound')
 pages={}
 expected_funcs={detail_func_name(i) for i in range(DETAIL_SHARD_COUNT)}
 actual_funcs={p.name for p in (root/'functions').glob('details*.func')}
 if actual_funcs!=expected_funcs:raise ReleaseError('Detail function set differs')
 for func_dir in (root/'functions').glob('*.func'):
  if dir_bytes(func_dir)>MAX_FUNCTION_BYTES:raise ReleaseError('Function byte bound')
 for shard in range(DETAIL_SHARD_COUNT):
  func=root/'functions'/detail_func_name(shard)
  if dir_bytes(func)>MAX_FUNCTION_BYTES:raise ReleaseError('Function byte bound')
  shard_pages=read_page_index(func);pack=(func/'pages.bin').read_bytes();dictionary=(func/'dictionary.bin').read_bytes()
  if (func/'pages.json').exists():raise ReleaseError('Uncompressed detail index')
  if not 1<=len(dictionary)<=32768:raise ReleaseError('Invalid shared dictionary')
  end=0
  for slug,row in shard_pages.items():
   clean_slug(slug)
   if detail_shard(slug)!=shard:raise ReleaseError('Detail route stored in the wrong shard')
   if row['offset']!=end or not 0<row['length']<=1_000_000 or not 0<row['bytes']<=1_000_000:raise ReleaseError('Invalid packed range')
   decoder=zlib.decompressobj(-15,zdict=dictionary)
   raw=decoder.decompress(pack[end:end+row['length']],1_000_001);end+=row['length']
   if not decoder.eof or decoder.unused_data or decoder.unconsumed_tail:raise ReleaseError('Invalid bounded compressed page')
   if len(raw)!=row['bytes'] or sha(raw)!=row['sha256']:raise ReleaseError('Packed HTML integrity failure')
  if end!=len(pack):raise ReleaseError('Trailing or missing packed pages')
  overlap=set(pages)&set(shard_pages)
  if overlap:raise ReleaseError('Duplicate detail routes')
  pages.update(shard_pages)
 if len(pages)!=manifest['routes']:raise ReleaseError('Route count mismatch')
 for slug,row in pages.items():
  target=row.get('redirect')
  if target is None:continue
  if not isinstance(target,str) or target not in pages or target==slug or pages[target].get('redirect') or pages[target].get('state') not in ('current','extended'):raise ReleaseError('Invalid packed redirect')
 data=(root/'static/data.json').read_bytes();home=(root/'static/index.html').read_text()
 if manifest['snapshot']['data_sha256']!=sha(data) or f'data-snapshot-sha256="{sha(data)}"' not in home:raise ReleaseError('Client/snapshot binding failure')
 names=('route-history.json','.catalog-state.json.gz','previous-route-slugs.json')
 if set(manifest.get('state_files',{}))!=set(names):raise ReleaseError('Missing bound publication state')
 for name in names:
  p=out/name;row=manifest['state_files'][name]
  if p.is_symlink() or p.stat().st_size>30_000_000:raise ReleaseError('Unsafe publication state file')
  raw=p.read_bytes()
  if len(raw)!=row['bytes'] or sha(raw)!=row['sha256']:raise ReleaseError('Publication state hash mismatch: '+name)
 history=json.loads((out/'route-history.json').read_text())
 if history.get('schema_version')!=1 or {k:v['name'] for k,v in history['routes'].items()}!={k:v['identity'] for k,v in pages.items()}:raise ReleaseError('Publication route identities differ')
 old=json.loads((out/'previous-route-slugs.json').read_text())
 if not isinstance(old,list) or any(not isinstance(s,str) for s in old) or len(old)!=len(set(old)) or len(old)!=manifest['historical_routes_before'] or not set(old)<=set(pages):raise ReleaseError('Historical route inventory differs or contains duplicates')
 with gzip.open(out/'.catalog-state.json.gz','rb') as stream:
  raw=stream.read(50_000_001)
  if len(raw)>50_000_000:raise ReleaseError('Expanded catalog state exceeds bound')
 state=json.loads(raw);public=json.loads(data)
 expected_state={x['name']:(x['slug'],x['rank']) for x in public['servers']}
 if len(state['servers'])!=len(expected_state) or {x['name']:(x['slug'],x['rank']) for x in state['servers']}!=expected_state or state['generated_at']!=public['generated_at'] or any('packages' in x or 'remotes' in x for x in state['servers']):raise ReleaseError('Catalog state differs from the verified public snapshot')
 return manifest

def _over(lost, total, numerator, denominator):
 """True when lost/total is strictly greater than numerator/denominator."""
 return total>0 and lost*denominator>total*numerator

def metrics_from_snapshot(snapshot):
 if not isinstance(snapshot, dict): raise ReleaseError('Snapshot is not an object')
 promo=snapshot.get('promotion_metrics')
 if isinstance(promo, dict) and type(promo.get('head_count')) is int and type(promo.get('listed_count')) is int:
  repos=promo.get('confirmed_repositories', {})
  if repos is not None and not isinstance(repos, dict): raise ReleaseError('Invalid promotion metrics')
  return {'head_count':promo['head_count'],'listed_count':promo['listed_count'],'confirmed_repositories':repos}
 policy=snapshot.get('indexable_policy')
 head=policy.get('indexable_pages') if isinstance(policy, dict) else None
 listed=snapshot.get('search_records')
 if type(head) is not int or type(listed) is not int: raise ReleaseError('Previous snapshot has no promotion counts')
 return {'head_count':head,'listed_count':listed,'confirmed_repositories':None}

def shrinkage_blocks(candidate, previous, allow_shrinkage=False):
 """Gate names that refuse promotion. allow_shrinkage skips every gate."""
 if allow_shrinkage: return []
 blocks=[]
 if _over(max(0, previous['head_count']-candidate['head_count']), previous['head_count'], 1, 10): blocks.append('head')
 if _over(max(0, previous['listed_count']-candidate['listed_count']), previous['listed_count'], 3, 20): blocks.append('listed')
 prev_repos=previous.get('confirmed_repositories')
 if isinstance(prev_repos, dict) and prev_repos:
  cur_repos=candidate.get('confirmed_repositories') or {}
  changed=sum(1 for name, url in prev_repos.items() if cur_repos.get(name)!=url)
  if _over(changed, len(prev_repos), 1, 20): blocks.append('repositories')
 return blocks

def check_promotion(candidate, previous, allow_shrinkage=False):
 blocks=shrinkage_blocks(candidate, previous, allow_shrinkage=allow_shrinkage)
 if blocks: raise ReleaseError('Promotion refused: '+', '.join(blocks)+' shrinkage exceeded the gate')

def check_promotion_files(snapshot_path, previous_path, allow_shrinkage=False):
 def load(path):
  try: return json.loads(pathlib.Path(path).read_text())
  except (OSError, json.JSONDecodeError) as error: raise ReleaseError('Unreadable snapshot') from error
 check_promotion(metrics_from_snapshot(load(snapshot_path)), metrics_from_snapshot(load(previous_path)), allow_shrinkage)

if __name__=='__main__':
 p=argparse.ArgumentParser();s=p.add_subparsers(dest='cmd',required=True);b=s.add_parser('build');b.add_argument('--capture',required=True);b.add_argument('--out',required=True);b.add_argument('--signals');v=s.add_parser('verify');v.add_argument('--out',required=True)
 g=s.add_parser('gate');g.add_argument('--snapshot',required=True);g.add_argument('--previous',required=True);g.add_argument('--allow-shrinkage',action='store_true')
 a=p.parse_args()
 if a.cmd=='gate':
  try: check_promotion_files(a.snapshot, a.previous, a.allow_shrinkage)
  except ReleaseError as error:
   print(str(error), file=sys.stderr); raise SystemExit(1)
  print('promotion gates passed')
 else:
  result=build(a.capture,a.out,signals=a.signals) if a.cmd=='build' else verify_package(a.out)
  print(json.dumps({k:result[k] for k in ('target_host','routes','historical_routes_before','historical_routes_missing','snapshot')},indent=2))
