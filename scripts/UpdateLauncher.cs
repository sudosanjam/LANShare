using System;
using System.IO;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Windows.Forms;
using System.Threading;

namespace LANShareUpdater
{
    class Program
    {
        [DllImport("kernel32.dll", SetLastError = true)]
        static extern bool AllocConsole();

        [DllImport("kernel32.dll")]
        static extern IntPtr GetConsoleWindow();

        [STAThread]
        static void Main(string[] args)
        {
            try
            {
                if (GetConsoleWindow() == IntPtr.Zero)
                {
                    AllocConsole();
                }

                string exeDir = AppDomain.CurrentDomain.BaseDirectory;
                Directory.SetCurrentDirectory(exeDir);

                try
                {
                    Console.Title = "LANShare Software Updater";
                }
                catch { }

                Console.ForegroundColor = ConsoleColor.Cyan;
                Console.WriteLine("============================================================");
                Console.WriteLine("                 LANShare Software Updater                  ");
                Console.WriteLine("============================================================");
                Console.ResetColor();

                string updateScript = Path.Combine(exeDir, "scripts", "update.ps1");
                if (!File.Exists(updateScript))
                {
                    Console.ForegroundColor = ConsoleColor.Red;
                    Console.WriteLine("\n[ERROR] Cannot find scripts\\update.ps1 at " + updateScript);
                    Console.ResetColor();
                    Console.WriteLine("Press any key to exit...");
                    Console.ReadKey();
                    return;
                }

                ProcessStartInfo psi = new ProcessStartInfo();
                psi.FileName = "powershell.exe";
                psi.Arguments = "-NoProfile -ExecutionPolicy Bypass -File \"" + updateScript + "\"";
                psi.UseShellExecute = false;

                using (Process proc = Process.Start(psi))
                {
                    if (proc != null)
                    {
                        proc.WaitForExit();
                        if (proc.ExitCode != 0)
                        {
                            Console.ForegroundColor = ConsoleColor.Red;
                            Console.WriteLine("\nUpdater exited with code " + proc.ExitCode);
                            Console.ResetColor();
                            Console.WriteLine("Press any key to exit...");
                            Console.ReadKey();
                            return;
                        }
                    }
                }

                Console.WriteLine("\nClosing updater in 3 seconds...");
                Thread.Sleep(3000);
            }
            catch (Exception ex)
            {
                MessageBox.Show("An unexpected error occurred during update:\n\n" + ex.Message,
                                "LANShare Update Error", MessageBoxButtons.OK, MessageBoxIcon.Error);
            }
        }
    }
}

