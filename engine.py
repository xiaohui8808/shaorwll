"""Local single-face pipeline. No account, network, camera or file writes."""
from pathlib import Path
import cv2 as cv
import numpy as np
import onnxruntime as ort
ort.disable_telemetry_events()
cv.setNumThreads(2)
cv.ocl.setUseOpenCL(False)
MODELS = Path(__file__).resolve().parent/'models'
BASE = np.float32([[38.2946,51.6963],[73.5318,51.5014],[56.0252,71.7366],
                   [41.5493,92.3655],[70.7299,92.2041]])
SWAP = BASE + np.float32([8,0])

def session(name, gpu=False):
    opt=ort.SessionOptions()
    opt.log_severity_level=3
    opt.intra_op_num_threads=3
    opt.inter_op_num_threads=1
    opt.execution_mode=ort.ExecutionMode.ORT_SEQUENTIAL
    opt.add_session_config_entry('session.intra_op.allow_spinning','0')
    providers=['CPUExecutionProvider']
    if gpu:
        opt.enable_mem_pattern=False
        providers.insert(0,('DmlExecutionProvider',{'device_id':0}))
    return ort.InferenceSession(str(MODELS/(name+'.onnx')),sess_options=opt,providers=providers)

def align(points, template):
    # Least-squares similarity fit. No random samples / perspective changes.
    p=points-points.mean(0)
    t=template-template.mean(0)
    den=max(float((p*p).sum()),1.)
    a=(p*t).sum()/den
    b=(p[:,0]*t[:,1]-p[:,1]*t[:,0]).sum()/den
    A=np.float32([[a,-b],[b,a]])
    return np.column_stack((A,template.mean(0)-A@points.mean(0)))

def unit(x):
    return x/max(float(np.linalg.norm(x)),1e-8)

def crop_aspect(im, aspect):
    if aspect==0: return im
    h,w=im.shape[:2]
    tw=min(w,int(h*aspect))//2*2
    th=min(h,int(w/aspect))//2*2
    x,y=(w-tw)//2,(h-th)//2
    return im[y:y+th,x:x+tw]

class Detector:
    def __init__(self):
        self.net=session('scrfd_2.5g')
        self.grid={}
    def detect(self,im,size=384,cut=.55):
        h,w=im.shape[:2]
        scale=size/max(h,w)
        sw,sh=max(1,round(w*scale)),max(1,round(h*scale))
        x,y=(size-sw)//2,(size-sh)//2
        canvas=np.zeros((size,size,3),np.uint8)
        canvas[y:y+sh,x:x+sw]=cv.resize(im,(sw,sh))
        blob=cv.dnn.blobFromImage(canvas,1/128.,(size,size),(127.5,)*3,swapRB=True)
        pred=self.net.run(None,{'input':blob})
        faces=[]
        for i,s in enumerate((8,16,32)):
            conf=pred[i].ravel()
            ids=np.flatnonzero(conf>=cut)
            if not ids.size: continue
            if (size,s) not in self.grid:
                self.grid[size,s]=np.repeat(np.mgrid[:size//s,:size//s][::-1].reshape(2,-1).T,2,axis=0).astype('f')*s
            centers=self.grid[size,s][ids]-np.float32([x,y])
            rect=pred[i+3].reshape(-1,4)[ids]*s
            landmarks=(pred[i+6].reshape(-1,5,2)[ids]*s+centers[:,None,:])/scale
            for score,c,r,pts in zip(conf[ids],centers,rect,landmarks):
                box=np.r_[c-r[:2],r[:2]+r[2:]]/scale
                if min(box[2:])>=26 and np.linalg.norm(pts[1]-pts[0])>8:
                    faces.append((box,pts,float(score)))
        if not faces: return []
        ix=cv.dnn.NMSBoxes([f[0].tolist() for f in faces],[f[2] for f in faces],cut,.4)
        return sorted([faces[j] for j in np.ravel(ix)],key=lambda f:-np.prod(f[0][2:]))

class Studio:
    def __init__(self,gpu=True):
        self.det=Detector()
        self.encoder=session('arcface_w600k_r50')
        self.proj=np.load(MODELS/'projection.npy',allow_pickle=False)
        self.prev=None
        self.gpu=False
        if gpu and 'DmlExecutionProvider' in ort.get_available_providers():
            try:
                self.net=session('inswapper_128_fp16',True)
                self.gpu=self.net.get_providers()[0]=='DmlExecutionProvider'
                self.net.run(None,{'target':np.zeros((1,3,128,128),'f'),'source':np.ones((1,512),'f')/23})
            except Exception:
                self.gpu=False
        if not self.gpu:
            self.net=session('inswapper_128_fp16')
        self.photo_detector=self.det
        if self.gpu:
            try:
                quick=Detector.__new__(Detector)
                quick.net=session('scrfd_2.5g',True)
                quick.grid={}
                quick.detect(np.zeros((384,384,3),np.uint8))
                self.det=quick
            except Exception:
                pass
        mask=np.zeros((128,128),np.float32)
        cv.fillConvexPoly(mask,np.int32([[20,32],[36,14],[91,14],[108,32],[112,62],[101,94],[83,113],[64,121],[45,113],[27,94],[16,62]]),1.)
        self.mask=cv.GaussianBlur(mask,(23,23),5)
        self.mask[:3]=0
        self.mask[-3:]=0
    def encode(self,im):
        faces=self.photo_detector.detect(im,640,.52)
        if not faces: raise ValueError('没有检测到人脸，请换一张清晰正面照')
        if len(faces)!=1: raise ValueError('照片中有多张脸，请裁剪到单人后再导入')
        mat=align(faces[0][1],BASE)
        img=cv.warpAffine(im,mat,(112,112),borderMode=cv.BORDER_REPLICATE)
        x=cv.dnn.blobFromImage(img,1/127.5,(112,112),(127.5,)*3,swapRB=True)
        vec=self.encoder.run(None,{'input':x})[0].reshape(1,-1)
        return unit(unit(vec)@self.proj),img
    def render(self,im,identity,strength=1.,detail=.2):
        faces=self.det.detect(im)
        if len(faces)!=1:
            self.prev=None
            return None,('请单人入镜' if faces else '等待人脸入镜')
        box,pts,score=faces[0]
        if min(box[2:])<48 or abs(pts[1,0]-pts[0,0])<.15*box[2]:
            self.prev=None
            return None,'请靠近镜头并看向前方'
        if self.prev is not None:
            delta=np.mean(np.linalg.norm(pts-self.prev,axis=1))/box[2]
            smooth=max(0.,.64-9*delta)
            pts=self.prev*smooth+pts*(1.-smooth)
        self.prev=pts
        M=align(pts,SWAP)
        tile=cv.warpAffine(im,M,(128,128),flags=cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)
        x=cv.dnn.blobFromImage(tile,1/255.,(128,128),swapRB=True)
        out=self.net.run(None,{'target':x,'source':identity})[0]
        face=np.ascontiguousarray(out[0].transpose(1,2,0)[:,:,::-1])*255.
        if not np.isfinite(face).all() or face.std()<1:
            return None,'模型输出异常'
        face=np.clip(face,0,255).astype('uint8')
        # Gentle local tone matching and unsharp mask on the generated region only.
        if detail>0:
            face=cv.addWeighted(face,1+detail,cv.GaussianBlur(face,(0,0),1.25),-detail,0)
        delta=cv.subtract(cv.resize(tile,(10,10),interpolation=cv.INTER_AREA),cv.resize(face,(10,10),interpolation=cv.INTER_AREA),dtype=cv.CV_16S)
        delta=cv.resize(cv.GaussianBlur(delta,(5,5),1.),(128,128))
        face=cv.addWeighted(face,1.,delta,.20,0,dtype=cv.CV_8U)
        inv=cv.invertAffineTransform(M)
        bounds=cv.transform(np.float32([[[0,0],[0,128],[128,128],[128,0]]]),inv)[0]
        x0,y0=np.maximum(0,np.floor(bounds.min(0)).astype(int))
        x1,y1=np.minimum(im.shape[1::-1],np.ceil(bounds.max(0)).astype(int))
        if x1<=x0 or y1<=y0: return None,'请回到镜头中心'
        inv[:,2]-=(x0,y0)
        size=(int(x1-x0),int(y1-y0))
        pred=cv.warpAffine(face,inv,size,flags=cv.INTER_CUBIC,borderMode=cv.BORDER_REPLICATE)
        weight=cv.warpAffine(self.mask,inv,size)[:,:,None]*strength
        result=im.copy()
        roi=result[y0:y1,x0:x1]
        roi[:]=np.clip(roi+(pred.astype('f')-roi)*weight+.5,0,255).astype('uint8')
        return result,'实时换脸'
