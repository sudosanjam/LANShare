using System;
using System.IO;
using System.Diagnostics;
using System.Net;
using System.Windows.Forms;
using System.Threading;

namespace LANShareAppLauncher
{
    class Program
    {
        [STAThread]
        static void Main(string[] args)
        {
            try
            {
                string exeDir = AppDomain.CurrentDomain.BaseDirectory;
                Directory.SetCurrentDirectory(exeDir);

                int port = 8080;
                string portFile = Path.Combine(exeDir, "data", "lanshare.port");
                string configFile = Path.Combine(exeDir, "config", "config.json");

                if (File.Exists(portFile))
                {
                    try
                    {
                        int p;
                        if (int.TryParse(File.ReadAllText(portFile).Trim(), out p) && p > 0)
                            port = p;
                    }
                    catch { }
                }
                else if (File.Exists(configFile))
                {
                    try
                    {
                        string cfg = File.ReadAllText(configFile);
                        System.Text.RegularExpressions.Match m = System.Text.RegularExpressions.Regex.Match(cfg, "\"port\"\\s*:\\s*(\\d+)");
                        if (m.Success)
                        {
                            int p;
                            if (int.TryParse(m.Groups[1].Value, out p) && p > 0)
                                port = p;
                        }
                    }
                    catch { }
                }

                string localUrl = "http://127.0.0.1:" + port;

                // 1. If server is already running, simply open browser and exit
                if (IsServerAlive(localUrl))
                {
                    Process.Start(localUrl);
                    return;
                }

                // 2. Check if start.ps1 exists
                string startScript = Path.Combine(exeDir, "scripts", "start.ps1");
                if (!File.Exists(startScript))
                {
                    MessageBox.Show("Could not find start.ps1 in scripts directory.\nExpected at: " + startScript,
                                    "LANShare Error", MessageBoxButtons.OK, MessageBoxIcon.Error);
                    return;
                }

                // 3. Launch start.ps1 silently in the background
                ProcessStartInfo psi = new ProcessStartInfo();
                psi.FileName = "powershell.exe";
                psi.Arguments = "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File \"" + startScript + "\" -OpenBrowser";
                psi.WindowStyle = ProcessWindowStyle.Hidden;
                psi.CreateNoWindow = true;
                psi.UseShellExecute = false;

                using (Process proc = Process.Start(psi))
                {
                    if (proc != null)
                    {
                        // Wait up to 15 seconds for start.ps1 to finish orchestrating background startup
                        proc.WaitForExit(15000);
                        if (proc.HasExited && proc.ExitCode != 0)
                        {
                            string logFile = Path.Combine(exeDir, "logs", "server.log");
                            string details = "LANShare background launcher failed with code " + proc.ExitCode + ".";
                            if (File.Exists(logFile))
                            {
                                details += "\n\nPlease check logs\\server.log for details.";
                            }
                            MessageBox.Show(details, "LANShare Startup Error", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                        }
                    }
                }
            }
            catch (Exception ex)
            {
                MessageBox.Show("Failed to launch LANShare:\n\n" + ex.Message,
                                "LANShare Launcher Error", MessageBoxButtons.OK, MessageBoxIcon.Error);
            }
        }

        static bool IsServerAlive(string url)
        {
            try
            {
                HttpWebRequest req = (HttpWebRequest)WebRequest.Create(url + "/api/status");
                req.Timeout = 1200;
                req.Method = "GET";
                using (HttpWebResponse resp = (HttpWebResponse)req.GetResponse())
                {
                    return resp.StatusCode == HttpStatusCode.OK;
                }
            }
            catch
            {
                return false;
            }
        }
    }
}

