"""固定三循环观测协议 v2.0。仅用于离线处理。"""
from pathlib import Path
import sys, csv, json, shutil, hashlib
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
from functools import lru_cache
from markers import Grid
here=Path(__file__).resolve().parent

import subprocess,imageio_ffmpeg
out=Path(sys.argv[1]).resolve()
qc=out/'00_协议与质检'
data=json.loads((qc/'审阅数据.js').read_text(encoding='utf8').split('=',1)[1][:-1])
root=[out/n for n in data['names']]
ai=[q/'AI_图片' for q in root]
vid=[q/'AI_视频' for q in root]
def dest(p):p.parent.mkdir(parents=True,exist_ok=True);return p
ph=['加载','保持','卸载']
def title(g,k,x,y,w):
    t=ms[k] if k>=0 else 0
    v=0 if t<0 else 1 if t<end else 2
    g.rectangle((x,y,x+w-1,y+51),fill=white)
    g.rectangle((x,y,x+6,y+51),fill=inks[v])
    txt(g,x+22,y+25,ph[v] if k>=0 else '保持期各点的分量中位数',23,inks[v],True)
    if k>=0:txt(g,x+w-20,y+26,f'{t/1000:+.3f} s',23,muted,True,'rm')
navy='#132F43';teal='#00766E';muted='#456174';pale='#ECF3F6';rule='#D1DFE5';white='#FFFFFF'
inks=['#1256AB','#A94A09','#00786D']
@lru_cache(None)
def font(size,bold,latin):
    import os
    style=('LATIN' if latin else 'CJK')+('_BOLD' if bold else '')
    family=('arialbd.ttf' if bold else 'arial.ttf') if latin else ('msyhbd.ttc' if bold else 'msyh.ttc')
    return ImageFont.truetype(os.environ.get('TWM_'+style, 'C:/Windows/Fonts/'+family),size)
def txt(g,x,y,s,size=22,col=navy,b=False,pos='lm'):
    s=str(s)
    g.text((x,y),s,font=font(size,b,s.isascii()),fill=col,anchor=pos)
def page(w,h,title,n):
    im=Image.new('RGB',(w,h),pale);g=ImageDraw.Draw(im)
    g.rectangle((0,0,w,84),fill=navy)
    txt(g,30,41,title,32,white,True)
    txt(g,w-30,41,f'第 {n} 轮  /  共 3 轮',24,white,True,'rm')
    return im,g
def save(im,p):im.save(dest(p))
def lut(m):
    ramp=[(247,250,252),(208,235,231),(133,205,199),(65,160,177),(44,102,148),(34,54,111),(34,27,79)]
    v=min(m/10,1)*(len(ramp)-1)
    l=min(int(v),len(ramp)-2);r=v-l
    return tuple(round(a+(b-a)*r) for a,b in zip(ramp[l],ramp[l+1]))
def field(j,k):
    im=Image.new('RGB',(584,592),white)
    g=ImageDraw.Draw(im)
    title(g,k,0,0,584)
    for l in range(4):txt(g,106+l*132,74,f'C{l+1}',19,muted,True,'mm')
    for l in range(6):txt(g,20,134+l*80,f'{l+1}',18,muted,True,'mm')
    for l,(dx,dy) in enumerate(D[j]):
        x,y=40+132*(l%4),94+80*(l//4)
        m=mag[j,l]
        ink=white if m>=5.5 else navy
        g.rectangle((x,y,x+129,y+77),fill=lut(m))
        txt(g,x+100,y+17,f'{m:.2f}',18,ink,True,'mm')
        txt(g,x+100,y+42,f'{dx:+.2f}',15,ink,False,'mm')
        txt(g,x+100,y+61,f'{dy:+.2f}',15,ink,False,'mm')
        a,b=x+39,y+39
        h,v=a+3.5*dx,b+3.5*dy
        g.ellipse((a-1,b-1,a+1,b+1),fill=ink)
        g.line((a,b,h,v),fill=ink,width=2 if m<2 else 3)
        if m>=.45:
            vx,vy=dx/m,dy/m
            r=min(7,m*3.2)
            g.polygon([(h,v),(h-r*vx+r*.62*vy,v-r*vy-r*.62*vx),(h-r*vx-r*.62*vy,v-r*vy+r*.62*vx)],fill=ink)
    return im
def legend(g,w,y):
    x=30
    txt(g,x,y,'位移模长  (px)',20,navy,True)
    for k in range(321):g.line((x+k,y+23,x+k,y+40),fill=lut(k/32))
    for k in range(0,11,2):txt(g,x+32*k,y+59,k,18,muted,True,'mm')
    txt(g,388,y-1,'+x 向右    +y 向下',19,navy,True)
    txt(g,388,y+30,'从上到下为模长、dx、dy',17,muted)
    txt(g,388,y+59,'箭头长度放大 3.5 倍',17,muted)
def plot(im,series,rect,xrange,yrange,xticks,yticks,label):
    x,y,w,h=rect
    g=ImageDraw.Draw(im)
    def px(t):return (t-xrange[0])*w/(xrange[1]-xrange[0])
    def py(t):return h-(t-yrange[0])*h/(yrange[1]-yrange[0])
    tile=Image.new('RGB',(w,h),white)
    r=ImageDraw.Draw(tile)
    for tick in yticks:
        v=py(tick)
        r.line((0,v,w,v),fill=rule if tick else muted,width=1 if tick else 2)
        txt(g,x-16,y+v,tick,21,muted,False,'rm')
    for tick in xticks:
        a=px(tick)
        r.line((a,0,a,h),fill=rule,width=1)
        txt(g,x+a,y+h+26,tick,21,muted,False,'mm')
    X,Y,K=series
    for k in (0,2,1):
        idx=np.where(K==k)[0]
        sl=slice(max(0,idx[0]-1),idx[-1]+1)
        r.line(list(zip(px(X[sl]),py(Y[sl]))),fill=inks[k],width=4,joint='curve')
    im.paste(tile,(x,y))
    g.rectangle((x,y,x+w,y+h),outline='#9AAFB9',width=1)
    txt(g,x+w/2,y+h+77,label,24,navy,True,'mm')

def writer(path,w,h,fps):
    return subprocess.Popen([imageio_ffmpeg.get_ffmpeg_exe(),'-hide_banner','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{w}x{h}','-r',str(fps),'-i','pipe:0','-an','-c:v','libx264','-threads','2','-preset','veryfast','-crf','14','-pix_fmt','yuv420p','-movflags','+faststart',str(dest(path))],stdin=subprocess.PIPE)
def drawforce():
    im,g=page(1760,1320,'系统响应   /   Z 向力与相对行程',n)
    txt(g,50,139,'校正后 Z 向力  (N)',26,navy,True)
    for k in range(3):
        x=1070+k*215
        g.line((x,139,x+42,139),fill=inks[k],width=6)
        txt(g,x+58,139,ph[k],23,inks[k],True)
    plot(im,(tm,f,stage),(110,190,1575,376),(-6.5,7),(-2,22),range(-6,8),[-2,0,5,10,15,20],'相对到达下端的时间  (s)')
    txt(g,50,725,'Z 向力  (N)   /   行程曲线',25,navy,True)
    txt(g,1110,725,'Z 向力  (N)   /   保持附近',25,navy,True)
    plot(im,(z,f,stage),(110,777,848,365),(-2,78),(-2,22),[0,10,20,30,40,50,60,70,75],[-2,0,5,10,15,20],'自静止位置向下的行程  (mm)')
    plot(im,(tm,f,stage),(1110,777,575,365),(-.5,1.5),(10,20),[-.5,0,.5,1,1.5],[10,12,14,16,18,20],'相对到达下端的时间  (s)')
    txt(g,50,1280,'行程包含接触前的空行程，向下为正。三幅图均按采集时间顺序连线，同一窗口内保留全部机器人读数。',22,muted)
    return im
def atlas():
    im,g=page(1832,1688,'连续位移分量   /   逐帧排列',n)
    txt(g,35,128,'每行对应一个标记点，编号依次为行、列。每列对应一个实测时刻。',23,muted)
    for j,lab in enumerate(['dx   /   右为正','dy   /   下为正']):
        y=246+j*740
        txt(g,40,y-55,lab,26,navy,True)
        for v in range(481):
            g.line((1140+v,y-66,1140+v,y-43),fill=div(v/24-10))
        for v in range(-10,11,5):txt(g,1380+24*v,y-27,str(v),17,muted,True,'mm')
        txt(g,1654,y-55,'px',19,muted)
        L=np.rint(116+((np.r_[-6500,(ms[:-1]+ms[1:])/2,7000]+6500)/13500)*1640).astype(int)
        for k in range(24):
            yy=y+k*24
            txt(g,79,yy+12,str(k//4+1)+','+str(k%4+1),17,muted,True,'rm')
            for l in range(len(ms)):g.rectangle((L[l],yy,L[l+1]-1,yy+22),fill=div(D[l,k,j]))
            if k%4==0:g.line((100,yy,1756,yy),fill='#a0b0bf',width=1)
        for v in range(-6,8):
            x=116+(v+6.5)/13.5*1640
            txt(g,x,y+598,str(v),19,muted,True,'mm')
        for v in [0,end/1000]:
            x=116+(v+6.5)/13.5*1640
            g.line((x,y,x,y+575),fill=navy,width=2)
    txt(g,915,1640,'相对到达下端的时间 (s)     /     两条竖线分别表示到达下端和开始返回',21,navy,True,'mm')
    return im
def div(v):
    end=(187,63,23) if v>0 else (32,79,164)
    return tuple(round(251+(w-251)*min(1,abs(v)/10)) for w in end)
def mappic(i):
    out=base.copy()
    out.paste(field(i,i),(28,84))
    return out
src=Path(sys.argv[2])
with (qc/'逐帧溯源.csv').open(encoding='utf-8-sig') as fp:
    source_files={(int(x['cycle']),int(x['frame'])):src/x['file'] for x in csv.DictReader(fp)}
for record in data['rows']:
    n=record['n'];ms=np.array(record['ms']);end=record['end'];N=len(ms)
    hold=record['hold'];idx=record['indices']
    D=np.array(record['delta']);D=np.concatenate([D,np.median(D[hold],axis=0)[None]])
    mag=np.linalg.norm(D,axis=2)
    base,g=page(640,800,'标记点位移',n)
    legend(g,640,704)
    if data['force']:
        tm=np.array(record['tm'])/1000;f=np.array(record['f']);z=np.array(record['z'])
        stage=np.where(tm<0,0,np.where(tm<end/1000,1,2))
        frc=drawforce()

        fb=frc.resize((1056,792),Image.Resampling.LANCZOS)
    wh=[(640,480),(640,800)]
    pipes=[writer(vid[0]/f'{n:02}_raw.mp4',640,480,N/13.5),writer(vid[2]/f'{n:02}_fields.mp4',640,800,N/13.5)]
    extra=writer(root[1]/'扩展_保持序列'/f'{n:02}_hold.mp4',640,800,(len(hold)-1)*1000/(ms[hold[-1]]-ms[hold[0]]))
    if data['force']:
        pipes.extend([writer(vid[3]/f'{n:02}_force.mp4',1056,792,N/13.5),writer(vid[4]/f'{n:02}_fusion.mp4',1696,800,N/13.5)])
    for i,stamp in enumerate(ms):
        with Image.open(source_files[n,i+1]) as fp:raw=fp.convert('RGB')
        fieldpic=mappic(i)
        buf=fieldpic.tobytes()
        pipes[0].stdin.write(raw.tobytes());pipes[1].stdin.write(buf)
        if i in hold:extra.stdin.write(buf)
        if data['force']:
            slide=fb.copy();g=ImageDraw.Draw(slide)
            ix=record['ix'][i]
            x=66+945*(tm[ix]+6.5)/13.5
            g.line((x,114,x,340),fill=navy,width=2)
            for x,y in [(x,114+225.6*(22-f[ix])/24),(66+508.8*(z[ix]+2)/80,466.2+219*(22-f[ix])/24)]:
                g.ellipse((x-7,y-7,x+7,y+7),fill='#D83C52',outline=white,width=2)
            txt(g,390,83,f'{stamp/1000:+.3f} s    {z[ix]:.2f} mm    {f[ix]:+.2f} N',20,navy,True,'mm')
            pipes[2].stdin.write(slide.tobytes())
            both=Image.new('RGB',(1696,800),pale);both.paste(fieldpic);both.paste(slide,(640,0))
            pipes[3].stdin.write(both.tobytes())
    for pipe in [*pipes,extra]:
        pipe.stdin.close()
        if pipe.wait()!=0:raise RuntimeError('encoding failed')
    print(n,N,'video',flush=True)
