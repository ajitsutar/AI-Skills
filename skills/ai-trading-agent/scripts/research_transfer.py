"""Create or verify a portable research handoff from an explicit, reviewed source catalog."""
import argparse
from io import BytesIO
import json
from pathlib import Path, PurePosixPath, PureWindowsPath
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from institutional_research import _publish
from report_facts import strict_json
from research_memory import seal
from review_packet import MAX_BYTES, no_links, root_path, relative, read, raw_hash, encode, require


def name(value):
    require(isinstance(value,str) and all(ord(c)>=32 for c in value),'PORTABLE_NAME_REQUIRED')
    path=PurePosixPath(value)
    require(isinstance(value,str) and bool(path.parts) and path.as_posix()==value and not path.is_absolute()
            and all(part not in ('.','..') and not part.endswith(('.',' ')) and not PureWindowsPath(part).is_reserved()
                    and not any(c in part for c in '\\:<>"|?*') for part in path.parts),'PORTABLE_NAME_REQUIRED')
    return value


def build(source_root,catalog,recipient_steps,output,historical_prompt=None,handoff_request=None):
    source_root=root_path(source_root)
    pins={}
    for item in catalog['artifacts']:
        path=name(item['path'])
        relative(source_root,path)
        if 'sha256' in item:
            pins[path]=item['sha256']
    entries=seal(source_root,catalog)
    require(isinstance(recipient_steps,str) and recipient_steps.strip(),'Provide the actual recipient replay steps')
    data={}
    records=[]
    for item in entries['artifacts']:
        path=name(item['path'])
        raw=read(relative(source_root,path))
        require(raw_hash(raw)==item['sha256'] and pins.get(path,item['sha256'])==item['sha256'],'Catalog artifact changed')
        data['artifacts/'+path]=raw
        records.append({k:item[k] for k in ('path','kind','as_of','sha256','bytes')})
    require(historical_prompt is None or 'artifacts/'+name(historical_prompt) in data,'Original prompt must be an actual artifact')
    require(handoff_request is None or 'artifacts/'+name(handoff_request) in data,
            'Handoff request must be an actual reviewed artifact')
    manifest={k:entries[k] for k in ('run_id','as_of','hold','universe')}
    manifest.update(artifacts=records,historical_prompt=historical_prompt)
    if handoff_request is not None:
        manifest['handoff_request'] = handoff_request
    guide=('Verify the private archive against the separately supplied SHA-256 using '
           '`python -B scripts/research_transfer.py verify ARCHIVE --sha256 DIGEST` from the matching skill. '
           'Replay only after verification in a fresh private directory. Artifact paths below are relative to artifacts/.\n\n'
           +recipient_steps.strip()+'\n')
    if handoff_request is not None:
        upstream = ('artifacts/' + historical_prompt if historical_prompt is not None
                    else 'not supplied in the reviewed source library')
        guide += (f'\nCurrent handoff request: artifacts/{handoff_request}\n'
                  f'Historical research prompt: {upstream}\n')
    data['RECIPIENT.md']=guide.encode()
    data['RESEARCH-MANIFEST.json']=encode(manifest)
    data['HASHES.json']=encode({k:raw_hash(v) for k,v in sorted(data.items())})
    buf=BytesIO()
    with ZipFile(buf,'w') as z:
        for k,v in sorted(data.items()):
            z.writestr(ZipInfo(k),v,compress_type=ZIP_DEFLATED)
    raw=buf.getvalue()
    require(len(raw)<=MAX_BYTES,'ARCHIVE_SIZE_CAP')
    output=no_links(output)
    require(not output.resolve().is_relative_to(Path(__file__).resolve().parents[1]),'Choose private output outside the skill')
    _publish(output,raw)
    return verify(output,raw_hash(raw))


def verify(archive,expected_sha256):
    raw=read(no_links(archive))
    require(raw_hash(raw)==expected_sha256,'ARCHIVE_DIGEST_MISMATCH')
    with ZipFile(BytesIO(raw)) as z:
        names=[name(k) for k in z.namelist()]
        require(len(names)==len({k.casefold() for k in names}),'DUPLICATE_NAME')
        inventory=strict_json(z.read('HASHES.json'))
        require(set(names)==set(inventory)|{'HASHES.json'} and 'HASHES.json' not in inventory,'MEMBERSHIP_MISMATCH')
        for k,h in inventory.items():
            require(raw_hash(z.read(k))==h,'MEMBER_HASH_MISMATCH')
        meta=strict_json(z.read('RESEARCH-MANIFEST.json'))
        paths=[name(a['path']) for a in meta['artifacts']]
        require(paths and len(paths)==len({k.casefold() for k in paths}),'INVALID_ARTIFACT_INVENTORY')
        require(meta['historical_prompt'] is None or meta['historical_prompt'] in paths,'HISTORICAL_PROMPT_BINDING_MISMATCH')
        handoff_request = meta.get('handoff_request')
        require(handoff_request is None or handoff_request in paths,'HANDOFF_REQUEST_BINDING_MISMATCH')
        require(set(inventory)=={'RECIPIENT.md','RESEARCH-MANIFEST.json',*('artifacts/'+name(a['path']) for a in meta['artifacts'])},
                'ARTIFACT_MEMBERSHIP_MISMATCH')
        for a in meta['artifacts']:
            k='artifacts/'+a['path']
            require(inventory[k]==a['sha256'] and z.getinfo(k).file_size==a['bytes'],'ARTIFACT_BINDING_MISMATCH')
    result = {'status':'VERIFIED_PORTABLE_HANDOFF','sha256':expected_sha256,'artifacts':len(meta['artifacts']),
              'historical_prompt':meta['historical_prompt'],'recipient_instructions':'RECIPIENT.md','replay_executed':False}
    if handoff_request is not None:
        result.update(archive=str(archive), handoff_request=handoff_request,
                      historical_prompt_status='SUPPLIED' if meta['historical_prompt'] is not None else 'NOT_SUPPLIED')
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__);commands=p.add_subparsers(dest='command',required=True)
    make=commands.add_parser('build')
    for arg in ('source_root','catalog','recipient_steps','output'):
        make.add_argument(arg,type=Path)
    make.add_argument('--historical-prompt')
    make.add_argument('--handoff-request',help='Reviewed relative artifact containing the current transfer request')
    check=commands.add_parser('verify');check.add_argument('archive',type=Path);check.add_argument('--sha256',required=True)
    a=p.parse_args()
    result=(build(a.source_root,strict_json(read(a.catalog)),read(a.recipient_steps).decode(),a.output,a.historical_prompt,a.handoff_request)
            if a.command=='build' else verify(a.archive,a.sha256))
    print(json.dumps(result,indent=2))

if __name__=='__main__':
    main()
