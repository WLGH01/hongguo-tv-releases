"""Apply version overrides after upstream source tests have checked the original metadata."""
from pathlib import Path
import os, re

p = Path('android/app/build.gradle')
text = p.read_text()
for pattern, value in [
    (r'def appVersion = "[\d.]+"', 'def appVersion = "' + os.environ['TV_VERSION'] + '"'),
    (r'def mpvVersionCode = \d+', 'def mpvVersionCode = ' + os.environ['TV_CODE']),
    (r'(?m)^        versionCode \d+$', '        versionCode ' + os.environ['TV_CODE']),
]:
    text, matches = re.subn(pattern, value, text)
    if matches != 1:
        raise SystemExit('Unexpected Gradle version declaration: ' + pattern)
p.write_text(text)
