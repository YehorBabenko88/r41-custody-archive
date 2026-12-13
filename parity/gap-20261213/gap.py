import subprocess,ast,json,collections,re,sys
M='/tmp/claude-0/s/922646782867/scratchpad/r64/mirror/'
def git(repo,*a):return subprocess.run(['git','-C',M+repo+'.git',*a],capture_output=True,check=True).stdout
def tree(repo,ref):
    for l in git(repo,'ls-tree','-r',ref).decode().splitlines():
        meta,path=l.split('\t',1);_,typ,oid=meta.split()
        if typ=='blob':yield path,oid
def defs(src):
    try:t=ast.parse(src)
    except Exception:return None
    out=set()
    for n in t.body:
        if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)):
            out.add(n.name)
            if isinstance(n,ast.ClassDef):
                for m in n.body:
                    if isinstance(m,(ast.FunctionDef,ast.AsyncFunctionDef)) and not m.name.startswith('__'):out.add(n.name+'.'+m.name)
    return out
REC={'bybit-cluster-grid':['main','review/r41-grid-absorption','claude/grid-donor-free-20261212'],
 'math':['main','review/r41-math-absorption','claude/math-donor-capabilities-20261212'],
 'Terminan':['main','review/r41-terminan-absorption'],
 'unified-system':['main','review/r41-uni-absorption','claude/uni-donor-free-20261212']}
names=collections.defaultdict(set);seen=set();methods=collections.defaultdict(set)
for repo,refs in REC.items():
    for ref in refs:
        for path,oid in tree(repo,'refs/m/heads/'+ref):
            if path.endswith('.py') and oid not in seen:
                seen.add(oid);d=defs(git(repo,'cat-file','blob',oid)) or set()
                for k in d:
                    names[k].add(repo)
                    if '.' in k:methods[k.split('.')[1]].add(repo)
# donor universe: all branches, per path all distinct blobs
out={}
for donor in ['strattester','meta_analyse']:
    refs=[r for r in git(donor,'for-each-ref','--format=%(refname)','refs/m/heads').decode().split()]
    per=collections.defaultdict(lambda:{'blobs':set(),'refs':set()})
    for ref in refs:
        for path,oid in tree(donor,ref):
            if not path.endswith('.py'):continue
            if re.search(r'(^|/)(tests?|testing)/|(^|/)test_|_test\.py$|conftest\.py$',path):continue
            per[path]['blobs'].add(oid);per[path]['refs'].add(ref.replace('refs/m/heads/',''))
    rows=[]
    for path,v in per.items():
        allnames=set()
        for oid in v['blobs']:allnames|=defs(git(donor,'cat-file','blob',oid)) or set()
        pub=[n for n in allnames if not n.split('.')[-1].startswith('_')]
        miss=[]
        for n in pub:
            if n in names:continue
            if '.' in n:
                if n.split('.')[0] in names:continue  # class exists; method rename tolerated
                miss.append(n)
            else:miss.append(n)
        rows.append(dict(path=path,refs=len(v['refs']),onmain='main' in v['refs'],ex_refs=sorted(v['refs'])[:3],pub=len(pub),missing=sorted(miss)))
    out[donor]=sorted(rows,key=lambda r:-len(r['missing']))
json.dump(out,open(sys.argv[1],'w'),indent=1)
for d,rows in out.items():
    g=[r for r in rows if r['missing']]
    print(d,'files',len(rows),'with_gaps',len(g),'missing_defs',sum(len(r['missing']) for r in g))
