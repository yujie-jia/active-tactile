"""Silent H.264 files with time stamps derived from the host monotonic clock."""
from fractions import Fraction
from pathlib import Path
import os
import uuid
import av


class Movie:
    def __init__(self,path,width,height,fps=30,live=False):
        self.path = Path(path)
        self.tmp = self.path.with_name(f".{self.path.stem}-{uuid.uuid4().hex[:8]}.part.mp4")
        self.count = 0
        self.clock = Fraction(1,90000) if live else Fraction(1,fps)
        self.container = av.open(str(self.tmp),"w",options={"movflags":"+faststart"})
        self.stream = self.container.add_stream("libx264",rate=fps)
        ctx=self.stream.codec_context
        ctx.width,ctx.height = width,height
        ctx.pix_fmt = "yuv420p"
        ctx.time_base = self.clock
        ctx.thread_count = 2
        ctx.options = {"preset":"ultrafast" if live else "veryfast",
                               "crf":"21" if live else "18","tune":"zerolatency"}
        self.pts = -1

    def write(self,bgr,elapsed=None):
        f = av.VideoFrame.from_ndarray(bgr,format="bgr24")
        self.pts = self.count if elapsed is None else max(self.pts+1,round(elapsed/self.clock))
        f.pts,f.time_base = self.pts,self.clock
        for packet in self.stream.encode(f):
            self.container.mux(packet)
        self.count += 1

    def __enter__(self):
        return self

    def __exit__(self,exc,*args):
        try:
            try:
                if not exc:
                    for packet in self.stream.encode():
                        self.container.mux(packet)
            finally:
                self.container.close()
            if not exc and self.count:
                os.replace(self.tmp,self.path)
        finally:
            self.tmp.unlink(missing_ok=True)


class SceneReader:
    """Forward-only nearest-frame reader, including variable frame-rate phone video."""
    def __init__(self,path):
        self.source = av.open(str(path))
        try:
            stream = self.source.streams.video[0]
            self.frames = self.source.decode(stream)
            self.frame = next(self.frames)
            self.origin = self.frame.time or 0.
            self.current = 0.
            self.interval = 1/float(stream.average_rate or 30)
            self.duration = (float(stream.duration*stream.time_base) if stream.duration else
                             (self.source.duration or 0)/av.time_base)
            if self.duration<=0:
                raise ValueError("找不到实拍视频时长")
            self.advance()
        except Exception:
            self.source.close()
            raise

    def advance(self):
        self.following = next(self.frames,None)
        self.upcoming = (float("inf") if self.following is None else
                         self.following.time-self.origin if self.following.time is not None
                         else self.current+self.interval)

    def read(self,sec):
        if sec<0 or sec>=self.duration:
            return None
        while sec>(self.current+self.upcoming)*.5:
            self.frame,self.current = self.following,self.upcoming
            self.advance()
        if abs(sec-self.current)>max(.15,self.interval*1.5):
            return None
        import numpy as np
        frame = self.frame.to_ndarray(format="bgr24")
        rotation = getattr(self.frame,"rotation",0) or 0
        return np.rot90(frame,round(rotation/90)) if rotation else frame

    def close(self):
        self.source.close()
