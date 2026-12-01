// LAUNCHER -- what "RCS Calculator.exe" at the root of the repository is made of (see SER_CALCULATOR/tools/gen_launcher.py);
// a copy of app/tools/launcher.cs (the SE and RMP launchers), kept apart so that the RCS tool stays in its own folder.
// An .exe carries its icon inside itself, which a .lnk cannot do: a shortcut's icon path is absolute.
// Starts SER_CALCULATOR\<name of this .exe>.bat, wherever the folder is; any file dropped on the .exe is passed on.
using System;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Windows.Forms;

static class Launcher
{
    [STAThread]
    static int Main(string[] args)
    {
        string exe = Process.GetCurrentProcess().MainModule.FileName;
        string app = Path.Combine(Path.GetDirectoryName(exe), "SER_CALCULATOR");
        string name = Path.GetFileNameWithoutExtension(exe);
        string bat = Path.Combine(app, name + ".bat");
        if (!File.Exists(bat))
        {
            MessageBox.Show("Cannot find:\n" + bat + "\n\nThis file must stay beside the SER_CALCULATOR folder.", name,
                            MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 1;
        }
        var start = new ProcessStartInfo(bat, string.Join(" ", args.Select(a => "\"" + a + "\"")));
        start.WorkingDirectory = app;
        start.UseShellExecute = true;
        Process.Start(start);
        return 0;
    }
}
