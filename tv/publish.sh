#!/usr/bin/env bash
set -euo pipefail
tag="v$TV_VERSION"
test "$(git ls-remote origin refs/heads/main | cut -f1)" = "$GITHUB_SHA"
(cd dist && sha256sum *.apk *.zip > SHA256SUMS.txt)
if ! gh release view "$tag" >/dev/null 2>&1; then
  gh release create "$tag" --draft --target "$GITHUB_SHA" --title "红果短剧 Android TV $tag" --notes-file notes.md
fi
if [[ $(gh release view "$tag" --json isDraft --jq .isDraft) == true ]]; then
  gh release upload "$tag" dist/* --clobber
  gh release edit "$tag" --draft=false --latest
fi
# A publish may have succeeded before the metadata commit was interrupted.
# Only advertise files actually available in the immutable published release.
gh api "repos/$GITHUB_REPOSITORY/releases/tags/$tag" > "$RUNNER_TEMP/assets.json"
python3 - <<'PY'
import json, os, re
from pathlib import Path
items = json.loads((Path(os.environ['RUNNER_TEMP'])/'assets.json').read_text())['assets']
assets = {i['name']:i for i in items if i['state']=='uploaded'}
for file in ['update.json','update-mpv.json']:
    p = Path(file)
    obj = json.loads(p.read_text())
    asset = assets[obj['download_url'].split('/')[-1]]
    digest = asset.get('digest','')
    assert re.fullmatch('sha256:[0-9a-f]{64}',digest) and 0 < asset['size'] <= 100*1024*1024
    if digest[7:] != obj['sha256'] or asset['size'] != obj['size']:
        # For a retry, verify the released binary's signature and identity again.
        import subprocess,tempfile,hashlib
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(['gh','release','download','v'+obj['version_name'],'-p',asset['name'],'-D',tmp],check=True)
            apk = Path(tmp)/asset['name']
            assert 'sha256:'+hashlib.sha256(apk.read_bytes()).hexdigest()==digest
            tools = Path(os.environ['ANDROID_HOME'])/'build-tools/35.0.0'
            cert = subprocess.check_output([tools/'apksigner','verify','--print-certs',apk],text=True)
            assert 'Signer #1 certificate SHA-256 digest: f5145efa92966b370f718ccabc69d5d1e9a81d5c8fbdff8efc6e2dd59af3d427' in cert and 'Signer #2' not in cert
            info = subprocess.check_output([tools/'aapt','dump','badging',apk],text=True)
            assert "package: name='{package_name}' versionCode='{version_code}' versionName='{version_name}'".format(**obj) in info
            obj.update(size=asset['size'],sha256=digest[7:])
            p.write_text(json.dumps(obj,indent=2,ensure_ascii=False)+'\n')
assert 'hongguo-tv-mpv-library-source-'+os.environ['TV_VERSION']+'.zip' in assets
PY
git config user.name 'github-actions[bot]'
git config user.email '41898282+github-actions[bot]@users.noreply.github.com'
git add update.json update-mpv.json tv-release.json
git commit -m "Update both Android TV channels to $tag"
git push origin HEAD:main
