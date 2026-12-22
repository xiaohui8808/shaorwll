using System;
using System.IO;
using System.Diagnostics;
using System.Windows.Forms;
using System.Reflection;
[assembly:AssemblyTitle("光映 · 本地实时换脸")]
[assembly:AssemblyProduct("光映")]
[assembly:AssemblyVersion("1.0.0.0")]
class Start {
    [STAThread]
    static int Main(string[] args) {
        bool check=args.Length==1 && args[0]=="--self-test";
        try {
            string dir=AppDomain.CurrentDomain.BaseDirectory;
            string python=Path.Combine(dir, "runtime", "pythonw.exe");
            string main=Path.Combine(dir,"studio.py");
            if(!File.Exists(python) || !File.Exists(main) || !Directory.Exists(Path.Combine(dir,"models")))
                throw new Exception("请把启动程序、模型和运行库保存在同一文件夹内。");
            ProcessStartInfo info=new ProcessStartInfo();
            info.UseShellExecute=false;
            info.CreateNoWindow=true;
            info.WorkingDirectory=dir;
            info.FileName=python;
            info.Arguments="-I -B \""+main+"\""+(check?" --self-test":"");
            info.EnvironmentVariables["QT_QPA_PLATFORM"]=check?"offscreen":"windows";
            info.EnvironmentVariables.Remove("QT_PLUGIN_PATH");
            info.EnvironmentVariables.Remove("QT_QPA_PLATFORM_PLUGIN_PATH");
            info.EnvironmentVariables.Remove("QML2_IMPORT_PATH");
            info.EnvironmentVariables.Remove("PYTHONHOME");
            info.EnvironmentVariables.Remove("PYTHONPATH");
            using(Process proc=Process.Start(info)){
                proc.WaitForExit();
                if(proc.ExitCode!=0 && !check)
                    MessageBox.Show("程序意外退出。请检查 runtime 和 models 是否完整，并确认显卡驱动正常。\n退出代码 "+proc.ExitCode,"光映",MessageBoxButtons.OK,MessageBoxIcon.Warning);
                return proc.ExitCode;
            }
        } catch(Exception e) {
            if(!check) MessageBox.Show(e.Message,"光映启动失败",MessageBoxButtons.OK,MessageBoxIcon.Error);
            return 2;
        }
    }
}