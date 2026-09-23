"""Prospective pairing bindings; no provider or generated-test execution."""
import copy
import importlib.util
import json
from pathlib import Path

import pytest

from adaptive_testgen.generation.engine import RunConfig, config_dict

spec = importlib.util.spec_from_file_location('paired_comparison', Path(__file__).parents[1]/'scripts/compare-paired-coverage.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def save(path, value):
    path.write_text(json.dumps(value))
    return {'path': str(path), 'sha256': module.file_hash(path)}


def fixture(tmp_path):
    config = config_dict(RunConfig('/source', 'm.py', strategy='adaptive',
                                  format_repair_policy='compact_on_truncation'))
    rid = module.digest(config)[:24]
    cell = {'module_id':'/source::m.py','repeat':0,'adaptive_run_id':rid,'native_run_id':'native-old',
            'project_root':'/source','target_file':'m.py'}
    design = {'schema_version':1,'scope':'development','mode':'development_known_native_baseline',
              'repeat_ids':[0],'modules':[{'module_id':'/source::m.py','project_root':'/source',
               'target_file':'m.py','universe_sha256':'u'}], 'pairs':[{k:cell[k] for k in
                ('module_id','repeat','adaptive_run_id','native_run_id')}]}
    design_ref = save(tmp_path/'design.json',design)
    native_ref = save(tmp_path/'native.json', {'original_pair':'historical-adaptive'})
    policy_ref = save(tmp_path/'policy.json', {'policy':'prospective'})
    protocol = {'dry_run_only':False,'runs':[config], 'design':design_ref,
                'native_protocol':native_ref,'comparison_policy':policy_ref}
    protocol_ref = save(tmp_path/'candidate.json',protocol)
    runtime = {'commit':'a'*40,'dirty':False,'source_files':{'engine.py':'hash'}}
    ledger = str(tmp_path/'ledger.json')
    launch = {'manifest':protocol_ref['path'],'manifest_sha256':protocol_ref['sha256'],
              'runtime':runtime,'ledger':ledger,'ordered_run_ids':[rid]}
    manifest = {'design':design_ref,'native_protocol':native_ref,'comparison_policy':policy_ref,
                'adaptive_protocol':protocol_ref,'adaptive_runtime':runtime,'canonical_ledger':ledger,
                'adaptive_launch_receipt':save(tmp_path/'launch.json',launch)}
    return manifest,design,protocol,cell,launch


def test_new_optin_plan_bound_to_historical_native_without_rewriting_it(tmp_path):
    manifest,design,protocol,cell,_ = fixture(tmp_path)
    original = Path(manifest['native_protocol']['path']).read_bytes()
    module.validate_prospective_bindings(manifest,design,protocol)
    module.validate_design_cells(design,[cell])
    assert Path(manifest['native_protocol']['path']).read_bytes() == original


@pytest.mark.parametrize('field', ['design','native_protocol','comparison_policy'])
def test_candidate_protocol_must_bind_inputs_before_launch(tmp_path,field):
    manifest,design,protocol,_,_ = fixture(tmp_path)
    protocol[field] = {'path':'replacement','sha256':'other'}
    with pytest.raises(ValueError,match='does not bind'):
        module.validate_prospective_bindings(manifest,design,protocol)


@pytest.mark.parametrize('field,value', [('manifest_sha256','other'),('ordered_run_ids',['old-id']),
                                        ('ledger','/different-ledger'),('runtime',{'commit':'other'})])
def test_launch_receipt_cannot_attest_different_plan_order_runtime_or_ledger(tmp_path,field,value):
    manifest,design,protocol,_,launch = fixture(tmp_path)
    launch[field] = value
    manifest['adaptive_launch_receipt'] = save(tmp_path/'launch.json',launch)
    with pytest.raises(ValueError):
        module.validate_prospective_bindings(manifest,design,protocol)


def test_design_rejects_dropped_pair_new_pair_or_wrong_source(tmp_path):
    _,design,_,cell,_ = fixture(tmp_path)
    for cells in ([], [cell,cell], [{**cell,'native_run_id':'different'}], [{**cell,'target_file':'other.py'}]):
        with pytest.raises(ValueError):
            module.validate_design_cells(design,cells)


def test_hash_reference_rejects_postfreeze_design_mutation(tmp_path):
    manifest,*_ = fixture(tmp_path)
    Path(manifest['design']['path']).write_text('{}')
    with pytest.raises(ValueError,match='Changed reference'):
        module.reference(manifest['design'])


def test_guarded_candidate_and_extra_arm_rejected(tmp_path):
    manifest,design,protocol,_,_ = fixture(tmp_path)
    changed = copy.deepcopy(protocol)
    changed['dry_run_only'] = True
    with pytest.raises(ValueError,match='guarded'):
        module.validate_prospective_bindings(manifest,design,changed)
    changed = copy.deepcopy(protocol)
    changed['runs'][0]['strategy'] = 'full'
    with pytest.raises(ValueError,match='adaptive cases only'):
        module.validate_prospective_bindings(manifest,design,changed)


def test_preserved_v8_artifacts_loader_and_bounds_regression(tmp_path, monkeypatch):
    """Test-only receipt hydration in tmp_path; never a new prospective result."""
    original = Path(__file__).parents[1]/'artifacts/coverup-matched-v8-canonical/comparison-manifest.json'
    if not original.is_file():
        pytest.skip('Optional preserved V8/native artifacts unavailable')
    # Historical SUT fingerprints were captured without a source-checkout
    # PYTHONPATH. Inherited `src` exposes this checkout's egg-info to the
    # SUT's pip freeze despite no installed-environment change. Keep real
    # fingerprint verification, but isolate this artifact fixture's subprocess
    # search path from the test runner's package-loading convenience.
    monkeypatch.delenv('PYTHONPATH', raising=False)
    from adaptive_testgen.evaluation.paired_bounds import evaluate_bounds
    old = module.read(original)
    original_hash = module.file_hash(original)
    native_path = Path(old['native_protocol']['path'])
    native_hash = module.file_hash(native_path)
    cells = old['cells']
    adaptive_protocol = module.reference(old['adaptive_protocol'])
    runs = [c for c in adaptive_protocol['runs'] if c['strategy'] == 'adaptive']
    measured = {c['adaptive_run_id']:module.reference(c['adaptive_result']) for c in cells}
    modules = {}
    for cell in cells:
        modules[cell['module_id']] = {k:cell[k] for k in ('module_id','project_root','target_file')}
        modules[cell['module_id']]['universe_sha256'] = module.legacy.coverage_universe_hash(measured[cell['adaptive_run_id']])
    design = {'schema_version':1, 'scope':'development', 'mode':'development_known_native_baseline',
              'repeat_ids':list(range(5)), 'modules':list(modules.values()),
              'pairs':[{k:c[k] for k in ('module_id','repeat','adaptive_run_id','native_run_id')} for c in cells],
              'historical_adaptive_empty_run_ids':['43176bc2c85116a3320c1f6b']}
    manifest = copy.deepcopy(old)
    manifest['design'] = save(tmp_path/'regression-design.json',design)
    protocol = {'dry_run_only':False, 'runtime_commit':old['adaptive_runtime']['commit'], 'runs':runs,
                'design':manifest['design'], 'comparison_policy':old['comparison_policy'],
                'native_protocol':old['native_protocol']}
    manifest['adaptive_protocol'] = save(tmp_path/'regression-protocol.json',protocol)
    launch = {'runtime':old['adaptive_runtime'], 'manifest':manifest['adaptive_protocol']['path'],
              'manifest_sha256':manifest['adaptive_protocol']['sha256'], 'ledger':old['canonical_ledger'],
              'ordered_run_ids':[module.digest(config_dict(RunConfig(**c)))[:24] for c in runs],
              'scope':'synthetic unit-test attestation, not an actual launch'}
    manifest['adaptive_launch_receipt'] = save(tmp_path/'regression-launch.json',launch)
    gate = module.reference(old['adaptive_branch_gate'])
    gate['provenance'][str(Path(manifest['adaptive_protocol']['path']).resolve())] = manifest['adaptive_protocol']['sha256']
    manifest['adaptive_branch_gate'] = save(tmp_path/'regression-gate.json',gate)
    loaded_design, loaded_cells, adaptive, native, branch, hashes = module.load_inputs(manifest)
    result = evaluate_bounds(loaded_design, loaded_cells, adaptive, native, branch)
    assert len(result['pairs']) == 30 and result['evidence_status'] == 'complete'
    assert sum(r['native_classification'] == 'algorithmic_invalid_skip' for r in result['classifications']) == 3
    assert result['bounds']['line']['difference_pp'][0] == pytest.approx(8.092, abs=.001)
    assert result['bounds']['branch']['difference_pp'][0] == pytest.approx(5.329, abs=.001)
    module.verify_hashes(hashes)
    assert module.file_hash(original) == original_hash and module.file_hash(native_path) == native_hash
    # Real measured coordinates cannot be silently replaced by a different preflight universe.
    changed = copy.deepcopy(design)
    changed['modules'][0]['universe_sha256'] = '0'*64
    with pytest.raises(ValueError,match='universe'):
        evaluate_bounds(changed,loaded_cells,adaptive,native,branch)


def empty_fixture(tmp_path):
    result = {'run_id':'new-empty','valid':True,'accepted_count':0,'final_execution':None,
              'config':{'initial_tests':None},'fingerprints':{'config':'config','environment':'env'},
              'candidates':[], 'coverage':{'universe':[{'path':'m.py','line':1,'end':None}], 'covered':[]}}
    result['initial_coverage'] = copy.deepcopy(result['coverage'])
    state = {'run_id':result['run_id'],'result':result,'config':result['config'],
             'fingerprints':result['fingerprints'],'suite':{},'candidates':[],
             'coverage':result['coverage'],'initial_coverage':result['initial_coverage']}
    envelope = {'sha256':module.digest(state),'state':state}
    cell = {'adaptive_run_id':'new-empty','adaptive_result':save(tmp_path/'result.json',result)}
    save(tmp_path/'checkpoint.json',envelope)
    design = {'empty_adaptive_policy':'checkpoint_empty_inventory_zero_v1'}
    return design,cell,result,envelope


def test_new_empty_requires_explicit_policy_and_real_checkpoint_proof(tmp_path):
    design,cell,result,envelope = empty_fixture(tmp_path)
    hashes = {}
    module.attach_empty_inventory_proof({},cell,result,hashes)
    assert not hashes and 'adaptive_empty_inventory_proof' not in cell
    module.attach_empty_inventory_proof(design,cell,result,hashes)
    proof = cell['adaptive_empty_inventory_proof']
    assert proof['envelope'] == envelope and proof['checkpoint']['path'] == str(tmp_path/'checkpoint.json')
    module.verify_hashes(hashes)
    assert result['final_execution'] is None


@pytest.mark.parametrize('change', ['checksum','result','fingerprints','suite','initial_tests','accepted','coverage'])
def test_empty_inventory_contradictions_rejected_even_with_updated_envelope_hash(tmp_path,change):
    design,cell,result,envelope = empty_fixture(tmp_path)
    state = copy.deepcopy(envelope['state'])
    if change == 'result':
        state['result']['valid'] = False
    elif change == 'fingerprints':
        state['fingerprints']['environment'] = 'wrong'
    elif change == 'suite':
        state['suite']['test.py'] = 'def test_f(): pass'
    elif change == 'initial_tests':
        result['config']['initial_tests'] = {'test_seed.py':'test'}
        state['config'] = result['config']
        state['result'] = result
    elif change == 'accepted':
        result['candidates'] = [{'accepted':True}]
        state['candidates'] = result['candidates']
        state['result'] = result
    elif change == 'coverage':
        state['coverage']['covered'] = [{'path':'m.py','line':1,'end':None}]
    envelope = {'state':state,'sha256':'wrong' if change == 'checksum' else module.digest(state)}
    save(tmp_path/'checkpoint.json',envelope)
    with pytest.raises(ValueError,match='Empty checkpoint'):
        module.attach_empty_inventory_proof(design,cell,result,{})


def fresh_fixture(tmp_path):
    manifest,design,protocol,cell,_ = fixture(tmp_path)
    design['scope'] = 'validation'
    design['mode'] = 'fresh_paired_validation'
    design['ordered_tasks'] = [{'arm':'native','run_id':cell['native_run_id']},
                               {'arm':'adaptive','run_id':cell['adaptive_run_id']}]
    manifest['design'] = save(tmp_path/'fresh-design.json',design)
    protocol['design'] = manifest['design']
    case = {'run_id':cell['native_run_id'],'repeat':cell['repeat'],'target_file':cell['target_file'],
            'adaptive_run_id':cell['adaptive_run_id'],'adaptive_config':protocol['runs'][0],
            'config':{'project_root':cell['project_root'],'module_files':[cell['target_file']]}}
    native = {'design':manifest['design'],'comparison_policy':manifest['comparison_policy'],'cases':[case]}
    manifest['native_protocol'] = save(tmp_path/'fresh-native.json',native)
    protocol['native_protocol'] = manifest['native_protocol']
    manifest['adaptive_protocol'] = save(tmp_path/'fresh-adaptive.json',protocol)
    manifest['native_runtime'] = manifest['adaptive_runtime']
    receipt = {'runtime':manifest['adaptive_runtime'],'ledger':manifest['canonical_ledger'],
               'design':manifest['design'],'adaptive_protocol':manifest['adaptive_protocol'],
               'native_protocol':manifest['native_protocol'],'ordered_tasks':design['ordered_tasks'],
               'native_environments':{}}
    manifest['paired_launch_receipt'] = save(tmp_path/'fresh-launch.json',receipt)
    del manifest['adaptive_launch_receipt']
    return manifest,design,protocol,native,cell,receipt


def test_fresh_validation_uses_actual_shared_receipt_and_canonical_prospective_pair(tmp_path):
    manifest,design,protocol,native,cell,receipt = fresh_fixture(tmp_path)
    module.validate_prospective_bindings(manifest,design,protocol)
    assert module.validate_mixed_launch(manifest,design,protocol,native) == receipt
    module.validate_fresh_pair(native['cases'][0],cell,protocol['runs'][0])
    assert 'adaptive_result' not in native['cases'][0]
    assert 'native_launch_receipt' not in manifest and 'adaptive_launch_receipt' not in manifest


@pytest.mark.parametrize('fault', ['duplicate','missing','extra','reorder','wrong_runtime','wrong_ledger','old_protocol'])
def test_fresh_receipt_cannot_substitute_tasks_or_freeze(tmp_path,fault):
    manifest,design,protocol,native,_,receipt = fresh_fixture(tmp_path)
    if fault == 'duplicate':
        receipt['ordered_tasks'] = [receipt['ordered_tasks'][0]]*2
    elif fault == 'missing':
        receipt['ordered_tasks'] = receipt['ordered_tasks'][:1]
    elif fault == 'extra':
        receipt['ordered_tasks'] = [*receipt['ordered_tasks'], {'arm':'adaptive','run_id':'other'}]
    elif fault == 'reorder':
        receipt['ordered_tasks'] = list(reversed(receipt['ordered_tasks']))
    elif fault == 'wrong_runtime':
        receipt['runtime'] = {'commit':'old'}
    elif fault == 'wrong_ledger':
        receipt['ledger'] = '/other-ledger'
    else:
        receipt['native_protocol'] = {'path':'old','sha256':'old'}
    manifest['paired_launch_receipt'] = save(tmp_path/'fresh-launch.json',receipt)
    with pytest.raises(ValueError,match='Mixed launch'):
        module.validate_mixed_launch(manifest,design,protocol,native)


@pytest.mark.parametrize('fault', ['old_result','wrong_id','wrong_repeat','different_config','noncanonical'])
def test_fresh_case_rejects_historical_or_mismatched_candidate_binding(tmp_path,fault):
    _,_,protocol,native,cell,_ = fresh_fixture(tmp_path)
    case = copy.deepcopy(native['cases'][0])
    if fault == 'old_result':
        case['adaptive_result'] = {'path':'historical','sha256':'old'}
    elif fault == 'wrong_id':
        case['adaptive_run_id'] = 'old'
    elif fault == 'wrong_repeat':
        case['repeat'] = 1
    elif fault == 'different_config':
        case['adaptive_config']['max_tokens'] = 1
    else:
        case['adaptive_config']['criterion_policy'] = 'all_remaining'
    with pytest.raises(ValueError,match='Fresh native'):
        module.validate_fresh_pair(case,cell,protocol['runs'][0])


def test_fresh_native_must_bind_prospective_policy_and_design(tmp_path):
    manifest,design,protocol,native,_,_ = fresh_fixture(tmp_path)
    native['comparison_policy'] = {'path':'old','sha256':'old'}
    with pytest.raises(ValueError,match='Fresh native protocol'):
        module.validate_mixed_launch(manifest,design,protocol,native)
