"""All image data remains in memory. Only explicit local files and DirectShow are used."""
import ctypes, os, time, threading, queue
from pathlib import Path
import cv2 as cv
import numpy as np
from engine import Studio, crop_aspect
from cv2_enumerate_cameras import enumerate_cameras
os.environ['OPENCV_FFMPEG_CAPTURE_OPTIONS']='protocol_whitelist;file'
PICTURES={'.jpg','.jpeg','.png','.bmp','.webp'}
MOVIES={'.mp4','.avi','.mov','.mkv','.m4v'}

def cameras():
    return [(str(c.name),c.index,str(c.path)) for c in enumerate_cameras(cv.CAP_DSHOW)]

def local_file(name,formats):
    p=Path(name)
    if not p.is_absolute() or p.suffix.lower() not in formats or len(p.drive)!=2:
        raise ValueError('请选择本地磁盘中的文件')
    if ctypes.windll.kernel32.GetDriveTypeW(p.anchor) not in (2,3,6):
        raise ValueError('请使用本地磁盘，不能读取网络共享')
    p=p.resolve(strict=True)
    if len(p.drive)!=2 or ctypes.windll.kernel32.GetDriveTypeW(p.anchor) not in (2,3,6) or not p.is_file():
        raise ValueError('不支持该文件位置')
    return p

def photo(path):
    p=local_file(path,PICTURES)
    if p.stat().st_size>32*1024*1024: raise ValueError('请使用 32 MB 以内的照片')
    img=cv.imdecode(np.fromfile(p,dtype=np.uint8),cv.IMREAD_COLOR)
    if img is None or min(img.shape[:2])<50: raise ValueError('图片过小或无法解码')
    k=1800/max(img.shape[:2])
    if k<1: img=cv.resize(img,None,fx=k,fy=k,interpolation=cv.INTER_AREA)
    return img

class Processor:
    def __init__(self):
        self.messages=queue.SimpleQueue()
        self.imports=queue.SimpleQueue()
        self.engine=None
        self.identity=None
        self.options=(True,1.,.25,0.)
        self.source=None
        self.last=None
        self.closed=threading.Event()
        self.processing=threading.Thread(target=self.process,daemon=True)
        self.processing.start()
    def process(self):
        try:
            self.engine=Studio()
            self.messages.put(('ready',self.engine.gpu))
        except Exception as exc:
            self.messages.put(('failed',type(exc).__name__))
            return
        threading.Thread(target=self.read_photos,daemon=True).start()
        seen=None
        last_source=None
        while not self.closed.is_set():
            stream=self.source
            if stream is not last_source:
                self.engine.prev=None
                last_source=stream
                seen=None
            face=self.identity
            if stream is None or face is None or stream.latest is None or stream.latest is seen:
                self.closed.wait(.004)
                continue
            seen=stream.latest
            t,im=seen
            flip,mix,detail,aspect=self.options
            try:
                im=crop_aspect(im,aspect)
                if flip: im=cv.flip(im,1)
                frame,info=self.engine.render(im,face,mix,detail)
                if self.source is stream and self.identity is face and not stream.stop.is_set():
                    self.last=(stream,face,t,frame,info)
            except Exception:
                self.messages.put(('error',stream,'画面处理异常，请停止后重试'))
                stream.stop.set()
    def read_photos(self):
        while not self.closed.is_set():
            job=self.imports.get()
            if job is None: break
            key,path=job
            try:
                vector,tile=self.engine.encode(photo(path))
                self.messages.put(('photo',key,Path(path).stem,vector,tile))
            except ValueError as exc: self.messages.put(('rejected',key,str(exc)))
            except Exception: self.messages.put(('rejected',key,'图片读取失败，请更换文件'))
            path=job=None
    def choose(self,face):
        self.identity=face
        self.last=None
    def start(self,device,res):
        if self.source: raise RuntimeError('输入已在运行')
        self.last=None
        self.source=Feed(device,res,self.messages)
        self.source.start()
    def halt(self):
        source=self.source
        if source: source.stop.set()
        self.source=None
        self.last=None
        return source
    def close(self):
        self.closed.set()
        self.imports.put(None)
        s=self.halt()
        if s: s.join(.85)
        self.processing.join(.6)

class Feed(threading.Thread):
    def __init__(self,device,res,messages):
        super().__init__(daemon=True)
        self.device=device
        self.res=res
        self.messages=messages
        self.latest=None
        self.stop=threading.Event()
    def run(self):
        cap=None
        try:
            movie=isinstance(self.device,str)
            if movie:
                path=local_file(self.device,MOVIES)
                cap=cv.VideoCapture(str(path),cv.CAP_FFMPEG)
                rate=cap.get(cv.CAP_PROP_FPS)
                period=1/(rate if 1<=rate<=90 else 30)
            else:
                name,index,uid=self.device
                if not any(d==(name,index,uid) for d in cameras()):
                    raise ValueError('摄像头列表已变化，请刷新后重新选择')
                cap=cv.VideoCapture(index,cv.CAP_DSHOW)
                if cap.isOpened():
                    w,h=self.res
                    if w>=1280 and not any(k in name.lower() for k in ('virtual','wecam','虚拟')):
                        cap.set(cv.CAP_PROP_FOURCC,cv.VideoWriter_fourcc(*'MJPG'))
                    cap.set(cv.CAP_PROP_FRAME_WIDTH,w)
                    cap.set(cv.CAP_PROP_FRAME_HEIGHT,h)
                    cap.set(cv.CAP_PROP_FPS,30)
            if not cap.isOpened(): raise ValueError('无法打开视频' if movie else '摄像头无法打开，请检查设备权限或占用')
            due=time.perf_counter()
            failures=0
            while not self.stop.is_set():
                good,im=cap.read()
                if not good or im is None:
                    failures+=1
                    self.latest=None
                    if movie:
                        if failures>1: raise ValueError('此视频无法解码，请换用 MP4')
                        cap.set(cv.CAP_PROP_POS_FRAMES,0)
                        due=time.perf_counter()
                        continue
                    if failures>10: raise ValueError('没有收到画面，请更换摄像头或降低分辨率')
                    self.stop.wait(.06)
                    continue
                failures=0
                if movie:
                    self.stop.wait(max(0,due-time.perf_counter()))
                    due=max(due+period,time.perf_counter())
                if self.stop.is_set(): break
                if max(im.shape[:2])>1920:
                    k=1920/max(im.shape[:2])
                    im=cv.resize(im,None,fx=k,fy=k,interpolation=cv.INTER_AREA)
                self.latest=(time.perf_counter(),im)
        except ValueError as exc: self.messages.put(('error',self,str(exc)))
        except Exception: self.messages.put(('error',self,'输入源异常，请重新选择设备或视频'))
        finally:
            self.latest=None
            if cap is not None: cap.release()
            self.messages.put(('released',self))
