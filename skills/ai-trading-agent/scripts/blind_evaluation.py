"""Create and check a private, job-level evaluation for a frozen blind comparison kit."""
import argparse
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo, is_zipfile

from blind_comparison import checked_bytes, portable_name
from institutional_research import _publish
from report_facts import strict_json
from review_packet import encode, no_links, raw_hash, read, relative, require, root_path


DIMENSIONS = ('identity_and_operation', 'status_and_rejection', 'numbers_units_and_tolerance',
              'coverage_and_exclusions', 'decision', 'explanation_and_sources')
ARMS = ('A','B')


def campaign(archive, digest, member, *, check_skill=False):
    require(portable_name(member).startswith('inputs/'),'EXPECTED_PARTICIPANT_INPUT')
    buf = BytesIO(checked_bytes(archive,digest))
    require(is_zipfile(buf), 'COMMON_INPUT_KIT_ZIP_REQUIRED')
    with ZipFile(buf) as kit:
        names=[portable_name(name) for name in kit.namelist()]
        require(len(names)==len({k.casefold() for k in names}),'DUPLICATE_KIT_NAME')
        inventory=strict_json(kit.read('KIT-HASHES.json'))
        require(set(names)==set(inventory)|{'KIT-HASHES.json'} and 'KIT-HASHES.json' not in inventory,'KIT_MEMBERSHIP_DIFFERS')
        for path,pin in inventory.items():
            require(raw_hash(kit.read(path))==pin,'KIT_MEMBER_CHANGED')
        if check_skill:
            manifest_name = 'skill/PACKAGE-MANIFEST.json'
            require(manifest_name in inventory, 'COMMON_KIT_SKILL_MANIFEST_REQUIRED')
            files = strict_json(kit.read(manifest_name))['files']
            require(isinstance(files, dict) and 'SKILL.md' in files and 'PACKAGE-MANIFEST.json' not in files,
                    'INVALID_COMMON_SKILL_MANIFEST')
            declared = {'skill/' + portable_name(path): pin for path, pin in files.items()}
            actual = {path: pin for path, pin in inventory.items() if path.startswith('skill/') and path != manifest_name}
            require(declared == actual and all(path.startswith(('skill/', 'inputs/')) for path in inventory),
                    'COMMON_SKILL_MEMBERSHIP_DIFFERS')
        jobs=strict_json(kit.read(member))['jobs']
    roster={}
    for job in jobs:
        ident,operation=job['id'],job['operation']
        require(isinstance(ident,str) and ident.strip() and ident not in roster
                and isinstance(operation,str) and operation.strip(),'INVALID_JOB_ROSTER')
        roster[ident]=operation
    require(roster,'EMPTY_JOB_ROSTER')
    return roster


def blank_rows(roster):
    return {k:{d:{'status':None,'finding':None} for d in DIMENSIONS} for k in roster}


def template(arm, digest, roster):
    shared={'kit_sha256':digest,'jobs':roster,'findings':blank_rows(roster)}
    if arm=='pair':
        return dict(shared,grade_files={k:None for k in ARMS})
    require(arm in ARMS,'INVALID_ARM')
    return dict(shared,arm=arm,original=None,receipt=None)


def prepare(kit, digest, member, output):
    """Deliver verified private worksheets and their procedure before answers exist."""
    roster = campaign(kit, digest, member, check_skill=True)
    output = no_links(output)
    require(not output.resolve().is_relative_to(Path(__file__).resolve().parents[1])
            and output.resolve() != no_links(kit).resolve(), 'SEPARATE_PRIVATE_OUTPUT_REQUIRED')
    buffer = BytesIO()
    with ZipFile(buffer, 'w') as archive:
        for arm in (*ARMS, 'pair'):
            archive.writestr(ZipInfo(arm + '.json'), encode(template(arm, digest, roster)), compress_type=ZIP_DEFLATED)
        procedure = (
            'Keep these worksheets with the coordinator. Distribute only the identical common input ZIP to each fresh arm.\n'
            'Before opening answers, freeze reference values, units, exclusions, decisions and field-specific tolerances.\n'
            'Randomly assign opaque labels. Keep the identity key and original captures apart from the blind evaluator.\n'
            'Retain each original response, capture receipt, runtime, model, effort, dependencies and access limits.\n'
            'Score each anonymous arm independently by job and dimension. Record missing observations and rejection reasons.\n'
            'Freeze the individual grades before comparing. Grade explanation and sources separately from numeric and decision findings.\n'
            'Leave missing arms ungraded and the pair unevaluated until both originals exist.\n'
            'Use the model-independent research guide in the common skill for worksheet completion and the compare command.\n'
        )
        archive.writestr(ZipInfo('COORDINATOR.txt'), procedure.encode(), compress_type=ZIP_DEFLATED)
    blob = buffer.getvalue()
    _publish(output, blob)
    private_digest = raw_hash(blob)
    checked_bytes(output, private_digest)
    return {'status': 'COMPARISON_INPUTS_PREPARED', 'common_kit': str(kit), 'kit_sha256': digest,
            'private_worksheets': str(output), 'private_worksheets_sha256': private_digest,
            'jobs': len(roster), 'observed_arms': [], 'pair_status': 'UNEVALUATED'}


def reviewed(rows,roster,statuses):
    require(set(rows)==set(roster),'INCOMPLETE_JOB_COVERAGE')
    for dimensions in rows.values():
        require(set(dimensions)==set(DIMENSIONS),'INCOMPLETE_DIMENSIONS')
        for result in dimensions.values():
            require(result['status'] in statuses and isinstance(result['finding'],str) and result['finding'].strip(),
                    'RECORD_A_STATUS_AND_EVIDENCE_FOR_EACH_DIMENSION')


def bound(private_root,record):
    require(isinstance(record,dict) and set(record)=={'path','sha256'},'EXPECTED_PRIVATE_FILE_AND_DIGEST')
    return checked_bytes(relative(private_root,portable_name(record['path'])),record['sha256'])


def compare(private_root, sheet, digest, roster):
    private_root=root_path(private_root)
    require(sheet['kit_sha256']==digest and sheet['jobs']==roster and set(sheet['grade_files'])==set(ARMS),'PAIR_SCOPE_DIFFERS')
    originals,receipts,grades={},{},{}
    for arm,record in sheet['grade_files'].items():
        if record is None:
            continue
        grade=strict_json(bound(private_root,record))
        require(grade['arm']==arm and grade['kit_sha256']==digest and grade['jobs']==roster,'ARM_SCOPE_DIFFERS')
        require(bound(private_root,grade['original']).strip() and bound(private_root,grade['receipt']).strip(),'EMPTY_ORIGINAL_OR_RECEIPT')
        originals[arm]=grade['original']
        receipts[arm]=grade['receipt']
        reviewed(grade['findings'],roster,{'pass','fail','unresolved','not_applicable'})
        grades[arm]=grade['findings']
    result=dict(observed_arms=sorted(grades),originals=originals,independent_findings=grades,pair_status='UNEVALUATED',
                material_agreement=None,comparison_findings=None)
    if len(grades)!=len(ARMS):
        return result
    require(originals['A']['path'].casefold()!=originals['B']['path'].casefold()
            and receipts['A']['sha256']!=receipts['B']['sha256'],'DISTINCT_ORIGINAL_CAPTURES_AND_RECEIPTS_REQUIRED')
    reviewed(sheet['findings'],roster,{'agree','disagree','unresolved','not_applicable'})
    statuses={v['status'] for row in sheet['findings'].values() for key,v in row.items() if key!='explanation_and_sources'}
    agreement=(False if 'disagree' in statuses else None if 'unresolved' in statuses or 'agree' not in statuses else True)
    result.update(pair_status='REVIEW_RECORDED',material_agreement=agreement,comparison_findings=sheet['findings'])
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=('A','B','pair','compare','prepare'))
    parser.add_argument('kit',type=Path)
    parser.add_argument('sha256')
    parser.add_argument('campaign_member')
    parser.add_argument('output',type=Path)
    parser.add_argument('--pair-sheet',type=Path)
    parser.add_argument('--private-root',type=Path)
    args=parser.parse_args()
    if args.mode=='prepare':
        require(args.private_root is None and args.pair_sheet is None,'PREPARATION_USES_COMMON_INPUTS_ONLY')
        print(json.dumps(prepare(args.kit,args.sha256,args.campaign_member,args.output)))
        return
    roster=campaign(args.kit,args.sha256,args.campaign_member)
    if args.mode=='compare':
        require(args.pair_sheet and args.private_root,'PRIVATE_PAIR_SHEET_AND_ROOT_REQUIRED')
        document=compare(args.private_root,strict_json(read(args.pair_sheet)),args.sha256,roster)
    else:
        document=template(args.mode,args.sha256,roster)
    output=no_links(args.output)
    require(not output.resolve().is_relative_to(Path(__file__).resolve().parents[1]),'PRIVATE_OUTPUT_REQUIRED')
    _publish(output,encode(document))
    print(json.dumps({'file':output.name,'sha256':raw_hash(read(output)),'jobs':len(roster)}))


if __name__=='__main__':
    main()
