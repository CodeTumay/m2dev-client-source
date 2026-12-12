using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Threading.Tasks;

static class LiveTrial
{
    static int Main(string[] args)
    {
        var folder = Path.GetFullPath(args[0]);
        try
        {
            var launcherPath = args.Length > 1 ? Path.GetFullPath(args[1]) : Path.Combine(folder, "Launcher.exe");
            var launcher = Assembly.LoadFrom(launcherPath);
            var type = launcher.GetType("GameBridge", true);
            using (var bridge = (IDisposable)Activator.CreateInstance(type, (Action<string>)(message =>
                File.AppendAllText(Path.Combine(folder, "live-trial.log"), message + Environment.NewLine)), true))
            {
                ((Task)type.GetMethod("Start").Invoke(bridge, null)).GetAwaiter().GetResult();
                var start = new ProcessStartInfo(Path.Combine(folder, "Metin2_Release.exe"))
                {
                    WorkingDirectory = folder,
                    UseShellExecute = false
                };
                type.GetMethod("ConfigureClient").Invoke(bridge, new object[] { start });
                using (var game = Process.Start(start))
                {
                    File.WriteAllText(Path.Combine(folder, "live-trial-ready.txt"), game.Id.ToString());
                    game.WaitForExit();
                    return game.ExitCode;
                }
            }
        }
        catch (Exception error)
        {
            File.WriteAllText(Path.Combine(folder, "live-trial.log"), error.GetBaseException().Message);
            return 1;
        }
    }
}
