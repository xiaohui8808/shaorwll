import sys,os,time,queue
from pathlib import Path
from PySide6.QtCore import QTimer
from PySide6.QtGui import QShortcut,QKeySequence
from PySide6.QtWidgets import (QApplication,QMainWindow,QVBoxLayout,QHBoxLayout,QGridLayout,
    QScrollArea,QComboBox,QFileDialog,QSizePolicy,QSlider,QMessageBox)
from visuals import *
import stream

def column(widget,margin=16,spacing=12):
    l=QVBoxLayout(widget)
    l.setContentsMargins(margin,margin,margin,margin)
    l.setSpacing(spacing)
    return l

def row(layout,*items,gap=10):
    l=QHBoxLayout()
    l.setSpacing(gap)
    for item in items:
        if item is None: l.addStretch(1)
        elif isinstance(item,tuple): l.addWidget(*item)
        else: l.addWidget(item)
    layout.addLayout(l)
    return l

class Selector(QComboBox):
    def paintEvent(self,event):
        super().paintEvent(event)
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor('#8fa4b7'),1.6,Qt.SolidLine,Qt.RoundCap))
        x,y=self.width()-14,self.height()/2
        p.drawLine(QPointF(x-3,y-1),QPointF(x,y+2))
        p.drawLine(QPointF(x,y+2),QPointF(x+3,y-1))
        p.end()

def combo(entries):
    c=Selector()
    for text,data in entries: c.addItem(text,data)
    c.setCursor(Qt.PointingHandCursor)
    return c

class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('光映  |  本地实时换脸')
        self.setAcceptDrops(True)
        self.setMinimumSize(960,610)
        area=QApplication.primaryScreen().availableGeometry()
        self.resize(min(1216,area.width()-42),min(808,area.height()-60))
        self.pipeline=stream.Processor()
        self.ready=False
        self.faces={}
        self.pending=set()
        self.generation=0
        self.autopick=None
        self.chosen=None
        self.warning=False
        self.stopping=None
        self.movie=None
        self.prev_packet=None
        self.reset_stats()
        self.clean=Output(self.stop,self.output_closed)
        root=QWidget()
        root.setObjectName('root')
        self.setCentralWidget(root)
        outer=column(root,19,13)
        outer.setContentsMargins(20,15,20,13)
        symbol=label()
        symbol.setPixmap(brand().scaled(38,38,Qt.KeepAspectRatio,Qt.SmoothTransformation))
        self.engine_label=label('正在加载模型…','minor')
        self.output_btn=button('打开直播输出',self.toggle_output)
        self.help_btn=button('使用说明',self.help,'quiet')
        row(outer,symbol,label('光映','logo'),label('本地实时换脸','minor'),None,self.engine_label,
            label('●  离线运行','badge'),self.help_btn,self.output_btn,gap=15)
        middle=QHBoxLayout()
        middle.setSpacing(14)
        outer.addLayout(middle,1)
        left=QVBoxLayout()
        left.setSpacing(13)
        middle.addLayout(left,1)
        preview=panel()
        left.addWidget(preview,1)
        p=column(preview,15,10)
        self.live=label('待机','minor')
        self.fps=label('— FPS','fps')
        self.mirror=button('镜像',self.options)
        self.mirror.setCheckable(True)
        self.mirror.setChecked(False)
        self.aspect=combo([('原始比例',0.),('横屏  16:9',16/9),('竖屏  9:16',9/16),('方形  1:1',1.)])
        self.aspect.currentIndexChanged.connect(self.options)
        row(p,label('画面预览','head'),self.live,None,self.fps,self.aspect,self.mirror)
        self.monitor=Monitor()
        p.addWidget(self.monitor,1)
        self.which=label('还未选择人物','minor')
        self.which.setMinimumWidth(60)
        self.which.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        self.notice=label('','minor')
        row(p,(self.which,1),self.notice)
        controls=panel()
        left.addWidget(controls)
        c=column(controls,15,12)
        self.camera=combo([])
        self.camera.setMinimumWidth(96)
        self.camera.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed)
        self.camera.currentIndexChanged.connect(self.update_controls)
        self.reload_btn=button('刷新',self.refresh,'quiet')
        self.film_btn=button('视频试播',self.pick_movie)
        self.res=combo([('720p',(1280,720)),('1080p',(1920,1080)),('480p',(640,480))])
        self.start_btn=button('启动摄像头',self.toggle,'main')
        self.start_btn.setMinimumHeight(39)
        row(c,label('输入源','minor'),(self.camera,1),self.reload_btn,self.res,self.film_btn,self.start_btn,gap=9)
        c.addWidget(rule())
        self.mix=QSlider(Qt.Horizontal)
        self.detail=QSlider(Qt.Horizontal)
        self.mix.setRange(60,100)
        self.mix.setValue(100)
        self.detail.setRange(0,100)
        self.detail.setValue(25)
        self.mxval=label('100%','fps')
        self.dtval=label('25%','fps')
        for x in (self.mxval,self.dtval): x.setFixedWidth(38)
        self.mix.valueChanged.connect(self.options)
        self.detail.valueChanged.connect(self.options)
        row(c,label('融合强度'),(self.mix,1),self.mxval,label('面部锐化'),(self.detail,1),self.dtval,button('还原',self.reset_controls,'quiet'),gap=11)
        library=panel()
        library.setFixedWidth(345)
        middle.addWidget(library)
        r=column(library,16,11)
        self.count=label('0 张','minor')
        self.add_btn=button('＋ 导入照片',self.pick_faces,'main')
        row(r,label('人物素材','head'),self.count,None,self.add_btn)
        r.addWidget(label('点击照片切换人物，也可用数字键 1–9','minor'))
        self.deck=QWidget()
        self.deck.setObjectName('deck')
        self.grid=QGridLayout(self.deck)
        self.grid.setAlignment(Qt.AlignTop|Qt.AlignLeft)
        self.grid.setContentsMargins(0,0,0,0)
        self.grid.setHorizontalSpacing(8)
        self.grid.setVerticalSpacing(8)
        self.scroll=QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setWidget(self.deck)
        self.scroll.setMinimumWidth(308)
        r.addWidget(self.scroll,1)
        self.empty=button('＋\n\n拖入照片或点击导入\n\nJPG   /   PNG   /   WEBP',self.pick_faces)
        self.empty.setStyleSheet('QPushButton{border:1px dashed #3a5565;background:#101a25;color:#9cb7ca;border-radius:12px;padding:20px;}QPushButton:hover{border-color:#66e4c2;color:#66e4c2;}')
        self.empty.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Expanding)
        r.addWidget(self.empty,1)
        self.msg=label('请选择本人或已获授权的单人正面照','minor')
        self.msg.setWordWrap(True)
        self.msg.setFixedHeight(38)
        r.addWidget(self.msg)
        r.addWidget(rule())
        self.remove_btn=button('移除选中',self.remove)
        self.clear_btn=button('清空列表',self.clear,'quiet')
        row(r,self.remove_btn,None,self.clear_btn)
        row(outer,label('仅在本机处理   /   不录制   /   不采集麦克风','minor'),None,
            label('素材仅在本次运行中有效     ·     空格停止输入','minor'))
        self.keys=[]
        for idx in range(9):
            sc=QShortcut(QKeySequence(str(idx+1)),self)
            sc.setContext(Qt.ApplicationShortcut)
            sc.activated.connect(lambda i=idx:self.shortcut(i))
            self.keys.append(sc)
        sc=QShortcut(QKeySequence('Space'),self)
        sc.activated.connect(self.stop)
        self.keys.append(sc)
        self.refresh()
        self.options()
        self.update_controls()
        self.timer=QTimer(self)
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.timeout.connect(self.tick)
        self.timer.start(12)

    def refresh(self):
        last=self.camera.currentData()
        self.camera.clear()
        try:
            devices=stream.cameras()
        except Exception:
            devices=[]
        for dev in devices:
            self.camera.addItem(dev[0],dev)
            if dev==last: self.camera.setCurrentIndex(self.camera.count()-1)
        if self.movie:
            self.camera.addItem('视频 · '+Path(self.movie).name,self.movie)
            self.camera.setCurrentIndex(self.camera.count()-1)
        if not self.camera.count(): self.camera.addItem('未找到摄像头',None)
        self.update_controls()

    def help(self):
        QMessageBox.information(self,'光映  ·  使用说明',
            '1    导入已获授权的单人正面照。点击缩略图或数字键 1–9 切换。\n\n'
            '2    选择 WeCam 或实体摄像头，点击启动。也可选本地视频循环试播。\n\n'
            '3    打开直播输出。在 OBS 或直播伴侣添加窗口采集，选择「光映 · 直播输出」。双击输出窗口切换全屏。请勿最小化输出窗口。\n\n'
            '4    空格停止输入。关闭输出窗口只关预览，结束使用请停止或退出主程序。\n\n'
            '请仅用获授权的素材并披露合成效果。随附模型限非商业研究，商业使用需另行取得授权。')

    def pick_movie(self):
        path,_=QFileDialog.getOpenFileName(self,'选择本地视频（无声循环）','','视频 (*.mp4 *.avi *.mov *.mkv *.m4v)',options=QFileDialog.DontUseNativeDialog)
        if path:
            self.movie=path
            self.refresh()
            if self.chosen is not None and self.ready and not self.stopping: self.toggle()

    def pick_faces(self):
        paths,_=QFileDialog.getOpenFileNames(self,'选择单人照，可多选','','人物图片 (*.jpg *.jpeg *.png *.bmp *.webp)',options=QFileDialog.DontUseNativeDialog)
        self.import_files(paths)
    def dragEnterEvent(self,event):
        if event.mimeData().hasUrls(): event.acceptProposedAction()
    def dropEvent(self,event):
        self.import_files([u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()])
        event.acceptProposedAction()

    def import_files(self,paths):
        if not paths: return
        paths=[p for p in paths if Path(p).suffix.lower() in stream.PICTURES]
        if not paths: return self.say('请拖入 JPG、PNG、BMP 或 WEBP 图片',True)
        limit=max(0,60-len(self.faces)-len(self.pending))
        if limit==0: return self.say('已达到 60 张上限，请先移除部分素材',True)
        self.generation+=1
        gen=self.generation
        self.autopick=gen
        self.say('正在分析照片…' if len(paths)<=limit else '最多导入 60 张，已跳过超出部分')
        for i,path in enumerate(paths[:limit]):
            key=(gen,i)
            self.pending.add(key)
            self.pipeline.imports.put((key,path))
        self.update_controls()

    def arrived(self,key,name,vector,tile):
        item=FaceTile(key,name,image_of(tile))
        item.clicked.connect(lambda checked=False,k=key:self.choose(k))
        self.faces[key]=(item,vector)
        self.reflow()
        if self.chosen is None or key[0]==self.autopick:
            self.choose(key)
        if not self.pending and not self.warning: self.say('已就绪，点击不同照片即可切换')
    def say(self,m,warning=False):
        self.warning=warning
        self.msg.setText(m)
        self.msg.setStyleSheet('color:#ffc78b;' if warning else 'color:#99b4c6;')
    def reflow(self):
        for i,(btn,vec) in enumerate(self.faces.values()):
            btn.number=i+1
            self.grid.addWidget(btn,i//3,i%3)
            btn.update()
        self.update_controls()
    def choose(self,key):
        if key not in self.faces:return
        self.autopick=None
        self.chosen=key
        for k,(b,v) in self.faces.items(): b.setChecked(k==key)
        item,vec=self.faces[key]
        if self.pipeline.identity is not vec and self.pipeline.source:
            self.prev_packet=None
        self.pipeline.choose(vec)
        self.scroll.ensureWidgetVisible(item)
        self.which.setText('当前人物    '+self.which.fontMetrics().elidedText(item.name,Qt.ElideRight,200))
        self.update_controls()
    def shortcut(self,index):
        if index<len(self.faces): self.choose(list(self.faces)[index])
    def remove(self):
        if self.chosen not in self.faces: return
        item,_=self.faces.pop(self.chosen)
        self.grid.removeWidget(item)
        item.hide()
        item.deleteLater()
        if self.faces:
            self.choose(next(iter(self.faces)))
        else:
            self.chosen=None
            self.pipeline.choose(None)
            self.stop()
        self.reflow()
    def clear(self):
        self.stop()
        self.pending.clear()
        self.autopick=None
        while True:
            try: self.pipeline.imports.get_nowait()
            except queue.Empty: break
        for btn,vec in self.faces.values():
            self.grid.removeWidget(btn)
            btn.hide()
            btn.deleteLater()
        self.faces.clear()
        self.chosen=None
        self.pipeline.choose(None)
        self.say('已清空本次素材，原图未改动')
        self.update_controls()

    def options(self,*_):
        self.pipeline.options=(self.mirror.isChecked(),self.mix.value()/100,self.detail.value()/100,self.aspect.currentData())
        self.mxval.setText(str(self.mix.value())+'%')
        self.dtval.setText(str(self.detail.value())+'%')
        if self.clean.isVisible() and self.sender() is self.aspect: self.fit_output()
    def reset_controls(self):
        self.mix.setValue(100)
        self.detail.setValue(25)
        self.mirror.setChecked(False)
        self.aspect.setCurrentIndex(0)
    def fit_output(self):
        if self.clean.isFullScreen() or self.clean.isMaximized(): return
        a=self.aspect.currentData()
        if not a:
            img=self.monitor.img
            a=img.width()/img.height() if img is not None else self.res.currentData()[0]/self.res.currentData()[1]
        area=self.clean.screen().availableGeometry()
        h=min(round(area.height()*.78),round(area.width()*.8/a),round(1280/a),960)
        self.clean.resize(round(h*a),h)
        if not area.contains(self.clean.frameGeometry()): self.clean.move(area.center()-self.clean.rect().center())
    def toggle_output(self):
        if self.clean.isVisible():
            self.clean.close()
        else:
            self.fit_output()
            self.clean.show()
            self.output_btn.setText('关闭输出窗口')
            self.notice.setText('输出窗口已打开')
    def output_closed(self):
        self.output_btn.setText('打开直播输出')
        self.notice.setText('输出窗口已关闭')
    def idle(self,title,sub=''):
        self.monitor.showimage(None,title,sub)
        self.clean.showimage(None)
    def update_controls(self,*_):
        running=self.pipeline.source is not None
        busy=self.stopping is not None
        movie=isinstance(self.camera.currentData(),str)
        valid=self.camera.currentData() is not None
        n=len(self.faces)
        self.count.setText(f'{n} 张'+(f'  ·  {len(self.pending)} 待处理' if self.pending else ''))
        self.remove_btn.setEnabled(self.chosen is not None)
        self.clear_btn.setEnabled(bool(n or self.pending))
        self.empty.setVisible(not n)
        self.scroll.setVisible(bool(n))
        for c in (self.camera,self.film_btn,self.reload_btn): c.setEnabled(not running and not busy)
        self.res.setEnabled(not running and not movie and not busy)
        self.start_btn.setEnabled(running or bool(n and self.ready and valid and not busy))
        self.start_btn.setText('停止输入' if running else '停止中…' if busy else '播放视频' if movie else '启动摄像头')
        self.start_btn.setObjectName('end' if running else 'main')
        self.start_btn.style().unpolish(self.start_btn)
        self.start_btn.style().polish(self.start_btn)
        if not running:
            self.live.setText('待机')
            self.live.setStyleSheet('color:#91a4b9')
            self.reset_stats()
            self.fps.setText('— FPS')
            if not self.ready:
                self.idle('正在加载本地模型','首次使用可能需要几秒钟')
            elif not n:
                self.which.setText('还未选择人物')
                self.idle('导入一张人物照片','拖入单人正面照，或点击右侧「导入照片」')
            elif not valid:
                self.idle('没有可用的摄像头','连接设备后刷新，或点击「视频试播」')
            else:
                self.idle('人物已就绪','点击「播放视频」试播' if movie else '选好输入源后，点击「启动摄像头」')
    def reset_stats(self):
        self.prev_packet=None
        self.frames=0
        self.clock=time.perf_counter()
        self.fresh=self.clock
        self.first=True
    def toggle(self):
        if self.pipeline.source: return self.stop()
        if not self.ready or self.chosen is None or self.stopping: return
        dev=self.camera.currentData()
        if dev is None: return
        self.reset_stats()
        self.pipeline.start(dev,self.res.currentData())
        self.idle('正在连接输入源','请保持单人入镜')
        self.live.setText('正在连接')
        self.update_controls()
    def stop(self):
        active=self.pipeline.halt()
        if active and active.is_alive(): self.stopping=active
        self.reset_stats()
        self.idle('已停止')
        self.update_controls()
    def tick(self):
        now=time.perf_counter()
        while not self.pipeline.messages.empty():
            k,*args=self.pipeline.messages.get_nowait()
            if k=='ready':
                self.ready=True
                self.engine_label.setText('GPU  ·  DirectML' if args[0] else 'CPU  ·  兼容模式')
                self.update_controls()
            if k=='failed':
                self.engine_label.setText('加载失败')
                self.idle('模型无法加载','请确认 models 与 runtime 文件夹完整')
                self.say('请重新启动。错误类型 '+args[0],True)
            if k=='error' and args[0] is self.pipeline.source:
                self.stop()
                self.say(args[1],True)
            if k=='released':
                if args[0] is self.pipeline.source: self.stop()
                if args[0] is self.stopping:
                    self.stopping=None
                    self.update_controls()
            if k in ('photo','rejected') and args[0] in self.pending:
                self.pending.remove(args[0])
                if k=='photo': self.arrived(*args)
                else:
                    self.say(args[1],True)
                    self.update_controls()
        src=self.pipeline.source
        if src is None: return
        packet=self.pipeline.last
        if packet is not None and packet is not self.prev_packet and packet[0] is src and packet[1] is self.pipeline.identity:
            self.prev_packet=packet
            _,_,stamp,frame,note=packet
            self.fresh=now
            self.live.setText(note)
            if frame is None:
                self.idle(note,'未检测到单张清晰人脸，直播输出已遮黑')
                self.live.setStyleSheet('color:#ffc78b')
            else:
                self.live.setStyleSheet('color:#69e7be')
                img=image_of(frame)
                self.monitor.showimage(img)
                self.clean.showimage(img)
                if self.first and self.clean.isVisible(): self.fit_output()
                self.first=False
                self.frames+=1
        if now-self.fresh>1.25:
            self.idle('等待画面','若长时间无响应，请停止输入并检查设备')
            self.live.setText('等待输入')
        if now-self.clock>=1:
            size=''
            if self.monitor.img is not None:
                size=f'{self.monitor.img.width()} × {self.monitor.img.height()}    '
            self.fps.setText(f'{size}{self.frames/(now-self.clock):.0f} FPS')
            self.frames=0
            self.clock=now
    def closeEvent(self,event):
        self.timer.stop()
        self.clean.showimage(None)
        self.clean.close()
        self.pipeline.close()
        event.accept()

def make_app():
    app=QApplication(sys.argv[:1])
    app.setApplicationName('光映')
    app.setOrganizationName('GuangYingLocal')
    app.setStyle('Fusion')
    app.setStyleSheet(STYLE)
    app.setWindowIcon(QIcon(brand()))
    return app

if __name__=='__main__':
    app=make_app()
    window=Window()
    window.show()
    if sys.argv[1:]==['--self-test']:
        # Offline smoke test of the exact GUI executable. No capture, files or network.
        def verify():
            if window.ready:
                assert window.pipeline.source is None
                window.toggle_output()
                assert window.clean.img is None
                window.close()
                app.exit(0)
            else:
                QTimer.singleShot(100,verify)
        QTimer.singleShot(100,verify)
        QTimer.singleShot(45000,lambda:app.exit(3))
    sys.exit(app.exec())
