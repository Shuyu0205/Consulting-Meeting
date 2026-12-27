"""Safe 6.15 checks. Provider HTTP traffic is simulated by the test fixtures."""
import os
import subprocess
import sys
from pathlib import Path

os.chdir(Path(__file__).resolve().parents[1])
if not __debug__ or Path('.env.local').exists():
    raise SystemExit('Run without optimization in a clean checkout without .env.local.')
env = {k:v for k,v in os.environ.items() if k in {
    'HOME','PATH','USER','TMPDIR','LANG','LC_ALL','LD_LIBRARY_PATH',
    'XDG_CACHE_HOME','FONTCONFIG_FILE','TESSDATA_PREFIX','TZ'
}}
def run(*args):
    subprocess.run([sys.executable,'-B','-m',*args],check=True,env=env)

run('unittest','v6.tests.test_gateway615','v6.tests.test_council615',
    'v6.tests.test_context614','experiments.test_workroom',
    'experiments.test_choice613','experiments.test_folios613')
if '--full' in sys.argv:
    run('experiments.provider_browser615')
    run('experiments.room615_browser')
