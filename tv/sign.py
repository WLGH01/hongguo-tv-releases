"""Sign and verify on a clean runner that has never executed upstream code."""
from pathlib import Path
import base64, hashlib, json, os, subprocess, tempfile, zipfile

version = os.environ['TV_VERSION']
code = int(os.environ['TV_CODE'])
tools = Path(os.environ['ANDROID_HOME']) / 'build-tools/35.0.0'
repo = 'WLGH01/hongguo-tv-releases'
assert os.environ['GITHUB_REPOSITORY'] == repo
expected_cert = 'f5145efa92966b370f718ccabc69d5d1e9a81d5c8fbdff8efc6e2dd59af3d427'
out = Path("dist")
out.mkdir(exist_ok=True)
kit = Path(f'packages/hongguo-tv-mpv-library-source-{version}.zip')
with zipfile.ZipFile(kit) as z:
    assert 'NOTICE.txt' in z.namelist() and 'BINARY-PINS.json' in z.namelist()
kit.replace(out/kit.name)
notes = f"""Android TV 定制版 {version}

基于 aston314/hongguo-tv v{os.environ['UPSTREAM']}，由 WLGH01 独立签名。
标准版和 MPV 版仅保留「设置 → 界面与导航 → 界面比例」定制功能，提供 60% 至 115% 共 8 档，默认 100%。
播放、弹幕、云同步和下一集预加载均沿用上游实现。
旧版自定义的弹幕透明度不会自动迁移，请按需在「设置 → 弹幕 → 弹幕不透明度」重新选择。数值越低，弹幕越淡。
初次从其他签名切换时请先备份本地记录并卸载对应旧版，后续可通过应用内检查更新升级。
MPV 版附带对应的第三方库源码及许可文件。"""
Path('notes.md').write_text(notes + '\n')
with tempfile.TemporaryDirectory() as tmp:
    key = Path(tmp)/'release.p12'
    key.write_bytes(base64.b64decode(os.environ.pop('KEYSTORE')))
    key.chmod(0o600)
    password = os.environ.pop('STOREPASS')
    for mpv in (False, True):
        variant = 'mpv' if mpv else 'standard'
        pkg = 'rocks.aston.hongguotv' + ('.mpv' if mpv else '')
        apk = out / ('hongguo-tv-' + ('mpv-' if mpv else '') + version + '.apk')
        subprocess.run([tools/'apksigner','sign','--ks',key,'--ks-key-alias','hongguo-tv',
                        '--ks-pass','env:STOREPASS','--v4-signing-enabled','false',
                        '--out',apk,f'packages/{variant}.apk'],check=True,env=dict(os.environ,STOREPASS=password))
        sig = subprocess.check_output([tools/'apksigner','verify','--print-certs',apk],text=True)
        assert f'Signer #1 certificate SHA-256 digest: {expected_cert}' in sig
        assert 'Signer #2' not in sig
        info = subprocess.check_output([tools/'aapt','dump','badging',apk],text=True)
        assert f"package: name='{pkg}' versionCode='{code}' versionName='{version}'" in info
        assert "sdkVersion:'23'" in info and 'application-debuggable' not in info
        with zipfile.ZipFile(apk) as z:
            for abi in ('arm64-v8a','armeabi-v7a','x86_64'):
                assert f'lib/{abi}/libhongguotv.so' in z.namelist()
                for lib in ['libmpv.so','libhongguompv.so']:
                    assert (f'lib/{abi}/{lib}' in z.namelist()) == mpv
            assert ('assets/mpv-notices.txt' in z.namelist()) == mpv
        size = apk.stat().st_size
        assert 0 < size <= 100*1024*1024
        sha = hashlib.sha256(apk.read_bytes()).hexdigest()
        manifest = dict(schema=1,variant=variant,package_name=pkg,version_code=code,version_name=version,min_sdk=23,
                        size=size,sha256=sha,download_url=f'https://github.com/{repo}/releases/download/v{version}/{apk.name}',
                        release_notes=notes)
        Path('update-mpv.json' if mpv else 'update.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False)+'\n')
        print(apk.name,sha)
state = dict(upstream=os.environ['UPSTREAM'], version=version, revision=int(os.environ['REVISION']), code=code)
Path("tv-release.json").write_text(json.dumps(state,indent=2)+'\n')
