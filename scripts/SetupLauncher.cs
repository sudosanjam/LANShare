using System;
using System.IO;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Windows.Forms;
using System.Threading;

namespace LANShareSetup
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
                // Ensure a console window is visible for interactive setup feedback
                if (GetConsoleWindow() == IntPtr.Zero)
                {
                    AllocConsole();
                }

                string exeDir = AppDomain.CurrentDomain.BaseDirectory;
                Directory.SetCurrentDirectory(exeDir);

                try
                {
                    Console.Title = "LANShare Setup & Installer";
                }
                catch { }

                Console.ForegroundColor = ConsoleColor.Cyan;
                Console.WriteLine("============================================================");
                Console.WriteLine("                 LANShare Setup & Installer                 ");
                Console.WriteLine("============================================================");
                Console.ResetColor();
                Console.WriteLine("Location: " + exeDir);
                Console.WriteLine();

                // Step 1: Unblock files and set CurrentUser ExecutionPolicy
                Console.ForegroundColor = ConsoleColor.Yellow;
                Console.WriteLine("[1/3] Preparing Windows environment & unblocking files...");
                Console.ResetColor();

                string unblockCmd = string.Format(
                    "Get-ChildItem -Path '{0}' -Recurse -Include *.ps1,*.bat,*.exe -ErrorAction SilentlyContinue | Unblock-File -ErrorAction SilentlyContinue; " +
                    "Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned -Force -ErrorAction SilentlyContinue",
                    exeDir.Replace("'", "''")
                );

                RunPowerShellHidden(unblockCmd);

                // Step 2: Run install.ps1
                Console.ForegroundColor = ConsoleColor.Yellow;
                Console.WriteLine("[2/3] Installing dependencies and configuring application...");
                Console.ResetColor();

                string installScript = Path.Combine(exeDir, "scripts", "install.ps1");
                if (!File.Exists(installScript))
                {
                    Console.ForegroundColor = ConsoleColor.Red;
                    Console.WriteLine("\n[ERROR] Cannot locate scripts\\install.ps1 at " + installScript);
                    Console.ResetColor();
                    Console.WriteLine("\nPress any key to exit...");
                    Console.ReadKey();
                    return;
                }

                int exitCode = RunPowerShellInteractive(string.Format("-NoProfile -ExecutionPolicy Bypass -File \"{0}\"", installScript));

                if (exitCode != 0)
                {
                    Console.ForegroundColor = ConsoleColor.Red;
                    Console.WriteLine("\n============================================================");
                    Console.WriteLine("[ERROR] Setup failed with exit code: " + exitCode);
                    Console.WriteLine("Please check the errors above.");
                    Console.WriteLine("============================================================");
                    Console.ResetColor();
                    Console.WriteLine("\nPress any key to exit...");
                    Console.ReadKey();
                    return;
                }

                // Step 3: Launch LANShare
                Console.ForegroundColor = ConsoleColor.Green;
                Console.WriteLine("\n[3/3] Starting LANShare in background...");
                Console.ResetColor();

                string startScript = Path.Combine(exeDir, "scripts", "start.ps1");
                if (File.Exists(startScript))
                {
                    RunPowerShellInteractive(string.Format("-NoProfile -ExecutionPolicy Bypass -File \"{0}\" -OpenBrowser", startScript));
                }

                Console.ForegroundColor = ConsoleColor.Green;
                Console.WriteLine("\n============================================================");
                Console.WriteLine("             Setup Complete! LANShare is Running.           ");
                Console.WriteLine("  System Tray: Check notification area for the LANShare icon");
                Console.WriteLine("  Desktop: Shortcut has been placed on your Desktop");
                Console.WriteLine("============================================================");
                Console.ResetColor();

                Console.WriteLine("\nThis window will close in 3 seconds...");
                Thread.Sleep(3000);
            }
            catch (Exception ex)
            {
                MessageBox.Show("An unexpected error occurred during setup:\n\n" + ex.Message + "\n\nStack:\n" + ex.StackTrace,
                                "LANShare Setup Error", MessageBoxButtons.OK, MessageBoxIcon.Error);
            }
        }

        static void RunPowerShellHidden(string command)
        {
            try
            {
                ProcessStartInfo psi = new ProcessStartInfo();
                psi.FileName = "powershell.exe";
                psi.Arguments = "-NoProfile -ExecutionPolicy Bypass -Command \"" + command + "\"";
                psi.WindowStyle = ProcessWindowStyle.Hidden;
                psi.CreateNoWindow = true;
                psi.UseShellExecute = false;
                using (Process proc = Process.Start(psi))
                {
                    if (proc != null)
                    {
                        proc.WaitForExit(10000);
                    }
                }
            }
            catch { }
        }

        static int RunPowerShellInteractive(string arguments)
        {
            ProcessStartInfo psi = new ProcessStartInfo();
            psi.FileName = "powershell.exe";
            psi.Arguments = arguments;
            psi.UseShellExecute = false;
            using (Process proc = Process.Start(psi))
            {
                if (proc == null) return -1;
                proc.WaitForExit();
                return proc.ExitCode;
            }
        }
    }
}

