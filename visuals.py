from PySide6.QtCore import Qt, QRectF, QRect, QSize, QPointF
from PySide6.QtGui import QPainter,QColor,QPen,QFont,QImage,QPixmap,QIcon,QLinearGradient,QRadialGradient
from PySide6.QtWidgets import QWidget,QPushButton,QLabel,QFrame
INK='#eaf2f6'
MINT='#66e4c2'
GREY='#93a3b5'
STYLE='''
QWidget {color:#eaf2f6; font-family:"Microsoft YaHei UI"; font-size:13px;}
QMainWindow,QWidget#root {background:#0d121a;}
QFrame#card {background:#151d28; border:1px solid #263341; border-radius:16px;}
QFrame#line {background:#293444; border:none;}
QLabel {background:transparent; border:none;}
QLabel#logo {font-size:23px; font-weight:700; letter-spacing:2px;}
QLabel#head {font-size:16px; font-weight:600;}
QLabel#minor {color:#92a4b8; font-size:12px;}
QLabel#tiny {color:#91a5bc; font-size:11px; font-weight:600; letter-spacing:1px;}
QLabel#badge {color:#82e6ce;background:#17352f;border-radius:12px;font-size:12px;padding:4px 12px;}
QLabel#fps {color:#9baec3;font-family:"Consolas";font-size:13px;}
QPushButton,QComboBox {background:#202c3a; border:1px solid #344458; border-radius:8px;
 font-weight:500; padding:0 10px; min-height:32px;}
QPushButton:hover,QComboBox:hover {background:#29394c; border-color:#54718e;}
QPushButton:pressed {background:#1b2634;}
QPushButton:checked {color:#8cedd4; border-color:#3c9d8a; background:#183834;}
QPushButton:disabled,QComboBox:disabled {color:#718298; background:#1a2431;border-color:#283544;}
QPushButton#main {background:#62e3c1;border:0;color:#072c26;font-weight:700;font-size:14px;padding:0 17px;}
QPushButton#main:hover {background:#8af0d5;}
QPushButton#main:disabled {background:#21463f;color:#81afaa;}
QPushButton#end {background:#643543;color:#ffccd2;border-color:#a85667;font-weight:600;}
QPushButton#quiet {background:transparent;color:#a9bccf;border:0;padding:0 4px;}
QPushButton#quiet:hover {color:#70e3c6;}
QPushButton#quiet:disabled {color:#59697b;}
QComboBox {padding-right:20px;}
QComboBox::drop-down {border:none;width:23px;}
QComboBox QAbstractItemView {padding:5px;background:#212d3e; selection-background-color:#24574f;border:1px solid #395065;outline:none;}
QSlider::groove:horizontal {height:5px;background:#304154;border-radius:2px;}
QSlider::sub-page:horizontal {background:#5edab8;border-radius:2px;}
QSlider::handle:horizontal {width:14px;margin:-5px 0px;background:#9cf9e1;border-radius:7px;}
QScrollArea,QWidget#deck {border:0;background:transparent;}
QScrollBar:vertical {background:transparent;width:6px;margin:0;}
QScrollBar::handle:vertical {background:#3c5168;border-radius:3px;min-height:30px;}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0px;}
QToolTip {background:#1e2e3c;color:white;padding:6px;border:1px solid #3c5168;}
'''
def image_of(arr):
    h,w=arr.shape[:2]
    return QImage(arr.data,w,h,arr.strides[0],QImage.Format_BGR888).copy()

def brand():
    pix=QPixmap(96,96)
    pix.fill(Qt.transparent)
    p=QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    g=QLinearGradient(0,0,96,96)
    g.setColorAt(0,QColor('#9bffdf'))
    g.setColorAt(1,QColor('#28b7ac'))
    p.setPen(Qt.NoPen)
    p.setBrush(g)
    p.drawRoundedRect(QRectF(2,2,92,92),25,25)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor('#102735'),6.5,Qt.SolidLine,Qt.RoundCap))
    p.drawArc(QRectF(21,21,54,54),35*16,252*16)
    p.drawEllipse(QPointF(48,48),11,11)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor('#102735'))
    p.drawEllipse(QPointF(73,64),5.5,5.5)
    p.end()
    return pix

def label(text='',kind=''):
    x=QLabel(text)
    x.setTextFormat(Qt.PlainText)
    x.setObjectName(kind)
    return x

def button(text,callback,kind=''):
    b=QPushButton(text)
    b.setCursor(Qt.PointingHandCursor)
    b.setObjectName(kind)
    b.clicked.connect(callback)
    return b

def panel():
    f=QFrame()
    f.setObjectName('card')
    return f

def rule():
    f=QFrame()
    f.setObjectName('line')
    f.setFixedHeight(1)
    return f

def caption(p,text,rect,size,color,heavy=False):
    f=QFont('Microsoft YaHei UI')
    f.setPixelSize(size)
    f.setWeight(QFont.DemiBold if heavy else QFont.Normal)
    p.setFont(f)
    p.setPen(QColor(color))
    p.drawText(rect,int(Qt.AlignCenter),text)

class FaceTile(QPushButton):
    def __init__(self,key,name,img):
        super().__init__()
        self.key=key
        self.name=name
        self.number=0
        self.setIcon(QIcon(QPixmap.fromImage(img)))
        self.setIconSize(QSize(80,80))
        self.setToolTip(name)
        self.setStyleSheet('QPushButton {min-width:95px;min-height:119px;max-width:95px;max-height:119px;padding:0;border:none;}')
        self.setFixedSize(95,119)
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHints(QPainter.Antialiasing|QPainter.SmoothPixmapTransform)
        active=self.isChecked()
        p.setBrush(QColor('#1e3939' if active else '#1e2937'))
        p.setPen(QPen(QColor(MINT if active else '#486477' if self.underMouse() else '#29384a'),2 if active else 1))
        p.drawRoundedRect(QRectF(1,1,93,117),10,10)
        self.icon().paint(p,QRect(7,6,81,81))
        if self.number<=9:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(MINT if active else '#c80b1420'))
            p.drawRoundedRect(QRectF(9,9,19,19),5,5)
            caption(p,str(self.number),QRect(9,9,19,18),11,'#10212c' if active else INK,True)
        text=p.fontMetrics().elidedText(self.name,Qt.ElideRight,78)
        caption(p,text,QRect(4,89,87,27),12,MINT if active else INK,active)
        p.end()

class Monitor(QWidget):
    def __init__(self,clean=False):
        super().__init__()
        self.clean=clean
        self.img=None
        self.message=''
        self.sub=''
        self.setAttribute(Qt.WA_OpaquePaintEvent)
        self.setMinimumSize(200,160)
    def showimage(self,img,message='',sub=''):
        self.img=img
        self.message=message
        self.sub=sub
        self.update()
    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHints(QPainter.Antialiasing|QPainter.SmoothPixmapTransform)
        w,h=self.width(),self.height()
        p.fillRect(self.rect(),QColor('black' if self.clean else '#101823'))
        if self.img is not None:
            target=self.img.size().scaled(self.size(),Qt.KeepAspectRatio)
            rect=QRect(0,0,target.width(),target.height())
            rect.moveCenter(self.rect().center())
            p.drawImage(rect,self.img)
        elif not self.clean:
            cx,cy=w/2,h/2-32
            grad=QRadialGradient(QPointF(cx,cy),max(250,w*.66))
            grad.setColorAt(0,QColor('#192f39'))
            grad.setColorAt(1,QColor('#0a101a'))
            p.fillRect(self.rect(),grad)
            p.setPen(QColor('#243849'))
            for y in range(13,h,24):
                for x in range(13,w,24): p.drawPoint(x,y)
            p.setPen(QPen(QColor('#53777c'),2))
            for sx,sy in ((1,1),(-1,1),(-1,-1),(1,-1)):
                a=QPointF(cx+sx*34,cy+sy*32)
                p.drawLine(a,a-QPointF(sx*12,0))
                p.drawLine(a,a-QPointF(0,sy*12))
            p.setPen(QPen(QColor(MINT),2))
            p.drawEllipse(QPointF(cx,cy-8),10,10)
            p.drawArc(QRectF(cx-19,cy+9,38,23),0,180*16)
            caption(p,self.message,QRect(0,int(cy+45),w,28),17,INK,True)
            caption(p,self.sub,QRect(0,int(cy+78),w,23),12,'#9eb6c6')
        p.end()

class Output(Monitor):
    def __init__(self,stop,closed):
        super().__init__(True)
        self.stop=stop
        self.closed=closed
        self.setWindowTitle('光映 · 直播输出')
        self.resize(960,540)
    def mouseDoubleClickEvent(self,event):
        if self.isFullScreen(): self.showNormal()
        else: self.showFullScreen()
    def keyPressEvent(self,event):
        if event.key()==Qt.Key_Escape:
            if self.isFullScreen(): self.showNormal()
            else: self.close()
        if event.key()==Qt.Key_Space: self.stop()
    def closeEvent(self,event):
        self.closed()
        super().closeEvent(event)
