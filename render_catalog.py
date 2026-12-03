"""Offline presentation candidate. Does not collect data or release the publication hold."""
import hashlib,html,json,pathlib,re
from build_data import assign_slugs
import shell
from shell import SUFFIX
PAGE_SIZE=120
SITE='https://getmcpindex.com'
PINS=((0.70,0.60),(0.86,0.36),(0.56,0.80),(0.92,0.74),(0.64,0.24))
def short(n):return f'{n/1e6:.2f}M' if n>=1e6 else f'{round(n/1e3)}K'
def home_sections(text,data,total):
 """Hero terrain, summit pins, the weekly ranking and the job list, from data['top'] (npm signals)."""
 import math
 e=lambda v:html.escape(str(v),quote=True)
 top=[x for x in (data.get('top') or []) if isinstance(x.get('npm_weekly'),int)][:5]
 hi=lambda n:(math.log10(max(n,1000))-3)/4*0.85+0.12
 peaks=[(PINS[i][0],PINS[i][1],hi(x['npm_weekly'])) for i,x in enumerate(top)] or [(0.7,0.58,1.0),(0.88,0.32,0.5),(0.58,0.8,0.4)]
 pins=''.join(f'<div class="peak-pin{" top" if x["npm_weekly"]>=1_000_000 else ""}{" flip" if PINS[i][0]>0.75 else ""}" style="left:{PINS[i][0]*100:.0f}%;bottom:{PINS[i][1]*100:.0f}%" aria-hidden="true"><i></i><span>{e(x["title"])} · {short(x["npm_weekly"])}/wk</span></div>' for i,x in enumerate(top))
 text=text.replace('<!--home:terrain-->',shell.terrain(peaks)).replace('<!--home:pins-->',pins)
 text=text.replace('<span id="hcount">the official MCP registry</span>',f'<span id="hcount">{total:,} servers</span>')
 if top:
  mx=max(x['npm_weekly'] for x in top)
  def row(i,x):
   on=max(1,round(24*x['npm_weekly']/mx))  # linear against the week's leader, so the gaps read true
   ticks=''.join('<i class="on"></i>' if j<on else '<i></i>' for j in range(24))
   terms=' '.join(str(x.get(k) or '') for k in ('title','name','description','category')).lower()
   copy=f'<span data-copy="{e(x["claude_code"])}"><button class="btn-line copy" type="button" aria-label="Copy the Claude Code install for {e(x["title"])}">Copy install</button></span>' if x.get('claude_code') else ''
   return (f'<div class="rank-row" data-peak="{i}" data-terms="{e(terms)}"><span class="rk">{i+1:02d}</span><div style="min-width:0"><a class="nmx" href="/s/{e(x["slug"])}">{e(x["title"])}</a>'
           f'<div class="sub">{e(x.get("description") or "")}</div></div><div class="ticks" aria-hidden="true">{ticks}</div>'
           f'<div class="wk">{x["npm_weekly"]:,}<small>npm / week</small></div>{copy}</div>')
  week=e(top[0].get('npm_fetched') or '')
  ranking=(f'<section class="wrap split" aria-labelledby="rank-h"><div><h2 id="rank-h">Most installed this week</h2>'
           f'<p class="note">npm downloads over the last 7 days, read <time datetime="{week}">{week}</time>. Bars are to scale against the leader. Select a row to find its summit.</p></div><div><div class="rank-list">'
           +''.join(row(i,x) for i,x in enumerate(top))+'</div><p id="rank-empty" class="note" hidden>None of this week\'s five match. Press Enter to search them all.</p></div></section>')
 else:ranking=''
 text=text.replace('<!--home:ranking-->',ranking)
 from build_data import category_slug
 cats=[c for c,_ in sorted((data.get('category_counts') or {}).items(),key=lambda x:-x[1]) if c!='Other']
 jobs=' / '.join(f'<a href="/category/{category_slug(c)}/">{e(c)}</a>' for c in cats[:8])+(f' / <a class="all" href="/categories/">all {len(cats)}</a>' if cats else '')
 cards=''.join(f'<a class="card" href="/s/{e(x["slug"])}"><b>{e(x["title"])}</b><span>{x["npm_weekly"]:,} npm / week</span></a>' for x in top[:3])
 if not cards:cards='<p>No weekly npm counts in this snapshot, so this box does not guess a stack.</p>'
 return text.replace('<!--home:jobs-->',jobs).replace('<!--home:stack-->',cards)
def shell_parts(text):
 return text.replace('<!--shell:head-->',shell.head()).replace('<!--shell:header-->',shell.header('/')).replace('<!--shell:footer-->',shell.footer()).replace('<!--shell:scripts-->',shell.scripts())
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
  text=re.sub(r'<title>.*?</title>',lambda m:'<title>'+e(next(x for x in ('Searchable Official MCP Registry'+SUFFIX,f'MCP Server List {day[:4]}'+SUFFIX) if len(x)<=60))+'</title>',text,count=1)
 if day:
  text=re.sub(r'(<span id="liveline">)[^<]*(</span>)',lambda m:m.group(1)+'Official MCP registry snapshot · updated <time datetime="'+e(data['generated_at'])+'">'+e(day)+'</time>'+m.group(2),text)
  text=re.sub(r'(<span id="footgen">)[^<]*(</span>)',lambda m:m.group(1)+'Last successful snapshot '+e(day)+' · refreshed daily from the official registry'+m.group(2),text)
 from build_data import category_slug
 cat_links=''.join(f'<a class="chip" href="/category/{category_slug(c)}/">{e(c)}</a>' for c,_ in sorted(cats.items(),key=lambda x:-x[1]) if c!='Other')
 if cat_links:
  browse='<details class="cat-browse"><summary>Browse by category</summary><nav class="filters" aria-label="Browse by category"><a class="chip" href="/categories/">All categories</a>'+cat_links+'</nav></details>'
  text=text.replace('  <div class="colhead">','  '+browse+'\n  <div class="colhead">',1)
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
  text=static_chrome(text,data,part,page,len(rows));text=shell_parts(home_sections(text,data,len(rows)))
  if page>1:
   a=text.index('<section class="strip hero"');b=text.index('<section id="index"');text=text[:a]+text[b:]
  start=text.index('  <div class="rows" id="rows">');end=text.index('</section>',start)
  text=text[:start]+f'<p>Snapshot {html.escape(data["generated_at"])} · {len(rows):,} saved records · page {page} of {pages}. {status}</p>\n  <div class="rows" id="rows">'+''.join(cards)+'</div>\n<div class="more" id="more"></div>\n<nav aria-label="Catalog pages" style="position:static;z-index:auto;background:transparent;backdrop-filter:none;border:0;display:flex;flex-wrap:wrap;gap:8px;margin:24px 0;align-items:center">'+nav+'</nav></div>\n'+text[end:]
  text=text.replace('href="style.css"','href="/style.css"').replace('href="favicon.svg"','href="/favicon.svg"')
  if page>1:
   text=text.replace(f'<link rel="canonical" href="{SITE}/">',f'<link rel="canonical" href="{SITE}/catalog/{page}/">')
   text=re.sub(r'<title>.*?</title>',f'<title>MCP server list, page {page} of {pages}'+SUFFIX+'</title>',text)
   span=sorted(str(x.get('updated_at') or '')[:10] for x in part if x.get('updated_at'))
   when=(f' updated {span[0]}' if span[0]==span[-1] else f' updated {span[0]} to {span[-1]}') if span else ''
   desc=f'MCP server list page {page} of {pages}: servers {(page-1)*PAGE_SIZE+1:,}–{(page-1)*PAGE_SIZE+len(part):,} of {len(rows):,} in the official MCP registry,{when}, newest first.'
   longer=desc[:-1]+', with install details.'
   desc=longer if len(longer)<=160 else desc
   text=re.sub(r'<meta name="description" content="[^"]*">',lambda m:'<meta name="description" content="'+html.escape(desc,quote=True)+'">',text,count=1)
   # each list page describes itself to crawlers and share cards; the FAQ markup stays on the home page only
   ptitle=f'MCP server list, page {page} of {pages}';url=f'{SITE}/catalog/{page}/'
   for k,v in (('og:url',url),('og:title',ptitle),('og:description',desc)):text=re.sub(rf'<meta property="{k}" content="[^"]*">',lambda m,k=k,v=v:f'<meta property="{k}" content="'+html.escape(v,quote=True)+'">',text,count=1)
   for k,v in (('twitter:title',ptitle),('twitter:description',desc)):text=re.sub(rf'<meta name="{k}" content="[^"]*">',lambda m,k=k,v=v:f'<meta name="{k}" content="'+html.escape(v,quote=True)+'">',text,count=1)
   text=re.sub(r'<script type="application/ld\+json">\s*\{"@context": "https://schema.org", "@type": "FAQPage".*?</script>\n?','',text,count=1,flags=re.S)
   crumbs=json.dumps({'@context':'https://schema.org','@type':'BreadcrumbList','itemListElement':[{'@type':'ListItem','position':1,'name':'Home','item':SITE+'/'},{'@type':'ListItem','position':2,'name':f'Page {page}','item':url}]},separators=(',',':'))
   text=text.replace('</head>','<script type="application/ld+json">'+crumbs+'</script>\n</head>',1)
   # rows sit directly under this page's H1, so their titles are H2 (no skipped level)
   text=re.sub(r'<div class="nm"><h3>(.*?)</h3>',r'<div class="nm"><h2>\1</h2>',text)
   text=text.replace('<h2 id="catalog-heading" class="catalog-heading">Every listed server</h2>',f'<h1 id="catalog-heading" class="catalog-heading">MCP server list, page {page} of {pages}</h1>',1)
   text=re.sub(r'<script[^>]+src="app.js[^\"]*"[^>]*></script>','',text)
   a=text.index('  <div class="controls">');b=text.index('  <div class="colhead"',a)
   text=text[:a]+'<p><a href="/#index">Search and filter the complete saved snapshot</a></p>\n'+text[b:]
  dest=root/'index.html' if page==1 else root/'catalog'/str(page)/'index.html';dest.parent.mkdir(parents=True,exist_ok=True);dest.write_text(text)
 return {'snapshot_sha256':digest,'records':len(rows),'pages':pages,'complete_source':data.get('collection_complete') is True,'publication':'candidate'}
if __name__=='__main__':
 import argparse
 p=argparse.ArgumentParser();p.add_argument('--out',required=True);a=p.parse_args();print(json.dumps(render(a.out,pathlib.Path(__file__).with_name('index.source.html').read_text())))
