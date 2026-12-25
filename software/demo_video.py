"""Render the recorded measurements off-line, independently of the control process."""
import argparse
from contextlib import ExitStack
from functools import lru_cache
import json
import math
from pathlib import Path
import shutil
import time
import cv2
import numpy as np
from PIL import Image, ImageDraw
from fonts import font
from replay import Replay, nearest
from markers import Grid
from video_io import Movie, SceneReader
from recorder import save

FPS = 30
W,H = 1600,900
# OpenCV BGR
BG,CARD,LINE = (29,20,12),(48,35,23),(72,55,40)
WHITE,MUTED,TEAL = (249,245,237),(194,172,148),(201,219,72)
AXES = [(255,172,88),(191,211,59),(87,161,255)]
AA = cv2.LINE_AA


@lru_cache(400)
def glyph(s,size,bold):
    f=font(size,bold)
    x,y,w,h=f.getbbox(s)
    a=Image.new("L",(max(1,w-x+2),max(1,h-y+2)))
    ImageDraw.Draw(a).text((1-x,1-y),s,font=f,fill=255)
    return np.asarray(a)


def label(im,x,y,s,size=20,color=WHITE,bold=False,align="left"):
    mask=glyph(str(s),size,bold)
    h,w=mask.shape
    x=int(x-({"right":w,"center":w/2}.get(align,0)))
    y=int(y-h/2)
    if x<0 or y<0 or x+w>W or y+h>H:
        return
    a=im[y:y+h,x:x+w]
    alpha=mask[:,:,None].astype(np.float32)/255
    a[:]=a+(np.asarray(color,np.float32)-a)*alpha


def panel(im,x,y,w,h,color=CARD):
    r=15
    cv2.rectangle(im,(x+r,y),(x+w-r,y+h),color,-1)
    cv2.rectangle(im,(x,y+r),(x+w,y+h-r),color,-1)
    for i in (x+r,x+w-r):
        for j in (y+r,y+h-r):
            cv2.circle(im,(i,j),r,color,-1,AA)


def fit(im,src,x,y,w,h,missing):
    if src is None:
        label(im,x+w//2,y+h//2,missing,22,MUTED,align="center")
        return
    ih,iw=src.shape[:2]
    scale=min(w/iw,h/ih)
    dw,dh=max(1,round(iw*scale)),max(1,round(ih*scale))
    x+=(w-dw)//2
    y+=(h-dh)//2
    im[y:y+dh,x:x+dw]=cv2.resize(src,(dw,dh),interpolation=cv2.INTER_AREA if scale<1 else cv2.INTER_LINEAR)


class Timeline:
    def __init__(self,root):
        self.h=h=Replay(root)
        if not len(h.times) or not len(h.ft):
            raise ValueError("实验缺少机械臂数据或触觉帧")
        self.t=(h.times-h.start)/1e9
        self.duration=(h.meta.get("end_ns",int(max(h.times[-1],h.ft[-1])))-h.start)/1e9
        cfg=h.meta["config"]
        ref=h.meta.get("reference")
        self.mock=cfg["mock"]
        ref_path=h.root/"reference.png"
        ref_frame=cv2.imdecode(np.fromfile(ref_path,np.uint8),1) if ref_path.is_file() else None
        if ref_frame is None:
            ref_frame=h.frame(int(np.argmin(abs(h.times-h.ft[0]))))[0]
        if ref_frame is None:
            raise ValueError("触觉参考帧不可读")
        self.grid=Grid(ref_frame,cfg.get("markers"),cfg["mock"])
        self.ref_label="静止参考" if ref and ref_path.is_file() else "首帧或首样本参考"
        self.v=h.rows[:,[2,3,4,8,9,10]].copy()
        self.v-=np.r_[ref["force"][:3],ref["xyz"]] if ref else self.v[0].copy()
        self.v[:,3:]*=1000
        self.smooth=self.v.copy()
        self.gap=max(.06,3/cfg["robot_hz"])
        self.blocks=np.split(np.arange(len(self.t)),np.flatnonzero(np.diff(self.t)>self.gap)+1)
        for block in self.blocks:
            if len(block)>2:
                self.smooth[block]=cv2.GaussianBlur(self.v[block],(1,0),sigmaX=0.035*cfg["robot_hz"],
                                                    borderType=cv2.BORDER_REPLICATE)
        self.events=[((int(e["host_time_ns"])-h.start)/1e9,e) for e in h.events]
        self.status="模拟数据" if self.mock else "实验记录"
        if h.meta.get("status")!="complete":
            self.status+="  ·  已中断"
        self.missing=0
        self.last_idx=None
        self.last_view=None
        self.last_peak=None
        self.count=0

    def tactile(self,i):
        idx=int(self.h.matches[i])
        if abs(self.h.times[i]-self.h.ft[idx])>self.h.limit*1e6:
            return None,None,0
        if idx!=self.last_idx:
            frame,_=self.h.frame(i)
            if frame is None:
                return None,None,0
            view,mag,_=self.grid.render(frame,False)
            self.last_idx=idx
            self.last_view=view[:384]
            self.count=int(np.isfinite(mag).sum())
            self.last_peak=float(np.nanmax(mag)) if self.count else None
        return self.last_view,self.last_peak,self.count

    def plot(self,im,sec,i,y,height,col,unit,title):
        x,w=816,752
        panel(im,x,y,w,height)
        small=height<200
        head=y+(23 if small else 36)
        label(im,x+22,head,title+"  /  "+unit,19 if small else 23,WHITE,True)
        for j,axis in enumerate("XYZ"):
            value=f"{self.v[i,col+j]:+.2f}" if i is not None else "—"
            label(im,x+333+j*138,head,axis+"  "+value,18 if small else 20,AXES[j],True)
        l,r=x+83,x+w-22
        top,bottom=y+(46 if small else 79),y+height-(26 if small else 45)
        span=min(self.duration,12.)
        start=max(0.,sec-span*.82)
        start=min(start,self.duration-span)
        a,b=np.searchsorted(self.t,[start,sec+1e-6])
        data=self.smooth[a:b,col:col+3]
        lo,hi=min(0.,float(data.min())) if len(data) else 0.,max(0.,float(data.max())) if len(data) else 0.
        extra=max((hi-lo)*.12,.35 if col==0 else .08)
        lo,hi=lo-extra,hi+extra
        def py(v):
            return bottom-(v-lo)*(bottom-top)/(hi-lo)
        def px(t):
            return l+(t-start)*(r-l)/span
        for val in (hi,(hi+lo)/2,lo):
            yp=round(py(val))
            cv2.line(im,(l,yp),(r,yp),LINE,1,AA)
            label(im,l-12,yp,f"{val:.2f}",14 if small else 17,MUTED,align="right")
        for t in np.linspace(start,start+span,5):
            xp=round(px(t))
            cv2.line(im,(xp,top),(xp,bottom),LINE,1,AA)
            label(im,xp,bottom+(14 if small else 23),f"{t:.1f}",14 if small else 17,MUTED,align="center")
        cv2.line(im,(l,round(py(0))),(r,round(py(0))),(104,82,57),1,AA)
        if len(data):
            xs=px(self.t[a:b])
            breaks=np.flatnonzero(np.diff(self.t[a:b])>self.gap)+1
            for j,color in enumerate(AXES):
                pts=np.rint(np.column_stack((xs,py(data[:,j])))).astype(np.int32)
                cv2.polylines(im,np.split(pts,breaks),False,color,2,AA)
                if i is not None:
                    cv2.circle(im,tuple(pts[-1]),4,color,-1,AA)
        cv2.line(im,(round(px(sec)),top),(round(px(sec)),bottom),WHITE,1,AA)

    def render(self,sec,i,dual,scene=None,phone=False):
        ok=abs(self.t[i]-sec)<=self.gap
        view,peak,count=self.tactile(i) if ok else (None,None,0)
        self.missing+=int(view is None)
        im=np.empty((H,W,3),np.uint8)
        cv2.rectangle(im,(0,0),(W,H),BG,-1)
        label(im,34,48,"Touch What Matters",32,WHITE,True)
        label(im,407,50,"/    "+self.status,20,TEAL,True)
        label(im,790,50,self.h.root.name[:32],18,MUTED)
        label(im,1566,48,f"{sec:06.2f}   /   {self.duration:.2f} s",27,WHITE,True,"right")
        cv2.line(im,(32,86),(1568,86),LINE,3,AA)
        cv2.line(im,(32,86),(round(32+1536*sec/self.duration),86),TEAL,3,AA)
        panel(im,32,110,764,488)
        if dual:
            label(im,56,144,"机械臂实拍",24,WHITE,True)
            label(im,771,144,"手机视频  ·  手动对时" if phone else "第二机位  ·  电脑接收时间",18,MUTED,align="right")
            fit(im,scene,52,171,724,407,"该时刻无实拍画面")
            panel(im,816,110,752,414)
        x=816 if dual else 32
        width=752 if dual else 764
        for j,name in enumerate(("视触觉原图","Marker 位移 ×5","位移热图  /  px")):
            label(im,x+width*(j+.5)/3,142,name,20,WHITE,True,"center")
        fit(im,view,x+12,166,width-24,343 if dual else 357,"触觉帧缺失或超出同步窗口")
        if not dual:
            from markers import LUT
            im[550:562,334:590]=LUT
            label(im,56,557,"位移色阶  /  px",18,MUTED)
            label(im,315,557,f"{self.grid.cfg['floor_px']:g}",18,MUTED,align="right")
            label(im,606,557,f"{self.grid.cfg['range_px']:g}+",18,MUTED)
        panel(im,32,616,764,217)
        event=next((e for t,e in reversed(self.events) if t<=sec),None)
        step="采集" if event is None else (("第 "+event["cycle_id"]+" 轮   /   " if event["cycle_id"]!="0" else "")+event["phase"])
        label(im,55,653,step[:20],23,TEAL,True)
        label(im,771,653,f"有效标记  {count} / 24",19,MUTED,align="right")
        metrics=[("合力变化  /  N",np.linalg.norm(self.v[i,:3]) if ok else None),
                 ("Z 位移  /  mm",self.v[i,5] if ok else None),("标记峰值  /  px",peak)]
        for j,(key,val) in enumerate(metrics):
            xx=56+247*j
            label(im,xx,710,key,19,MUTED)
            label(im,xx,771,"—" if val is None else f"{val:.2f}",39,WHITE,True)
        self.plot(im,sec,i if ok else None,538 if dual else 110,141 if dual else 352,0,"N","三轴力变化")
        self.plot(im,sec,i if ok else None,692 if dual else 481,141 if dual else 352,3,"mm","TCP 相对位移")
        label(im,34,865,self.ref_label+"    /    热图表示标记位移，未经压力标定",17,MUTED)
        label(im,1566,865,"时间  /  s     ·     曲线平滑显示，数值为原始采样减参考",17,MUTED,align="right")
        return im


def export(root,phone=None,offset=0.,kind="all",progress=None):
    root=Path(root).resolve()
    cv2.setNumThreads(1)
    timeline=Timeline(root)
    duration=timeline.duration
    if not math.isfinite(duration) or duration<=0:
        raise ValueError("无有效录制时长")
    scene_path=Path(phone).resolve() if phone else root/"scene.mp4"
    if phone and scene_path in [root/"dashboard.mp4",root/"demo.mp4",root/"phone_demo.mp4"]:
        raise ValueError("请选择原始实拍视频")
    with ExitStack() as stack:
        scene=None
        start,end=0.,duration
        writers={}
        if not phone and kind!="dual":
            writers["dashboard"]=stack.enter_context(Movie(root/"dashboard.mp4",W,H))
        if phone or (kind!="single" and scene_path.is_file() and (root/"scene.json").is_file()):
            scene=SceneReader(scene_path)
            stack.callback(scene.close)
            if phone:
                start,end=max(0.,offset),min(duration,offset+scene.duration)
                if not math.isfinite(offset) or end<=start:
                    raise ValueError("实拍与实验没有重叠时段，请检查时间偏移")
            else:
                offset=json.loads((root/"scene.json").read_text(encoding="utf8"))["offset_s"]
            name="phone_demo" if phone else "demo"
            writers[name]=stack.enter_context(Movie(root/(name+".mp4"),W,H))
        if not writers:
            raise ValueError("未找到第二机位视频")
        n=max(1,round((end-start)*FPS))
        stamps=start+np.arange(n)/FPS
        indices=nearest(timeline.t,stamps)
        missing=0
        for k,(sec,i) in enumerate(zip(stamps,indices)):
            if k%30==0:
                if shutil.disk_usage(root).free < timeline.h.meta["config"].get("reserve_mb",1024)*2**20:
                    raise OSError("磁盘余量不足，已停止视频导出")
                if progress:
                    progress(round(k*100/n))
            if "dashboard" in writers:
                writers["dashboard"].write(timeline.render(sec,i,False))
            if scene:
                picture=scene.read(sec-offset)
                missing+=int(picture is None)
                writers[name].write(timeline.render(sec,i,True,picture,bool(phone)))
    report=dict(files=[w.path.name for w in writers.values()],fps=FPS,frames=n,
                start_s=start,end_s=end,scene_offset_s=offset if scene else None,
                scene_missing=missing,tactile_missing=timeline.missing//len(writers),
                sync="manual" if phone else "host_receive",audio=False)
    if phone:
        report["source"]=scene_path.name
    save(root/("phone_demo.json" if phone else "video_report.json"),report)
    return report


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("root")
    parser.add_argument("--phone")
    parser.add_argument("--offset",type=float,default=0.)
    args=parser.parse_args()
    base=Path(args.root)
    def update(pct):
        if pct%5==0:
            print(pct,flush=True)
    print(export(base,args.phone,args.offset,progress=update),flush=True)
