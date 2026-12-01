"""Offline presentation candidate. Does not collect data or release the publication hold."""
import hashlib,html,json,pathlib,re
from build_data import assign_slugs
PAGE_SIZE=120
SITE='https://mcp.kymatalabs.com'
def static_chrome(text,data,part,page,total):
 """Server-render what app.js used to build after downloading the full snapshot."""
 e=lambda v:html.escape(str(v),quote=True)
 day=str(data.get('generated_at') or '')[:10]
 cats=data.get('category_counts') or {}
 stats=[(data.get('server_count',total),'Servers listed'),(data.get('new_this_week',0),'New this week'),(data.get('active_count',0),'Registry updated &lt;30d'),(len(data.get('categories') or cats),'Categories')]
 text=text.replace('<div class="meta-row" id="metarow"></div>','<div class="meta-row" id="metarow">'+''.join(f'<div class="m"><b>{int(v):,}</b><span>{label}</span></div>' for v,label in stats)+'</div>')
 chip=lambda label,group,val,n=None:f'<button class="chip{" active" if group=="cat" and val=="All" else ""}" type="button" data-group="{e(group)}" data-val="{e(val)}">{e(label)}'+(f'<span class="n">{int(n):,}</span>' if n is not None else '')+'</button>'
 text=text.replace('<div class="filters" id="filters"></div>','<div class="filters" id="filters">'+chip('All','cat','All',data.get('server_count',total))+''.join(chip(c,'cat',c,n) for c,n in sorted(cats.items(),key=lambda x:-x[1]))+'</div>')
 text=text.replace('<div class="toggles" id="toggles"></div>','<div class="toggles" id="toggles">'+chip('New ⚡','onlyNew','new',data.get('new_this_week',0))+chip('Remote','transport','Remote')+chip('Local','transport','Local')+chip('Recent registry update','health','active')+'</div>')
 first=(page-1)*PAGE_SIZE
 text=text.replace('<div class="count" id="count"></div>',f'<div class="count" id="count">Showing <b>{first+1:,}–{first+len(part):,}</b> of <b>{total:,}</b> listed servers</div>')
 if page==1 and day:
  text=re.sub(r'<title>.*?</title>',lambda m:'<title>'+e(next(x for x in (f'MCP Server List {day[:4]}: Search {total:,} MCP Servers | MCP Index',f'MCP Server List {day[:4]} | MCP Index') if len(x)<=60))+'</title>',text,count=1)
 if day:
  text=re.sub(r'(<span id="liveline">)[^<]*(</span>)',lambda m:m.group(1)+'Official MCP registry snapshot · updated <time datetime="'+e(data['generated_at'])+'">'+e(day)+'</time>'+m.group(2),text)
  text=re.sub(r'(<span id="footgen">)[^<]*(</span>)',lambda m:m.group(1)+'Last successful snapshot '+e(day)+' · refreshed daily from the official registry'+m.group(2),text)
 from build_data import category_slug
 cat_links=''.join(f'<a class="chip" href="/category/{category_slug(c)}/">{e(c)}</a>' for c,_ in sorted(cats.items(),key=lambda x:-x[1]) if c!='Other')
 if cat_links:text=text.replace('  <div class="colhead">','  <nav class="filters" aria-label="Browse by category" style="margin:6px 0 18px"><a class="chip" href="/categories/">All categories</a>'+cat_links+'</nav>\n  <div class="colhead">',1)
 items=[{'@type':'ListItem','position':first+i+1,'url':SITE+'/s/'+x['slug'],'name':x.get('title') or x['name']} for i,x in enumerate(part[:50])]
 ld=json.dumps({'@context':'https://schema.org','@type':'ItemList','name':'MCP servers in the official registry, most recently updated first','numberOfItems':total,'itemListElement':items},ensure_ascii=False,separators=(',',':')).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
 return text.replace('</head>','<script type="application/ld+json" id="ld-itemlist">'+ld+'</script>\n</head>',1)
def render(root,template):
 root=pathlib.Path(root);raw=(root/'data.json').read_bytes();data=json.loads(raw);rows=assign_slugs(data['servers']);digest=hashlib.sha256(raw).hexdigest();pages=max(1,(len(rows)+PAGE_SIZE-1)//PAGE_SIZE)
 slugs=[x['slug'] for x in rows]
 if len(set(slugs))!=len(slugs) or any(not re.fullmatch(r'[a-z0-9-]+',s) for s in slugs):raise ValueError('Unsafe or duplicate published slug')
 for page in range(1,pages+1):
  text=template.replace('<html lang="en">',f'<html lang="en" data-snapshot-sha256="{digest}">')
  part=rows[(page-1)*PAGE_SIZE:page*PAGE_SIZE];cards=[]
  for x in part:
   esc=lambda k:html.escape(str(x.get(k) or ''),quote=True)
   when=str(x.get('updated_at') or '')
   stamp=f'Updated <time datetime="{esc("updated_at")}">{html.escape(when[:10])}</time>' if when else 'Update date not recorded'
   cards.append(f'<a class="row" href="/s/{esc("slug")}"><div class="nm"><h3>{esc("title")}</h3><div class="ns">{esc("name")}</div><p>{esc("description")}</p></div><div class="cat">{esc("category")}</div><div class="health">{stamp}</div><div class="cat tcell">{esc("transport")}</div></a>')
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
  text=static_chrome(text,data,part,page,len(rows))
  start=text.index('  <div class="rows" id="rows">');end=text.index('</section>',start)
  text=text[:start]+f'<p>Snapshot {html.escape(data["generated_at"])} · {len(rows):,} saved records · page {page} of {pages}. {status}</p>\n  <div class="rows" id="rows">'+''.join(cards)+'</div>\n<div class="more" id="more"></div>\n<nav aria-label="Catalog pages" style="position:static;z-index:auto;background:transparent;backdrop-filter:none;border:0;display:flex;flex-wrap:wrap;gap:8px;margin:24px 0;align-items:center">'+nav+'</nav></div>\n'+text[end:]
  text=text.replace('href="style.css"','href="/style.css"').replace('href="favicon.svg"','href="/favicon.svg"')
  if page>1:
   text=text.replace(f'<link rel="canonical" href="{SITE}/">',f'<link rel="canonical" href="{SITE}/catalog/{page}/">')
   text=re.sub(r'<title>.*?</title>',f'<title>MCP server list, page {page} of {pages} | The MCP Index</title>',text)
   span=sorted(str(x.get('updated_at') or '')[:10] for x in part if x.get('updated_at'))
   when=(f' updated {span[0]}' if span[0]==span[-1] else f' updated {span[0]} to {span[-1]}') if span else ''
   desc=f'MCP server list page {page} of {pages}: servers {(page-1)*PAGE_SIZE+1:,}–{(page-1)*PAGE_SIZE+len(part):,} of {len(rows):,} in the official MCP registry,{when}, newest first.'
   longer=desc[:-1]+', with install details.'
   desc=longer if len(longer)<=160 else desc
   text=re.sub(r'<meta name="description" content="[^"]*">',lambda m:'<meta name="description" content="'+html.escape(desc,quote=True)+'">',text,count=1)
   text=re.sub(r'<script[^>]+src="app.js[^\"]*"[^>]*></script>','',text)
   a=text.index('  <div class="controls">');b=text.index('  <div class="colhead"',a)
   text=text[:a]+'<p><a href="/#index">Search and filter the complete saved snapshot</a></p>\n'+text[b:]
  dest=root/'index.html' if page==1 else root/'catalog'/str(page)/'index.html';dest.parent.mkdir(parents=True,exist_ok=True);dest.write_text(text)
 return {'snapshot_sha256':digest,'records':len(rows),'pages':pages,'complete_source':data.get('collection_complete') is True,'publication':'candidate'}
if __name__=='__main__':
 import argparse
 p=argparse.ArgumentParser();p.add_argument('--out',required=True);a=p.parse_args();print(json.dumps(render(a.out,pathlib.Path(__file__).with_name('index.source.html').read_text())))
