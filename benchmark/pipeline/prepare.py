"""固定三循环观测协议 v2.0。仅用于离线处理。"""
from pathlib import Path
import sys, csv, json, shutil, hashlib
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
from functools import lru_cache
from markers import Grid
here=Path(__file__).resolve().parent
src=Path(sys.argv[1]).resolve()
out=Path(sys.argv[2]).resolve()
assert src!=out and not out.is_relative_to(src) and not sys.flags.optimize
def dest(p):
    p.parent.mkdir(exist_ok=True,parents=True)
    return p
def table(p,cols,rows):
    with dest(p).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(cols.split())
        w.writerows(rows)
def rd(f):
    with (src/f).open(encoding='utf-8-sig') as fp:return list(csv.DictReader(fp))
def readjson(f):return json.loads((src/f).read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def pic(f):
    a=cv2.imdecode(np.fromfile(src/f,np.uint8),cv2.IMREAD_COLOR)
    assert a is not None and a.shape==(480,640,3),f
    return a
def arr(rows,key,kind=float):return np.array([kind(x[key]) for x in rows])
def nearest(t,s):return int(np.argmin(abs(t-s)))
def check(ok,msg):
    if not ok:raise ValueError(msg)
names=['R1_原始触觉图像','R2_空间位移','R3_时空位移','R4_力位移','R5_融合']
root=[out/n for n in names]
ai=[q/'AI_图片' for q in root]
vid=[q/'AI_视频' for q in root]
qc=out/'00_协议与质检'
check('--rebuild' in sys.argv or not qc.exists(),'目标已存在')
meta=readjson('metadata.json')
status=readjson('qc.json')
check(meta['status']=='complete' and not meta['config']['mock'] and not any(status['queue_drops'].values()),'采集异常')
check(meta['units']['position']=='m' and meta['units']['force']=='N','单位不符')
rob,cam,events=map(rd,['robot.csv','camera_frames.csv','events.csv'])
t,c=arr(rob,'host_time_ns',int),arr(cam,'host_time_ns',int)
ids=arr(cam,'frame_id',int)
z=arr(rob,'z')
d=(meta['reference']['xyz'][2]-z)*1000
check(np.isfinite(d).all() and (np.diff(t)>0).all() and (np.diff(c)>0).all(),'时间戳或位置异常')
check(np.all(np.diff(ids)>0) and np.all(arr(cam,'valid',int)==1) and len(set(x['file'] for x in cam))==len(c),'无效帧或重复帧')
check(np.diff(t).max()<=30e6,'采样长间隙，需复核')
near=np.array([nearest(t,j) for j in c])
sync=np.abs(t[near]-c)/1e6
check(max(sync)<=60,'相机与机器人匹配超限')
ph=['加载','保持','卸载']
times=[]
for i in range(1,4):
    ev=[x for x in events if x['cycle_id']==str(i)]
    check([q['phase'] for q in ev]==['开始','下移','到达下端','停留结束','返回','复位','结束'],'事件不完整')
    steps=arr(ev,'host_time_ns',int)
    check((np.diff(steps)>0).all() and steps[0]>t[0] and steps[-1]<t[-1] and (not times or steps[0]>times[-1][-1]),'事件顺序或范围错误')
    times.append(steps[1:-1])
grid=Grid(pic('reference.png'))
check(len(grid.templates)==24,'参考点不足')
cache=np.load(here.parent/'qc'/(src.parent.name[:2]+'.npz'))
D=cache['D'];S=cache['S']
assert len(D)==len(cam) and sha(src/'reference.png')==str(cache['ref_sha'])
recover=[]
for j,k in zip(*np.where(~np.isfinite(D[:,:,0]))):
    grid.cfg['contrast']=.22
    recovered,score=grid.track(pic(cam[j]['file']))
    grid.cfg['contrast']=.32
    delta=recovered[k]
    dist=np.linalg.norm(D[[j-1,j+1],k]-delta,axis=1)
    check(score[k]>=.75 and np.max(dist)<.75,'低对比点未通过邻帧复核')
    D[j,k]=delta
    recover.append([int(ids[j]),int(k+1),*delta,score[k],*dist])
mag=np.linalg.norm(D,axis=-1)
jump=np.linalg.norm(np.diff(D,axis=0),axis=2)
rest=np.percentile(mag[c<times[0][0]],95)
check(np.isfinite(D).all() and S.min()>=.55 and jump.max()<3 and rest<.4,'跟踪不稳定，请人工检查')
check(mag.max()<=10,'位移超固定图域，需要先统一修订协议')
F=arr(rob,'Fz') if 'Fz' in rob[0] else np.full(len(t),np.nan)
reasons=[]
if not np.isfinite(F).all() or not np.all(np.diff(arr(rob,'controller_s'))>0) or status['robot']['split_reads']!=0:
    reasons.append('力缺测、非有限值、控制器时钟或跨周期读取异常')
stats=[];traces=[];tracecsv=[]
for i,(a,b,h,u,e) in enumerate(times):
    base=(t>=a)&(t<b)&(d>=3)&(d<=12)
    back=(t>=u)&(t<e)&(d>=3)&(d<=12)
    bm=(c>=a)&(c<b)&(d[near]>=3)&(d[near]<=12)
    mask=(t>=a)&(t<e)
    if min(base.sum(),back.sum())<60 or bm.sum()<15:
        reasons.append('基线窗口不足')
        continue
    f0=np.median(F[base]);noise=np.std(F[base])
    f=F-f0
    drift=np.median(f[back])
    offset=mag[bm].max()
    peak=f[mask].max()
    hold=np.median(f[(t>=b)&(t<h)])
    if noise>.5 or abs(drift)>.75 or offset>.50 or noise<.001 or hold<max(1,5*noise) or (np.diff(f[mask])==0).mean()>.1:
        reasons.append(f'第{i+1}轮的基线、回零、动态范围或重复值未通过')
    if np.min(f[mask])< -2 or peak>22 or d[mask].min()< -2 or d[mask].max()>78:
        reasons.append('超过固定绘图范围，需在评测前统一复核')
    stats.append([i+1,base.sum(),f0,noise,offset,drift,hold,peak,d[mask].max(),d[nearest(t,(b+h)//2)],mask.sum()])
    # 保留停留结束至返回指令之间的下端间隔，画线归入保持段。
    phase=np.where(t<b,0,np.where(t<u,1,2))
    traces.append((d[mask],f[mask],phase[mask]))
    for k in np.where(mask)[0]:
        tracecsv.append([i+1,(t[k]-a)/1e9,'LHU'[phase[k]],f'{d[k]:.6f}',f'{f[k]:.6f}'])
useF=not reasons and '--omit-force' not in sys.argv
if '--omit-force' in sys.argv:reasons.append('按跨样本统一方案关闭力条件')
print(src.parent.name, 'force',useF,reasons,'max',mag.max(),'jump',jump.max(),'recovered',len(recover),flush=True)
table(qc/'retracked.csv','source_frame marker dx dy score dist_previous dist_next',recover)

import subprocess
table(qc/'力与行程质检.csv','cycle baseline_count baseline_N baseline_std_N baseline_max_marker_px return_offset_N hold_median_N peak_N travel_max_mm H50_mm robot_n',stats)
table(qc/'跟踪质检.csv','frame_id min_score max_magnitude_px max_step_px nearest_robot_abs_ms',zip(ids,S.min(1),mag.max(1),np.r_[np.nan,jump.max(1)],sync))
table(qc/'参考点.csv','row col x_px y_px',([k//4+1,k%4+1,*xy] for k,xy in enumerate(grid.centers)))
if useF:table(root[3]/'数值'/'full_cycle.csv','cycle elapsed_s stage travel_mm force_z_N',tracecsv)
def run3(x):return np.flatnonzero(x[:-2]&x[1:-1]&x[2:])[0]
def fmt(x):return np.round(x,6).tolist()
records=[];frames=[];index=[];plotindex=[];nearH=[];mrows=[];temporal=[];robotdata=[]
for n,(a,b,h,u,e) in enumerate(times,1):
    lo=b-6500000000; hi=b+7000000000
    J=np.flatnonzero((c>=lo)&(c<hi))
    I=np.flatnonzero((t>=lo)&(t<hi))
    check(np.diff(c[J]).max()<50e6,'采样窗口内长间隔')
    ms=(c[J]-b)/1e6
    tm=(t[I]-b)/1e6
    maxm=mag[J].max(1)
    onset=run3(maxm>=.45)
    dep=run3((maxm<.40)&(c[J]>=u))
    hold=np.flatnonzero((c[J]>=b)&(c[J]<h))
    K=J[hold]
    check(ms[onset]>-6200 and ms[onset]<0 and ms[dep]<6800 and len(K)>=25 and max(sync[J])<15,'窗口或配对不适用，停止检查')
    sampled=[nearest(ms,v) for v in np.arange(-6500+84.375,7000,168.75)]
    check(len(set(sampled))==80,'时刻重复')
    f0=stats[n-1][2] if useF else 0
    rec={'n':n,'ms':fmt(ms),'end':(u-b)/1e6,'on':int(onset),'off':int(dep),'hold':hold.tolist(),'indices':sampled,
         'delta':fmt(D[J]),'tm':fmt(tm),'f':fmt(F[I]-f0) if useF else [],'z':fmt(d[I]) if useF else [],'ix':(near[J]-I[0]).clip(0,len(I)-1).tolist()}
    if useF:
        check(max(abs(t[I[rec['ix']]]-c[J]))<=15e6,'窗口内力样本无法配对')
        fil=np.convolve(F[I]-f0,np.ones(15)/15,mode='same')
        active=np.flatnonzero(fil>=.6)
        rec['force_window']=fmt(tm[active[[0,-1]]])
        check(tm[active[0]]> -6200 and tm[active[-1]]<6650,'力窗口异常')
        for k,v in enumerate(I):
            robotdata.append([n,k+1,tm[k],'L' if t[v]<b else 'H' if t[v]<u else 'U',round(d[v],8),round(F[v]-f0,8)])
    records.append(rec)
    print(n,len(J),len(I),len(K),ms[onset],ms[dep],rec.get('force_window'),np.min(ms),np.max(ms),flush=True)
    for l,j in enumerate(J):
        tag='L' if c[j]<b else 'H' if c[j]<u else 'U'
        local=cam[j]['file']
        index.append([n,l+1,local,ids[j],c[j],ms[l],tag,near[j]+2,t[near[j]],(t[near[j]]-c[j])/1e6,round(maxm[l],6),round(S[j].min(),6),cache['sha'][j]])
        frames.append([n,local,l+1,ms[l],tag])
        for k,(dx,dy) in enumerate(D[j]):
            v=[n,l+1,ms[l],tag,k//4+1,k%4+1,round(dx,8),round(dy,8),round(mag[j,k],8)]
            temporal.append(v)
            if j in K:nearH.append(v)
    for s,l in enumerate(sampled):
        plotindex.append([n,s//20+1,s%20+1,l+1,ids[J[l]],ms[l],ms[l]-(-6500+84.375+168.75*s)])
    median=np.median(D[K],axis=0)
    for k,(dx,dy) in enumerate(median):
        mrows.append([n,len(K),k//4+1,k%4+1,round(dx,8),round(dy,8),round(np.hypot(dx,dy),8)])
table(qc/'逐帧溯源.csv','cycle frame file source_id host_time_ns t_ms stage robot_line nearest_robot_ns robot_minus_camera_ms max_px min_score sha256',index)
table(qc/'拼图索引.csv','cycle page cell frame source_id t_ms error_ms',plotindex)
table(root[0]/'原帧'/'frames.csv','cycle file frame t_ms stage',frames)
for folder in [ai[0],vid[0],root[0]/'原帧']:shutil.copyfile(src/'reference.png',dest(folder/'00_reference.png'))
cols='cycle frame t_ms stage row col dx_px dy_px magnitude_px'
table(root[1]/'数值'/'spatial.csv','cycle samples row col dx_px dy_px magnitude_px',mrows)
table(root[1]/'扩展_保持序列'/'hold.csv',cols,nearH)
table(root[2]/'数值'/'fields.csv',cols,temporal)
if useF:
    table(root[3]/'数值'/'force.csv','cycle sample t_ms stage travel_mm force_z_N',robotdata)
    for i in [2,3]:
        for f in (root[i]/'数值').iterdir():shutil.copyfile(f,dest(root[4]/'数值'/f.name))
data=dict(names=names if useF else names[:3],rows=records,force=useF,reasons=reasons)
dest(qc/'审阅数据.js').write_text('const DATA='+json.dumps(data,separators=(',',':'),ensure_ascii=False)+';',encoding='utf8')
