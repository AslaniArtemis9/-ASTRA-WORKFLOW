#!/usr/bin/env python3
"""ASTRA Research CLI — standard-library-only evidence register."""
import argparse, json, sys
from datetime import datetime, timezone
from pathlib import Path

SOURCE_TYPES = {"primary","systematic_review","review","textbook","official_dataset","other"}
VERIFY = {"unverified","metadata_checked","content_reviewed","independently_verified"}

def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

def paths(workspace):
    root=Path(workspace)
    return root,root/"sources.json",root/"claims.json"

def load(path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default

def save(path, data):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+".tmp")
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    tmp.replace(path)

def validate_source(s):
    errors=[]
    for k in ("source_id","title","source_type","verification_status"):
        if not isinstance(s.get(k),str) or not s[k].strip(): errors.append("missing/invalid "+k)
    if s.get("source_type") not in SOURCE_TYPES: errors.append("invalid source_type")
    if s.get("verification_status") not in VERIFY: errors.append("invalid verification_status")
    if not isinstance(s.get("claims_supported",[]),list): errors.append("claims_supported must be a list")
    return errors

def metadata_score(s):
    fields=("title","authors_or_institution","publication_date","url_or_doi","source_type","methods","limitations","accessed_at")
    return round(100*sum(bool(str(s.get(k,"")).strip()) for k in fields)/len(fields))

def add_source(workspace,s):
    errors=validate_source(s)
    if errors: raise ValueError("; ".join(errors))
    _,sp,_=paths(workspace); data=load(sp,[])
    if any(x.get("source_id")==s["source_id"] for x in data): raise ValueError("duplicate source_id")
    s.setdefault("accessed_at",now()); data.append(s); save(sp,data)

def add_claim(workspace,c):
    for k in ("claim_id","statement","confidence"):
        if not str(c.get(k,"")).strip(): raise ValueError("missing "+k)
    if c["confidence"] not in {"high","medium","low","unknown"}: raise ValueError("invalid confidence")
    _,_,cp=paths(workspace); data=load(cp,[])
    if any(x.get("claim_id")==c["claim_id"] for x in data): raise ValueError("duplicate claim_id")
    c.setdefault("supporting_sources",[]); c.setdefault("contradicting_sources",[]); c.setdefault("rationale","")
    data.append(c); save(cp,data)

def build_report(workspace):
    _,sp,cp=paths(workspace); sources=load(sp,[]); claims=load(cp,[])
    out=["# ASTRA Research Report","",f"Generated: {now()}",""," > Metadata scores are completeness indicators, not credibility ratings.","","## Claims",""]
    if not claims: out.append("_No claims registered._")
    for c in claims:
        out += [f"### {c['claim_id']}: {c['statement']}","",f"- Confidence: **{c['confidence']}**",f"- Supporting: {', '.join(c.get('supporting_sources',[])) or 'None recorded'}",f"- Contradicting: {', '.join(c.get('contradicting_sources',[])) or 'None recorded'}",f"- Rationale / limitations: {c.get('rationale','Not recorded')}",""]
    out += ["## Sources",""]
    if not sources: out.append("_No sources registered._")
    for s in sources:
        out += [f"### {s['source_id']}: {s['title']}","",f"- Author / institution: {s.get('authors_or_institution','Not recorded')}",f"- Type: {s['source_type']}",f"- Publication date: {s.get('publication_date','Not recorded')}",f"- DOI / URL: {s.get('url_or_doi','Not recorded')}",f"- Verification: {s['verification_status']}",f"- Metadata completeness: {metadata_score(s)} / 100",f"- Methods: {s.get('methods','Not recorded')}",f"- Limitations: {s.get('limitations','Not recorded')}",f"- Conflicts: {s.get('conflicts_of_interest','Not recorded')}",""]
    return "\n".join(out)

def main(argv=None):
    p=argparse.ArgumentParser(description="ASTRA Research evidence register")
    p.add_argument("--workspace",default="./astra_workspace")
    sub=p.add_subparsers(dest="cmd",required=True)
    sub.add_parser("init")
    for n in ("add-source","add-claim"):
        q=sub.add_parser(n); q.add_argument("--input",required=True)
    q=sub.add_parser("report"); q.add_argument("--output")
    sub.add_parser("validate")
    a=p.parse_args(argv); root,sp,cp=paths(a.workspace)
    try:
        if a.cmd=="init":
            root.mkdir(parents=True,exist_ok=True)
            if not sp.exists(): save(sp,[])
            if not cp.exists(): save(cp,[])
            print("Initialized",root)
        elif a.cmd in {"add-source","add-claim"}:
            obj=json.loads(Path(a.input).read_text(encoding="utf-8"))
            (add_source if a.cmd=="add-source" else add_claim)(a.workspace,obj); print("Record added.")
        elif a.cmd=="report":
            value=build_report(a.workspace)
            if a.output: Path(a.output).write_text(value+"\n",encoding="utf-8")
            else: print(value)
        elif a.cmd=="validate":
            sources,claims=load(sp,[]),load(cp,[]); errors=[]
            for i,s in enumerate(sources): errors += [f"source[{i}]: {e}" for e in validate_source(s)]
            ids={s.get("source_id") for s in sources}
            for i,c in enumerate(claims):
                for sid in c.get("supporting_sources",[])+c.get("contradicting_sources",[]):
                    if sid not in ids: errors.append(f"claim[{i}]: unknown source {sid}")
            if errors: print("\n".join(errors),file=sys.stderr); return 1
            print(f"Valid: {len(sources)} sources, {len(claims)} claims.")
        return 0
    except (OSError,ValueError,json.JSONDecodeError) as e:
        print("error:",e,file=sys.stderr); return 2

if __name__=="__main__": raise SystemExit(main())
