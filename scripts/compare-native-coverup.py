#!/usr/bin/env python3
"""Offline paired development comparison of native CoverUp and frozen V8 adaptive."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import statistics
from fractions import Fraction
from pathlib import Path
from typing import Any

CAPS = {'max_calls': 28, 'max_tokens': 250000, 'max_usd': .25}


def digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path: Path) -> Any:
    return json.loads(path.read_text())


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def reference(ref: dict[str, Any]) -> Any:
    path = Path(ref['path'])
    require(file_hash(path) == ref['sha256'], 'Changed reference: '+str(path))
    return read(path)


def verify_hashes(hashes: dict[str, str]) -> None:
    require(bool(hashes), 'Missing evidence hashes')
    for p, h in hashes.items():
        require(file_hash(Path(p)) == h, 'Changed evidence: '+p)


def coverage_universe_hash(result: dict[str, Any]) -> str:
    return digest(sorted(result['coverage']['universe'], key=lambda target: json.dumps(target, sort_keys=True)))


def validate_endpoint(result: dict[str, Any]) -> None:
    if result['valid'] is not True:
        return  # Invalid suite coverage stays NA; never promote a cleared metric to success.
    empty_native = result.get('native_accepted_test_files') == []
    empty_adaptive = result.get('accepted_count') == 0
    measured = result.get('final_execution')
    if empty_native or empty_adaptive:
        require(not result['coverage']['covered'], 'Empty generated suite must have zero observed coverage')
    if empty_native:
        measured = result['evaluation_provenance']['initial_execution']
    elif empty_adaptive and measured is None:
        require(not any(c.get('accepted') for c in result.get('candidates', []))
                and not result['config'].get('initial_tests')
                and not result['initial_coverage']['covered'], 'Empty adaptive suite evidence conflicts')
        require(result['coverage']==result['initial_coverage'], 'Empty adaptive universe differs from initial coverage')
        return  # Frozen engine explicitly has no final test replay for an empty suite.
    if not isinstance(measured, dict):
        raise ValueError('Valid nonempty endpoint lacks final execution')
    require(result['coverage']==measured['coverage'], 'Reported coverage differs from final measured coverage')
    details = measured['details']
    require(details.get('measurement_schema')=='canonical-source-v2', 'Noncanonical final coverage measurement')
    expected = 'no_tests' if empty_native or empty_adaptive else 'passed'
    replays = details.get('replay', [])
    require(measured['outcome']==expected and len(replays)==2
            and all(r['outcome']==expected and r['coverage']==measured['coverage'] for r in replays),
            'Valid endpoint lacks exactly two successful stable canonical replays')


def coverage(result: dict[str, Any], metric: str) -> tuple[float | None, int, str]:
    validate_endpoint(result)
    universe = result['coverage']['universe']
    covered = result['coverage']['covered']
    u, c = {digest(t) for t in universe}, {digest(t) for t in covered}
    require(len(u) == len(universe) and len(c) == len(covered) and c <= u, 'Invalid coverage target sets')
    branch = metric == 'branch'
    denominator = sum((t['end'] is not None) == branch for t in universe)
    if not denominator:
        return None, 0, 'structural_na'
    if result['valid'] is not True:
        return None, denominator, 'unresolved_invalid_suite'
    final = result.get('final_execution')
    if final is not None:
        require(final['outcome'] in ('passed', 'no_tests'), 'Valid result contradicts final execution')
    numerator = sum((t['end'] is not None) == branch for t in covered)
    if result.get('native_accepted_test_files') == [] or result.get('accepted_count') == 0:
        require(not covered, 'Empty generated suite must have zero observed coverage')
    return numerator / denominator, denominator, 'observed'


def evaluate(cells: list[dict[str, Any]], adaptive: dict[str, Any], native: dict[str, Any],
             branch_gate: dict[str, Any]) -> dict[str, Any]:
    modules = sorted({c['module_id'] for c in cells})
    require(len(cells) == 30 and len(modules) == 6, 'Require fixed six modules and30 paired cells')
    require(len({c['adaptive_run_id'] for c in cells}) == len({c['native_run_id'] for c in cells}) == 30,
            'Duplicate paired run IDs')
    require(set(adaptive) == {c['adaptive_run_id'] for c in cells}
            and set(native) == {c['native_run_id'] for c in cells}, 'Missing or extra paired results')
    for module in modules:
        require(sorted(c['repeat'] for c in cells if c['module_id'] == module) == list(range(5)),
                'Missing or duplicate declared repeat')
    paired = []
    universes: dict[str, str] = {}
    for cell in cells:
        a, n = adaptive[cell['adaptive_run_id']], native[cell['native_run_id']]
        unavailable = n.get('comparison_unavailable') is True
        require(n['run_id']==cell['native_run_id'], 'Unavailable native identity mismatch')
        for result, arm in ([(a,'adaptive')] if unavailable else [(a,'adaptive'),(n,'native')]):
            require(result['run_id'] == cell[f'{arm}_run_id'], 'Paired run identity mismatch')
            require(result['config']['repeat'] == cell['repeat'], 'Paired repeat mismatch')
            require(result['config']['project_root'] == cell['project_root']
                    and result['config']['target_file'] == cell['target_file'], 'Paired target mismatch')
            require(result['config']['strategy'] == ('adaptive' if arm == 'adaptive' else 'coverup_native'),
                    'Wrong algorithm arm')
            require(type(result['valid']) is bool, 'Missing validity evidence')
        uh = coverage_universe_hash(a)
        require(unavailable or uh == coverage_universe_hash(n), 'Native/adaptive canonical universe mismatch')
        require(cell['module_id'] not in universes or universes[cell['module_id']] == uh,
                'Cross-repeat canonical universe mismatch')
        universes[cell['module_id']] = uh
        row = {k:cell[k] for k in ('module_id', 'repeat', 'adaptive_run_id', 'native_run_id')}
        row['valid'] = {'adaptive': a['valid'], 'native': False if unavailable else n['valid']}
        row['native_unavailable_reason'] = n.get('reason') if unavailable else None
        for metric in ('line', 'branch'):
            av, den, ast = coverage(a, metric)
            nv, nden, nst = (None,den,'unresolved_missing_artifact') if unavailable else coverage(n, metric)
            require(den == nden, 'Coverage denominators differ')
            fraction = None
            if av is not None and nv is not None:
                numerator = sum((t['end'] is not None)==(metric=='branch') for t in a['coverage']['covered'])
                numerator -= sum((t['end'] is not None)==(metric=='branch') for t in n['coverage']['covered'])
                fraction = Fraction(numerator*100,den)
            row[metric] = {'adaptive': av, 'native': nv, 'denominator': den,
                           'adaptive_status': ast, 'native_status': nst,
                           'difference_pp': float(fraction) if fraction is not None else None,
                           'difference_fraction': [fraction.numerator,fraction.denominator] if fraction is not None else None}
        paired.append(row)
    table = []
    for module in modules:
        rows = [r for r in paired if r['module_id'] == module]
        entry: dict[str, Any] = {'module_id': module, 'pairs': 5, 'universe_sha256': universes[module]}
        for metric in ('line', 'branch'):
            rr = [r[metric] for r in rows]
            structural = rr[0]['denominator'] == 0
            resolved = all(r['difference_pp'] is not None for r in rr)
            mean_fraction = sum((Fraction(*r['difference_fraction']) for r in rr),Fraction(0))/5 if resolved else None
            entry[metric] = {'mean_fraction': [mean_fraction.numerator,mean_fraction.denominator] if mean_fraction is not None else None, 'status': 'structural_na' if structural else 'observed' if resolved else 'unresolved_invalid_suite',
                'mean_difference_pp': float(mean_fraction) if mean_fraction is not None else None,
                'paired_difference_std_pp': statistics.stdev(r['difference_pp'] for r in rr) if resolved else None,
                'arms': {arm: {'mean': statistics.mean(r[arm] for r in rr) if all(r[arm] is not None for r in rr) else None,
                              'std': statistics.stdev(r[arm] for r in rr) if all(r[arm] is not None for r in rr) else None}
                         for arm in ('adaptive', 'native')}}
        table.append(entry)
    summary = {}
    for metric in ('line', 'branch'):
        applicable = [m for m in table if m[metric]['status'] != 'structural_na']
        resolved = bool(applicable) and all(m[metric]['status'] == 'observed' for m in applicable)
        exact_delta = sum((Fraction(*m[metric]['mean_fraction']) for m in applicable),Fraction(0))/len(applicable) if resolved else None
        delta = float(exact_delta) if exact_delta is not None else None
        summary[metric] = {'difference_pp': delta, 'applicable_modules': len(applicable),
                           'structural_na_modules': [m['module_id'] for m in table if m[metric]['status']=='structural_na'],
                           'status': 'unresolved' if exact_delta is None else 'directional_pass' if exact_delta > 0 else 'not_higher'}
    retained = branch_gate['retention']
    mechanism = (branch_gate['threshold'] == .10 and branch_gate['fixed_module_denominator'] == 6
                 and branch_gate['branch_gate'] == 'pass' and branch_gate['attribution_gate'] == 'pass'
                 and branch_gate['macro_original_alternative_reduction'] >= .10
                 and retained['requested'] > 0 and retained['retained'] == retained['requested']
                 and not branch_gate['issues'])
    valid = all(r['valid']['adaptive'] and r['valid']['native'] for r in paired)
    direction = all(summary[m]['status'] == 'directional_pass' for m in ('line', 'branch'))
    decision = ('unresolved' if not valid or any(summary[m]['status']=='unresolved' for m in summary) else
                'development_directional_pass' if direction and mechanism else 'not_passed')
    return {'schema_version': 1, 'decision': decision, 'coverage': summary, 'branch_mechanism_pass': mechanism,
            'branch_mechanism': branch_gate, 'modules': table, 'pairs': paired,
            'invalid_runs': [{'run_id':r[f'{arm}_run_id'], 'arm':arm, 'module_id':r['module_id'], 'repeat':r['repeat']}
                             for r in paired for arm in ('adaptive','native') if not r['valid'][arm]],
            'scope': 'Development extension: known V8 adaptive versus new native CoverUp. Equal module means; administrative repeat pairing. No statistical superiority or power claim. Historical Full/legacy coverage gates are not the comparison objective.'}


def validate_request_account(audit: dict[str, Any], record: dict[str, Any]) -> None:
    from dataclasses import asdict

    from adaptive_testgen.generation.models import decode_usage
    status, usage = record['status'], record.get('usage')
    http_status = audit.get('http_status')
    require(http_status is None or type(http_status) is int and 100 <= http_status <= 599, 'Invalid audit HTTP status')
    decoded = None
    if isinstance(audit.get('response'), dict):
        try:
            decoded = asdict(decode_usage(audit['response']))
        except (ValueError, KeyError, TypeError):
            pass
    if usage is not None:
        require(status=='completed' and audit['status'] in ('received','completed')
                and (http_status is None or 200 <= http_status < 300), 'Observed ledger usage contradicts audit status')
        require(decoded is not None and decoded==audit.get('usage')==usage, 'Audit response/usage differs from settled ledger')
    else:
        require(status in ('pending','unknown') and audit['status'] in ('pending','unknown','received_usage_unverified'),
                'Unknown ledger reservation contradicts audit status')
        require(audit.get('usage') is None and decoded is None, 'Unsettled auditable usage requires reconciliation')
        require(http_status is None or http_status >= 400 or audit['status']=='received_usage_unverified',
                'Unexplained successful HTTP response with unknown usage')


def usage_rows(ids: dict[str, str], ledger: dict[str, Any], audit_dir: Path) -> tuple[list[dict[str, Any]], dict[str, str]]:
    rows, hashes = [], {}
    inventory = {}
    for path in audit_dir.glob('*.json'):
        audit = read(path)
        if audit.get('run_id') not in ids:
            continue
        qid = audit['request_id']
        require(qid not in inventory and path.name==qid+'.json', 'Duplicate or misnamed request audit')
        inventory[qid] = audit
    expected_requests = {qid for qid,r in ledger['requests'].items() if r['run_id'] in ids}
    require(set(inventory)==expected_requests, 'Missing or extra selected-run request audits')
    require(set(ids) <= set(ledger['runs']), 'Missing canonical ledger registration')
    for rid, arm in ids.items():
        limits = ledger['runs'][rid]['limits']
        require(limits == {'usd':.25, 'calls':28, 'tokens':250000, 'wall_seconds':1800}, 'Ledger caps differ')
        records = [(qid,r) for qid,r in ledger['requests'].items() if r['run_id']==rid]
        row: dict[str, Any] = {'run_id':rid, 'arm':arm, 'calls':len(records), 'input_tokens':0, 'output_tokens':0,
               'cached_tokens':0, 'known_usd':0.0, 'unknown_input_bound':0, 'unknown_output_bound':0,
               'unknown_reserved_tokens':0, 'unknown_reserved_usd':0.0, 'unknown_requests':[], 'decoding':[]}
        for qid, record in records:
            path = audit_dir/f'{qid}.json'
            audit = read(path)
            hashes[str(path.resolve())] = file_hash(path)
            require(audit['run_id']==rid and audit['request_id']==qid, 'Request audit identity mismatch')
            validate_request_account(audit,record)
            payload = audit['request']
            require(payload['model']=='gpt-6-luna' and payload['reasoning']=={'effort':'none'}
                    and payload['max_output_tokens']==2048, 'Model or output cap differs')
            normal = payload.get('temperature')==0 and 'top_p' not in payload
            repair = payload.get('temperature')==.7 and payload.get('top_p')==.95
            require(normal or (arm=='adaptive' and repair), 'Unsupported decoding policy')
            row['decoding'].append({'request_id':qid,'temperature':payload['temperature'],'top_p':payload.get('top_p')})
            usage = record.get('usage')
            if usage is None:
                ib = len(json.dumps(payload,ensure_ascii=False).encode())+512
                ob = payload['max_output_tokens']
                require(ib+ob==record['reserved_tokens'], 'Unknown exact payload reservation mismatch')
                prices = ledger['prices']
                expected_usd = (ib*max(prices['input_per_million'],prices['cache_write_per_million'])
                                +ob*prices['output_per_million'])/1_000_000
                require(math.isclose(record['reserved_usd'],expected_usd,rel_tol=1e-12,abs_tol=1e-12),
                        'Unknown USD reservation does not match canonical prices')
                require(record['status'] in ('pending','unknown'), 'Missing usage without reservation status')
                row['unknown_input_bound'] += ib
                row['unknown_output_bound'] += ob
                row['unknown_reserved_tokens'] += record['reserved_tokens']
                row['unknown_reserved_usd'] += record['reserved_usd']
                row['unknown_requests'].append({'request_id':qid,'status':record['status'],'input_bound':ib,
                    'output_bound':ob,'reserved_usd':record['reserved_usd']})
            else:
                for metric in ('input_tokens','output_tokens','cached_tokens'):
                    value = usage.get(metric,0)
                    require(type(value) is int and value >= 0, 'Invalid known usage')
                    row[metric] += value
                require(math.isfinite(record['actual_usd']) and record['actual_usd']>=0, 'Invalid actual cost')
                cached, writes = usage.get('cached_tokens',0), usage.get('cache_write_tokens',0)
                require(type(writes) is int and writes >= 0 and cached+writes <= usage['input_tokens'], 'Invalid cache usage')
                prices = ledger['prices']
                expected_usd = ((usage['input_tokens']-cached-writes)*prices['input_per_million']
                    +cached*prices['cached_per_million']+writes*prices['cache_write_per_million']
                    +usage['output_tokens']*prices['output_per_million'])/1_000_000
                require(math.isclose(record['actual_usd'],expected_usd,rel_tol=1e-12,abs_tol=1e-12), 'Actual cost/usage mismatch')
                row['known_usd'] += record['actual_usd']
        row['cost_admissible_interval_usd'] = [row['known_usd'],row['known_usd']+row['unknown_reserved_usd']]
        rows.append(row)
    return rows, hashes


def validate_caps(adaptive_config: dict[str, Any], native_config: dict[str, Any]) -> None:
    require(all(adaptive_config[k]==v and native_config[k]==v for k,v in CAPS.items())
            and adaptive_config['wall_seconds']==native_config['timeout']==1800, 'Comparison caps differ')
    require(native_config['passes']==3 and native_config['max_concurrency']==1, 'Native algorithm settings differ')


def load_inputs(manifest: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any], dict[str, Any], dict[str, Any], dict[str,str]]:
    require(manifest['scope']=='development', 'Only declared development comparison supported')
    adaptive_protocol = reference(manifest['adaptive_protocol'])
    native_protocol = reference(manifest['native_protocol'])
    policy = manifest['comparison_policy']
    require(file_hash(Path(policy['path']))==policy['sha256'], 'Comparison policy document changed')
    require(native_protocol['comparison_policy']==policy, 'Policy not frozen in native protocol before launch')
    branch_gate = reference(manifest['adaptive_branch_gate'])
    launch = reference(manifest['native_launch_receipt'])
    replay_receipt = reference(manifest['canonical_replay_receipt'])
    require(replay_receipt['runtime']==manifest['evaluation_runtime'] and replay_receipt['timeout']==30
            and replay_receipt['stability_repeats']==2, 'Canonical replay invocation differs from shared30s/two-replay policy')
    require(not native_protocol['dry_run_only'] and native_protocol['runtime_commit']==manifest['native_runtime']['commit'],
            'Native protocol still draft or wrong runtime')
    require(native_protocol['model']=={'name':'gpt-6-luna','reasoning':'none','max_output_tokens':2048}, 'Native model policy differs')
    require(Path(native_protocol['campaign']).is_absolute(), 'Missing canonical campaign path')
    campaign = read(Path(native_protocol['campaign']))
    require((Path(native_protocol['campaign']).parent/Path(campaign['ledger'])).resolve()==Path(manifest['canonical_ledger']).resolve(), 'Different canonical campaign ledger')
    # The launch receipt must attest the actual adapter and all prepared environments.
    require(launch['runtime']==manifest['native_runtime'], 'Native launch adapter freeze mismatch')
    require(launch['manifest_sha256']==manifest['native_protocol']['sha256']
            and Path(launch['manifest']).resolve()==Path(manifest['native_protocol']['path']).resolve(),
            'Native launch not bound to exact prospective protocol')
    require(Path(launch['ledger']).resolve()==Path(manifest['canonical_ledger']).resolve(), 'Launch uses different campaign ledger')
    for name in ('adaptive_runtime','native_runtime','evaluation_runtime'):
        require(manifest[name]['dirty'] is False and len(manifest[name]['commit'])==40
                and bool(manifest[name]['source_files']), 'Missing clean runtime freeze')
    require(adaptive_protocol['runtime_commit']==manifest['adaptive_runtime']['commit'], 'Adaptive freeze mismatch')
    for path in ('src/adaptive_testgen/schema.py','src/adaptive_testgen/execution/runner.py',
                 'src/adaptive_testgen/execution/_worker.py','src/adaptive_testgen/execution/_isolate.py'):
        require(manifest['adaptive_runtime']['source_files'][path] == manifest['evaluation_runtime']['source_files'][path],
                'Canonical measurement implementation changed between arms')
    verify_hashes(branch_gate['provenance'])
    branch_protocol = str(Path(manifest['adaptive_protocol']['path']).resolve())
    require({str(Path(p).resolve()):h for p,h in branch_gate['provenance'].items()}.get(branch_protocol)
            == manifest['adaptive_protocol']['sha256'], 'Mechanism gate belongs to different adaptive protocol')
    from adaptive_testgen.baselines.coverup import UPSTREAM_COMMIT
    from adaptive_testgen.evaluation.coverup_replay import inspect_native
    from adaptive_testgen.generation.engine import RunConfig, config_dict, project_hashes
    from adaptive_testgen.runtime.formal import environment_fingerprint
    plans = {digest(config_dict(RunConfig(**c)))[:24]:config_dict(RunConfig(**c))
             for c in adaptive_protocol['runs'] if c['strategy']=='adaptive'}
    cases = {c['run_id']:c for c in native_protocol['cases']}
    cells = manifest['cells']
    require(set(replay_receipt['results'])==set(cases), 'Replay receipt missing declared native IDs')
    require(launch['ordered_run_ids']==[c['run_id'] for c in native_protocol['cases']], 'Native order changed')
    require(len(cases)==len(native_protocol['cases'])==30 and len(plans)==30, 'Wrong protocol population')
    require(set(plans)=={c['adaptive_run_id'] for c in cells} and set(cases)=={c['native_run_id'] for c in cells},
            'Comparison mixes missing, extra, or old pilot runs')
    adaptive, native = {}, {}
    hashes = {str(Path(manifest[name]['path']).resolve()):manifest[name]['sha256'] for name in
              ('adaptive_protocol','native_protocol','adaptive_branch_gate','native_launch_receipt','canonical_replay_receipt','comparison_policy')}
    project_cache, env_cache = {}, {}
    for cell in cells:
        arid, nrid = cell['adaptive_run_id'], cell['native_run_id']
        a = reference(cell['adaptive_result'])
        hashes[str(Path(cell['adaptive_result']['path']).resolve())] = cell['adaptive_result']['sha256']
        case = cases[nrid]
        require(case['adaptive_run_id']==arid and case['repeat']==cell['repeat'], 'Native/adaptive pairing differs')
        require(case['adaptive_result']==cell['adaptive_result'], 'Adaptive result reference differs')
        artifact = Path(cell['native_artifact']).resolve()
        require(artifact == Path(case['output']).resolve()/'adaptation-result.json', 'Native output root differs')
        replay_ref = replay_receipt['results'][nrid]
        if replay_ref.get('status')=='unavailable':
            require(file_hash(Path(replay_ref['evidence']['path']))==replay_ref['evidence']['sha256'], 'Unavailable replay evidence changed')
            require(bool(replay_ref['reason']), 'Unavailable replay requires concrete reason')
            require(a['config']==plans[arid] and a['fingerprints']['generator']==manifest['adaptive_runtime'], 'Wrong adaptive generation')
            require(a['fingerprints']['config']==digest(a['config']) and arid==digest(a['config'])[:24], 'Adaptive ID mismatch')
            require(case['config']['project_root']==cell['project_root'] and case['target_file']==cell['target_file'], 'Unavailable case scope mismatch')
            validate_caps(a['config'],case['config'])
            require(a['fingerprints']['project']==project_hashes(Path(cell['project_root'])), 'Adaptive original source changed')
            require(a['fingerprints']['environment']==cell['canonical_environment_fingerprint']
                    ==environment_fingerprint(a['config']['python']), 'Adaptive environment changed')
            require(file_hash(Path(cell['project_root'])/cell['target_file'])==cell['source_sha256'], 'Original source changed')
            adaptive[arid] = a
            native[nrid] = {'run_id':nrid,'comparison_unavailable':True,'reason':replay_ref['reason'],
                            'evidence':replay_ref['evidence']}
            hashes[str(Path(replay_ref['evidence']['path']).resolve())] = replay_ref['evidence']['sha256']
            continue
        require(Path(replay_ref['path']).resolve()==Path(cell['native_replay_result']).resolve(), 'Replay result path differs')
        reference(replay_ref)
        inspected = inspect_native(artifact)
        raw = inspected['native']
        npath = Path(cell['native_replay_result'])
        n = read(npath)
        hashes[str(artifact)] = file_hash(artifact)
        hashes[str(npath.resolve())] = file_hash(npath)
        require(raw['config']==case['config'] and raw['run_id']==nrid and raw['source_hashes']==case['source_hashes'],
                'Native raw identity/source differs from prospective case')
        require(raw['upstream_commit']==UPSTREAM_COMMIT, 'Unexpected upstream algorithm revision')
        require(n['run_id']==nrid and n['native_generation']==raw, 'Native replay not derived from exact raw artifact')
        require(n['baseline_kind']=='coverup_native' and n['measurement_schema']=='canonical-source-v2', 'Wrong native measurement')
        ep = n['evaluation_provenance']
        if n['valid']:
            measured = n['final_execution'] if n['native_accepted_test_files'] else ep['initial_execution']
            replays = measured['details']['replay']
            require(len(replays)==2 and all(r['outcome']==('passed' if n['native_accepted_test_files'] else 'no_tests') for r in replays),
                    'Native valid endpoint lacks two successful replay records')
            require(all(r['coverage']==measured['coverage'] for r in replays), 'Native replay coverage was not stable')
        require(ep['generator']==manifest['evaluation_runtime'] and ep['api_calls']==0 and ep['ledger_writes']==0,
                'Canonical evaluator differs from freeze')
        for ref in ep['original_artifacts'].values():
            require(file_hash(Path(ref['path']))==ref['sha256'], 'Native replay suite/artifact changed')
        require(ep['original_artifacts']==inspected['artifacts'], 'Native artifact inventory changed after replay')
        require(a['config']==plans[arid] and a['fingerprints']['generator']==manifest['adaptive_runtime'], 'Wrong adaptive generation')
        require(a['fingerprints']['config']==digest(a['config']) and arid==digest(a['config'])[:24], 'Adaptive ID mismatch')
        c, nc = a['config'], raw['config']
        validate_caps(c,nc)
        require(nc['module_files']==[cell['target_file']] and c['qualname'] is None and n['config']['qualname'] is None,
                'Require identical one-module scope')
        require(c['project_root']==nc['project_root']==cell['project_root'], 'Project root mismatch')
        require(cell['module_id']==cell['project_root']+'::'+cell['target_file'], 'Module identity mismatch')
        require(c['python']==case['canonical_python']==n['config']['python'], 'Canonical interpreter differs')
        root = cell['project_root']
        if root not in project_cache:
            project_cache[root] = project_hashes(Path(root))
        if c['python'] not in env_cache:
            env_cache[c['python']] = environment_fingerprint(c['python'])
        require(a['fingerprints']['project']==n['fingerprints']['project']==project_cache[root], 'Canonical source tree differs')
        expected_env = cell['canonical_environment_fingerprint']
        require(a['fingerprints']['environment']==n['fingerprints']['environment']==env_cache[c['python']]
                ==case['canonical_environment_fingerprint']==expected_env, 'Canonical environment differs')
        require(file_hash(Path(root)/cell['target_file'])==cell['source_sha256'], 'Target source changed')
        require(launch['native_environments'][nc['python']]==case['native_environment_fingerprint'], 'Native environment not attested')
        if nc['python'] not in env_cache:
            env_cache[nc['python']] = environment_fingerprint(nc['python'])
        require(env_cache[nc['python']]==case['native_environment_fingerprint'], 'Native environment changed')
        for r in (a,n):
            require({digest(t) for t in r['initial_coverage']['universe']} == {digest(t) for t in r['coverage']['universe']},
                    'Original universe drifted during generation/evaluation')
        adaptive[arid], native[nrid] = a,n
    return cells,adaptive,native,branch_gate,hashes


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest',type=Path,required=True)
    parser.add_argument('--ledger',type=Path,required=True)
    parser.add_argument('--audit-dir',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args = parser.parse_args()
    require(not args.output.exists(), 'Output already exists; preserve prior evidence')
    manifest = read(args.manifest)
    cells,adaptive,native,branch,hashes = load_inputs(manifest)
    ledger = read(args.ledger)
    canonical = read(Path(manifest['canonical_ledger']))
    require(ledger['signature']==canonical['signature'] and ledger['prices']==canonical['prices']
            and ledger['limits']==canonical['limits'], 'Ledger snapshot is not canonical campaign')
    ids = {**dict.fromkeys(adaptive,'adaptive'),**dict.fromkeys(native,'native')}
    def selected(x):
        return {qid:r for qid,r in x['requests'].items() if r['run_id'] in ids}
    require(selected(ledger)==selected(canonical), 'Ledger snapshot omits or alters campaign requests for these60 runs')
    usage,request_hashes = usage_rows(ids,ledger,args.audit_dir)
    result = evaluate(cells,adaptive,native,branch)
    result['usage'] = usage
    result['usage_totals'] = {arm:{k:sum(r[k] for r in usage if r['arm']==arm) for k in
        ('calls','input_tokens','output_tokens','cached_tokens','known_usd','unknown_input_bound',
         'unknown_output_bound','unknown_reserved_tokens','unknown_reserved_usd')} for arm in ('adaptive','native')}
    result['pending_request_ids'] = [q['request_id'] for r in usage for q in r['unknown_requests'] if q['status']=='pending']
    if result['pending_request_ids']:
        result['decision']='unresolved'
    result['decoding_policy'] = 'Normal Luna none/temp0/2048 both arms; native always temp0, frozen adaptive format repair may use temp0.7/top_p0.95. Exact counts in usage. Not identical all-request decoding.'
    hashes.update(request_hashes)
    hashes.update({str(p.resolve()):file_hash(p) for p in (args.manifest,args.ledger,Path(__file__))})
    result['provenance'] = hashes
    verify_hashes(hashes)
    args.output.mkdir(parents=True)
    with (args.output/'comparison.json').open('x') as f:
        json.dump(result,f,indent=2,sort_keys=True)
    with (args.output/'modules.csv').open('x') as f:
        f.write('module,line_difference_pp,branch_difference_pp,line_status,branch_status\n')
        for m in result['modules']:
            f.write(','.join(str(x) if x is not None else '' for x in (m['module_id'],m['line']['mean_difference_pp'],
                m['branch']['mean_difference_pp'],m['line']['status'],m['branch']['status']))+'\n')
    print(json.dumps({'decision':result['decision'],'coverage':result['coverage'],'output':str(args.output)}))


if __name__=='__main__':
    main()
