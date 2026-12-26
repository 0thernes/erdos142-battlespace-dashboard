"""Deterministic public history database; never imports private local atlas files."""
from pathlib import Path
from html.parser import HTMLParser
import argparse,hashlib,html,json,re,subprocess
from collections import Counter
from urllib.parse import urljoin,urlparse
if __package__:
    from . import glossary_audit
else:
    import glossary_audit
D=Path(__file__).resolve().parent
R=D.parent
def git(*args):return subprocess.check_output(['git','-C',str(R),*args])
class Links(HTMLParser):
    def __init__(self):super().__init__(convert_charrefs=True);self.items=[];self.current=None
    def handle_starttag(self,tag,attrs):
        if tag=='a':
            self.current={'url':dict(attrs).get('href',''),'label':''}
    def handle_data(self,s):
        if self.current is not None:self.current['label']+=s
    def handle_endtag(self,tag):
        if tag=='a' and self.current is not None:
            self.items.append(self.current);self.current=None
def sources():
    legacy=json.loads((D/'legacy-navigation.json').read_text(encoding='utf8'))
    # Verify every archived region against its source commit, not the modified template.
    for name,s in legacy['segments'].items():
        k='html' if 'html' in s else 'markdown'
        src='page.html.in' if k=='html' else 'README.md'
        line=git('show',legacy['sourceCommit']+':'+src).decode('utf8').splitlines()[s['line']-1]
        if line!=s[k] or hashlib.sha256(line.encode()).hexdigest()!=s['sha256']:raise ValueError('Historical segment differs: '+name)
    return legacy
def entries():
    names=[n for n in git('ls-files','-z').decode().split('\0') if re.fullmatch(r'(?:atlas-v\d+\.html|LEAN_THEOREM_GLOSSARY_v\d+\.(?:json|md))',n)]
    if not names:raise ValueError('No historical versions')
    rows=[]
    for n in sorted(names,key=lambda x:(-int(re.search(r'_?v(\d+)',x)[1]),x)):
        b=git('show',':'+n); h=hashlib.sha256(b).hexdigest();blob=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
        actual=git('rev-parse',':'+n).decode().strip()
        if blob!=actual:raise ValueError('Git blob mismatch '+n)
        revision=git('log','-1','--format=%H','--',n).decode().strip()
        if not revision:raise ValueError('Historical file has no committed revision '+n)
        # Existing historical versions are immutable, not edited to fake a current view.
        if git('show',revision+':'+n)!=b:raise ValueError('Historical file changed without commit: '+n)
        m=re.search(r'_?v(\d+)',n); rows.append({'version':int(m[1]),'file':n,'kind':'atlas' if n.startswith('atlas-v') else 'glossary','bytes':len(b),'sha256':h,'gitBlob':blob,'lastRevision':revision,'source':f'https://github.com/0thernes/erdos142-battlespace-dashboard/blob/{revision}/{n}'})
    return rows
def safe_link(u):
    if u.startswith(('https://','http://')) and urlparse(u).netloc:return u
    if re.fullmatch(r'(?:atlas-v\d+\.html|LEAN_THEOREM_GLOSSARY_v\d+\.(?:json|md))',u):return '../'+u
    if u.startswith('#'):return '../index.html'+u
    return None
HISTORY_BASE="https://0thernes.github.io/erdos142-battlespace-dashboard/history/"
def display_label(label):
    # Decode only complete entities for presentation; retain source label bytes in JSON.
    return re.sub(r'&(?:#[0-9]+|#[xX][0-9a-fA-F]+|[A-Za-z][A-Za-z0-9]+);',lambda m:html.unescape(m[0]),label)
def destination_index(rows,refs):
    assets={urljoin(HISTORY_BASE,"../"+r["file"]):r["file"] for r in rows}
    indexed={}
    for i,r in enumerate(refs):
        href=safe_link(r["url"])
        # Preserve query and fragment distinctions; never infer equivalence between different revisions.
        destination=urljoin(HISTORY_BASE,href) if href else None
        key=("url",destination) if href else ("unlinked",r["url"])
        if key not in indexed:indexed[key]={"destination":destination,"href":href,"unlinkedRawUrl":None if href else r["url"],"assetFile":assets.get(destination),"aliasIndices":[],"occurrences":0}
        group=indexed[key];group["aliasIndices"].append(i);group["occurrences"]+=r["occurrences"]
    return sorted(indexed.values(),key=lambda g:(g["destination"] or "",g["unlinkedRawUrl"] or ""))
def render(legacy,rows):
    links=[]
    for name,s in legacy['segments'].items():
        if 'html' in s:
            p=Links();p.feed(s['html']);ls=p.items
        else:ls=[{'label':m[0],'url':m[1]} for m in re.findall(r'\[([^\]]+)\]\((https?://[^)]+)\)',s['markdown'])]
        links.extend({'origin':name,**x} for x in ls)
    by={}
    for x in links:
        key=(x['label'],x['url'])
        by.setdefault(key,[]).append(x['origin'])
    unique=[{'label':a,'url':b,'origins':sorted(set(origins)),'originCounts':dict(sorted(Counter(origins).items())),'occurrences':len(origins)} for (a,b),origins in sorted(by.items())]
    data={'schema':1,'scope':'Historical publication files and prior navigation references. Not current claims, not the private research archive, not a unique proof count.','files':rows,'archivedReferences':unique,'destinationIndex':destination_index(rows,unique),'rawReferenceOccurrences':len(links),'sourceCommit':legacy['sourceCommit']}
    E=lambda t:html.escape(str(t),quote=True)
    by_asset={g['assetFile']:g for g in data['destinationIndex'] if g['assetFile']}
    def aliases(g):
        if not g:return ''
        rs=[unique[i] for i in g['aliasIndices']]
        items=''.join('<li><span>'+E(display_label(r['label']))+'</span> <small>('+E(r['occurrences'])+' occurrence(s): '+E(', '.join(f'{k} ({v})' for k,v in r['originCounts'].items()))+')</small><br><code>'+E(r['url'])+'</code></li>' for r in rs)
        return '<details class="aliases"><summary>'+str(len(rs))+' archived alias(es); '+str(g['occurrences'])+' original occurrence(s)</summary><ul>'+items+'</ul></details>'
    tr=''.join('<tr data-filter="assets"><td>'+str(r['version'])+'</td><td>'+E(r['kind'])+'</td><td><a href="../'+E(r['file'])+'">'+E(r['file'])+'</a>'+aliases(by_asset.get(r['file']))+'</td><td>'+str(r['bytes'])+'</td><td><code>'+E(r['sha256'])+'</code></td><td><a href="'+E(r['source'])+'">source revision</a></td></tr>' for r in rows)
    ls=[]
    for g in data['destinationIndex']:
        if g['assetFile']:continue
        rs=[unique[i] for i in g['aliasIndices']]
        label=E(display_label(rs[0]['label']) or rs[0]['url']);u=g['href']
        ls.append('<li data-filter="references">'+('<a href="'+E(u)+'">'+label+'</a>' if u else label+' <code>'+E(g['unlinkedRawUrl'])+'</code>')+aliases(g)+'</li>')
    raw=''.join('<details><summary>'+E(k)+' (verbatim prior source text)</summary><pre>'+E(s.get('html',s.get('markdown','')))+'</pre></details>' for k,s in legacy['segments'].items())
    css='*{box-sizing:border-box}body{background:#101925;color:#e8f1fc;font:16px/1.5 system-ui;margin:0}main{max-width:1200px;margin:auto;padding:18px}a{color:#77dcff;overflow-wrap:anywhere}a:focus-visible,input:focus-visible{outline:3px solid #fbbf24}section{background:#172438;padding:14px;border:1px solid #40536a;border-radius:10px;margin:1rem 0}table{border-collapse:collapse;width:100%;min-width:720px}td,th{border-bottom:1px solid #37475e;padding:8px;text-align:left;vertical-align:top}code,pre{overflow-wrap:anywhere;white-space:pre-wrap}small{color:#b9cbe1}input{padding:8px;font:inherit;width:min(100%,30rem)}.scroll{overflow:auto}summary{cursor:pointer}li{margin:6px 0}.paging{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin:.5rem 0}button{font:inherit;padding:4px 10px;cursor:pointer}button:disabled{cursor:default;opacity:.65}button:focus-visible{outline:3px solid #fbbf24}'
    js='''const q=document.getElementById("q"),status=document.getElementById("status"),size=50;
const groups=["assets","references"].map(name=>({name,page:0,rows:[...document.querySelectorAll(`[data-filter="${name}"]`)].map(e=>({e,text:(e.textContent+" "+[...e.querySelectorAll("a")].map(a=>a.getAttribute("href")).join(" ")).toLowerCase()}))}));
function render(reset=false){const x=q.value.trim().toLowerCase();let total=0,shown=0;for(const g of groups){if(reset)g.page=0;let matches=g.rows.filter(r=>r.text.includes(x));g.page=Math.max(0,Math.min(g.page,Math.ceil(matches.length/size)-1));for(const r of g.rows)r.e.hidden=true;let start=g.page*size,end=Math.min(start+size,matches.length);for(const r of matches.slice(start,end))r.e.hidden=false;total+=matches.length;shown+=end-start;document.getElementById(g.name+"-result").textContent=(matches.length?start+1:0)+"–"+end+" of "+matches.length;document.getElementById(g.name+"-prev").disabled=g.page===0;document.getElementById(g.name+"-next").disabled=end>=matches.length;}status.textContent=total+" matching distinct destinations; "+shown+" visible on these pages. All records remain available in history.json.";}
for(const g of groups){for(const [k,d] of [["prev",-1],["next",1]])document.getElementById(g.name+"-"+k).addEventListener("click",()=>{g.page+=d;render()});}q.addEventListener("input",()=>render(true));render();'''
    def controls(group):return '<div class="paging"><button type="button" id="'+group+'-prev">Previous</button> <button type="button" id="'+group+'-next">Next</button> <span id="'+group+'-result" role="status"></span></div>'
    page='<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ISR archive database</title><style>'+css+'</style></head><body><main><nav><a href="../index.html">Observatory</a> · <a href="../atlas-suite/index.html">Current ISR evidence</a> · <a href="history.json">Machine-readable history</a></nav><h1>ISR edition history</h1><p>One searchable historical database inside the existing repository. All retained version files keep their original URLs. Dated standings and lexical counts below are not current certification.</p><label>Filter version, file, source, or historical link <input id="q" type="search"></label><p id="status" role="status"></p><section><h2>'+str(len(rows))+' historical assets</h2>'+controls('assets')+'<div class="scroll" tabindex="0" aria-label="Scrollable historical asset table"><table><thead><tr><th>Edition</th><th>Type</th><th>File</th><th>Bytes</th><th>SHA-256</th><th>Immutable source</th></tr></thead><tbody>'+tr+'</tbody></table></div></section><section id="historical-links"><h2>'+str(len(ls))+' additional destinations</h2><p>'+str(len(data['destinationIndex']))+' resolved reference destinations, of which '+str(len(by_asset))+' are already in the asset table above. '+str(len(unique))+' distinct original alias/URL pairs and '+str(len(links))+' original occurrences retained. Expand aliases for their source locations and counts; all original labels are in history.json.</p>'+controls('references')+'<ul>'+''.join(ls)+'</ul></section><section><h2>Verbatim historical context</h2><p>Original navigation, source notes and verification context remain accessible; these fragments are not reclassified as current claims.</p>'+raw+'</section></main><script>'+js+'</script></body></html>\n'
    corrections, counts = glossary_audit.outputs(rows)
    marker = '<label>Filter version'
    if page.count(marker) != 1:
        raise ValueError("Missing archive search form")
    page = page.replace(marker, corrections + marker)
    return {'history.json':json.dumps(data,ensure_ascii=False,indent=2).encode()+b"\n",
            'glossary-counts.json': counts, 'index.html':page.encode()}
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--check',action='store_true');a=ap.parse_args()
    outputs=render(sources(),entries())
    for n,b in outputs.items():
        p=D/n
        if a.check:
            if p.read_bytes()!=b:raise SystemExit('Stale '+n)
        else:p.write_bytes(b)
    meta=json.loads(outputs['history.json'])
    print(len(meta['files']),'historical public assets;',meta['rawReferenceOccurrences'],'link occurrences;',len(meta['archivedReferences']),'distinct label/URL pairs')
if __name__=='__main__':main()
