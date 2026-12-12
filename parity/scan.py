import subprocess,ast,sys,json,hashlib,collections
M='/tmp/claude-0/s/922646782867/scratchpad/r64/mirror/'
def git(repo,*a):return subprocess.run(['git','-C',M+repo+'.git',*a],capture_output=True,check=True).stdout
def tree(repo,ref):
    out=[]
    for l in git(repo,'ls-tree','-r',ref).decode().splitlines():
        meta,path=l.split('\t',1);_,typ,oid=meta.split();out.append((path,oid))
    return out
def norm_defs(src):
    try:t=ast.parse(src)
    except Exception:return None
    res={}
    for n in ast.walk(t):
        if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)):
            b=n.body
            if b and isinstance(b[0],ast.Expr) and isinstance(getattr(b[0],'value',None),ast.Constant) and isinstance(b[0].value.value,str):n.body=b[1:] or [ast.Pass()]
            res.setdefault(n.name,set()).add(hashlib.sha1(ast.dump(n,annotate_fields=False).encode()).hexdigest())
    return res
receivers={'bybit-cluster-grid':['refs/m/heads/main','refs/m/heads/review/r41-grid-absorption'],'math':['refs/m/heads/main','refs/m/heads/review/r41-math-absorption'],
 'Terminan':['refs/m/heads/main','refs/m/heads/review/r41-terminan-absorption'],'unified-system':['refs/m/heads/main','refs/m/heads/review/r41-uni-absorption']}
blobs=collections.defaultdict(set);defs=collections.defaultdict(set);names=collections.defaultdict(set);seen=set()
for repo,refs in receivers.items():
    for ref in refs:
        for path,oid in tree(repo,ref):
            blobs[oid].add(f'{repo}:{ref.split("/")[-1]}:{path}')
            if path.endswith('.py') and (repo,oid) not in seen:
                seen.add((repo,oid))
                d=norm_defs(git(repo,'cat-file','blob',oid))
                for k,hs in (d or {}).items():
                    for h in hs:defs[h].add(repo)
                    names[k].add(repo)
def scan(repo,ref,label):
    rows=[]
    for path,oid in tree(repo,ref):
        if not path.endswith('.py'):
            rows.append(dict(path=path,kind='nonpy',exact=sorted(blobs.get(oid,()))[:2]));continue
        d=norm_defs(git(repo,'cat-file','blob',oid)) or {}
        total=sum(len(v) for v in d.values());same=sum(1 for v in d.values() for h in v if h in defs)
        byname=sum(1 for k in d if k in names)
        rows.append(dict(path=path,kind='py',exact=sorted(blobs.get(oid,()))[:2],defs=total,ast_identical=same,name_present=byname,names=len(d)))
    py=[r for r in rows if r['kind']=='py'];non=[r for r in rows if r['kind']=='nonpy']
    ex=sum(1 for r in py if r['exact']);full=sum(1 for r in py if not r['exact'] and r['defs'] and r['ast_identical']==r['defs'])
    part=sum(1 for r in py if not r['exact'] and r['defs'] and 0<r['ast_identical']<r['defs']);none=sum(1 for r in py if not r['exact'] and r['defs'] and r['ast_identical']==0);nodefs=sum(1 for r in py if not r['exact'] and not r['defs'])
    D=sum(r['defs'] for r in py);S=sum(r['ast_identical'] for r in py)
    summ=dict(label=label,files=len(rows),py=len(py),py_exact_blob=ex,py_all_defs_ast_identical=full,py_partial=part,py_no_def_match=none,py_no_defs=nodefs,defs_total=D,defs_ast_identical=S,nonpy=len(non),nonpy_exact=sum(1 for r in non if r['exact']))
    return summ,rows
out={}
for repo,ref,label in [('strattester','refs/m/heads/main','strattester@main'),('meta_analyse',sys.argv[1],'meta_analyse@'+sys.argv[1].split('/')[-1])]:
    s,r=scan(repo,ref,label);out[label]=dict(summary=s,rows=r);print(json.dumps(s))
json.dump(out,open('/tmp/claude-0/s/922646782867/scratchpad/r67/parity/parity.json','w'),indent=1)
