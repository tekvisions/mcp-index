"""Offline presentation candidate. Does not collect data or release the publication hold."""
import hashlib,html,json,pathlib,re
from build_data import assign_slugs
PAGE_SIZE=120
SITE='https://mcp.kymatalabs.com'
def render(root,template):
 root=pathlib.Path(root);raw=(root/'data.json').read_bytes();data=json.loads(raw);rows=assign_slugs(data['servers']);digest=hashlib.sha256(raw).hexdigest();pages=max(1,(len(rows)+PAGE_SIZE-1)//PAGE_SIZE)
 slugs=[x['slug'] for x in rows]
 if len(set(slugs))!=len(slugs) or any(not re.fullmatch(r'[a-z0-9-]+',s) for s in slugs):raise ValueError('Unsafe or duplicate published slug')
 for page in range(1,pages+1):
  text=template.replace('<html lang="en">',f'<html lang="en" data-snapshot-sha256="{digest}">')
  part=rows[(page-1)*PAGE_SIZE:page*PAGE_SIZE];cards=[]
  for x in part:
   esc=lambda k:html.escape(str(x.get(k) or ''),quote=True)
   cards.append(f'<a class="row" href="/s/{esc("slug")}"><div class="nm"><h3>{esc("title")}</h3><div class="ns">{esc("name")}</div><p>{esc("description")}</p></div><div class="cat">{esc("category")}</div><div class="health">Registry updated {esc("updated_at")}</div><div class="cat tcell">{esc("transport")}</div></a>')
  visible=sorted({1,pages,*range(max(1,page-2),min(pages,page+2)+1)})
  link=lambda n,label:f'<a class="chip" href="{("/" if n==1 else "/catalog/"+str(n)+"/")}"'+(' aria-current="page"' if n==page else '')+f'>{label}</a>'
  links=([link(page-1,'Previous')] if page>1 else [])
  for n in visible:
   if links and n>1 and n-1 not in visible:links.append('<span aria-hidden="true">…</span>')
   links.append(link(n,str(n)))
  if page<pages:links.append(link(page+1,'Next'))
  nav=' '.join(links)

  start=text.index('  <div class="rows" id="rows">');end=text.index('</section>',start)
  window=(data.get('publication_filter') or {}).get('updated_within_days')
  listed=f'only registry-active servers updated within the last {window} days are listed' if window else 'registry-deleted records are excluded from search'
  status=f'Latest-version cursor traversal completed; {listed}. Availability and safety are not independently verified.' if data.get('collection_complete') is True else 'Completeness unverified; refresh paused.'
  text=text[:start]+f'<p>Snapshot {html.escape(data["generated_at"])} · {len(rows):,} saved records · page {page} of {pages}. {status}</p>\n  <div class="rows" id="rows">'+''.join(cards)+'</div>\n<div class="more" id="more"></div>\n<nav aria-label="Catalog pages" style="position:static;z-index:auto;background:transparent;backdrop-filter:none;border:0;display:flex;flex-wrap:wrap;gap:8px;margin:24px 0;align-items:center">'+nav+'</nav></div>\n'+text[end:]
  text=text.replace('href="style.css"','href="/style.css"').replace('href="favicon.svg"','href="/favicon.svg"')
  if page>1:
   text=text.replace(f'<link rel="canonical" href="{SITE}/">',f'<link rel="canonical" href="{SITE}/catalog/{page}/">')
   text=re.sub(r'<title>.*?</title>',f'<title>MCP server list, page {page} of {pages} | The MCP Index</title>',text)
   span=sorted(str(x.get('updated_at') or '')[:10] for x in part if x.get('updated_at'))
   when=(f' updated {span[0]}' if span[0]==span[-1] else f' updated {span[0]} to {span[-1]}') if span else ''
   desc=f'MCP server list page {page} of {pages}: servers {(page-1)*PAGE_SIZE+1:,}–{(page-1)*PAGE_SIZE+len(part):,} of {len(rows):,} in the official registry,{when}, newest first.'
   text=re.sub(r'<meta name="description" content="[^"]*">',lambda m:'<meta name="description" content="'+html.escape(desc,quote=True)+'">',text,count=1)
   text=re.sub(r'<script[^>]+src="app.js[^\"]*"[^>]*></script>','',text)
   a=text.index('  <div class="controls">');b=text.index('  <div class="colhead"',a)
   text=text[:a]+'<p><a href="/#index">Search and filter the complete saved snapshot</a></p>\n'+text[b:]
  dest=root/'index.html' if page==1 else root/'catalog'/str(page)/'index.html';dest.parent.mkdir(parents=True,exist_ok=True);dest.write_text(text)
 return {'snapshot_sha256':digest,'records':len(rows),'pages':pages,'complete_source':data.get('collection_complete') is True,'publication':'candidate'}
if __name__=='__main__':
 import argparse
 p=argparse.ArgumentParser();p.add_argument('--out',required=True);a=p.parse_args();print(json.dumps(render(a.out,pathlib.Path(__file__).with_name('index.source.html').read_text())))
