"""Check local 1.0 weights. Reproduce the projection only from a verified ONNX."""
import argparse
import hashlib
import io
from pathlib import Path


EXPECTED = {
    "scrfd_2.5g.onnx": "2c07342347cef21a619c49dd5664fb8c09570ae9eda5bff3e385c11eafc45ada",
    "arcface_w600k_r50.onnx": "f1f79dc3b0b79a69f94799af1fffebff09fbd78fd96a275fd8f0cbbea23270d1",
    "inswapper_128_fp16.onnx": "c4eccca86ad177586c85c28bf1a64a9d9ed237e283a15818d831f7facfd3f420",
    "projection.npy": "cee626bc81721d71c5d6cb1f76f830b9ae46f595514b0884dd8ae34785576764",
}


def verify(path):
    if not path.is_file():
        raise SystemExit(f"缺少本地文件 {path.name}，请按 README.md 准备模型。")
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != EXPECTED[path.name]:
        raise SystemExit(f"文件校验失败 {path.name}，请核对模型版本。")
    print(f"OK  {path.name}")


def export_projection(model, output):
    try:
        import numpy as np
        import onnx
    except ImportError as ex:
        raise SystemExit("首次生成矩阵时需要安装 numpy 与 onnx==1.17.0。") from ex
    graph = onnx.load(str(model), load_external_data=False).graph
    matrix = onnx.numpy_helper.to_array(graph.initializer[-1]).astype(np.float32)
    if matrix.shape != (512, 512):
        raise SystemExit("模型投影矩阵尺寸异常。")
    buf = io.BytesIO()
    np.save(buf, matrix, allow_pickle=False)
    data = buf.getvalue()
    if hashlib.sha256(data).hexdigest() != EXPECTED["projection.npy"]:
        raise SystemExit("投影矩阵校验失败，未写入文件。")
    with output.open("xb") as stream:
        stream.write(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", type=Path, default=Path(__file__).resolve().parent / "models")
    parser.add_argument("--check-only", action="store_true", help="只检查文件，不生成矩阵")
    args = parser.parse_args()
    folder = args.models
    for name in EXPECTED:
        if name.endswith(".onnx"):
            verify(folder / name)
    projection = folder / "projection.npy"
    if not projection.exists() and not args.check_only:
        export_projection(folder / "inswapper_128_fp16.onnx", projection)
    verify(projection)


if __name__ == "__main__":
    main()
