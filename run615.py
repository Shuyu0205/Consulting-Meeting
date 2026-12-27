"""Start the 6.15 meeting service. External models only, with explicit outbound permission."""
from pathlib import Path
import os,sys,json,argparse
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root))
import uvicorn
from v6.studio615 import app_for,speech

def make(**kw):
    fiction=json.loads((root/"demo614.json").read_bytes())
    library=json.loads((root/"cases612.json").read_bytes())
    kw.setdefault("default_board",next(iter(library.values()))["board"])
    return app_for({fiction["id"]:fiction, **library},**kw)

def application():
    # Factory for the original v6/run.sh entry point.
    return make(official=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--port',type=int,default=os.environ.get('PORT','3615'))
    parser.add_argument('--speech-folder')
    parser.add_argument('--owner-preview',action='store_true')
    parser.add_argument('--rehearsal-first',action='store_true',help='Default to the scripted rehearsal instead of the provider-backed meeting')
    args=parser.parse_args()
    if not 1<=args.port<=65535:parser.error('port must be between 1 and 65535')
    if args.speech_folder:speech.MODEL=Path(args.speech_folder).resolve()
    host=os.environ.get("CODEX_PREVIEW_HOST","") if args.owner_preview else ""
    if args.owner_preview and not host:
        sys.exit("预览主机未配置，停止启动。")
    uvicorn.run(make(preview_host=host,official=not args.rehearsal_first),host='0.0.0.0' if host else '127.0.0.1',
                port=args.port,access_log=False,log_level='warning',proxy_headers=False)
