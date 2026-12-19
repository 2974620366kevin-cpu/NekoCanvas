using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;

[assembly: System.Reflection.AssemblyVersion("1.6.0.0")]
[assembly: System.Reflection.AssemblyProduct("NekoCanvas")]
[assembly: System.Reflection.AssemblyTitle("NekoCanvas")]
static class NekoCanvas {
    [STAThread]
    static int Main(string[] args) {
        string root = AppDomain.CurrentDomain.BaseDirectory;
        string start = Path.Combine(root, "Start-NekoCanvas.ps1");
        if (args.Length == 1 && args[0] == "--check")
            return File.Exists(start) && File.Exists(Path.Combine(root, "anima_prompt.py")) ? 0 : 1;
        try {
            if (!File.Exists(start)) throw new FileNotFoundException("Extract the complete ZIP before starting.", start);
            string shell = Path.Combine(Environment.SystemDirectory, @"WindowsPowerShell\v1.0\powershell.exe");
            var cmd = new ProcessStartInfo(shell, "-NoProfile -STA -ExecutionPolicy RemoteSigned -File \"" + start + "\"" +
                (args.Length == 1 && args[0] == "--setup" ? " --setup" : ""));
            cmd.WorkingDirectory = root;
            cmd.UseShellExecute = false;
            cmd.CreateNoWindow = File.Exists(Path.Combine(root, "local.json")) && args.Length == 0;
            using (var task = Process.Start(cmd)) {
                task.WaitForExit();
                if (task.ExitCode != 0) throw new Exception("Startup failed. Run Start-NekoCanvas.bat for details.");
            }
            return 0;
        } catch(Exception e) {
            MessageBox.Show(e.Message, "NekoCanvas", MessageBoxButtons.OK, MessageBoxIcon.Warning);
            return 1;
        }
    }
}
