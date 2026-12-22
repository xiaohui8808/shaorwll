# 光映 1.0 · Windows 本地实时换脸

从本地照片选择人物，处理单人摄像头画面或本地视频。模型和依赖准备好后，运行时无需联网、登录或积分。

1.0 版替换面部五官，保留输入画面中的头发、头部轮廓、衣服和背景。转头或遮挡可能影响效果。未检测到人脸或检测到多张脸时，输出会变黑。检测可能误判，请勿依赖此功能保护身份。

## 从源码运行

在 Windows 64 位系统上准备 Python 3.12 x64。从包含 `studio.py` 的目录打开 PowerShell。首次安装依赖时，pip 默认从网络获取软件包。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 准备模型

如已有获授权的光映 1.0 安装目录，可将其中的 `models` 文件夹复制到 `studio.py` 所在目录。文件布局如下。

```text
models/
  scrfd_2.5g.onnx
  arcface_w600k_r50.onnx
  inswapper_128_fp16.onnx
  projection.npy
```

四个文件齐全时，执行以下命令核对 SHA-256。

```powershell
.\.venv\Scripts\python.exe prepare_models.py --check-only
```

如果只有三个 ONNX 文件，使用以下命令生成缺少的 `projection.npy`。脚本先校验三个权重，再从换脸模型中提取矩阵，不会覆盖已有文件。仅生成矩阵时需要安装 `onnx`。

```powershell
.\.venv\Scripts\python.exe -m pip install onnx==1.17.0
.\.venv\Scripts\python.exe prepare_models.py
```

模型需要另行取得并遵守相应授权。版本、来源和校验值见[组件与许可](./组件与许可.txt)。校验失败时请核对文件名和版本。

### 启动与使用

```powershell
.\.venv\Scripts\python.exe studio.py
```

1. 导入本人或已获授权的单人照片，点击缩略图或按数字键 1–9 切换人物。
2. 选择摄像头或 WeCam，再点「启动摄像头」。也可选择「视频试播」进行离线预览。
3. 点击「打开直播输出」，在 OBS 或抖音直播伴侣中采集「光映 · 直播输出」窗口。音频由直播软件单独管理。
4. 点击「停止输入」或按空格清空输出。更多操作见[使用说明](./使用说明.txt)。

运行 `.\.venv\Scripts\python.exe studio.py --self-test` 可检查界面、模型初始化和输出窗口。自检不启动摄像头，完成后自动退出，退出码 0 表示通过。

## 可选的 Windows 启动器

直接运行 `studio.py` 可跳过本节。要重建原版启动器，需要 64 位 .NET Framework 4.x 自带的 C# 编译器，以及原版中完整的 `runtime` 目录。

```powershell
.\.venv\Scripts\python.exe build_launcher.py
```

脚本使用 `Start.cs` 和 `brand.ico` 在当前源码目录生成 `启动光映.exe`。启动器固定调用同目录下的 `runtime\pythonw.exe`。请保留原版运行库的 `python312._pth`、依赖库、`models` 和四个应用源码文件。虚拟环境 `.venv` 仅用于上面的源码运行方式和构建命令。

## 文件与使用范围

- `studio.py`、`visuals.py` 负责界面、预览和输出窗口。`stream.py` 负责输入与处理线程，`engine.py` 负责模型推理和图像融合。
- 源码包不含模型权重、嵌入式运行库、编译产物或个人素材。[使用说明](./使用说明.txt)与[组件与许可](./组件与许可.txt)保留了原版安装目录的说明。
- 请仅使用已获授权的肖像和视频，展示时清楚标明 AI 合成。原版所用的 [InsightFace 预训练模型](https://github.com/deepinsight/insightface#license)限非商业研究。商业用途需另行向权利人取得许可。
