from pathlib import Path
import sys,subprocess,concurrent.futures as cf, time
here=Path(__file__).parent.resolve()
root=here.parent
def process(src):
    oid=src.parent.name[:2]
    dest=root/'samples'/src.parent.name
    for script in sys.argv[2:]:
        done=root/'qc'/f'{oid}.{script}.ok'
        if done.exists():continue
        if script=='prepare':
            for j in range(150):
                if (root/'qc'/f'{oid}.npz').exists():break
                time.sleep(2)
        cmd=[sys.executable,'-X','utf8',str(here/(script+'.py'))]+([str(src),str(dest),'--rebuild'] if script=='prepare' else [str(dest),str(src)])
        t=time.time()
        with (root/'qc'/f'{oid}.{script}.log').open('w',encoding='utf8') as log:
            p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
        print(oid,script,p.returncode,round(time.time()-t,1),flush=True)
        if p.returncode:return False
        done.write_text('done',encoding='utf8')
    return True
if __name__=='__main__':
    with cf.ThreadPoolExecutor(int(sys.argv[1])) as pool:
        jobs=list(pool.map(process,sorted(root.parent.glob('[0-9][0-9]_*/UR_*'))))
        assert len(jobs)==15 and all(jobs)
