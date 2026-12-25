"""survey_profiles.py -- first draft of the creature reader: nine characteristics and their raised bonuses, by letter position.

Covers the five older lines, not DH2. Run it on the farm (about a minute); writes profiles.json to the scratch folder.
Not part of the build; to be replaced by the real extractor.
"""
import json,fitz,os,re,sys
from collections import Counter,defaultdict
sys.path.insert(0,"scripts")
import dev_helpers as d
H=["ws","bs","s","t","ag","int","per","wp","fel"]
out=[]; bad=[]
for b,rec in d.man.items():
    if not rec["include"] or rec["line"]=="dh2": continue
    try: P=d.paras(b)
    except Exception: continue
    pages=sorted({p for p,x in P if re.search(r"(?i)\bWS\W+BS\W+S\W+T\b",x) or re.search(r"\bWounds: ?\d",x)})
    if not pages: continue
    doc=fitz.open(os.path.join("../Warhammer_40k",rec["path"]))
    for p in pages:
        ch=[]
        for bl in doc[p-1].get_text("dict", flags=fitz.TEXT_PRESERVE_LIGATURES|fitz.TEXT_PRESERVE_WHITESPACE)["blocks"]:
            for l in bl.get("lines",[]):
                for s in l["spans"]:
                    if s["text"].strip(): ch.append((s["bbox"][0],s["bbox"][1],s["bbox"][2],s["bbox"][3],s["size"],s["font"],s["text"].strip()))
        ws=[w for w in doc[p-1].get_text("words")]
        used=set()
        for w in ws:
            if w[4].lower()!="ws": continue
            row=sorted((v for v in ws if abs(v[1]-w[1])<4 and w[0]-1<=v[0]<w[0]+290 and v[4].lower() in H),key=lambda v:v[0])
            seq=[]
            for v in row:
                if len(seq)<9 and v[4].lower()==H[len(seq)]: seq.append(v)
            if len(seq)<9: continue
            k=(round(w[0]/6),round(w[1]/6))
            if k in used: continue
            used.add(k)
            cx=[(v[0]+v[2])/2 for v in seq]; step=(cx[-1]-cx[0])/8
            below=[c for c in ch if w[3]-3<=c[1]<=w[3]+34 and cx[0]-step*.6<=(c[0]+c[2])/2<=cx[-1]+step*.6 and re.fullmatch(r"[\d()\[\]†*x—–\-+ ]+",c[6])]
            big=max((c[4] for c in below),default=0)
            val=[""]*9; bon=[""]*9
            for c in sorted(below):
                i=min(range(9),key=lambda i:abs(cx[i]-(c[0]+c[2])/2))
                if c[4]>=big*.8: val[i]+=c[6]
                else: bon[i]+=c[6]
            up=[c for c in ch if -46<=c[1]-w[1]<-3 and w[0]-30<=c[0]<=w[0]+260 and c[4]>=9 and not re.search("Columbus",c[5])]
            t=" ".join(c[6] for c in sorted(up,key=lambda c:(round(c[1]/4),c[0])))
            ok=all(re.fullmatch(r"\d{1,3}|[—–\-]+|†?\d+†?",v) for v in val)
            r={"book":b,"line":rec["line"],"auth":rec["authority"],"page":p,"title":t,"val":val,"bon":bon,"ok":ok}
            out.append(r)
json.dump(out,open(d.SC+"profiles.json","w"),ensure_ascii=False)
print(len(out),"profiles;",sum(r["ok"] for r in out),"with nine clean values;",Counter(r["line"] for r in out))
