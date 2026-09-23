import copy
import importlib.util
import json
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location('native_comparison', Path(__file__).parents[1]/'scripts/compare-native-coverup.py')
assert spec and spec.loader
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)


def bind_measurement(r, outcome='passed'):
    coverage=copy.deepcopy(r['coverage'])
    execution={'outcome':outcome,'coverage':coverage,'details':{'measurement_schema':'canonical-source-v2',
        'replay':[{'outcome':outcome,'coverage':copy.deepcopy(coverage)} for _ in range(2)]}}
    r['initial_coverage']={'universe':copy.deepcopy(coverage['universe']),'covered':[]}
    r['final_execution']=execution
    return execution


def fixture():
    cells, adaptive, native = [], {}, {}
    universe = [{'path':'m.py','line':i,'end':None} for i in range(1,11)]
    universe += [{'path':'m.py','line':1,'end':i} for i in (2,3)]
    for module in range(6):
        for repeat in range(5):
            a, n = f'a{module}-{repeat}', f'n{module}-{repeat}'
            cells.append({'module_id':f'/p{module}::m.py','project_root':f'/p{module}','target_file':'m.py',
                          'repeat':repeat,'adaptive_run_id':a,'native_run_id':n})
            for rid, arm, target in ((a,'adaptive',adaptive),(n,'coverup_native',native)):
                covered = universe if arm=='adaptive' else universe[:8]+universe[-2:-1]
                target[rid] = {'run_id':rid,'config':{'project_root':f'/p{module}','target_file':'m.py',
                    'repeat':repeat,'strategy':arm},'coverage':{'universe':copy.deepcopy(universe),'covered':copy.deepcopy(covered)},
                    'valid':True,'final_execution':{'outcome':'passed'}}
                bind_measurement(target[rid])
    gate = {'threshold':.1,'fixed_module_denominator':6,'branch_gate':'pass','attribution_gate':'pass',
            'macro_original_alternative_reduction':.175,'retention':{'requested':10,'retained':10},
            'issues':[],'coverage_gate':'unresolved_missing_coverage','decision':'fail'}
    return cells,adaptive,native,gate


def test_both_endpoints_positive_and_old_full_gate_not_veto():
    report = M.evaluate(*fixture())
    assert report['decision']=='development_directional_pass'
    assert report['coverage']['line']['difference_pp']==pytest.approx(20)
    assert report['coverage']['branch']['difference_pp']==50
    assert len(report['pairs'])==30 and len(report['modules'])==6


@pytest.mark.parametrize('bad_arm',['adaptive','native'])
def test_invalid_suite_na_forbids_pass_without_dropping_pair(bad_arm):
    cells,a,n,g=fixture()
    r=(a if bad_arm=='adaptive' else n)[cells[0][f'{bad_arm}_run_id']]
    r['valid']=False
    r['final_execution']['outcome']='unstable'
    r['coverage']['covered']=[]
    report=M.evaluate(cells,a,n,g)
    assert report['decision']=='unresolved'
    assert report['coverage']['line']['difference_pp'] is None
    assert len(report['pairs'])==30 and len(report['invalid_runs'])==1


def test_valid_empty_zero_not_na():
    cells,a,n,g=fixture()
    r=n[cells[0]['native_run_id']]
    r.update(native_accepted_test_files=[],final_execution=None)
    r['coverage']['covered']=[]
    r['evaluation_provenance']={'initial_execution':bind_measurement(r,'no_tests')}
    r['final_execution']=None
    result=M.evaluate(cells,a,n,g)
    assert result['pairs'][0]['line']['native']==0
    assert result['pairs'][0]['line']['native_status']=='observed'
    assert result['decision']=='development_directional_pass'


def test_mixed_direction_or_tie_not_pass():
    cells,a,n,g=fixture()
    for r in n.values():
        r['coverage']['covered']=r['coverage']['universe'][:8]+r['coverage']['universe'][-2:]
        bind_measurement(r)
    assert M.evaluate(cells,a,n,g)['decision']=='not_passed'
    for r in a.values():
        r['coverage']['covered']=r['coverage']['universe'][:10]+r['coverage']['universe'][-2:-1]
        bind_measurement(r)
    assert M.evaluate(cells,a,n,g)['coverage']['branch']['difference_pp']==-50


@pytest.mark.parametrize('fault',['repeat','module','universe','algorithm'])
def test_missing_or_mismatched_cells_rejected(fault):
    cells,a,n,g=fixture()
    if fault=='repeat':
        cells[1]['repeat']=0
    elif fault=='module':
        cells.pop()
    elif fault=='universe':
        n[cells[0]['native_run_id']]['coverage']['universe'].pop()
    else:
        n[cells[0]['native_run_id']]['config']['strategy']='full'
    with pytest.raises(ValueError):
        M.evaluate(cells,a,n,g)


def test_macro_is_equal_module_not_pooled_targets():
    cells,a,n,g=fixture()
    for c in cells:
        if c['module_id']=='/p0::m.py':
            ar,nr=a[c['adaptive_run_id']],n[c['native_run_id']]
            universe=[{'path':'m.py','line':i,'end':None} for i in range(1000)]
            universe += [{'path':'m.py','line':0,'end':i} for i in (1,2)]
            ar['coverage']={'universe':universe,'covered':universe[-2:]}
            nr['coverage']={'universe':universe,'covered':universe}
            bind_measurement(ar)
            bind_measurement(nr)
    r=M.evaluate(cells,a,n,g)
    assert r['coverage']['line']['difference_pp']==pytest.approx(0,abs=1e-12)
    assert r['decision']=='not_passed'


def test_structural_branch_na_disclosed_no_zero_imputation():
    cells,a,n,g=fixture()
    for c in cells:
        if c['module_id']=='/p0::m.py':
            for r in (a[c['adaptive_run_id']],n[c['native_run_id']]):
                for key in ('universe','covered'):
                    r['coverage'][key]=[t for t in r['coverage'][key] if t['end'] is None]
                bind_measurement(r)
    r=M.evaluate(cells,a,n,g)
    assert r['coverage']['branch']['applicable_modules']==5
    assert r['coverage']['branch']['structural_na_modules']==['/p0::m.py']
    assert r['pairs'][0]['branch']['difference_pp'] is None


def test_branch_mechanism_failure_remains_veto():
    cells,a,n,g=fixture()
    g['retention']['retained']=9
    assert M.evaluate(cells,a,n,g)['decision']=='not_passed'


def usage_fixture(tmp_path):
    payload={'model':'gpt-6-luna','reasoning':{'effort':'none'},'temperature':0,
             'max_output_tokens':2048,'input':[{'role':'user','content':'hello'}]}
    bound=len(json.dumps(payload,ensure_ascii=False).encode())+512
    prices={'input_per_million':.1,'output_per_million':.5,'cached_per_million':.01,'cache_write_per_million':.125}
    audit={'request_id':'q','run_id':'n','request':payload,'status':'unknown'}
    (tmp_path/'q.json').write_text(json.dumps(audit))
    ledger={'prices':prices,'runs':{'n':{'limits':{'usd':.25,'calls':28,'tokens':250000,'wall_seconds':1800}}},
            'requests':{'q':{'run_id':'n','status':'unknown','reserved_tokens':bound+2048,
                            'reserved_usd':(bound*.125+2048*.5)/1e6}}}
    return payload,bound,ledger


def test_unknown_cost_and_token_bounds_not_zero(tmp_path):
    _,bound,ledger=usage_fixture(tmp_path)
    rows,_=M.usage_rows({'n':'native'},ledger,tmp_path)
    row=rows[0]
    assert row['known_usd']==0
    assert row['unknown_input_bound']==bound
    assert row['unknown_reserved_tokens']==bound+2048
    assert row['cost_admissible_interval_usd'][1]>0
    ledger['requests']['q']['reserved_tokens']+=1
    with pytest.raises(ValueError,match='reservation mismatch'):
        M.usage_rows({'n':'native'},ledger,tmp_path)


def test_native_nonzero_temperature_rejected(tmp_path):
    payload,_,ledger=usage_fixture(tmp_path)
    payload['temperature']=.7
    payload['top_p']=.95
    (tmp_path/'q.json').write_text(json.dumps({'request_id':'q','run_id':'n','request':payload,'status':'unknown'}))
    with pytest.raises(ValueError,match='decoding'):
        M.usage_rows({'n':'native'},ledger,tmp_path)


@pytest.mark.parametrize('field',['max_calls','max_tokens','max_usd','timeout','passes','max_concurrency'])
def test_budget_and_native_policy_differences_rejected(field):
    a={**M.CAPS,'wall_seconds':1800}
    n={**M.CAPS,'timeout':1800,'passes':3,'max_concurrency':1}
    M.validate_caps(a,n)
    n[field]+=1
    with pytest.raises(ValueError):
        M.validate_caps(a,n)


def test_changed_prospective_reference_rejected(tmp_path):
    p=tmp_path/'protocol.json'
    p.write_text('{}')
    ref={'path':str(p),'sha256':M.file_hash(p)}
    assert M.reference(ref)=={}
    p.write_text('{"changed":true}')
    with pytest.raises(ValueError,match='Changed reference'):
        M.reference(ref)


def test_no_applicable_branch_endpoint_cannot_claim_both_improved():
    cells,a,n,g=fixture()
    for r in list(a.values())+list(n.values()):
        for field in ('universe','covered'):
            r['coverage'][field]=[t for t in r['coverage'][field] if t['end'] is None]
        bind_measurement(r)
    report=M.evaluate(cells,a,n,g)
    assert report['decision']=='unresolved'
    assert report['coverage']['branch']['difference_pp'] is None


def test_unavailable_native_keeps_pair_as_na_without_invented_result():
    cells,a,n,g=fixture()
    rid=cells[0]['native_run_id']
    n[rid]={'run_id':rid,'comparison_unavailable':True,'reason':'Canonical replay infrastructure failed'}
    result=M.evaluate(cells,a,n,g)
    assert len(result['pairs'])==30
    assert result['decision']=='unresolved'
    assert result['pairs'][0]['line']['native_status']=='unresolved_missing_artifact'
    assert result['pairs'][0]['line']['native'] is None
    assert result['pairs'][0]['native_unavailable_reason']=='Canonical replay infrastructure failed'


@pytest.mark.parametrize('arm',['adaptive','native'])
def test_reported_coverage_must_equal_actual_final_execution(arm):
    cells,a,n,g=fixture()
    r=(a if arm=='adaptive' else n)[cells[0][f'{arm}_run_id']]
    r['coverage']['covered']=r['coverage']['covered'][:-1]
    with pytest.raises(ValueError,match='differs from final measured'):
        M.evaluate(cells,a,n,g)


@pytest.mark.parametrize('fault',['one_replay','different_replay','wrong_schema'])
def test_canonical_two_replay_proof_required(fault):
    cells,a,n,g=fixture()
    details=a[cells[0]['adaptive_run_id']]['final_execution']['details']
    if fault=='one_replay':
        details['replay'].pop()
    elif fault=='different_replay':
        details['replay'][1]['coverage']['covered'].pop()
    else:
        details['measurement_schema']='other'
    with pytest.raises(ValueError):
        M.evaluate(cells,a,n,g)


def test_frozen_engine_valid_empty_has_no_invented_final_replay():
    cells,a,n,g=fixture()
    r=a[cells[0]['adaptive_run_id']]
    r.update(accepted_count=0,candidates=[],final_execution=None)
    r['coverage']['covered']=[]
    result=M.evaluate(cells,a,n,g)
    assert result['pairs'][0]['line']['adaptive']==0
    assert result['pairs'][0]['line']['adaptive_status']=='observed'


def test_known_request_requires_http_status_and_decoded_usage_agreement():
    from dataclasses import asdict

    from adaptive_testgen.generation.models import decode_usage

    response={'usage':{'input_tokens':100,'output_tokens':20,'input_tokens_details':{'cached_tokens':3}}}
    usage=asdict(decode_usage(response))
    audit={'status':'completed','response':response,'usage':usage}
    record={'status':'completed','usage':copy.deepcopy(usage)}
    M.validate_request_account(audit,record)
    record['usage']['input_tokens']=101
    with pytest.raises(ValueError,match='differs from settled ledger'):
        M.validate_request_account(audit,record)
    record['usage']=usage
    audit['http_status']=500
    with pytest.raises(ValueError,match='contradicts audit status'):
        M.validate_request_account(audit,record)


def test_unknown_received_usage_is_not_treated_as_zero(tmp_path):
    _,_,ledger=usage_fixture(tmp_path)
    audit=json.loads((tmp_path/'q.json').read_text())
    audit.update(status='received_usage_unverified',response={'usage':{'input_tokens':1,'output_tokens':2}})
    (tmp_path/'q.json').write_text(json.dumps(audit))
    with pytest.raises(ValueError,match='requires reconciliation'):
        M.usage_rows({'n':'native'},ledger,tmp_path)


@pytest.mark.parametrize('fault',['extra','duplicate'])
def test_extra_or_duplicate_matching_run_audits_rejected(tmp_path,fault):
    _,_,ledger=usage_fixture(tmp_path)
    audit=json.loads((tmp_path/'q.json').read_text())
    if fault=='extra':
        audit['request_id']='q2'
    (tmp_path/'q2.json').write_text(json.dumps(audit))
    with pytest.raises(ValueError,match='request audit'):
        M.usage_rows({'n':'native'},ledger,tmp_path)
