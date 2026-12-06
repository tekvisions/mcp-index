/* getmcpindex — search + filter + sort, rendered from the official registry data.
   Vanilla JS, no deps. Public registry data: data.json. */
(function(){
  "use strict";
  var W = window, D = document;
  var nav = D.getElementById("nav");
  if(nav){ var on=function(){nav.classList.toggle("scrolled",W.scrollY>20)}; W.addEventListener("scroll",on,{passive:true}); on(); }
  var REDUCE = W.matchMedia && W.matchMedia("(prefers-reduced-motion:reduce)").matches;

  var ALL=[], PAGE=120, limit=PAGE;
  var state={q:"",cat:"All",transport:"All",health:"All",onlyNew:false};
  var sort={key:null,dir:1};          // null key = registry default order (freshest first)
  var firstPaint=true, prevLimit=0;   // entrance animation only on first paint + load-more

  function esc(s){return String(s==null?"":s).replace(/[&<>"']/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;"}[c];});}
  function rx(s){return String(s).replace(/[.*+?^${}()|[\]\\]/g,"\\$&");}
  // highlight query hits in already-escaped text
  function hi(escaped, q){
    if(!q) return escaped;
    try{ return escaped.replace(new RegExp("("+rx(esc(q))+")","ig"),'<mark>$1</mark>'); }
    catch(e){ return escaped; }
  }
  // Stable catalog URL slug from the public server name.
  function slugify(name){
    var s=String(name||"").toLowerCase().replace(/[^a-z0-9]+/g,"-").replace(/-+/g,"-").replace(/^-|-$/g,"");
    return s||"server";
  }
  function safeUrl(u){
    if(!u) return null;
    try{ var p=new URL(u, location.href).protocol; return (p==="http:"||p==="https:")?u:null; }
    catch(e){ return null; }
  }
  function fmtDays(d){
    if(d==null) return "—";
    if(d<1) return "today"; if(d<2) return "1d ago";
    if(d<30) return Math.round(d)+"d ago";
    if(d<365) return Math.round(d/30)+"mo ago";
    return Math.round(d/365)+"y ago";
  }
  function relDate(iso){ if(!iso) return "recently"; return fmtDays((Date.now()-new Date(iso).getTime())/86400000); }

  // tiny recency micro-bar (the mesh motif, per row): how fresh, on a log 0–365d axis
  function freshPct(d){
    if(d==null) return 4;
    var p=(1-(Math.log10(Math.max(d,0.3)+1)/Math.log10(366)))*100;
    return Math.max(4, Math.min(100, p));
  }
  function spark(s){
    var p=freshPct(s.updated_days);
    return '<span class="spark '+esc(s.health)+'" title="updated '+esc(fmtDays(s.updated_days))+'" aria-hidden="true">'
      +'<i style="width:'+p.toFixed(0)+'%"></i></span>';
  }

  /* registry-position movement vs the prior daily run: ▲N climbed, ▼N slipped, → held.
     rank_delta>0 means a smaller (better) rank number — i.e. climbed toward the top.
     Returns '' when there's no prior history yet (fills in as the index runs daily). */
  function moveBadge(s){
    var d=s.rank_delta;
    if(d==null) return '';
    if(d>0) return ' <span class="mv up" title="Climbed '+d+' since the prior run">▲'+d+'</span>';
    if(d<0) return ' <span class="mv dn" title="Slipped '+Math.abs(d)+' since the prior run">▼'+Math.abs(d)+'</span>';
    return ' <span class="mv flat" title="Held position">→</span>';
  }

  /* movers strip: horizontally-scrollable chips linking to detail pages. Each shows
     the position climb (▲N) when tracked, else a NEW tag on day one before history. */
  function renderMovers(movers){
    var el=D.getElementById("movers"); if(!el) return;
    if(!movers||!movers.length){ el.hidden=true; return; }
    var chips=movers.map(function(m,i){
      var d=m.rank_delta;
      // a server with no prior position (new to the index, or untracked) is NEW, never a
      // 35,000-place "climb"; a numeric 0 HELD position; only a tracked climb shows ▲N.
      var isNew=!!m.is_new||d==null;
      var climbed=!isNew&&typeof d==="number"&&d>0;
      var tag=climbed?'<span class="mv up">▲'+d+'</span>'
        :(isNew?'<span class="mv new">NEW</span>':'<span class="mv flat" title="Held position">→</span>');
      var sub=isNew?esc(m.category||"new"):("now #"+m.rank);
      return '<a class="mover" href="/s/'+esc(m.slug||slugify(m.name))+'" style="--d:'+(i*50)+'ms">'
        +tag+'<span class="mvn">'+esc(m.title||m.name)+'</span><span class="mvs">'+sub+'</span></a>';
    }).join("");
    el.innerHTML='<span class="movers-l">Movers</span><div class="movers-track">'+chips+'</div>';
    el.hidden=false;
  }

  function matches(s){
    if(state.onlyNew && !s.is_new) return false;
    if(state.cat!=="All" && s.category!==state.cat) return false;
    if(state.transport!=="All" && s.transport!==state.transport) return false;
    if(state.health!=="All" && s.health!==state.health) return false;
    if(state.q){
      var q=state.q.toLowerCase();
      if((s.name+" "+s.title+" "+s.description).toLowerCase().indexOf(q)<0) return false;
    }
    return true;
  }
  function sortVal(s){
    var k=sort.key;
    if(k==="updated_days"){ var v=s.updated_days; return v==null?1e9:v; } // unknown sinks last
    return String(s[k]==null?"":s[k]).toLowerCase();
  }
  function applySort(arr){
    if(!sort.key) return arr;
    return arr.slice().sort(function(a,b){
      var av=sortVal(a), bv=sortVal(b);
      if(av<bv) return -1*sort.dir; if(av>bv) return 1*sort.dir; return 0;
    });
  }

  function rowHTML(s, i, animFrom){
    var q=state.q;
    var reg=(s.registries||[]).map(function(r){return '<span>'+esc(r)+'</span>';}).join("");
    var nw=s.is_new?'<span class="new">NEW</span>':'';
    var title=hi(esc(s.title),q), name=hi(esc(s.name),q);
    var desc=s.description?'<p>'+hi(esc(s.description),q)+'</p>':'';
    // entrance stagger only for freshly-revealed rows
    var anim = (animFrom!=null && i>=animFrom && i<animFrom+40)
      ? ' style="animation-delay:'+Math.min((i-animFrom)*22,420)+'ms"' : '';
    var cls = (animFrom!=null && i>=animFrom) ? 'row reveal' : 'row';
    return '<a class="'+cls+'" href="/s/'+esc(s.slug||slugify(s.name))+'"'+anim+'>'
      +'<div class="nm"><h3>'+title+' '+nw+moveBadge(s)+'</h3><div class="ns">'+name+'</div>'
        +desc+(reg?'<div class="reg">'+reg+'</div>':'')+'</div>'
      +'<div class="cat">'+esc(s.category)+'</div>'
      +'<div class="health">'+spark(s)+'<span class="hl"><span class="d '+esc(s.health)+'"></span>'+esc(s.health)+' · '+fmtDays(s.updated_days)+'</span></div>'
      +'<div class="cat tcell" style="color:var(--muted)">'+esc(s.transport)+'<span class="go" style="margin-left:8px">↗</span></div></a>';
  }

  function render(){
    D.documentElement.classList.toggle("is-searching", !!state.q);
    var filtered=applySort(ALL.filter(matches));
    var shown=filtered.slice(0,limit);
    // animate first paint (all) or only the appended slice on load-more
    var animFrom = firstPaint ? 0 : (limit>prevLimit ? prevLimit : null);
    if(REDUCE) animFrom=null;
    D.getElementById("rows").innerHTML = shown.length ? shown.map(function(s,i){return rowHTML(s,i,animFrom);}).join("")
      : '<div class="empty"><div class="empty-mark">∅</div><b>No servers match.</b><span>Try a broader term or clear the filters.</span>'
        +'<button id="resetf" type="button">Reset filters</button></div>';
    var rf=D.getElementById("resetf"); if(rf) rf.addEventListener("click",resetAll);

    var cEl=D.getElementById("count");
    cEl.innerHTML = 'Showing <b>'+Math.min(limit,filtered.length).toLocaleString()+'</b> of <b>'+filtered.length.toLocaleString()+'</b> matching'
      + (filtered.length!==ALL.length ? ' · '+ALL.length.toLocaleString()+' total' : '')
      + (sort.key ? ' · sorted by <b>'+sortLabel(sort.key)+'</b> '+(sort.dir>0?'↑':'↓') : '');
    var more=D.getElementById("more");
    more.innerHTML = filtered.length>limit ? '<button id="loadmore">Load <b>'+Math.min(PAGE,filtered.length-limit)+'</b> more · '+(filtered.length-limit).toLocaleString()+' remaining</button>' : '';
    var lm=D.getElementById("loadmore");
    if(lm) lm.addEventListener("click",function(){prevLimit=limit;limit+=PAGE;firstPaint=false;render();});
    prevLimit=limit; firstPaint=false;
    if (typeof paintQuery === "function" && lastData) paintQuery(lastData);
  }
  function sortLabel(k){return {title:"name",category:"category",updated_days:"freshness",transport:"transport"}[k]||k;}

  function chip(label,group,val,n){
    return '<button class="chip" data-group="'+group+'" data-val="'+esc(val)+'">'+esc(label)+(n!=null?'<span class="n">'+n.toLocaleString()+'</span>':'')+'</button>';
  }

  /* animated stat counter (count-up on load) */
  function counter(el, to){
    if(REDUCE || to>100000){ el.textContent=to.toLocaleString(); return; }
    var start=performance.now(), dur=900;
    function step(t){
      var k=Math.min(1,(t-start)/dur), e=1-Math.pow(1-k,3); // easeOutCubic
      el.textContent=Math.round(to*e).toLocaleString();
      if(k<1) requestAnimationFrame(step);
    }
    requestAnimationFrame(step);
  }
  function statCell(value,label){
    return '<div class="m"><b data-to="'+value+'">0</b><span>'+label+'</span></div>';
  }

  function injectItemList(data){
    var top=(data.servers||[]).slice(0,50);
    var ld={"@context":"https://schema.org","@type":"ItemList","name":"getmcpindex: featured servers",
      "numberOfItems":top.length,
      "itemListElement":top.map(function(s,i){return {"@type":"ListItem","position":i+1,
        "url":"https://getmcpindex.com/s/"+(s.slug||slugify(s.name)),"name":s.title||s.name};})};
    var el=D.createElement("script"); el.type="application/ld+json"; el.id="ld-itemlist";
    el.textContent=JSON.stringify(ld); D.head.appendChild(el);
  }

  function resetAll(){
    state={q:"",cat:"All",transport:"All",health:"All",onlyNew:false};
    var q=D.getElementById("q"); if(q) q.value="";
    var clear=D.getElementById("clear"); if(clear) clear.style.display="none";
    D.querySelectorAll(".chip").forEach(function(x){x.classList.remove("active");});
    var allc=D.querySelector('.chip[data-group="cat"][data-val="All"]'); if(allc) allc.classList.add("active");
    limit=PAGE; syncURL(); render();
  }

  // keep ?q= in the URL (the site's advertised SearchAction) without reloading
  function syncURL(){
    try{
      var u=new URL(location.href);
      if(state.q) u.searchParams.set("q",state.q); else u.searchParams.delete("q");
      history.replaceState(null,"",u.pathname+(u.search||"")+u.hash);
    }catch(e){}
  }

  var lastData = null;
  function build(data){
    lastData = data;
    ALL=data.servers||[];
    var used={};
    ALL.forEach(function(s){if(s.slug) used[s.slug]=true;});
    ALL.forEach(function(s){if(!s.slug){var base=slugify(s.name),slug=base,n=1;while(used[slug]){n+=1;slug=base+'-'+n;}used[slug]=true;s.slug=slug;}});
    if(!D.getElementById("ld-itemlist")) injectItemList(data);
    // movers strip — biggest climbers since the prior run (rank_delta), or newest
    // servers on day one before registry-position history exists.
    renderMovers(data.movers||[]);
    if(!D.getElementById("metarow").children.length) D.getElementById("metarow").innerHTML =
      statCell(data.server_count,"Servers indexed")
      + statCell(data.new_this_week,"New this week")
      + statCell(data.active_count,"Registry updated &lt;30d")
      + statCell(data.categories.length,"Categories");
    D.querySelectorAll("#metarow b[data-to]").forEach(function(b){counter(b, +b.getAttribute("data-to"));});

    D.getElementById("liveline").textContent="Sourced from the official MCP registry · updated "+relDate(data.generated_at);
    var fg=D.getElementById("footgen"); if(fg) fg.textContent="Updated "+relDate(data.generated_at)+" from the official registry";

    var cc=data.category_counts||{};
    var cats=Object.keys(cc).sort(function(a,b){return cc[b]-cc[a];});
    D.getElementById("filters").innerHTML =
      chip("All","cat","All",data.server_count) + cats.map(function(c){return chip(c,"cat",c,cc[c]);}).join("");
    D.getElementById("toggles").innerHTML =
      chip("New ⚡","onlyNew","new",data.new_this_week)
      + chip("Remote","transport","Remote") + chip("Local","transport","Local")
      + chip("Recent registry update","health","active");

    D.querySelector('.chip[data-group="cat"][data-val="All"]').classList.add("active");

    D.querySelectorAll(".chip").forEach(function(c){
      c.addEventListener("click",function(){
        var g=c.getAttribute("data-group");
        if(g==="onlyNew"){
          state.onlyNew=c.classList.toggle("active");
        } else if(g==="transport" || g==="health"){
          var wasActive=c.classList.contains("active");
          D.querySelectorAll('.chip[data-group="'+g+'"]').forEach(function(x){x.classList.remove("active");});
          if(wasActive){ state[g]="All"; } else { c.classList.add("active"); state[g]=c.getAttribute("data-val"); }
        } else {
          D.querySelectorAll('.chip[data-group="cat"]').forEach(function(x){x.classList.remove("active");});
          c.classList.add("active"); state.cat=c.getAttribute("data-val");
        }
        limit=PAGE; render();
      });
    });

    var q=D.getElementById("q"), clear=D.getElementById("clear"), tmr;
    // deep-link: ?q= from the advertised SearchAction
    try{ var pq=new URL(location.href).searchParams.get("q"); if(pq){ q.value=pq; state.q=pq.trim(); clear.style.display=state.q?"":"none"; } }catch(e){}
    state.q=q.value.trim();
    function onQ(){ if(D.activeElement&&D.activeElement.id==="hq") handoff=true; state.q=q.value.trim(); clear.style.display=state.q?"":"none"; limit=PAGE;
      clearTimeout(tmr); tmr=setTimeout(function(){ render(); syncURL(); }, 90); }
    q.addEventListener("input",onQ);
    clear.addEventListener("click",function(){q.value="";state.q="";clear.style.display="none";limit=PAGE;render();syncURL();q.focus();});

    // sortable column headers — click/Enter toggles asc/desc, third click clears to default
    var heads=D.querySelectorAll(".colhead .sortable");
    function paint(){ heads.forEach(function(h){
      var k=h.getAttribute("data-sort");
      h.setAttribute("aria-pressed", sort.key===k ? "true" : "false");
      h.setAttribute("title", sort.key===k ? "Sorted "+(sort.dir>0?"ascending":"descending") : "Sort");
    }); }
    heads.forEach(function(h){
      h.addEventListener("click",function(){
        var k=h.getAttribute("data-sort");
        if(sort.key!==k){ sort.key=k; sort.dir=1; }
        else if(sort.dir===1){ sort.dir=-1; }
        else { sort.key=null; sort.dir=1; }
        paint(); limit=PAGE; render();
      });
    });

    // keyboard: "/" or Cmd/Ctrl-K focuses search; Esc clears it
    D.addEventListener("keydown",function(ev){
      if((ev.key==="/"&&!/^(input|textarea)$/i.test((ev.target.tagName||"")))||((ev.metaKey||ev.ctrlKey)&&ev.key.toLowerCase()==="k")){
        ev.preventDefault(); q.focus(); q.select();
      } else if(ev.key==="Escape" && D.activeElement===q && q.value){
        q.value="";state.q="";clear.style.display="none";limit=PAGE;render();syncURL();
      }
    });

    render();
    paintQuery(data);
  }

  var qf={run:"Any",noauth:false,age:0,all:false,filters:false,q:""}, handoff=false;
  var APPS=[["Claude Code","/claude-code/"],["Cursor","/cursor/"],["Codex","/codex/"],["ChatGPT","/chatgpt/"],["Gemini","/gemini/"]];
  var ICON_FIND='<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>';
  var ICON_SLIDERS='<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 5h18M6 12h12M10 19h4"/></svg>';
  var ICON_SHIELD='<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3 4 6v6c0 5 3.5 8 8 9 4.5-1 8-4 8-9V6z"/><path d="m9 12 2 2 4-4"/></svg>';
  var ICON_LOCK='<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 7.5-2"/></svg>';
  function setSearch(v){
    // one source of truth: the hero box when there is one (it also drives the ranking rows
    // and the summits), else the catalog box
    var src=D.getElementById("hq")||D.getElementById("q");
    src.value=v; src.dispatchEvent(new Event("input",{bubbles:true}));
  }
  function qrow(s){
    var official=s.official?'<span class="badge b-ok" style="margin-left:8px;vertical-align:2px">'+ICON_SHIELD+'Official</span>':"";
    var run=s.transport==="Remote"?'<span class="badge b-ok">Remote · HTTP</span>':'<span class="badge">Local · stdio</span>';
    var auth=s.auth==="none"?'<span class="badge b-ok">'+ICON_LOCK+'No auth</span>':"";
    var when=(s.updated_at||s.updated||"").slice(0,10);
    return '<a class="row" href="/s/'+esc(s.slug||slugify(s.name))+'"><div class="nm"><b>'+esc(s.title||s.name)+official+'</b><span class="id">'+esc(s.name)+'</span><p>'+esc(s.description||"")+'</p></div>'
      +'<div class="meta hide-m">'+esc(s.category||"")+'</div><div class="meta chips">'+run+auth+'</div>'
      +'<div class="meta r n dim" style="font-size:13px">'+esc(when)+'</div></a>';
  }
  function pill(group,val,label,on,count){
    return '<button type="button" class="pill'+(on?' on':'')+'" data-qf="'+group+'" data-v="'+val+'" aria-pressed="'+(on?'true':'false')+'">'+label+(count!=null?' <span class="c">'+count+'</span>':'')+'</button>';
  }
  function paintQuery(data){
    var box=D.getElementById("qview");
    if(!box) return;
    var q=(state.q||"").trim();
    var wasQv=D.activeElement&&D.activeElement.id==="qv-q";
    if(D.activeElement&&(D.activeElement.id==="hq"||D.activeElement.id==="q")&&q) handoff=true; /* the hero is about to hide: keep the caret */
    D.documentElement.classList.toggle("is-query",!!q);
    if(!q){
      box.innerHTML=""; qf={run:"Any",noauth:false,age:0,all:false,filters:false,q:""};
      if(wasQv){ var hq0=D.getElementById("hq"); if(hq0) hq0.focus(); }
      return;
    }
    if(qf.q!==q){ qf.all=false; qf.q=q; }
    var layout=(data.query_layout||{})[q.toLowerCase()];
    var needle=q.toLowerCase();
    var scan=function(){ return (data.servers||[]).filter(function(s){
      return [s.name,s.title,s.description,s.category].join(" ").toLowerCase().indexOf(needle)>=0; }); };
    var pool=(layout&&!qf.all)?layout.hits:scan();
    var total=layout?layout.total:pool.length;
    var all=qf.all||!layout?pool:null;
    var remoteN=layout?layout.remote:pool.filter(function(s){return s.transport==="Remote";}).length;
    var localN=layout?layout.local:pool.filter(function(s){return s.transport==="Local";}).length;
    var hits=pool.filter(function(s){
      if(qf.run!=="Any"&&s.transport!==qf.run) return false;
      if(qf.noauth&&s.auth!=="none") return false;
      if(qf.age&&typeof s.updated_days==="number"&&s.updated_days>qf.age) return false;
      return true;
    });
    var shown=hits.slice(0,qf.all?200:hits.length);
    var more=(!qf.all&&layout&&layout.hits.length<total)?total-layout.hits.length:0;
    var filtering=qf.run!=="Any"||qf.noauth||qf.age;
    // the search box is created once so typing never loses focus
    if(!box.querySelector(".qv-head")){
      box.innerHTML='<h1 class="sr" id="qv-h"></h1><form class="search focus qv-head" role="search" aria-label="Search results">'+ICON_FIND
        +'<input class="q" id="qv-q" type="search" autocomplete="off" enterkeyhint="search" aria-label="Search servers" spellcheck="false"><span class="kbd hide-m">esc</span>'
        +'<button class="go" type="submit" aria-label="Search">'+ICON_FIND+'<span>Search</span></button></form><div class="qv-body"></div>';
      var qi=box.querySelector("#qv-q");
      qi.addEventListener("input",function(){ setSearch(qi.value); });
      qi.addEventListener("keydown",function(ev){ if(ev.key==="Escape"){ ev.preventDefault(); qi.value=""; setSearch(""); } });
      box.querySelector(".qv-head").addEventListener("submit",function(ev){ ev.preventDefault(); qi.blur(); });
      box.addEventListener("click",function(ev){
        var b=ev.target.closest&&ev.target.closest("[data-qf],[data-qmore],[data-qfilters]"); if(!b||!box.contains(b)) return;
        if(b.hasAttribute("data-qmore")){ qf.all=true; }
        else if(b.hasAttribute("data-qfilters")){ qf.filters=!qf.filters; }
        else{
          var g=b.getAttribute("data-qf"), v=b.getAttribute("data-v");
          if(g==="run") qf.run=v; else if(g==="noauth") qf.noauth=!qf.noauth; else if(g==="age") qf.age=+v;
        }
        if(lastData) paintQuery(lastData);
      });
    }
    var qin=box.querySelector("#qv-q");
    if(qin.value!==q&&D.activeElement!==qin) qin.value=q;
    box.querySelector("#qv-h").textContent="Search results for "+q;
    box.classList.toggle("filters-open",!!qf.filters);
    var apps=APPS.map(function(a){ return '<a class="pill ai" href="'+a[1]+'">'+a[0]+'</a>'; }).join("");
    var aside='<aside class="qv-filters" id="qv-filters"><div class="card" style="padding:20px"><div class="kicker" style="color:var(--ink3)">AI app guides</div><div class="chips" style="margin-top:10px">'+apps
      +'</div><div class="hr"></div><div class="kicker" style="color:var(--ink3)">Runs</div><div class="chips" style="margin-top:10px">'
      +pill("run","Any","Any",qf.run==="Any")+pill("run","Remote","Remote",qf.run==="Remote",remoteN)+pill("run","Local","Local",qf.run==="Local",localN)
      +'</div><div class="hr"></div><div class="kicker" style="color:var(--ink3)">Auth</div><div class="chips" style="margin-top:10px">'+pill("noauth","1","No auth",qf.noauth)
      +'</div><div class="hr"></div><div class="kicker" style="color:var(--ink3)">Updated</div><div class="chips" style="margin-top:10px">'
      +pill("age","0","Any time",!qf.age)+pill("age","30","30 days",qf.age===30)+pill("age","120","120 days",qf.age===120)+'</div></div>'
      +'<div class="card" id="qv-hub" style="margin-top:16px;border-color:var(--accline)" hidden><span class="kicker">Product hub</span><h2 class="sr">Product hub</h2><h3 style="margin-top:6px">'+esc(q)+' MCP servers</h3><p class="muted" style="font-size:14px;margin-top:6px">'+total.toLocaleString()+' servers, most-used first, with FAQ.</p><a class="link" href="/servers/'+encodeURIComponent(needle)+'/">Open hub →</a></div></aside>';
    var list=shown.length?'<div class="list"><div class="thead"><span>Server</span><span>Category</span><span>Runs · auth</span><span style="text-align:right">Updated</span></div>'+shown.map(qrow).join("")+'</div>'
      :'<div class="empty"><div class="empty-mark">∅</div><b>No servers match.</b><span>'+(filtering?'Try removing a filter.':'Try a broader term or another spelling.')+'</span></div>';
    box.querySelector(".qv-body").innerHTML='<div class="qv-bar"><b class="n">'+(filtering?hits.length.toLocaleString()+' of ':'')+total.toLocaleString()+' servers</b><span class="dim" style="font-size:14.5px">match “'+esc(q)+'” · best match first</span>'
      +'<button type="button" class="pill show-m" data-qfilters aria-expanded="'+(qf.filters?'true':'false')+'" aria-controls="qv-filters" style="margin-left:auto">'+ICON_SLIDERS+'Filters</button></div>'
      +'<div class="side3" style="margin-top:16px">'+aside+'<div style="min-width:0">'+list
      +(more?'<div class="qv-more"><button type="button" class="btn" data-qmore>Show '+more.toLocaleString()+' more</button></div>':'')+'</div></div>';
    // the product hub link only appears when that hub page exists
    var hub=box.querySelector("#qv-hub");
    if(hub&&/^[a-z0-9-]+$/.test(needle)) fetch("/servers/"+needle+"/",{method:"HEAD"}).then(function(r){ if(r.ok&&qf.q===q) hub.hidden=false; }).catch(function(){});
    if(handoff){ handoff=false; qin.focus(); try{ qin.setSelectionRange(qin.value.length,qin.value.length); }catch(e){} }
  }

  /* The first catalog page, stats and filter chips are server-rendered. The full
     search snapshot (several MB) loads only when someone searches, filters or sorts,
     or arrives with ?q=. Crawlers and readers who only browse never download it. */
  var loading=null, pending=null;
  function replay(){
    var p=pending; pending=null; if(!p) return;
    var el=p.sort ? D.querySelector('.colhead .sortable[data-sort="'+p.sort+'"]')
      : D.querySelector('.chip[data-group="'+p.group+'"][data-val="'+String(p.val).replace(/"/g,'\\"')+'"]');
    if(el) el.click();
  }
  function load(){
    if(loading) return loading;
    loading=fetch("/data.json",{cache:"no-cache"}).then(function(r){if(!r.ok)throw new Error('Unavailable');return r.text();}).then(async function(raw){
      var expected=D.documentElement.dataset.snapshotSha256;
      if(expected){
        if(!W.crypto||!W.crypto.subtle)throw new Error('Unbound snapshot');
        var bytes=await W.crypto.subtle.digest('SHA-256',new TextEncoder().encode(raw));
        var actual=Array.from(new Uint8Array(bytes)).map(function(b){return b.toString(16).padStart(2,'0');}).join('');
        if(actual!==expected)throw new Error('Snapshot changed');
      }
      return JSON.parse(raw);
    }).then(function(data){build(data);replay();}).catch(function(e){
      var rows=D.getElementById("rows");
      if(rows.innerHTML.indexOf('href="/s/')<0)rows.innerHTML='<div class="loading">Could not load the index. Refresh to retry.</div>';
      else D.getElementById("count").textContent='Live filters are unavailable. Browse the saved catalog pages below or refresh to retry.';
    });
    return loading;
  }
  function intent(ev){
    if(!ALL.length && ev && ev.target && ev.target.closest){
      var c=ev.target.closest(".chip,.sortable");
      if(c) pending=c.classList.contains("sortable")?{sort:c.getAttribute("data-sort")}:{group:c.getAttribute("data-group"),val:c.getAttribute("data-val")};
    }
    load();
  }
  [".controls",".colhead"].forEach(function(sel){
    var el=D.querySelector(sel); if(!el) return;
    el.addEventListener("pointerdown",intent); el.addEventListener("focusin",intent); el.addEventListener("click",intent);
  });
  D.addEventListener("keydown",function(ev){
    if(ALL.length) return;
    if((ev.key==="/"&&!/^(input|textarea)$/i.test((ev.target&&ev.target.tagName)||""))||((ev.metaKey||ev.ctrlKey)&&String(ev.key).toLowerCase()==="k")){
      var qi=D.getElementById("q"); if(qi){ev.preventDefault();qi.focus();} load();
    }
  });
  function qtext(el){ return el && el.value ? String(el.value).trim() : ""; }
  function markSearching(){
    var qi=D.getElementById("q"); if(!qi) return;
    var on=!!qtext(qi);
    D.documentElement.classList.toggle("is-searching", on);
    if(!on || ALL.length) return;
    var c=D.getElementById("count"); if(c) c.textContent="Searching…";
    var rows=D.getElementById("rows");
    if(rows && rows.innerHTML.indexOf('href="/s/')>=0) rows.innerHTML='<div class="loading">Searching…</div>';
    load();
  }
  var qLive=D.getElementById("q");
  if(qLive){
    qLive.addEventListener("input", markSearching);
    try{ var initial=new URL(location.href).searchParams.get("q"); if(initial && !qLive.value) qLive.value=initial; }catch(e){}
    if(qtext(qLive)) markSearching();
  }
  try{ if(new URL(location.href).searchParams.get("q")) load(); }catch(e){}
})();
