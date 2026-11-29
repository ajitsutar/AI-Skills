"""Render private facts from an exact supplied quant bundle and calculate sampled modeled equity drawdown."""
import argparse
from datetime import datetime
import html
import json
from math import isclose,isfinite
from pathlib import Path
from collections import Counter

from institutional_research import _publish
from report_facts import digest, markdown, project, strict_json
from review_packet import no_links, raw_hash, read


def require(condition,reason):
    if not condition:
        raise ValueError(reason)


def instant(value):
    require(isinstance(value,str),'Missing modeled period timestamp')
    dt=datetime.fromisoformat(value.replace('Z','+00:00'))
    require(dt.utcoffset() is not None,'Missing timezone for modeled period')
    return dt


def level(value):
    require(type(value) in (int,float) and isfinite(value) and value>=0,'Invalid modeled equity level')
    return value


def matched_benchmark(source, native, observations, input_root, result_root):
    """Compare the two wealth changes over the already matched portfolio periods."""
    unknown = dict(status='UNAVAILABLE', difference_percentage_points=None)
    if source.get('return_basis') != 'total_return_decimal':
        return dict(unknown, reason='A source-declared total_return_decimal basis is required.')
    wealth = 1.0
    benchmark_pointers = []
    for period, observation in zip(source['periods'], observations[1:]):
        value = period.get('benchmark_return')
        try:
            require(type(value) in (int,float) and isfinite(value) and value >= -1, 'Invalid benchmark return')
            wealth *= 1 + value
        except (ValueError,OverflowError):
            return dict(unknown, reason='A finite decimal benchmark return of at least -1 is required for every matched period.',
                        period_pointer=observation['input_period_pointer'])
        benchmark_pointers.append(observation['input_period_pointer'] + '/benchmark_return')
    portfolio = observations[-1]['equity'] / observations[0]['equity'] - 1
    benchmark = wealth - 1
    spread = portfolio - benchmark
    if not all(isfinite(x * 100) for x in (portfolio, benchmark, spread)):
        return dict(unknown, reason='Compounded comparison exceeds the finite reporting range.')
    stored = {}
    metrics = native.get('metrics')
    for parent, name, path, value in (
        (metrics, 'total_return', '/metrics/total_return', portfolio),
        (native, 'benchmark_total_return', '/benchmark_total_return', benchmark),
        (native, 'total_return_difference', '/total_return_difference', spread),
    ):
        if isinstance(parent, dict) and name in parent:
            original = parent[name]
            agrees = type(original) in (int,float) and isclose(original,value,rel_tol=1e-10,abs_tol=1e-12)
            stored[name] = dict(pointer=result_root+path, matches_calculation=agrees)
    return dict(status='CALCULATED', portfolio_return_fraction=portfolio, benchmark_return_fraction=benchmark,
                difference_percentage_points=spread*100, periods=len(benchmark_pointers),
                start=source['periods'][0]['start'], end=source['periods'][-1]['end'],
                portfolio_denominator='opening modeled equity', benchmark_denominator='opening benchmark wealth of one',
                return_basis_pointer=input_root+'/return_basis', benchmark_return_pointers=benchmark_pointers,
                initial_equity_pointer=observations[0]['equity_pointer'], final_equity_pointer=observations[-1]['equity_pointer'],
                stored_comparisons=stored)


def sampled(doc,index,result,unique_result):
    wrapped=isinstance(doc.get('result'),dict) and 'results' in doc['result']
    root=f'/result/results/{index}' if wrapped else f'/results/{index}'
    summary=dict(job_id=result.get('id'),operation=result.get('operation'),job_pointer=root,
                 status='UNAVAILABLE',value=None,unit='loss_fraction',denominator='running peak sampled modeled equity',
                 basis='Initial modeled equity and successive period-end marks; intraperiod and realized account drawdown unknown.')
    if result.get('status')!='COMPUTED':
        return dict(summary,status='NOT_COMPUTED',reason_pointer=root+'/reason')
    try:
        require(result.get('result',{}).get('status')=='SIMULATED','Missing simulated result status')
        inputs=doc.get('input')
        recorded=doc.get('result',{})
        require(isinstance(inputs,dict) and digest(inputs)==recorded.get('input_sha256') and
                digest(recorded)==doc.get('result_sha256'),'Stored input/result hashes unavailable or inconsistent')
        matches=[(i,j) for i,j in enumerate(inputs['jobs']) if j.get('id')==result.get('id')]
        require(unique_result and isinstance(result.get('id'),str) and len(matches)==1 and
                matches[0][1]['operation']==result['operation'],'Ambiguous or missing matching portfolio input')
        j,job=matches[0]
        inp=job['inputs']
        source=inp['document']
        native=result['result']
        require(digest(inp)==result.get('resolved_inputs_sha256') and digest(source)==native.get('input_sha256'),
                'Resolved portfolio input binding unavailable or inconsistent')
        input_root=f'/input/jobs/{j}/inputs/document'
        opening=level(source['initial_equity'])
        require(opening>0,'Positive initial modeled equity required')
        marks=native['curve']
        periods=source['periods']
        require(isinstance(marks,list) and marks and isinstance(periods,list) and len(marks)==len(periods),
                'Incomplete modeled equity path')
        evidence=[dict(equity_pointer=input_root+'/initial_equity',equity=opening)]
        peak=opening
        loss=0.0
        prior=None
        for k,(mark,period) in enumerate(zip(marks,periods)):
            start,end=instant(mark['start']),instant(mark['end'])
            require(start==instant(period['start']) and end==instant(period['end']) and start<end
                    and (prior is None or start==prior),'Unbound or noncontiguous modeled period')
            value=level(mark['equity'])
            peak=max(peak,value)
            loss=max(loss,(peak-value)/peak)
            prior=end
            evidence.append(dict(equity_pointer=f'{root}/result/curve/{k}/equity',equity=value,
                                 result_period_pointer=f'{root}/result/curve/{k}',input_period_pointer=f'{input_root}/periods/{k}'))
        summary.update(status='CALCULATED',value=loss,samples=len(evidence),observations=evidence)
        metric=native.get('metrics',{}).get('max_drawdown') if isinstance(native.get('metrics'),dict) else None
        if type(metric) in (int,float) and isfinite(metric):
            summary.update(stored_metric_pointer=root+'/result/metrics/max_drawdown',stored_metric=metric,
                           stored_metric_matches=isclose(metric,loss,rel_tol=1e-10,abs_tol=1e-12))
        summary['matched_benchmark'] = matched_benchmark(source,native,evidence,input_root,root+'/result')
        return summary
    except (KeyError,TypeError,ValueError,OverflowError,AttributeError) as exc:
        return dict(summary,reason=str(exc) if type(exc) is ValueError else 'Missing or unsupported modeled path field')


def report(raw,expected_sha256=None,include_source_text=False):
    pin=raw_hash(raw)
    require(expected_sha256 is None or expected_sha256==pin,'Supplied bundle SHA-256 differs from expected receipt')
    facts=project(raw,'quant',include_source_text=include_source_text)
    require(facts['source_artifact_sha256']==pin,'Primary source binding differs')
    doc=strict_json(raw)
    result=doc['result'] if isinstance(doc.get('result'),dict) and 'results' in doc['result'] else doc
    jobs=result['results']
    ids=Counter(row.get('id') for row in jobs)
    computed=[dict(sampled(doc,i,row,ids[row.get('id')]==1),source_artifact_sha256=pin)
              for i,row in enumerate(jobs) if row.get('operation')=='backtest.portfolio']
    prefix = '/result/results' if result is not doc else '/results'
    job_evidence = []
    for i, job in enumerate(jobs):
        root = f'{prefix}/{i}'
        pointers = {'job': root}
        for field in ('id', 'operation', 'status'):
            if field in job:
                pointers[field] = root + '/' + field
        if job.get('status') == 'COMPUTED':
            nested = job.get('result')
            if isinstance(nested, dict) and 'status' in nested:
                pointers['nested_status'] = root + '/result/status'
        elif 'reason' in job:
            pointers['reason'] = root + '/reason'
        job_evidence.append(dict(job_id=job.get('id'), source_artifact_sha256=pin, pointers=pointers))
    facts['job_evidence'] = job_evidence
    facts.update(primary_source_role='SUPPLIED_STORED_BUNDLE',expected_source_sha256=expected_sha256,
                 calculation_replayed=False,sampled_modeled_equity_drawdowns=computed)
    lines=['# Stored workbench report','','Supplied bundle SHA-256: `'+pin+'`.',
           'The facts below use the supplied bytes. This report did not rerun the workbench.','']
    lines.extend(['## Job evidence', ''])
    for record in job_evidence:
        label = html.escape(json.dumps(record['job_id'], ensure_ascii=True))
        paths = ', '.join(f"{kind} `{path}`" for kind,path in record['pointers'].items())
        lines.append(f"- Job {label}. {paths}.")
    lines.append('')
    if computed:
        lines.extend(['## Sampled modeled portfolio equity',''])
    for item in computed:
        label=html.escape(json.dumps(item['job_id'],ensure_ascii=True))
        if item['status']=='CALCULATED':
            lines.append(f"- Job {label}. Maximum sampled drawdown {item['value']:.8%} across {item['samples']} equity levels. {item['basis']}")
            first, last = item['observations'][0], item['observations'][-1]
            lines.append(f"  Opening modeled equity {first['equity']} at `{first['equity_pointer']}`. "
                         f"Last sampled equity {last['equity']} at `{last['equity_pointer']}`. "
                         "Sampled loss compares each mark with the running peak, including the opening level.")
            lines.append('  Source pointers: '+', '.join('`'+p['equity_pointer']+'`' for p in item['observations'])+'.')
            if item.get('stored_metric_matches') is False:
                lines.append('  The supplied stored drawdown differs from the sampled calculation; both values are retained in facts.json.')
            comparison = item.get('matched_benchmark')
            if comparison and comparison['status'] == 'CALCULATED':
                lines.append(f"  From {comparison['start']} to {comparison['end']} across {comparison['periods']} modeled period(s), "
                             f"portfolio return was {comparison['portfolio_return_fraction']:.6%} of opening modeled equity. "
                             f"The benchmark compounded to a return of {comparison['benchmark_return_fraction']:.6%} "
                             f"on opening benchmark wealth of one. Portfolio minus benchmark was "
                             f"{comparison['difference_percentage_points']:+.6f} percentage points.")
                lines.append('  Return basis and benchmark inputs: '+', '.join(
                    '`'+p+'`' for p in [comparison['return_basis_pointer'],*comparison['benchmark_return_pointers']])+'.')
                for stored in comparison['stored_comparisons'].values():
                    if not stored['matches_calculation']:
                        lines.append(f"  The stored comparison at `{stored['pointer']}` differs from this calculation.")
            elif comparison:
                lines.append('  Matched-period benchmark comparison unavailable. '+comparison['reason'])
        else:
            lines.append(f"- Job {label}. {item['status']}. "+html.escape(str(item.get('reason',item.get('reason_pointer','')))))
    lines.extend(['','## Stored facts','',markdown(facts)])
    return facts,'\n'.join(lines)


def publish(source,private_dir,expected_sha256=None,include_source_text=False,verify_existing=False):
    raw=read(source)
    facts,text=report(raw,expected_sha256,include_source_text)
    directory=no_links(private_dir)
    require(not directory.resolve().is_relative_to(Path(__file__).resolve().parents[1]),'Choose a private output directory outside the installed skill')
    if not verify_existing:
        directory.mkdir(parents=True,exist_ok=True)
    outputs={'facts.json':(json.dumps(facts,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode(),
             'report.md':text.encode()}
    for n,b in outputs.items():
        target=no_links(directory/n)
        if verify_existing:
            require(target.is_file() and read(target)==b,'Delivered artifact differs from the source-bound report: '+n)
        else:
            require(not target.exists() or read(target)==b,'Existing private artifact differs')
    if not verify_existing:
        for n,b in outputs.items():
            _publish(directory/n,b)
    return dict(source_sha256=facts['source_artifact_sha256'],artifacts={n:raw_hash(read(directory/n)) for n in outputs})


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('bundle',type=Path)
    p.add_argument('--expected-sha256')
    p.add_argument('--private-dir',type=Path,required=True)
    p.add_argument('--include-source-text',action='store_true')
    p.add_argument('--verify-existing',action='store_true',
                   help='Read and compare the delivered files to a fresh projection of the original bundle')
    a=p.parse_args()
    print(json.dumps(publish(a.bundle,a.private_dir,a.expected_sha256,a.include_source_text,a.verify_existing),indent=2))
