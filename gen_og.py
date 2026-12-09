#!/usr/bin/env python3
"""Render the public share card from the same current catalog snapshot. No network."""
from pathlib import Path
import json
from PIL import Image, ImageDraw, ImageFont, PngImagePlugin

SITE = 'mcp-index'
ROOT = Path(__file__).resolve().parent
CARDS = {
 'model-radar': {'name':'Model Radar','host':'modelradar.kymatalabs.com','key':'models','kicker':'TRENDING ON HUGGING FACE · UPDATED DAILY','lines':[("What's ", 'surging', ' on Hugging'),('Face right now','','')],'description':'{count} trending AI models ranked by public Hugging Face signals — downloads, likes and freshness. Updated daily.'},
 'agent-velocity': {'name':'Agent Velocity','host':'agentvelocity.kymatalabs.com','key':'repos','kicker':'THE CODING-AGENT RACE · UPDATED DAILY','lines':[("Who's ",'shipping fastest',' in the'),('coding-agent race?','','')],'description':'{count} open-source coding agents ranked by public GitHub signals. Updated daily.'},
 'stacktracker': {'name':'StackTracker','host':'stacktracker.kymatalabs.com','key':'repos','kicker':'PUBLIC SOURCE SIGNALS · UPDATED DAILY','lines':[('The live ','momentum index',' for'),('AI infrastructure','','')],'description':'{count} projects ranked by public GitHub signals. Recomputed daily.'},
 'mcp-index': {'name':'getmcpindex','host':'getmcpindex.com','key':'servers','kicker':'OFFICIAL REGISTRY · DATED SNAPSHOT','lines':[('Explore ','MCP servers',''),('from the official registry','','')],'description':'{count} publisher-declared records. Freshness reflects registry timestamps, not tested availability.'},
}

def font(name, size, weight=400):
    f = ImageFont.truetype(str(ROOT/'.build-assets'/'fonts'/name), size)
    try:
        axes = f.get_variation_axes()
    except OSError:  # static font (Instrument Serif): nothing to set
        return f
    values = []
    for axis in axes:
        label = axis['name'].decode().lower()
        value = weight if 'weight' in label else (144 if 'optical' in label else axis['default'])
        values.append(max(axis['minimum'], min(axis['maximum'], value)))
    f.set_variation_by_axes(values)
    return f

def render(data, output):
    """Dark Forge share card: the site's orange "/" mark, get/mcp/index wordmark and Instrument Serif headline."""
    card=CARDS[SITE]
    entries=data.get(card['key'])
    if not isinstance(entries,list) or not entries:
        raise ValueError('A non-empty current public catalog snapshot is required')
    count=len(entries)
    bg=(13,12,11); ink='#F7F5F0'; ink2='#BDB5AC'; muted='#9A9188'; accent='#FF6B2C'; ok='#34D399'; line='#2E2A27'
    img=Image.new('RGB',(1200,630),bg)
    glow=Image.new('L',(1200,630),0); g=ImageDraw.Draw(glow)
    for i in range(60):  # soft orange wash, top left (the hero glow)
        r=520-i*8; g.ellipse((160-r*1.4,130-r*.7,160+r*1.4,130+r*.7),fill=int(46*i/60))
    img.paste(Image.new('RGB',(1200,630),(255,107,44)),(0,0),glow.point(lambda v:int(v*.75)))
    d=ImageDraw.Draw(img)
    d.rounded_rectangle((80,72,132,124),radius=12,fill=accent)
    d.line((112,86,100,110),fill='#1A0B03',width=6); d.ellipse((109,83,115,89),fill='#1A0B03'); d.ellipse((97,107,103,113),fill='#1A0B03')
    wm=font('instrumentserif.ttf',44); x=150
    for part in ('get','/','mcp','/','index'):
        d.text((x,98),part,font=wm,fill=accent if part=='/' else ink,anchor='lm'); x+=d.textlength(part,font=wm)
    kfont=font('jetbrainsmono.ttf',16,600)
    d.ellipse((80,183,90,193),fill=ok)
    d.text((102,188),'OFFICIAL MCP REGISTRY · READ DAILY',font=kfont,fill=ok,anchor='lm')
    size=104
    while size>64:
        reg=font('instrumentserif.ttf',size); ita=font('instrumentserif-italic.ttf',size)
        if d.textlength('The searchable ',font=reg)+d.textlength('official',font=ita)+d.textlength(' MCP',font=reg)<=1040:break
        size-=2
    y=222; x=80
    for value,f in (('The searchable ',reg),('official',ita),(' MCP',reg)):
        d.text((x,y),value,font=f,fill=accent if f is ita else ink,anchor='lt'); x+=d.textlength(value,font=f)
    d.text((80,y+size*1.02),'registry.',font=reg,fill=ink,anchor='lt')
    description=card['description'].format(count=f'{count:,}')
    mono=font('jetbrainsmono.ttf',21)
    lines=[];current=''
    for word in description.split():
        candidate=(current+' '+word).strip()
        if current and d.textlength(candidate,font=mono)>1040:lines.append(current);current=word
        else:current=candidate
    if current:lines.append(current)
    if len(lines)>3:raise ValueError('Card description exceeds its reserved layout')
    for i,text in enumerate(lines):d.text((80,452+i*30),text,font=mono,fill=ink2,anchor='lt')
    d.line((80,532,1120,532),fill=line,width=1)
    footer=font('jetbrainsmono.ttf',16)
    d.text((80,560),'A Kymata Labs product',font=footer,fill=muted,anchor='lt')
    host_font=font('jetbrainsmono.ttf',16,600);host=card['host']
    d.text((1120-d.textlength(host,font=host_font),560),host,font=host_font,fill=accent,anchor='lt')
    meta=PngImagePlugin.PngInfo();meta.add_text('Title',card['name']);meta.add_text('Description',description);meta.add_text('CanonicalURL','https://'+host+'/');meta.add_text('Publisher','Kymata Labs LLC')
    output=Path(output);tmp=output.with_suffix('.tmp.png');img.save(tmp,pnginfo=meta,optimize=True);tmp.replace(output)
    return {'site':SITE,'count':count,'size':[1200,630],'canonical':'https://'+host+'/','description':description}

if __name__=='__main__':
    data=json.loads((ROOT/'data.json').read_text())
    receipt=render(data,ROOT/'og.png')
    render(data,ROOT/'og-20261030.png')
    print(json.dumps(receipt))
