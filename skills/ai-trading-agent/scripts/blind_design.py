"""Prepare the two deliverables for a blinded comparison of one input-only workbench campaign."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from blind_comparison import ROOT, build, checked_bytes
from blind_evaluation import prepare as prepare_evaluation
from institutional_research import _publish
from quant_workbench import prepare as prepare_jobs
from report_facts import strict_json
from review_packet import encode, no_links, raw_hash, read, require, root_path


INSTRUCTIONS = (
    "Run the complete frozen campaign from the extracted common kit in a fresh session. "
    "Retain the first answer, calculations and original command results. Record actual runtime, capabilities, "
    "dependencies, model and effort when exposed. Report missing or failed jobs.\n"
    "python -B skill/scripts/quant_workbench.py run inputs/prepared.json --output result.json\n"
    "python -B skill/scripts/quant_workbench.py verify result.json --output verification.json\n"
    "For every input job retain its original ID, operation, status, unrounded output and units, exclusions or rejection reason, "
    "decision, and a separate explanation. Preserve the original narrative and structured output.\n"
)


def design(campaign_file, private_directory, *, skill_root=ROOT):
    private = root_path(private_directory)
    require(no_links(campaign_file).resolve() not in (private/'common.zip', private/'coordinator.zip'),
            'SEPARATE_SOURCE_AND_DELIVERABLES_REQUIRED')
    return design_bytes(read(campaign_file), private, skill_root=skill_root)


def design_bytes(raw, private_directory, *, skill_root=ROOT):
    """Assemble only the supplied input campaign. Preserve the exact original representation."""
    campaign = strict_json(raw)
    require(isinstance(campaign,dict) and set(campaign)=={'schema_version','contract','jobs'} and
            isinstance(campaign['contract'],dict) and isinstance(campaign['jobs'],list) and
            all(isinstance(job,dict) and set(job)=={'id','operation','inputs'} for job in campaign['jobs']),
            'EXPECTED_INPUT_ONLY_WORKBENCH_CAMPAIGN')
    try:
        prepared = prepare_jobs(campaign)
    except (KeyError, TypeError, ValueError):
        # An arm must see the original invalid parameters and reproduce rejected jobs.
        # A failed all-job preparation cannot justify dropping the rejected input.
        prepared = campaign
    private = root_path(private_directory)
    skill = root_path(skill_root)
    require(not private.is_relative_to(skill),'CHOOSE_PRIVATE_OUTPUT_OUTSIDE_SKILL')
    common,coordinator = [no_links(private/name) for name in ('common.zip','coordinator.zip')]
    with TemporaryDirectory(prefix='comparison-',dir=private) as work:
        staging = Path(work).resolve()
        inputs = staging/'inputs'
        inputs.mkdir()
        roles = [('campaign.json',raw,['contract','raw_input']),('prepared.json',encode(prepared),['raw_input']),
                 ('instructions.txt',INSTRUCTIONS.encode(),['commands','response_schema'])]
        allowlist = []
        for name,blob,functions in roles:
            (inputs/name).write_bytes(blob)
            allowlist.append(dict(path=name,sha256=raw_hash(blob),roles=functions))
        plan = staging/'plan.json'
        plan.write_bytes(encode({'inputs':allowlist}))
        manifest_pin = raw_hash(read(skill/'PACKAGE-MANIFEST.json'))
        staged_common,staged_private = staging/'common.zip',staging/'coordinator.zip'
        kit = build(plan,raw_hash(read(plan)),inputs,manifest_pin,staged_common,skill)
        result = prepare_evaluation(staged_common,kit['kit_sha256'],'inputs/prepared.json',staged_private)
        products = [(common,staged_common,result['kit_sha256']),(coordinator,staged_private,result['private_worksheets_sha256'])]
        for target,staged,pin in products:
            checked_bytes(staged,pin)
            if target.exists(): checked_bytes(target,pin)
        for target,staged,pin in products:
            _publish(target,checked_bytes(staged,pin))
            checked_bytes(target,pin)
    return dict(result,common_kit=str(common),private_worksheets=str(coordinator),input_sha256=raw_hash(raw),skill_manifest_sha256=manifest_pin)



def delivery(raw, private_parent):
    """Build both archives in a private temporary directory before exposing a report."""
    checked_participant_contract(raw)
    with TemporaryDirectory(prefix='comparison-delivery-', dir=root_path(private_parent)) as temp:
        result = design_bytes(raw, Path(temp).resolve())
        files = {name: checked_bytes(Path(temp)/name, result[key]) for name, key in
                 [('common.zip', 'kit_sha256'), ('coordinator.zip', 'private_worksheets_sha256')]}
    receipt = dict(common_kit='common.zip', private_worksheets='coordinator.zip',
                   kit_sha256=result['kit_sha256'], private_worksheets_sha256=result['private_worksheets_sha256'],
                   input_sha256=result['input_sha256'], skill_manifest_sha256=result['skill_manifest_sha256'],
                   observed_arms=[], pair_status='UNEVALUATED')
    return files, receipt


def checked_participant_contract(raw):
    """Automatic delivery accepts declared participant inputs, never extra contract metadata."""
    campaign = strict_json(raw)
    allowed = {'prompt', 'purpose', 'as_of', 'base_currency', 'horizon_id', 'comparison_mode'}
    require(isinstance(campaign, dict) and isinstance(campaign.get('contract'), dict)
            and set(campaign['contract']) <= allowed, 'REVIEW_EXTRA_CONTRACT_FIELDS_BEFORE_KIT_DELIVERY')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('participant_campaign',type=Path,help='An inspected input-only campaign suitable for both recipients')
    parser.add_argument('private_directory',type=Path,help='Existing private working directory for the two output ZIPs')
    arguments=parser.parse_args()
    print(json.dumps(design(arguments.participant_campaign,arguments.private_directory),indent=2))

