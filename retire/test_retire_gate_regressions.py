import sys,json,hashlib,subprocess
from pathlib import Path
import pytest
sys.path.insert(0,str(Path(__file__).parent));import retire_gate as g

@pytest.mark.parametrize('path',['integration/four_owner/cohort.json','docs/qualification/offline-causal-20261120/cohort.json'])
def test_live_cohort_dependency_is_scanned(path,tmp_path,monkeypatch):
 def run(*cmd,**kwargs):
  if 'ls-tree' in cmd:return path+'\n'
  if 'show' in cmd:return '{"repository":"YehorBabenko88/strattester"}'
  return ''
 monkeypatch.setattr(g,'run',run)
 assert g.scan_tree('unified-system','final',tmp_path)

@pytest.mark.parametrize('with_block',["ref: '"+'a'*40+"'\n      repository: 'YehorBabenko88/bybit-cluster-grid'",'repository: YehorBabenko88/bybit-cluster-grid\n      ref: '+'a'*40])
def test_grid_checkout_order_and_quotes_are_checked(with_block,tmp_path,monkeypatch):
 text='jobs:\n  checks:\n    steps:\n    - uses: actions/checkout@v4\n      with:\n        '+with_block.replace('\n      ','\n        ')+'\n'
 def run(*cmd,**kwargs):
  if 'ls-tree' in cmd:return '.github/workflows/check.yml\n'
  if 'show' in cmd:return text
  return ''
 monkeypatch.setattr(g,'run',run);calls=[]
 def fetch(*args,**kwargs):calls.append(args);return subprocess.CompletedProcess(args,1)
 monkeypatch.setattr(g.subprocess,'run',fetch)
 assert g.g5({'unified-system':['final']},tmp_path)
 assert len(calls)==1

def metadata(tmp_path):
 root=tmp_path/'github-metadata';root.mkdir();sums=[];data={}
 for donor in g.DONORS:
  (root/donor).mkdir()
  for name in ['repo','issues','pulls','issue_comments','review_comments','labels','milestones']:
   obj={'id':1,'body':'preserved'};obj=obj if name=='repo' else [obj]
   raw=json.dumps(obj).encode();(root/donor/(name+'.json')).write_bytes(raw);sums.append(hashlib.sha256(raw).hexdigest()+'  '+donor+'/'+name+'.json');data[(donor,name)]=obj
 (root/'SHA256SUMS').write_text('\n'.join(sums)+'\n');return data

@pytest.mark.parametrize('name',['issues','pulls','issue_comments','review_comments'])
def test_same_count_metadata_edit_fails_closed(tmp_path,monkeypatch,name):
 data=metadata(tmp_path)
 def run(*cmd,**kwargs):
  if '--jq' in cmd:return '1\n'
  endpoint=next(x for x in cmd if isinstance(x,str) and x.startswith('repos/'))
  donor=endpoint.split('/')[2];part=endpoint.split('/',3)[3].split('?')[0] if endpoint.count('/')>2 else 'repo'
  key={'issues/comments':'issue_comments','pulls/comments':'review_comments'}.get(part,part)
  obj=data[(donor,key)]
  if donor=='strattester' and key==name:obj=[{'id':1,'body':'edited live'}]
  return json.dumps(obj if key=='repo' else [obj])
 monkeypatch.setattr(g,'run',run)
 assert any('live metadata content differs: strattester/'+name+'.json' in p for p in g.g2(tmp_path))


def test_unchanged_complete_metadata_passes(tmp_path,monkeypatch):
 data=metadata(tmp_path)
 def run(*cmd,**kwargs):
  endpoint=next(x for x in cmd if isinstance(x,str) and x.startswith('repos/'))
  parts=endpoint.split('/');donor=parts[2]
  part='/'.join(parts[3:]).split('?')[0] or 'repo'
  key={'issues/comments':'issue_comments','pulls/comments':'review_comments'}.get(part,part)
  obj=data[(donor,key)];return json.dumps(obj if key=='repo' else [obj])
 monkeypatch.setattr(g,'run',run)
 assert g.g2(tmp_path)==[]


def test_g7_comment_only_claims_are_not_coverage(tmp_path,monkeypatch):
 tables={'grid':['candles','executions','data_gaps','orderbook_observations','open_interest_samples','archive_sources','historical_trades','archive_import_checkpoints','archive_coverage'],'math':['profiles'],'terminan':['paper_fills','level_map','level_sync_journal','checkpoints']}
 source='def receiver_map():\n return '+repr(tables)+'\n'
 comment='# '+repr(tables)+" 'uni.donor-retirement.meta-export.v1'\n"
 monkeypatch.setattr(g,'_show',lambda repo,ref,path,work: source if path==g.META_TABLES else comment)
 receivers={'unified-system':['u'],'bybit-cluster-grid':['g'],'math':['m'],'Terminan':['t']}
 ingest={owner:[{'repo':repo,'ref':ref,'path':'claim.py'}] for owner,repo,ref in [('grid','bybit-cluster-grid','g'),('math','math','m'),('terminan','Terminan','t')]}
 assert g.g7(receivers,ingest,tmp_path)


def test_g7_empty_contract_and_wrong_owner_ref_are_denied(tmp_path,monkeypatch):
 monkeypatch.setattr(g,'_show',lambda *args:'def receiver_map():\n return {}\n')
 ingest={x:[{'repo':'math','ref':'m','path':'claim.py'}] for x in ['grid','math','terminan']}
 errors=g.g7({'unified-system':['u'],'math':['m']},ingest,tmp_path)
 assert any('closed Meta v1' in x for x in errors)
 assert any('wrong owner' in x for x in errors)


def test_no_preservation_evidence_cannot_be_ready():
 assert g.g8({},None,None,None,'.')

def preservation_fixture(tmp_path,monkeypatch):
 receivers={repo:['final'] for repo in ['bybit-cluster-grid','math','Terminan','unified-system']}
 pins={repo:{'final':'b'*40} for repo in receivers}
 monkeypatch.setattr(g,'run',lambda *args,**kwargs:'b'*40+'\n')
 tables=[]
 expected={'grid':['candles','executions','data_gaps','orderbook_observations','open_interest_samples','archive_sources','historical_trades','archive_import_checkpoints','archive_coverage'],'math':['profiles'],'terminan':['paper_fills','level_map','level_sync_journal','checkpoints']}
 for owner,names in expected.items():
  for table in names:
   raw=b'["synthetic-row"]\n';item={'table':table,'receiver':owner,'sha256':hashlib.sha256(raw).hexdigest(),'source_count':1,'received_count':1,'restored_count':1}
   for field in ['source_rows','received_rows','restored_rows']:
    filename=table+'-'+field+'.jsonl';(tmp_path/filename).write_bytes(raw);item[field]=filename
   tables.append(item)
 evidence={'schema':'custody.meta-preservation-readback.v1','source_commit':'a'*40,'receiver_refs':pins,'source_inventory':[t['table'] for t in tables],'tables':tables}
 return receivers,evidence


def write_evidence(tmp_path,value):
 path=tmp_path/'qualified-synthetic.json';raw=json.dumps(value,sort_keys=True,separators=(',',':')).encode();path.write_bytes(raw)
 return path,hashlib.sha256(raw).hexdigest()


def test_g8_synthetic_artifact_comparison_passes(tmp_path,monkeypatch):
 receivers,value=preservation_fixture(tmp_path,monkeypatch);path,digest=write_evidence(tmp_path,value)
 assert g.g8(receivers,path,digest,'a'*40,tmp_path)==[]

@pytest.mark.parametrize('fault',['count','bool','missing_table','source_inventory','pin','source_pin','false_flag','restore_bytes','artifact_digest','traversal','same_file'])
def test_g8_invalid_preservation_evidence_fails_closed(tmp_path,monkeypatch,fault):
 receivers,value=preservation_fixture(tmp_path,monkeypatch)
 if fault=='count':value['tables'][0]['restored_count']=2
 if fault=='bool':value['tables'][0]['source_count']=True
 if fault=='missing_table':value['tables'].pop()
 if fault=='source_inventory':value['source_inventory'].append('unknown_installed_table')
 if fault=='pin':value['receiver_refs']['math']['final']='c'*40
 if fault=='source_pin':value['source_commit']='c'*40
 if fault=='false_flag':value['preserved']=True
 if fault=='restore_bytes':(tmp_path/value['tables'][0]['restored_rows']).write_bytes(b'["changed"]\n')
 if fault=='traversal':value['tables'][0]['restored_rows']='../foreign.jsonl'
 if fault=='same_file':value['tables'][0]['restored_rows']=value['tables'][0]['source_rows']
 path,digest=write_evidence(tmp_path,value)
 if fault=='artifact_digest':digest='f'*64
 assert g.g8(receivers,path,digest,'a'*40,tmp_path)


def test_g1_through_g7_pass_without_g8_cannot_yield_global_go(tmp_path,monkeypatch,capsys):
 path=tmp_path/'receivers.json';path.write_text('{}')
 for name in ['g1','g2','g3','g4','g5','g7']:monkeypatch.setattr(g,name,lambda *args:[])
 monkeypatch.setattr(sys,'argv',['retire_gate.py','--receivers',str(path),'--settings-checked'])
 assert g.main()==1
 output=json.loads(capsys.readouterr().out)
 assert output['verdict']=='NO_GO'
 assert output['checks']['G8_meta_preservation_restore']['ok'] is False


@pytest.mark.parametrize('text',["jobs: {a: {steps: [{uses: actions/checkout@v4, with: {repository: YehorBabenko88/bybit-cluster-grid, ref: main}}]}}", "jobs: {a: {steps: [{uses: actions/checkout@v4, with: {repository: YehorBabenko88/bybit-cluster-grid, ref: a, ref: b}}]}}"])
def test_ambiguous_or_unpinned_checkout_is_denied(text):
 with pytest.raises(ValueError):g._grid_checkout_pins(text)


def test_fetched_contract_is_never_executed(tmp_path):
 sentinel=tmp_path/'must-not-exist'
 source='from pathlib import Path\nPath('+repr(str(sentinel))+').write_text("executed")\ndef receiver_map():\n return {}\n'
 assert g.meta_receiver_map(source)=={}
 assert not sentinel.exists()


def test_annotated_receiver_declaration_is_safe():
 literals,apis=g._module_contract('uninitialised: str\nSCHEMA="uni.donor-retirement.meta-export.v1"\n')
 assert 'uni.donor-retirement.meta-export.v1' in literals


def test_linked_restore_witness_is_denied(tmp_path,monkeypatch):
 receivers,value=preservation_fixture(tmp_path,monkeypatch)
 path,digest=write_evidence(tmp_path,value)
 original=Path.is_symlink;target=tmp_path/value['tables'][0]['restored_rows']
 monkeypatch.setattr(Path,'is_symlink',lambda self:self==target or original(self))
 assert g.g8(receivers,path,digest,'a'*40,tmp_path)



def test_g7_reads_frozen_g3_commit_without_refetch(tmp_path,monkeypatch):
 (tmp_path/'math.git').mkdir();calls=[]
 def run(*cmd,**kwargs):
  calls.append(cmd)
  if 'rev-parse' in cmd:return 'c'*40+'\n'
  if 'show' in cmd:return 'frozen module'
  raise AssertionError('unexpected fetch')
 monkeypatch.setattr(g,'run',run)
 assert g._show('math','final','module.py',tmp_path)=='frozen module'
 assert not any('fetch' in cmd for cmd in calls)
 assert any('c'*40+':module.py' in cmd for cmd in calls)
