"""python3 tools/i18n/build.py extract|check|build
English pages are the source. Text runs (text plus inline tags) are pulled out,
translated in tools/i18n/<lang>.json as {id: text}, and put back to make
<lang>/<page>. English pages get hreflang tags and a language list."""
import re,sys,os,json,hashlib,glob
ROOT=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))+'/'
SITES={'hit':dict(dir=ROOT,host='https://hit.enalmar.uk/',app='6809584040',langs=['de','es','fr','it','ja','zh-Hans','zh-Hant'],
  pages=['','garmin-to-apple-health/','google-fit-to-apple-health/','fitbit-to-apple-health/','strava-to-apple-health/','import-fit-gpx-tcx-to-apple-health/'],
  other=['apps-to-import-into-apple-health/','support/','privacy/']),
 'het':dict(dir=ROOT,host='https://het.enalmar.uk/',app='6832320729',langs=['de','es','fr','it','ja','zh-Hans','zh-Hant'],
  pages=['','ask-ai-about-apple-health/','apple-health-to-json/','back-up-apple-health/','export-apple-health-to-csv/','apple-health-to-garmin-strava/'],
  other=['support/','privacy/'])}
NAMES={'en':'English','de':'Deutsch','es':'Español','fr':'Français','it':'Italiano','ja':'日本語','zh-Hans':'简体中文','zh-Hant':'繁體中文'}
OG={'en':'en_GB','de':'de_DE','es':'es_ES','fr':'fr_FR','it':'it_IT','ja':'ja_JP','zh-Hans':'zh_CN','zh-Hant':'zh_TW'}
INLINE={'a','strong','b','em','code','br','small'}
TOK=re.compile(r'<!--.*?-->|<script\b.*?</script>|<style\b.*?</style>|<[^>]+>|[^<]+',re.S)
norm=lambda s:re.sub(r'\s+',' ',s).strip()
key=lambda s:hashlib.md5(norm(s).encode()).hexdigest()[:8]
SKIP=re.compile(r'^(?:[\d\s.,:/–●…-]|HIT|HET|FIT|Strava|Garmin|Google|Garmin Connect|Intervals\.icu|TrainingPeaks|Connect|[\w.-]+\.(?:zip|txt|fit|csv|json)|Health Import Tool|Health Export Tool)*$')
def tag(t):
    m=re.match(r'</?\s*([a-zA-Z0-9]+)',t); return m[1].lower() if m else ''
def runs(h):
    """Yield (start,end) of translatable runs in the body."""
    b=h.index('<body'); chrome=False; cur=[]; out=[]
    def flush():
        nonlocal cur
        r=cur; cur=[]
        # drop unbalanced or empty edges
        while r:
            k,s,e,x=r[0]
            if k=='text' and x.strip(): break
            if k=='tag':
                if x.startswith('</') or tag(x)=='br': r=r[1:]; continue
                n=tag(x); d=0; j=None
                for i,(kk,_,_,xx) in enumerate(r):
                    if kk=='tag' and tag(xx)==n: d+=-1 if xx.startswith('</') else 1
                    if d==0: j=i; break
                if j is None or j==len(r)-1: r=r[1:]; continue   # whole run is wrapped, or never closed
                if all(kk=='text' and not xx.strip() for kk,_,_,xx in r[j+1:]): r=r[1:j]; continue
                break
            r=r[1:]
        while r:
            k,s,e,x=r[-1]
            if k=='text' and x.strip(): break
            if k=='tag' and x.startswith('</'):
                n=tag(x); d=0; ok=False
                for kk,_,_,xx in reversed(r):
                    if kk=='tag' and tag(xx)==n:
                        d+=1 if xx.startswith('</') else -1
                        if d==0: ok=True; break
                if ok: break
            r=r[:-1]
        if not r: return
        s=r[0][1]; e=r[-1][2]; raw=h[s:e]; lead=len(raw)-len(raw.lstrip()); trail=len(raw)-len(raw.rstrip())
        s+=lead; e-=trail
        if re.search(r'[A-Za-z]{2}',re.sub(r'<[^>]+>','',h[s:e])) and not SKIP.match(re.sub(r'<[^>]+>|&nbsp;',' ',h[s:e]).strip()): out.append((s,e))
    for m in TOK.finditer(h,b):
        x=m[0]
        if x[0]=='<':
            n=tag(x)
            if n in ('header','footer'): flush(); chrome=not x.startswith('</')
            if not x.startswith(('<!--','<script','<style')) and n in INLINE and not (chrome and n=='a'): cur.append(('tag',m.start(),m.end(),x))
            else: flush()
        else: cur.append(('text',m.start(),m.end(),x))
    flush(); return out
ATTR=re.compile(r'(?:\balt|aria-label|data-label)="([^"]+)"')
META=re.compile(r'<meta (?:name|property)="(?:description|og:title|og:description)" content="([^"]*)"')
def spots(h):
    out=runs(h); body=h.index('<body')
    for m in ATTR.finditer(h,body):
        if re.search('[A-Za-z]{2}',m[1]) and not SKIP.match(m[1]): out.append(m.span(1))
    for m in META.finditer(h): out.append(m.span(1))
    m=re.search(r'<title>(.*?)</title>',h,re.S); out.append(m.span(1))
    return sorted(set(out))
def ldstr(h):
    r=[]
    for m in re.finditer(r'ld\+json">(.*?)</script>',h,re.S):
        d=json.loads(m[1]);
        for k in ('description','headline'):
            if k in d: r.append(d[k])
        r+=d.get('featureList',[])
        if 'offers' in d: r.append(d['offers']['description'])
    return r
def clean(h):
    h=re.sub(r'\n?<!-- i18n:head -->.*?<!-- /i18n:head -->','',h,flags=re.S)
    return re.sub(r'\n? *<!-- i18n:langs -->.*?<!-- /i18n:langs -->','',h,flags=re.S)
def rd(p): return open(p,encoding='utf-8').read()
def wr(p,t): os.makedirs(os.path.dirname(p),exist_ok=True); open(p,'w',encoding='utf-8').write(t)
def head(c,p):
    l=['en']+c['langs']; u=lambda x:c['host']+('' if x=='en' else x+'/')+p
    return '\n<!-- i18n:head -->\n'+''.join(f'<link rel="alternate" hreflang="{x}" href="{u(x)}">\n' for x in l)+f'<link rel="alternate" hreflang="x-default" href="{u("en")}">\n<!-- /i18n:head -->'
def langs(c,p,me):
    up='../'*(p.count('/')+(me!='en')); f=lambda x:(up+('' if x=='en' else x+'/')+p) or './'
    a=''.join(f'<span lang="{x}" aria-current="true">{NAMES[x]}</span>' if x==me else f'<a href="{f(x)}" lang="{x}" hreflang="{x}">{NAMES[x]}</a>' for x in ['en']+c['langs'])
    return f'\n    <!-- i18n:langs --><div class="row langs">{a}</div><!-- /i18n:langs -->'
def dress(h,c,p,me):
    h=re.sub(r'(<link rel="canonical"[^>]*>)',lambda m:m[1]+head(c,p),h,count=1)
    i=h.index('</div>',h.index('<div class="row">',h.index('<footer')))+6
    return h[:i]+langs(c,p,me)+h[i:]
def main():
    site,cmd='het',sys.argv[1]; c=SITES[site]; D=c['dir']; T=ROOT+'tools/i18n/'
    src={p:clean(rd(D+p+'index.html')) for p in c['pages']}
    if cmd=='extract':
        en={}
        for p,h in src.items():
            for s,e in spots(h): en.setdefault(key(h[s:e]),norm(h[s:e]))
            for x in ldstr(h): en.setdefault(key(x),norm(x))
        os.makedirs(T,exist_ok=True); json.dump(en,open(T+'en.json','w'),ensure_ascii=False,indent=0)
        print(site,len(en),'strings',sum(len(v.split()) for v in en.values()),'words'); return
    en=json.load(open(T+'en.json')); bad=0
    for l in c['langs']:
        f=T+l+'.json'
        if not os.path.exists(f): print(l,'missing file'); bad=1; continue
        t=json.load(open(f))
        for k,v in en.items():
            tg=lambda s:sorted(re.findall(r'<[^>]+>',s)); w=t.get(k)
            if not w: print(l,k,'MISSING',v[:60]); bad=1
            elif tg(w)!=tg(v): print(l,k,'TAGS',v[:80],'|',w[:80]); bad=1
            elif '—' in w or '——' in w: print(l,k,'DASH',w[:80]); bad=1
            elif '"' in re.sub(r'<[^>]+>','',w): print(l,k,'QUOTE',w[:80]); bad=1
    print(site,'translations','BAD' if bad else 'OK')
    if cmd=='check' or bad: sys.exit(bad)
    for p,h in src.items(): wr(D+p+'index.html',dress(h,c,p,'en'))
    for l in c['langs']:
        t=json.load(open(T+l+'.json'))
        for p,h in src.items():
            o=h
            for s,e in reversed(spots(h)):
                v=t[key(h[s:e])]
                o=o[:s]+v+o[e:]
            def ld(m):
                d=json.loads(m[1])
                for k in ('description','headline'):
                    if k in d: d[k]=t[key(d[k])]
                if 'featureList' in d: d['featureList']=[t[key(x)] for x in d['featureList']]
                if 'offers' in d: d['offers']['description']=t[key(d['offers']['description'])]; d['offers']['priceCurrency']={'ja':'JPY','zh-Hans':'CNY','zh-Hant':'TWD'}.get(l,'EUR')
                d['inLanguage']=l
                for k in ('url','mainEntityOfPage'):
                    if k in d: d[k]=c['host']+l+'/'+p
                return 'ld+json">'+json.dumps(d,ensure_ascii=False)+'</script>'
            o=re.sub(r'ld\+json">(.*?)</script>',ld,o,flags=re.S)
            o=o.replace('<html lang="en-GB">',f'<html lang="{l}">')
            o=re.sub(r'(rel="canonical" href=")[^"]*',lambda m:m[1]+c['host']+l+'/'+p,o); o=re.sub(r'(og:url" content=")[^"]*',lambda m:m[1]+c['host']+l+'/'+p,o)
            o=o.replace('<meta property="og:type"',f'<meta property="og:locale" content="{OG[l]}">\n<meta property="og:type"',1)
            o=re.sub(r'https://apps\.apple\.com/(?:gb/)?app/(?:[a-z-]+/)?id(\d+)',r'https://apps.apple.com/app/id\1',o)
            # paths: shared files and untranslated pages live one level further up
            up='../'*p.count('/')
            for a in ['assets/','screenshots/']: o=re.sub(r'((?:href|src)=")'+re.escape(up)+a,lambda m:m[1]+'../'+up+a,o)
            for a in c['other']: o=re.sub(r'(href=")'+re.escape(up+a),lambda m:m[1]+'../'+up+a,o)
            o=o.replace('screenshots/en/',f'screenshots/{l}/')
            if os.path.exists(D+f'screenshots/{l}/files.webp'): o=o.replace('screenshots/files-zip.jpg',f'screenshots/{l}/files.webp')
            o=re.sub(r'href="https://(hit|het)\.enalmar\.uk/?([a-z0-9-]*/)?"',lambda m:f'href="https://{m[1]}.enalmar.uk/{l+"/" if l in SITES[m[1]]["langs"] and (m[2] or "") in SITES[m[1]]["pages"] else ""}{m[2] or ""}"',o)
            wr(D+l+'/'+p+'index.html',dress(o,c,p,l))
    sm='<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
    for l in ['en']+c['langs']:
        for p in c['pages']:
            u=lambda x:c['host']+('' if x=='en' else x+'/')+p
            sm+=f'  <url><loc>{u(l)}</loc><lastmod>2027-01-01</lastmod>'+''.join(f'<xhtml:link rel="alternate" hreflang="{x}" href="{u(x)}"/>' for x in ['en']+c['langs'])+f'<xhtml:link rel="alternate" hreflang="x-default" href="{u("en")}"/></url>\n'
    for p in c['other']: sm+=f'  <url><loc>{c["host"]}{p}</loc><lastmod>{"2027-01-01" if (p,site)==("privacy/","het") else "2026-11-11" if p=="privacy/" else "2027-01-01"}</lastmod></url>\n'
    wr(D+'sitemap.xml',sm+'</urlset>\n'); print('built',site)
main()
