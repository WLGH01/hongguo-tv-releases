"""Select an upstream stable release and allocate independent Android TV versions."""
from pathlib import Path
import json, os, re, subprocess

def version(s):
    if not re.fullmatch(r'\d+\.\d+\.\d+', s):
        raise ValueError(s)
    return tuple(map(int, s.split('.')))

def plan(upstream):
    prev = json.loads(Path('tv-release.json').read_text()) if Path('tv-release.json').exists() else {}
    old = prev.get('upstream', '0.0.0')
    if version(upstream) < version(old):
        raise SystemExit("Refusing an upstream downgrade")
    if upstream == old and os.environ.get('REBUILD') != 'true':
        print('Already published', prev['version'])
        return {}
    revision = int(prev['revision']) + 1 if upstream == old else 1
    code = 1 + max(json.loads(Path(p).read_text())['version_code'] for p in ['update.json','update-mpv.json'])
    assert 0 < code <= 2100000000
    return dict(upstream=upstream, version=f'{upstream}-tv.{revision}', code=code, revision=revision)

if __name__ == '__main__':
    tag = subprocess.check_output(['gh','api','repos/aston314/hongguo-tv-releases/releases/latest','--jq','.tag_name'], text=True).strip()
    if not tag.startswith('v'):
        raise SystemExit('Unexpected stable tag')
    values = plan(tag[1:])
    with open(os.environ['GITHUB_OUTPUT'], 'a') as f:
        for key, value in values.items():
            print(f'{key}={value}', file=f)
    print(values)
