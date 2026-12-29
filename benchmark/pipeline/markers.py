"""Reference-relative tracking for the 4-column, 6-row optical pad."""
import cv2
import numpy as np

DEFAULT = {"grid":[232/640,103/480,61/640,62/480],
           "range_px":5., "floor_px":.35, "min_score":.55}
ANCHORS = np.float32([[245,247,251],[222,225,255],[138,157,237],
                      [110,84,207],[192,68,142],[242,83,57],[255,179,56]])
LUT = np.stack([np.interp(np.linspace(0,6,256),np.arange(7),c)
                for c in ANCHORS.T],axis=-1).astype(np.uint8)[:,::-1].copy()


def gray(frame):
    return cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY)


def subpixel(a,b,c):
    d = float(a)-2*float(b)+float(c)
    return np.clip(.5*(float(a)-float(c))/d,-.5,.5) if d < -1e-6 else 0.


class Grid:
    def __init__(self, frame, settings=None, mock=False):
        self.cfg = {**DEFAULT, **(settings or {})}
        h,w = self.shape = frame.shape[:2]
        x,y,sx,sy = np.array(self.cfg["grid"])*[w,h,w,h]
        if mock:
            x,y,sx,sy = 135,70,70,45
        self.pitch = np.float32([sx,sy])
        self.seeds = np.array([[x+i*sx,y+j*sy] for j in range(6) for i in range(4)])
        self.r = r = max(6,round(min(sx,sy)*.19))
        self.search = max(3,round(min(sx,sy)*.34))
        self.centers = self.seeds.copy()
        g = gray(frame)
        self.templates = {}
        for k,(cx,cy) in enumerate(self.seeds):
            x,y = round(cx),round(cy)
            radius = max(6, round(.265*min(sx,sy)))
            if x-radius<0 or y-radius<0 or x+radius>=w or y+radius>=h:
                continue
            patch = g[y-radius:y+radius+1,x-radius:x+radius+1]
            blurred = cv2.GaussianBlur(patch,(5,5),1.2)
            bg = np.median(blurred)
            dark = bg-blurred.astype(float)
            if dark.max()<12:
                continue
            mask = np.uint8(dark>max(10,dark.max()*.41))
            n,labels,stats,_ = cv2.connectedComponentsWithStats(mask)
            best = np.argmax(stats[1:,4])+1
            area = stats[best,4]
            if area < r*r*.11 or area>r*r*3.3:
                continue
            m = cv2.moments(np.float32(dark*(labels==best)))
            x += round(m["m10"]/m["m00"])-radius
            y += round(m["m01"]/m["m00"])-radius
            if np.linalg.norm(self.seeds[k]-[x,y])>.28*min(sx,sy):
                continue
            self.centers[k] = (x,y)
            self.templates[k] = g[y-r:y+r+1,x-r:x+r+1].copy()

    def track(self, frame):
        d = np.full((24,2),np.nan)
        score = np.zeros(24)
        if frame.shape[:2]!=self.shape:
            return d,score
        g = gray(frame)
        radius = self.r+self.search
        for k,t in self.templates.items():
            x,y = map(int,self.centers[k])
            roi = g[y-radius:y+radius+1,x-radius:x+radius+1]
            if roi.shape!=(2*radius+1,2*radius+1):
                continue
            corr = cv2.matchTemplate(roi,t,cv2.TM_CCOEFF_NORMED)
            _,peak,_,(i,j) = cv2.minMaxLoc(corr)
            score[k] = peak
            if peak<self.cfg["min_score"] or min(i,j)<=0 or max(i,j)>=2*self.search:
                continue
            if roi[j:j+len(t),i:i+len(t)].std()<self.cfg.get("contrast",.32)*t.std():
                continue
            dx = i-self.search+subpixel(corr[j,i-1],peak,corr[j,i+1])
            dy = j-self.search+subpixel(corr[j-1,i],peak,corr[j+1,i])
            d[k] = dx,dy
        return d,score

    def render(self, frame, smooth=False):
        d,score = self.track(frame)
        mag = np.linalg.norm(d,axis=1)
        floor,cap = self.cfg["floor_px"],self.cfg["range_px"]
        valid = np.isfinite(mag)
        intensity = np.clip((np.nan_to_num(mag)-floor)/max(.01,cap-floor),0,1)
        size = 64
        width,height = 4*size,6*size
        # Map the physical row/column order to three equally sized panels.
        mid = np.median(self.seeds,axis=0)
        scale = size/self.pitch
        transform = np.column_stack((np.diag(scale),[width/2,height/2]-mid*scale))
        raw = cv2.warpAffine(frame,transform,(width,height))
        vec = np.full_like(raw,(49,36,23))
        heat = np.empty_like(raw)
        if smooth and valid.all():
            heat[:] = LUT[np.uint8(255*cv2.resize(intensity.reshape(6,4),(width,height),
                                                   interpolation=cv2.INTER_LINEAR))]
        for k,v in enumerate(d):
            x,y = k%4*size,k//4*size
            center = (x+size//2,y+size//2)
            cv2.circle(vec,center,4,(160,148,128),1,cv2.LINE_AA)
            if valid[k]:
                stop = tuple(np.int32(np.round(center+v*min(5,27/max(mag[k],.001)))))
                if mag[k]>floor:
                    cv2.arrowedLine(vec,center,stop,(209,223,69),2,cv2.LINE_AA,tipLength=.3)
                cv2.circle(vec,stop,3,(245,240,227),-1,cv2.LINE_AA)
                color = LUT[round(255*intensity[k])]
                label = f"{mag[k]:.1f}"
            else:
                label = "--"
                color = (100,100,100)
                cv2.drawMarker(vec,center,(90,95,255),cv2.MARKER_TILTED_CROSS,16,2)
            if not (smooth and valid.all()):
                heat[y:y+size,x:x+size] = color
                cv2.rectangle(heat,(x,y),(x+size-1,y+size-1),(255,255,255),1)
            ink = (51,36,22) if heat[center[1],center[0],1]>145 else (255,255,255)
            w = cv2.getTextSize(label,0,.55,1)[0][0]
            cv2.putText(heat,label,(center[0]-w//2,center[1]+6),0,.55,ink,1,cv2.LINE_AA)
        gap = np.full((height,12,3),(55,35,16),np.uint8)
        view = np.hstack([raw,gap,vec,gap,heat])
        bar = np.repeat(LUT[None,:,:],10,axis=0)
        footer = np.full((48,view.shape[1],3),(55,35,16),np.uint8)
        footer[:10,-width:]=bar
        for x,label in [(60,"CAMERA"),(315,"SHIFT x5"),(536,f"{floor:g}"),(720,f"{cap:g} px")]:
            cv2.putText(footer,label,(x,34),0,.68,(241,229,208),1,cv2.LINE_AA)
        return np.vstack([view,footer]),mag,score
