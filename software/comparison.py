"""Build a single-session comparison from the two native sample clocks."""
import argparse
from datetime import datetime
from functools import lru_cache
import math
from pathlib import Path
import uuid

import cv2
import numpy as np
from PIL import Image, ImageDraw
from fonts import font as load_font

from markers import Grid
from replay import Replay


OUTPUT = "实验数据对照.png"


def intervals(h, duration):
    """Pair recorded start/end events. Never infer three cycles from the plan."""
    spans = []
    active = None
    for e in sorted(h.events, key=lambda event: int(event["host_time_ns"])):
        t = min(duration, max(0., (int(e["host_time_ns"])-h.start)/1e9))
        n, phase = e["cycle_id"], e["phase"]
        if active and (phase in ("STOP","失败","记录结束","开始") or
                       (phase=="结束" and active[0]==n)):
            if t>active[1]:
                spans.append((*active, t, phase=="结束"))
            active = None
        if phase=="开始" and n!="0":
            active = (n,t)
    if active and duration>active[1]:
        spans.append((*active, duration, False))
    return spans


def track_peaks(h):
    """One maximum per camera frame. Missing or invalid frames stay missing."""
    values = np.full(len(h.frames), np.nan)
    cfg = h.meta["config"]
    reference = h.root/"reference.png"
    ref = None
    if reference.is_file():
        try:
            ref = cv2.imdecode(np.fromfile(reference,np.uint8),cv2.IMREAD_COLOR)
        except (cv2.error,OSError):
            pass
    fallback = ref is None
    grid = Grid(ref,cfg.get("markers"),cfg["mock"]) if ref is not None else None
    for j in range(len(h.frames)):
        frame = h.camera_frame(j)
        if frame is None:
            continue
        if grid is None:
            grid = Grid(frame,cfg.get("markers"),cfg["mock"])
        shifts,_ = grid.track(frame)
        mag = np.linalg.norm(shifts,axis=1)
        if np.isfinite(mag).any():
            values[j] = np.nanmax(mag)
    return values, fallback


def series(h):
    t = (h.times-h.start)/1e9
    u = (h.ft-h.start)/1e9
    duration = max((h.meta.get("end_ns",h.start)-h.start)/1e9,
                   t[-1] if len(t) else 0., u[-1] if len(u) else 0., .001)
    ref = h.meta.get("reference")
    z = fz = np.array([])
    if len(t):
        z = 1000*((ref["xyz"][2] if ref else h.rows[0,10])-h.rows[:,10])
        fz = h.rows[:,4]-(ref["force"][2] if ref else h.rows[0,4])
    mag, fallback = track_peaks(h)
    traces = [
        ("TCP 下移量","mm",t,z,"#276ac5"),
        ("Z 轴力变化","N",t,fz,"#c45216"),
        ("标记点位移","px · 每帧最大值",u,mag,"#007d75")]
    return duration,intervals(h,duration),traces,not ref or fallback


def peaks(times,values,spans):
    for _,a,b,_ in spans:
        left,right = times.searchsorted(a),times.searchsorted(b,side="right")
        part = values[left:right]
        if np.isfinite(part).any():
            yield left+int(np.nanargmax(part))


def nice_step(value):
    base = 10**math.floor(math.log10(value))
    return next(k*base for k in (1,1.5,2,2.5,3,4,5,6,8,10) if k*base>=value)


def scale(data):
    """Keep zero visible, including when the force or travel is negative."""
    low,high = min(0.,float(data.min())),max(0.,float(data.max()))
    span = max(high-low,.01)
    step = nice_step(span/10)
    bottom = math.floor(low/step)*step if low < -.05*span else 0.
    top = math.ceil((high+.06*span)/step)*step
    return min(low,bottom),top,[bottom,(bottom+top)/2,top]


def draw_chart(h,duration,spans,traces,fallback):
    scale_factor = 2
    image = Image.new("RGB",(2880,1620),"white")
    draw = ImageDraw.Draw(image)

    @lru_cache(None)
    def font(size,bold):
        return load_font(size*scale_factor,bold)

    def label(x,y,s,size=22,color="#183044",bold=False,anchor="lm",outline=0):
        draw.text((round(x*2),round(y*2)),s,font=font(size,bold),fill=color,anchor=anchor,
                  stroke_width=outline*2,stroke_fill="white")

    def line(pts,color,width=1):
        draw.line([(round(x*2),round(y*2)) for x,y in pts],fill=color,width=round(2*width),joint="curve")

    def X(v):
        return 220+1160*v/duration

    complete = len(spans)==3 and all(s[3] for s in spans)
    title = "三循环实测数据对照" if complete else "实验数据对照"
    if h.meta["config"]["mock"]:
        title = "模拟实验数据对照"
    if h.meta.get("status")!="complete":
        title += "  ·  记录不完整"
    label(38,47,title,32,bold=True)
    stamp = datetime.fromisoformat(h.meta["started"]).strftime("%Y.%m.%d    /    %H:%M:%S")
    label(1380,49,stamp,21,"#587187",anchor="rm")
    last_right = 190
    for n,a,b,closed in spans:
        draw.rectangle((round(X(a)*2),260,round(X(b)*2),1412),fill="#f2f6fa" if closed else "#fff2e4")
        center = min(1340,max(260,X((a+b)/2)))
        caption = f"第 {n} 轮"+("" if closed else " · 未完成")
        half = font(22,True).getlength(caption)/4
        if center-half>last_right:
            label(center,104,caption,22,"#557183" if closed else "#a4521d",True,"mm")
            last_right = center+half+8

    for k,(name,unit,arr,values,color) in enumerate(traces):
        top = 136+199*k
        label(36,top+59,name,22,color,True)
        label(36,top+94,unit,17,"#456376")
        valid = np.flatnonzero(np.isfinite(values))
        if not len(valid):
            label(800,top+80,"暂无有效数据",21,"#607789",anchor="mm")
            continue
        lo,hi,ticks = scale(values[valid])
        def Y(v):
            return top+155-150*(v-lo)/(hi-lo)
        for val in ticks:
            line([(220,Y(val)),(1380,Y(val))],"#d3dee7")
            label(198,Y(val),f"{val:.4g}",17,"#607789",anchor="rm")
        # Do not draw a continuous line through invalid matches or long sampling gaps.
        gap = max(.06,3*np.median(np.diff(arr))) if len(arr)>1 else .06
        splits = (np.diff(valid)>1) | (np.diff(arr[valid])>gap)
        for block in np.split(valid,np.flatnonzero(splits)+1):
            if len(block)>1:
                line(zip(X(arr[block]),Y(values[block])),color,2.5)
            else:
                x,y = X(arr[block[0]]),Y(values[block[0]])
                draw.ellipse((2*x-3,2*y-3,2*x+3,2*y+3),fill=color)
        boxes = []
        for i in peaks(arr,values,spans or [("",0,duration,False)]):
            x,y = X(arr[i]),Y(values[i])
            draw.ellipse((2*x-10,2*y-10,2*x+10,2*y+10),fill=color)
            s = f"{values[i]:.2f}"
            width = font(20,True).getlength(s)/2
            mid_y = y-23 if x+16+width>1420 and y>top+28 else y-3
            for left,mid in ((x+16,y-3),(x-16-width,mid_y),(x+10,y+24),(x-10-width,y+24)):
                if left<215 or left+width>1420 or mid>top+162:
                    continue
                if any(abs(mid-cy)<25 and left<r+6 and left+width>l-6 for l,r,cy in boxes):
                    continue
                label(left,mid,s,20,color,True,outline=2)
                boxes.append((left,left+width,mid))
                break

    for tick in np.arange(0,duration+1e-9,nice_step(duration/10)):
        label(X(tick),732,f"{tick:g}",18,"#52697d",anchor="mm")
    reference = "缺少静止参考的通道使用首个样本" if fallback else "相对静止参考计算"
    note = "阴影为轮次，圆点为各轮最大值" if spans else "未划分轮次，圆点为全程最大值"
    if any(not closed for *_,closed in spans):
        note += "，浅橙为未完成轮次"
    label(36,775,reference+"  ·  原始采样  ·  "+note,18,"#587187")
    label(1380,775,"实验时间 / s",19,"#52697d",anchor="rm")
    return image.resize((1440,810),Image.Resampling.LANCZOS)


def export(root):
    h = Replay(root)
    if not len(h.times) and not len(h.ft):
        raise ValueError("没有可绘制的采样数据")
    duration,spans,traces,fallback = series(h)
    chart = draw_chart(h,duration,spans,traces,fallback)
    output = h.root/OUTPUT
    temp = h.root/f".comparison-{uuid.uuid4().hex}.tmp"
    try:
        chart.save(temp,format="PNG")
        temp.replace(output)
    finally:
        temp.unlink(missing_ok=True)
    for name,unit,x,y,_ in traces:
        maxima = [round(float(y[j]),3) for j in peaks(x,y,spans or [("",0,duration,False)])]
        print(name,unit,"有效样本",int(np.isfinite(y).sum()),"最大值",maxima)
    return output


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("root",type=Path)
    cv2.setNumThreads(1)
    print(export(parser.parse_args().root))
