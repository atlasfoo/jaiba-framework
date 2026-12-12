#!/usr/bin/env python3
"""Exercise the workflow's actual bash blocks against isolated command mocks."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import tomllib

ROOT = Path(__file__).resolve().parents[4]
WORKFLOW = ROOT / ".github/workflows/bump.yml"


def blocks():
    lines = WORKFLOW.read_text().splitlines()
    found = {}
    current = None
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("      - name: "):
            current = line.split(": ", 1)[1]
        if current in ("Bump version", "Publish GitHub Release") and line.strip() == "run: |":
            indent = len(line) - len(line.lstrip()) + 2
            i += 1
            body = []
            while i < len(lines) and (not lines[i].strip() or len(lines[i]) - len(lines[i].lstrip()) >= indent):
                body.append(lines[i][indent:] if lines[i].strip() else "")
                i += 1
            found[current] = "\n".join(body) + "\n"
            continue
        i += 1
    assert len(found) == 2, f"Expected two relevant run blocks; found {list(found)}"
    return found


MOCK = r'''#!/usr/bin/env python3
import os, sys, json
name=os.path.basename(sys.argv[0]); a=sys.argv[1:]; s=os.environ['STATE']; d=json.load(open(s)); mode=os.environ['CASE']
def save(): json.dump(d,open(s,'w'))
def log(x): open(os.environ['CALLS'],'a').write(x+'\n')
if name=='cz':
    log('cz '+ ' '.join(a))
    if mode=='no-bump': sys.exit(0)
    d['head']='bumped'; d['tags']['v2.0.0']={'subject':os.environ['MARKER'],'commit':'bumped'}; save(); sys.exit(0)
if name=='git':
    log('git '+' '.join(a))
    if a[:2]==['rev-parse','HEAD']: print(d['head']); sys.exit()
    if a[:2]==['rev-parse','refs/tags/v2.0.0^{}^']: print('sha'); sys.exit()
    if a[0]=='rev-parse' and a[1].startswith('refs/tags/'):
        tag=a[1].split('/')[2].split('^')[0]; print(d['tags'][tag]['commit']); sys.exit()
    if a[0]=='for-each-ref':
        for t,v in d['tags'].items(): print(t+' tag '+v['subject'])
        sys.exit()
    if a[0]=='tag' and a[1]=='--list': print('\n'.join(d['tags'])); sys.exit()
    if a[0]=='push':
        if mode=='push-failure': sys.exit(1)
        d['remote'].append(a[-1].split(':')[-1].removeprefix('refs/tags/')); save(); sys.exit()
    sys.exit(0)
if name=='gh':
    log('gh '+' '.join(a))
    if a[:2]==['api','--paginate']:
        if mode in ('api-error','auth-error'): print('API failure',file=sys.stderr); sys.exit(1)
        for tag in d['releases']:
            print(tag+'\t'+('true' if mode=='existing-draft' else 'false'))
        sys.exit()
    if a[:2]==['release','create']:
        if mode=='create-failure' and not d.get('failed_once'):
            d['failed_once']=True; save(); sys.exit(1)
        tag=a[2];
        if tag not in d['remote']: print('tag absent',file=sys.stderr); sys.exit(1)
        d['releases'].append(tag); save(); sys.exit()
'''


def run_case(name, b, retry=False):
    with tempfile.TemporaryDirectory() as td:
        p = Path(td); binpath = p / "bin"; binpath.mkdir()
        dispatcher = binpath / "dispatcher"; dispatcher.write_text(MOCK); dispatcher.chmod(0o755)
        for cmd in ("git", "gh", "cz"):
            (binpath / cmd).symlink_to(dispatcher)
        marker = "JAIBA release run 7 (sha)"
        state = {"head": "sha", "tags": {}, "remote": [], "releases": []}
        if name in ("existing-release", "existing-draft"): state.update(head="bumped", tags={"v2.0.0":{"subject":marker,"commit":"bumped"}}, remote=["v2.0.0"], releases=["v2.0.0"])
        if name == "missing-remote": state.update(head="bumped", tags={"v2.0.0":{"subject":marker,"commit":"bumped"}})
        if retry: state.update(head="bumped", tags={"v2.0.0":{"subject":marker,"commit":"bumped"}}, remote=["v2.0.0"])
        sf=p/'state'; sf.write_text(__import__('json').dumps(state)); calls=p/'calls'; calls.write_text('')
        env=os.environ.copy(); env.update(PATH=str(binpath)+':'+env['PATH'], STATE=str(sf), CALLS=str(calls), CASE=name, MARKER=marker, GITHUB_RUN_ID='7', GITHUB_SHA='sha', RUNNER_TEMP=td, GITHUB_OUTPUT=str(p/'output'), GH_REPO='org/repo', GH_TOKEN='mock', RELEASE_TAG='v2.0.0')
        def execute(script): return subprocess.run(['bash','-e'], input=script, text=True, env=env, capture_output=True)
        bump=execute(b['Bump version'])
        assert bump.returncode == 0, f"{name}: bump: {bump.stderr}"
        out=(p/'output').read_text() if (p/'output').exists() else ''
        if name=='no-bump': assert not out and 'cz ' in calls.read_text(); return
        assert 'tag=v2.0.0' in out, (name,out)
        if 'push=true' in out:
            push=subprocess.run(['git','push','--atomic','origin','HEAD:refs/heads/master','refs/tags/v2.0.0:refs/tags/v2.0.0'],env=env,capture_output=True,text=True)
            if name=='push-failure': assert push.returncode; return
            assert push.returncode==0, name
        release=execute(b['Publish GitHub Release'])
        if name in ('api-error','auth-error','missing-remote'):
            assert release.returncode != 0, name; return
        if name=='existing-draft':
            assert release.returncode != 0, name
            assert 'gh release create' not in calls.read_text(), name
            return
        if name=='create-failure':
            assert release.returncode != 0
            # Re-run the actual bump block as a workflow rerun, then publish again.
            cz_before=calls.read_text().count('cz ')
            again=execute(b['Bump version']); assert again.returncode==0 and calls.read_text().count('cz ')==cz_before
            release=execute(b['Publish GitHub Release'])
        assert release.returncode==0, f"{name}: {release.stderr}"
        state=__import__('json').loads(sf.read_text()); log=calls.read_text()
        if name=='new-bump': assert log.index('git push') < log.index('gh api')
        assert state['releases']==(['v2.0.0'] if name!='existing-release' else ['v2.0.0'])
        if name=='new-bump':
            assert 'gh release create v2.0.0 --verify-tag --title v2.0.0 --generate-notes' in log
            assert 'v1.0.0' not in log


def schema_url_lockstep_bump():
    # 10th case: simulate a Commitizen bump in an isolated temp copy.
    # Parse .cz.toml version_files, copy every matched file preserving its
    # repo-relative path, then replay Commitizen's exact line-matching
    # replacement (only lines matching the entry pattern get the old
    # version string swapped for the target) via an atomic temp+rename
    # per file, and assert every pinned $schema/$id URL lands on 9.9.9.
    new_version = '9.9.9'
    with open(ROOT / '.cz.toml', 'rb') as fh:
        cz = tomllib.load(fh)['tool']['commitizen']
    old_version = cz['version']
    assert old_version != new_version, old_version
    with tempfile.TemporaryDirectory() as td:
        work = Path(td)
        copied = {}

        def copied_text(rel):
            return copied[rel].read_text(encoding='utf-8')

        for entry in cz['version_files']:
            glob_pattern, sep, pattern = entry.partition(':')
            assert sep and glob_pattern and pattern, entry
            regex = re.compile(pattern)
            matched = sorted(p for p in ROOT.glob(glob_pattern) if p.is_file())
            assert matched, f'{entry}: expands to no files'
            hit = False
            for src in matched:
                rel = src.relative_to(ROOT).as_posix()
                dst = copied.get(rel)
                if dst is None:
                    dst = work / rel
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src, dst)
                    copied[rel] = dst
                out_lines = []
                for line in dst.read_text(encoding='utf-8').splitlines(keepends=True):
                    if regex.search(line) and old_version in line:
                        hit = True
                        line = line.replace(old_version, new_version)
                    out_lines.append(line)
                staging = dst.parent / (dst.name + '.tmp')
                staging.write_text(''.join(out_lines), encoding='utf-8')
                staging.replace(dst)
            assert hit, f'{entry}: no matched line contains {old_version}'

        base = f'https://raw.githubusercontent.com/atlasfoo/jaiba-framework/v{new_version}/skills/jaiba-configure/assets'
        for rel, dst in copied.items():
            text = dst.read_text(encoding='utf-8')
            assert f'/v{old_version}/' not in text, f'{rel}: residual /v{old_version}/ URL'
            assert 'raw.githubusercontent.com/atlasfoo/jaiba-framework/master' not in text, f'{rel}: residual /master/ URL'

        for name in ('config.schema.json', 'mappings.schema.json', 'conduct.schema.json'):
            data = json.loads(copied_text(f'skills/jaiba-configure/assets/{name}'))
            assert data['$id'] == f'{base}/{name}', name

        header_pairs = (
            ('skills/jaiba-configure/assets/config-template.yaml', 'config.schema.json'),
            ('skills/jaiba-configure/assets/mappings-template.yaml', 'mappings.schema.json'),
            ('skills/jaiba-configure/assets/conduct-template.yaml', 'conduct.schema.json'),
            ('skills/jaiba-orca-orchestrator/assets/conduct-snippet.yaml', 'conduct.schema.json'),
        )
        for rel, schema_name in header_pairs:
            first = copied_text(rel).splitlines()[0]
            assert first == f'# yaml-language-server: $schema={base}/{schema_name}', rel

        ssot_text = copied_text('skills/jaiba-configure/scripts/jaiba_ssot.py')
        assert f'SCHEMA_BASE_URL = "{base}"' in ssot_text

        ref_match = re.search(r'^ref:\s*v(\S+)\s*$', copied_text('skills/jaiba-configure/assets/skillset.txt'), re.MULTILINE)
        assert ref_match and ref_match.group(1) == new_version, 'skillset.txt ref:'

        for rel, dst in copied.items():
            if re.fullmatch(r'skills/[^/]+/SKILL\.md', rel):
                version_match = re.search(r'^version:\s*(\S+)\s*$', dst.read_text(encoding='utf-8'), re.MULTILINE)
                assert version_match and version_match.group(1) == new_version, rel

        readme = copied_text('README.md')
        assert f'jaiba-framework#v{new_version}' in readme, 'README.md #v pin'
        assert f'#v{old_version}' not in readme, 'README.md residual #v pin'

        segment_re = re.compile(r"https://raw\.githubusercontent\.com/atlasfoo/jaiba-framework/([^/\s\"'`),]+)/")
        for rel in ('README.md',
                    'skills/jaiba-configure/references/conduct-orchestration.md',
                    'skills/conduct/references/orchestrator-surface.md',
                    'skills/jaiba-configure/evals/evals.json'):
            segments = segment_re.findall(copied_text(rel))
            assert segments and set(segments) == {f'v{new_version}'}, (rel, segments)
        json.loads(copied_text('skills/jaiba-configure/evals/evals.json'))


def main():
    b=blocks()
    for case in ('new-bump','no-bump','existing-release','existing-draft','missing-remote','push-failure','api-error','auth-error','create-failure'):
        run_case(case,b)
        print(f"PASS {case}")
    schema_url_lockstep_bump()
    print("PASS schema-url-lockstep-bump")

if __name__ == '__main__': main()
