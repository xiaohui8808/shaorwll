"""Build the optional Windows launcher with the .NET Framework C# compiler."""
import os
from pathlib import Path
import subprocess


def main():
    base = Path(__file__).resolve().parent
    compiler = (Path(os.environ.get("WINDIR", "C:/Windows")) / "Microsoft.NET"
                / "Framework64" / "v4.0.30319" / "csc.exe")
    if not compiler.is_file():
        raise SystemExit("需要 Windows 64 位 .NET Framework 4.x C# 编译器。")
    output = base / "启动光映.exe"
    if output.exists():
        raise SystemExit("目标文件已存在。请先移走旧的启动器，避免覆盖。")
    subprocess.run([
        str(compiler), "/nologo", "/target:winexe", "/codepage:65001",
        "/optimize+", "/reference:System.Windows.Forms.dll",
        "/win32icon:brand.ico", f"/out:{output.name}", "Start.cs",
    ], cwd=base, check=True)
    print(f"已生成 {output.name}。运行还需要同目录的 runtime、models 和 Python 源文件。")


if __name__ == "__main__":
    main()
