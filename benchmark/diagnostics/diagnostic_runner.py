"""Run frozen trial envelopes as stateless CLI child agents. No target file is read."""
from pathlib import Path
import json,datetime,time,re,sys,os,shutil,subprocess,tempfile,hashlib,concurrent.futures as cf,threading,argparse
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()
parser=argparse.ArgumentParser()
parser.add_argument('--tasks',type=Path,default=Path(__file__).resolve().parent/'agent')
parser.add_argument('--out',type=Path,default=Path(__file__).resolve().parent/'private')
parser.add_argument('--work',type=Path,default=Path(tempfile.gettempdir())/'review-jobs')
parser.add_argument('--jobs',type=int,default=3)
parser.add_argument('--limit',type=int,default=28)
parser.add_argument('--repeat',type=int,default=0)
args=parser.parse_args()
pack=args.tasks;out=args.out;tmp=args.work
tasks=[json.loads(v) for v in (pack/'trials.jsonl').read_text(encoding='utf8').splitlines()]
if args.repeat:tasks=[t for t in tasks if t['repeat']==args.repeat]
exe=shutil.which('codex')
version=subprocess.check_output([exe,'--version'],text=True).strip()
cfg=json.loads((pack.parent/'protocol'/'freeze.json').read_text('utf8'))
assert sha(pack/'trials.jsonl')==cfg['hashes']['agent/trials.jsonl']
assert sha(pack/'checksums.csv')==cfg['hashes']['agent/checksums.csv']
out.mkdir(exist_ok=True,parents=True);tmp.mkdir(exist_ok=True,parents=True)
stop=threading.Event()
def launch(t):
    uid=t['trial_id']
    final=out/(uid+'.json')
    if final.exists():return
    for seq in range(1,2):
        if stop.is_set():return
        log=out/(uid+'.attempt'+str(seq)+'.log')
        if log.exists():continue
        with tempfile.TemporaryDirectory(dir=tmp) as cwd:
            cmd=[exe,'exec','--ephemeral','--skip-git-repo-check','--ignore-user-config','--no-read-memories','--no-subagents','--web-search','disabled','--sandbox','read-only','--disable','shell_tool','--effort',cfg['effort'],'-c','approval_policy="never"','-c','features.apps=false','--model',cfg['model'],'--json']
            for j,filename in enumerate(t['images']):
                local=f'{j+1:02}.jpg';shutil.copyfile(pack/filename,Path(cwd)/local);cmd+=['-i',local]
            # Only neutral relative attachment names enter the child process.
            started=utc();events=[];answer=None;thread=None;usage=None;errors=[];tools=[]
            env={k:v for k,v in os.environ.items() if k.upper() not in {'HF_TOKEN','HUGGING_FACE_HUB_TOKEN','GITHUB_TOKEN','GH_TOKEN','PYTHONPATH','CODEX_THREAD_ID'}}
            env['NO_COLOR']='1'
            try:
                p=subprocess.run(cmd+['-'],input=t['prompt'].encode(),capture_output=True,cwd=cwd,timeout=300,env=env)
                for v in p.stdout.decode('utf8','replace').splitlines():
                    try:e=json.loads(v)
                    except Exception:continue
                    kind=e.get('type','')
                    if kind=='thread.started':thread=e['thread_id']
                    if kind=='turn.completed':usage=e.get('usage')
                    if kind in ('error','turn.failed'):errors.append(str(e.get('message',e.get('error','')))[:450])
                    if kind=='item.completed':
                        item=e.get('item',{})
                        if item.get('type')=='agent_message':answer=item.get('text','')
                        elif item.get('type')!='reasoning':tools.append(item.get('type'))
                rc=p.returncode
                if answer is None and rc!=0 and not errors:
                    errors.append(p.stderr.decode('utf8','replace')[-420:])
            except subprocess.TimeoutExpired:
                rc=124;errors.append('transport timeout before result')
            except OSError as e:
                rc=125;errors.append(type(e).__name__)
            transport=answer is None and (rc!=0 or usage is None)
            obj=dict(trial_id=uid,repeat=t['repeat'],representation=t['representation'],model=cfg['model'],effort=cfg['effort'],cli=version,attempt=seq,thread_id=thread,images=len(t['images']),started=started,ended=utc(),exit_code=rc,transport=transport,errors=errors,unexpected_tools=tools,usage=usage,raw=answer)
            dump=json.dumps(obj,ensure_ascii=False,indent=2)
            log.write_text(dump,encoding='utf8')
            print(utc(),uid,seq,rc,'transport' if transport else 'received',len(tools),flush=True)
            if True:
                final.write_text(dump,encoding='utf8')
                return
            if re.search('usage limit|rate.limit|quota|not authenticated|login required|credits|unauthorized|out of usage|usage cap',str(errors),re.I):
                print('Provider limit. No automatic retries until reviewed.',flush=True)
                stop.set();return
            time.sleep(12*seq)
with cf.ThreadPoolExecutor(args.jobs) as pool:
    list(pool.map(launch,tasks[:args.limit]))
print('Finished',len(list(out.glob('*.json'))),'of',len(tasks),flush=True)

