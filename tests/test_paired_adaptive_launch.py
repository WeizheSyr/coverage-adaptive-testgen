"""Prospective launch rejection checks; all data synthetic and zero API calls."""
import copy
import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location('paired_launch', Path(__file__).parents[1]/'scripts/run-paired-adaptive.py')
launch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(launch)


def contract():
    runs = [{'strategy':'adaptive','qualname':None,'criterion_policy':'branch_focus',
             'format_repair_policy':'compact_on_truncation','model_identity':'gpt-6-luna:none',
             'history':'reset','dependencies':'prefetch','support_policy':'shared_full',
             'max_rounds':20,'max_stagnation':5,'backend':'bubblewrap','max_calls':28,'max_tokens':250000,'max_usd':.25,'wall_seconds':1800}]
    runtime = {'commit':'a'*40,'dirty':False,'source_files':{'engine':'hash'}}
    protocol = {'dry_run_only':False,'launch_hold_reasons':[], 'scope':'development',
                'mode':'development_known_native_baseline','ordered_run_ids':['new'], 'runtime':runtime,
                'runs':runs, 'model':{'name':'gpt-6-luna','reasoning':'none','max_output_tokens':2048},
                'scheduling':{'concurrency':4,'rpm':60,'tpm':200000,'policy':'asyncio_lock_fifo_tpm_acquisition_v1'}}
    proof = {'passed':True,'runtime':runtime,'ordered_run_ids':['new'],'runs_sha256':launch.digest(runs)}
    design = {'scope':'development','mode':'development_known_native_baseline','pairs':[{'adaptive_run_id':'new'}]}
    return protocol,proof,design


@pytest.mark.parametrize('field,value', [('dry_run_only',True),('launch_hold_reasons',['review']),
                                        ('ordered_run_ids',['old']),('mode','fresh_confirmation')])
def test_guarded_or_mismatched_protocol_rejected(field,value):
    protocol,proof,design = contract()
    protocol[field] = value
    with pytest.raises(ValueError):
        launch.validate_contract(protocol,proof,design,['new'])


@pytest.mark.parametrize('field,value', [('passed',False),('runtime',{'commit':'wrong'}),
                                        ('ordered_run_ids',['old']),('runs_sha256','wrong')])
def test_stale_preflight_rejected(field,value):
    protocol,proof,design = contract()
    proof[field] = value
    with pytest.raises(ValueError,match='Preflight'):
        launch.validate_contract(protocol,proof,design,['new'])


def budget():
    from dataclasses import asdict

    from adaptive_testgen.runtime.budget import Prices
    campaign = {'model':'gpt-6-luna','max_usd':200,'max_calls':10000,
                'max_tokens':100000000,'wall_seconds':100000}
    limits = {'usd':200,'calls':10000,'tokens':100000000,'wall_seconds':100000}
    ledger = {'limits':limits,'prices':asdict(Prices()),'started_at':0,'runs':{},'requests':{}}
    ledger['signature'] = launch.digest({'limits':limits,'prices':ledger['prices']})
    configs = contract()[0]['runs']
    return campaign,ledger,configs


def test_existing_campaign_headroom_valid_and_prior_run_forbidden():
    campaign,ledger,configs = budget()
    assert launch.validate_budget(campaign,ledger,configs,['new'],10)['calls'] == 0
    ledger['runs']['new'] = {'limits':{}}
    with pytest.raises(ValueError,match='already registered'):
        launch.validate_budget(campaign,ledger,configs,['new'],10)


@pytest.mark.parametrize('status', ['pending','unknown'])
def test_pending_or_unknown_reservations_not_free(status):
    campaign,ledger,configs = budget()
    ledger['requests']['q'] = {'status':status,'run_id':'old','reserved_usd':200,'reserved_tokens':1}
    with pytest.raises(ValueError,match='Pending|headroom'):
        launch.validate_budget(campaign,ledger,configs,['new'],10)


@pytest.mark.parametrize('field,value', [('max_calls',10001),('max_tokens',100000001),
                                        ('max_usd',201),('wall_seconds',100001)])
def test_insufficient_ceiling_or_wall_headroom_blocks_batch(field,value):
    campaign,ledger,configs = budget()
    configs[0][field] = value
    with pytest.raises(ValueError,match='headroom|wall budget'):
        launch.validate_budget(campaign,ledger,configs,['new'],10)


def test_changed_freeze_file_fails_before_launch(tmp_path):
    evidence = tmp_path/'source.py'
    evidence.write_text('original')
    hashes = {str(evidence):launch.file_hash(evidence)}
    launch.verify_hashes(hashes)
    evidence.write_text('changed')
    with pytest.raises(ValueError,match='Changed evidence'):
        launch.verify_hashes(hashes)


def test_changed_reference_and_empty_evidence_rejected(tmp_path):
    import json
    path = tmp_path/'preflight.json'
    path.write_text(json.dumps({'passed':True}))
    ref = {'path':str(path),'sha256':launch.file_hash(path)}
    path.write_text('{}')
    with pytest.raises(ValueError,match='Changed reference'):
        launch.reference(ref)
    with pytest.raises(ValueError,match='Missing evidence'):
        launch.verify_hashes({})


def test_altered_model_or_scheduling_policy_rejected():
    protocol,proof,design = contract()
    for category,key,value in [('model','max_output_tokens',4096),('scheduling','concurrency',8),
                               ('scheduling','tpm',800000)]:
        changed = copy.deepcopy(protocol)
        changed[category][key] = value
        with pytest.raises(ValueError):
            launch.validate_contract(changed,proof,design,['new'])


@pytest.mark.parametrize('change', ['signature','prices'])
def test_ledger_identity_cannot_be_substituted(change):
    campaign,ledger,configs = budget()
    if change == 'signature':
        ledger['signature'] = 'other'
    else:
        ledger['prices']['input_per_million'] *= 2
        ledger['signature'] = launch.digest({'limits':ledger['limits'],'prices':ledger['prices']})
    with pytest.raises(ValueError,match='prices/signature'):
        launch.validate_budget(campaign,ledger,configs,['new'],10)


def test_main_holds_canonical_lock_through_run_and_releases_after_failure(tmp_path, monkeypatch):
    import fcntl
    import json
    ledger = tmp_path/'ledger.json'
    ledger.write_text('{}')
    protocol = tmp_path/'protocol.json'
    protocol.write_text(json.dumps({'canonical_ledger':str(ledger)}))
    lock_path = ledger.with_name(ledger.name+'.paired-launch.lock')
    checked = []
    def fake_run(args, locked_ledger):
        assert locked_ledger == ledger and args.check_only
        with lock_path.open('a') as competing:
            with pytest.raises(BlockingIOError):
                fcntl.flock(competing, fcntl.LOCK_EX | fcntl.LOCK_NB)
        checked.append(True)
        raise ValueError('stop before any launch')
    monkeypatch.setattr(launch, 'run', fake_run)
    monkeypatch.setattr(launch.sys, 'argv', ['launcher','--protocol',str(protocol),
        '--analysis-freeze',str(tmp_path/'freeze.json'),'--receipt-dir',str(tmp_path/'receipt'),'--check-only'])
    with pytest.raises(ValueError,match='before any launch'):
        launch.main()
    assert checked == [True] and not (tmp_path/'receipt').exists()
    with lock_path.open('a') as released:
        fcntl.flock(released, fcntl.LOCK_EX | fcntl.LOCK_NB)
    assert ledger.read_text() == '{}'


def test_contending_launcher_never_reaches_run(tmp_path, monkeypatch):
    import fcntl
    import json
    ledger = tmp_path/'ledger.json'
    ledger.write_text('{}')
    protocol = tmp_path/'protocol.json'
    protocol.write_text(json.dumps({'canonical_ledger':str(ledger)}))
    monkeypatch.setattr(launch, 'run', lambda *_: pytest.fail('contending launcher entered run'))
    monkeypatch.setattr(launch.sys, 'argv', ['launcher','--protocol',str(protocol),
        '--analysis-freeze',str(tmp_path/'freeze.json'),'--receipt-dir',str(tmp_path/'receipt')])
    with ledger.with_name(ledger.name+'.paired-launch.lock').open('a') as held:
        fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with pytest.raises(BlockingIOError):
            launch.main()


@pytest.mark.parametrize('field,value', [('max_calls',29),('stability_repeats',1),('timeout',60),
                                        ('initial_tests',{'test_seed.py':'seed'}),('history','retain')])
def test_changed_generation_or_measurement_caps_rejected(field,value):
    protocol,proof,design = contract()
    protocol['runs'][0][field] = value
    proof['runs_sha256'] = launch.digest(protocol['runs'])
    with pytest.raises(ValueError,match='Fixed candidate'):
        launch.validate_contract(protocol,proof,design,['new'])
