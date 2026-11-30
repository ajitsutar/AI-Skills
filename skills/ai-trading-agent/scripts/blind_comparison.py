"""Build one identical, input-only ZIP for a frozen two-model comparison."""
import argparse
import io
import json
from pathlib import Path, PurePosixPath
import re
import zipfile

from institutional_research import _publish
from report_facts import strict_json
from review_packet import encode, no_links, raw_hash, read, relative, require, root_path

ROOT = Path(__file__).resolve().parents[1]
ROLES = {'contract', 'raw_input', 'commands', 'response_schema'}


def checked_bytes(path, digest):
    data = read(path)
    require(raw_hash(data) == digest, 'FROZEN_BYTES_DIFFER')
    return data


def frontmatter_prefix(data):
    """Exact bytes through the closing YAML delimiter, including its line ending."""
    opening = re.match(rb'---\r?\n', data)
    if opening:
        closing = re.compile(rb'^---\r?\n', re.MULTILINE).search(data, opening.end())
        if closing:
            return data[:closing.end()]
    return b''


def skill_member_bytes(skill, name, digest, manifest):
    path = relative(skill, name)
    if name != 'SKILL.md' or 'skill_md_frontmatter' not in manifest:
        return checked_bytes(path, digest)
    installed = read(path)
    if raw_hash(installed) == digest:
        return installed

    header = manifest['skill_md_frontmatter']
    require(isinstance(header, str), 'FROZEN_BYTES_DIFFER')
    header = header.encode('utf-8')
    require(header and frontmatter_prefix(header) == header, 'FROZEN_BYTES_DIFFER')
    # Some loaders also consume the single blank line between metadata and body.
    newline = b'\r\n' if header.endswith(b'\r\n') else b'\n'
    for separator in (b'', newline):
        canonical = header + separator + installed
        if raw_hash(canonical) == digest:
            return canonical
    raise ValueError('FROZEN_BYTES_DIFFER')


def portable_name(value):
    path = PurePosixPath(value)
    require(value and value == path.as_posix() and not path.is_absolute()
            and all(part not in ('.', '..') for part in path.parts)
            and '\\' not in value and ':' not in value, 'PORTABLE_RELATIVE_NAME_REQUIRED')
    return value


def build(plan_file, plan_sha256, source_root, skill_sha256, output, skill_root=ROOT):
    sources = root_path(source_root)
    skill = root_path(skill_root)
    output = no_links(output)
    require(output.parent.is_dir() and not output.resolve().is_relative_to(skill),
            'CHOOSE_PRIVATE_OUTPUT_OUTSIDE_SKILL')
    plan = strict_json(checked_bytes(plan_file, plan_sha256))
    require(isinstance(plan, dict) and set(plan) == {'inputs'} and isinstance(plan['inputs'], list),
            'EXPLICIT_PARTICIPANT_INPUT_ALLOWLIST_REQUIRED')
    manifest = checked_bytes(skill/'PACKAGE-MANIFEST.json', skill_sha256)
    metadata = strict_json(manifest)
    files = metadata['files']
    require(isinstance(files, dict) and files and 'PACKAGE-MANIFEST.json' not in files, 'INVALID_SKILL_MANIFEST')
    roles = set()
    names = set()
    inventory = {}
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w') as archive:
        def add(name, data):
            portable_name(name)
            require(name.casefold() not in names, 'DUPLICATE_ARCHIVE_PATH')
            names.add(name.casefold())
            member = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            archive.writestr(member, data, compress_type=zipfile.ZIP_DEFLATED)
            inventory[name] = raw_hash(data)

        add('skill/PACKAGE-MANIFEST.json', manifest)
        for name, digest in sorted(files.items()):
            add('skill/'+portable_name(name), skill_member_bytes(skill, name, digest, metadata))
        for row in plan['inputs']:
            require(isinstance(row, dict) and set(row) == {'path', 'sha256', 'roles'}
                    and isinstance(row['roles'], list) and row['roles'] and set(row['roles']) <= ROLES,
                    'ONLY_DECLARED_PARTICIPANT_INPUT_ROLES_ALLOWED')
            roles.update(row['roles'])
            name = portable_name(row['path'])
            add('inputs/'+name, checked_bytes(relative(sources, name), row['sha256']))
        require(roles == ROLES, 'MISSING_CONTRACT_DATA_COMMANDS_OR_OUTPUT_SCHEMA')
        add('KIT-HASHES.json', encode(dict(sorted(inventory.items()))))
    blob = buffer.getvalue()
    _publish(output, blob)
    require(raw_hash(output.read_bytes()) == raw_hash(blob), 'ARCHIVE_READBACK_DIFFERS')
    return {'status':'COMMON_INPUT_KIT_PREPARED', 'kit_sha256':raw_hash(blob),
            'participants_observed':0, 'agreement':'UNEVALUATED'}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('plan',type=Path)
    parser.add_argument('--plan-sha256',required=True)
    parser.add_argument('--source-root',type=Path,required=True)
    parser.add_argument('--skill-sha256',required=True,help='SHA256 of this complete skill package manifest')
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    print(json.dumps(build(args.plan,args.plan_sha256,args.source_root,args.skill_sha256,args.output),indent=2))


if __name__=='__main__':
    main()
