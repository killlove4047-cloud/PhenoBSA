using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Net;
using System.Net.Sockets;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Windows.Forms;

namespace MutMapStudioLauncher
{
    static class Program
    {
        [STAThread]
        static void Main(string[] args)
        {
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);

            bool noBrowser = false;
            if (args != null)
            {
                foreach (string a in args)
                {
                    if (string.Equals(a, "--no-browser", StringComparison.OrdinalIgnoreCase))
                        noBrowser = true;
                }
            }

            string appDir = AppDomain.CurrentDomain.BaseDirectory.TrimEnd('\\', '/');
            string runsDir = Path.Combine(appDir, "runs");
            Directory.CreateDirectory(runsDir);
            string activeUrlFile = Path.Combine(runsDir, ".active_url.txt");

            // 按安装目录生成互斥锁，防止同一目录重复启动；若已运行则直接拉起浏览器
            string mutexName = "Local\\PhenoBSA_" + ComputeShortHash(appDir.ToLowerInvariant());
            bool createdNew;
            using (Mutex mutex = new Mutex(true, mutexName, out createdNew))
            {
                if (!createdNew)
                {
                    if (File.Exists(activeUrlFile))
                    {
                        string existingUrl = File.ReadAllText(activeUrlFile, Encoding.UTF8).Trim('\uFEFF', ' ', '\t', '\r', '\n');
                        if (!string.IsNullOrEmpty(existingUrl) && IsHttpReady(existingUrl + "/api/health"))
                        {
                            if (!noBrowser) OpenUrl(existingUrl);
                            return;
                        }
                    }
                    MessageBox.Show(
                        "PhenoBSA is already running in the background. Click the system tray icon to open the workbench.\n（PhenoBSA 已在后台运行，请点击右下角系统托盘图标打开工作台。）",
                        "PhenoBSA",
                        MessageBoxButtons.OK,
                        MessageBoxIcon.Information
                    );
                    return;
                }

                Application.Run(new StudioTrayContext(appDir, runsDir, activeUrlFile, noBrowser));
            }
        }

        internal static string ComputeShortHash(string text)
        {
            using (SHA256 sha = SHA256.Create())
            {
                byte[] hash = sha.ComputeHash(Encoding.UTF8.GetBytes(text));
                StringBuilder sb = new StringBuilder();
                for (int i = 0; i < 8; i++) sb.Append(hash[i].ToString("x2"));
                return sb.ToString();
            }
        }

        internal static bool IsHttpReady(string url)
        {
            try
            {
                HttpWebRequest req = (HttpWebRequest)WebRequest.Create(url);
                req.Method = "GET";
                req.Timeout = 1000;
                req.ReadWriteTimeout = 1000;
                req.Proxy = null; // 本地回环不走系统代理
                using (HttpWebResponse resp = (HttpWebResponse)req.GetResponse())
                {
                    return ((int)resp.StatusCode >= 200 && (int)resp.StatusCode < 300);
                }
            }
            catch
            {
                return false;
            }
        }

        internal static void OpenUrl(string url)
        {
            try
            {
                Process.Start(new ProcessStartInfo(url) { UseShellExecute = true });
            }
            catch { }
        }
    }

    class StudioTrayContext : ApplicationContext
    {
        private readonly string _appDir;
        private readonly string _runsDir;
        private readonly string _activeUrlFile;
        private readonly string _logPath;
        private readonly bool _noBrowser;
        private readonly NotifyIcon _trayIcon;
        private Process _serverProc;
        private string _activeUrl = "";
        private volatile bool _exiting = false;

        public StudioTrayContext(string appDir, string runsDir, string activeUrlFile, bool noBrowser)
        {
            _appDir = appDir;
            _runsDir = runsDir;
            _activeUrlFile = activeUrlFile;
            _noBrowser = noBrowser;
            _logPath = Path.Combine(runsDir, "studio_launcher.log");

            Icon appIcon = SystemIcons.Application;
            try
            {
                Icon extracted = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
                if (extracted != null) appIcon = extracted;
            }
            catch { }

            ContextMenuStrip menu = new ContextMenuStrip();
            ToolStripMenuItem itemOpen = new ToolStripMenuItem("Open PhenoBSA Workbench (打开工作台)");
            itemOpen.Font = new Font(itemOpen.Font, FontStyle.Bold);
            itemOpen.Click += (s, e) => { if (!string.IsNullOrEmpty(_activeUrl)) Program.OpenUrl(_activeUrl); };

            ToolStripMenuItem itemRuns = new ToolStripMenuItem("Open Results Directory (runs)");
            itemRuns.Click += (s, e) =>
            {
                try { Process.Start("explorer.exe", _runsDir); } catch { }
            };

            ToolStripMenuItem itemLog = new ToolStripMenuItem("View Runtime Log (查看日志)");
            itemLog.Click += (s, e) =>
            {
                try
                {
                    if (File.Exists(_logPath)) Process.Start("notepad.exe", _logPath);
                }
                catch { }
            };

            ToolStripMenuItem itemExit = new ToolStripMenuItem("Exit PhenoBSA (安全退出)");
            itemExit.Click += (s, e) => ShutdownAndExit();

            menu.Items.Add(itemOpen);
            menu.Items.Add(itemRuns);
            menu.Items.Add(itemLog);
            menu.Items.Add(new ToolStripSeparator());
            menu.Items.Add(itemExit);

            _trayIcon = new NotifyIcon
            {
                Icon = appIcon,
                Text = "PhenoBSA Starting...",
                ContextMenuStrip = menu,
                Visible = true
            };
            _trayIcon.DoubleClick += (s, e) =>
            {
                if (!string.IsNullOrEmpty(_activeUrl)) Program.OpenUrl(_activeUrl);
            };

            Thread bg = new Thread(StartServerRoutine) { IsBackground = true };
            bg.Start();
        }

        private string ResolvePythonExe()
        {
            string portablePy = Path.Combine(_appDir, "runtime", "python.exe");
            if (File.Exists(portablePy)) return portablePy;

            string venvPy = Path.Combine(_appDir, ".venv", "Scripts", "python.exe");
            if (File.Exists(venvPy)) return venvPy;

            return null;
        }

        private int PickFreePort(int preferred)
        {
            for (int p = preferred; p < preferred + 50; p++)
            {
                TcpListener listener = null;
                try
                {
                    listener = new TcpListener(IPAddress.Loopback, p);
                    listener.Start();
                    return p;
                }
                catch
                {
                }
                finally
                {
                    if (listener != null) { try { listener.Stop(); } catch { } }
                }
            }
            return preferred;
        }

        private void StartServerRoutine()
        {
            try
            {
                string pyExe = ResolvePythonExe();
                if (pyExe == null)
                {
                    // 若在未初始化的轻量版目录中运行，自动转交 bootstrap.ps1 完成首次初始化
                    string bootstrapPs1 = Path.Combine(_appDir, "scripts", "bootstrap.ps1");
                    if (File.Exists(bootstrapPs1))
                    {
                        _trayIcon.ShowBalloonTip(3000, "PhenoBSA", "Initializing local environment on first launch...", ToolTipIcon.Info);
                        ProcessStartInfo bpsi = new ProcessStartInfo
                        {
                            FileName = "powershell.exe",
                            Arguments = "-NoProfile -ExecutionPolicy Bypass -File \"" + bootstrapPs1 + "\"",
                            WorkingDirectory = _appDir,
                            UseShellExecute = true
                        };
                        Process.Start(bpsi);
                        SafeInvokeExit();
                        return;
                    }

                    ShowErrorAndExit("未找到内置 Python 运行时（runtime\\python.exe）。请确认完整解压了压缩包后再双击启动。");
                    return;
                }

                int port = PickFreePort(18765);
                _activeUrl = "http://127.0.0.1:" + port;

                string mplCache = Path.Combine(_runsDir, ".mplcache");
                Directory.CreateDirectory(mplCache);
                string vendorDir = Path.Combine(_appDir, "vendor", "MutMap-master");

                ProcessStartInfo psi = new ProcessStartInfo
                {
                    FileName = pyExe,
                    Arguments = "-s -m app.main --host 127.0.0.1 --port " + port + " --no-browser",
                    WorkingDirectory = _appDir,
                    UseShellExecute = false,
                    CreateNoWindow = true,
                    RedirectStandardOutput = true,
                    RedirectStandardError = true,
                    StandardOutputEncoding = Encoding.UTF8,
                    StandardErrorEncoding = Encoding.UTF8
                };

                // 严格隔离宿主机环境变量，杜绝系统旧 Python / Anaconda / 代理干扰
                psi.EnvironmentVariables["PYTHONUTF8"] = "1";
                psi.EnvironmentVariables["PYTHONIOENCODING"] = "utf-8";
                psi.EnvironmentVariables["PYTHONNOUSERSITE"] = "1";
                psi.EnvironmentVariables["MPLBACKEND"] = "Agg";
                psi.EnvironmentVariables["MPLCONFIGDIR"] = mplCache;
                psi.EnvironmentVariables["PYTHONPATH"] = _appDir + ";" + vendorDir;
                psi.EnvironmentVariables.Remove("PYTHONHOME");

                _trayIcon.ShowBalloonTip(2500, "PhenoBSA", "Starting local desktop workbench...", ToolTipIcon.Info);

                using (StreamWriter logWriter = new StreamWriter(_logPath, false, new UTF8Encoding(false)))
                {
                    logWriter.AutoFlush = true;
                    logWriter.WriteLine("[Launcher] Started at " + DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss"));
                    logWriter.WriteLine("[Launcher] Python: " + pyExe);
                    logWriter.WriteLine("[Launcher] URL: " + _activeUrl);

                    _serverProc = new Process { StartInfo = psi, EnableRaisingEvents = true };
                    object logLock = new object();
                    _serverProc.OutputDataReceived += (s, ev) =>
                    {
                        if (ev.Data != null)
                        {
                            lock (logLock) { try { logWriter.WriteLine(ev.Data); } catch { } }
                        }
                    };
                    _serverProc.ErrorDataReceived += (s, ev) =>
                    {
                        if (ev.Data != null)
                        {
                            lock (logLock) { try { logWriter.WriteLine("[STDERR] " + ev.Data); } catch { } }
                        }
                    };

                    _serverProc.Start();
                    _serverProc.BeginOutputReadLine();
                    _serverProc.BeginErrorReadLine();

                    bool ready = false;
                    for (int i = 0; i < 120; i++)
                    {
                        if (_exiting || _serverProc.HasExited) break;
                        if (Program.IsHttpReady(_activeUrl + "/api/health"))
                        {
                            ready = true;
                            break;
                        }
                        Thread.Sleep(250);
                    }

                    if (_exiting) return;

                    if (!ready)
                    {
                        ShowErrorAndExit("本地分析引擎启动超时或异常退出。\n请查看日志文件：" + _logPath);
                        return;
                    }

                    File.WriteAllText(_activeUrlFile, _activeUrl, new UTF8Encoding(false));
                    _trayIcon.Text = "PhenoBSA Running (" + _activeUrl + ")";
                    if (!_noBrowser)
                    {
                        _trayIcon.ShowBalloonTip(3000, "PhenoBSA Ready", "Workbench opened in browser; right-click tray icon to exit.", ToolTipIcon.Info);
                        Program.OpenUrl(_activeUrl);
                    }

                    _serverProc.WaitForExit();
                }

                if (!_exiting)
                {
                    ShowErrorAndExit("PhenoBSA background server stopped unexpectedly.\nLog: " + _logPath);
                }
            }
            catch (Exception ex)
            {
                if (!_exiting)
                {
                    ShowErrorAndExit("Error launching PhenoBSA:\n" + ex.Message);
                }
            }
        }

        private void KillServerTree()
        {
            try
            {
                if (File.Exists(_activeUrlFile)) File.Delete(_activeUrlFile);
            }
            catch { }

            if (_serverProc != null)
            {
                try
                {
                    if (!_serverProc.HasExited)
                    {
                        ProcessStartInfo kpsi = new ProcessStartInfo
                        {
                            FileName = "taskkill.exe",
                            Arguments = "/PID " + _serverProc.Id + " /T /F",
                            CreateNoWindow = true,
                            UseShellExecute = false
                        };
                        using (Process kp = Process.Start(kpsi))
                        {
                            if (kp != null) kp.WaitForExit(3000);
                        }
                    }
                }
                catch
                {
                    try { _serverProc.Kill(); } catch { }
                }
            }
        }

        private void ShutdownAndExit()
        {
            _exiting = true;
            KillServerTree();
            _trayIcon.Visible = false;
            _trayIcon.Dispose();
            Application.Exit();
        }

        private void SafeInvokeExit()
        {
            _exiting = true;
            _trayIcon.Visible = false;
            _trayIcon.Dispose();
            Application.Exit();
        }

        private void ShowErrorAndExit(string msg)
        {
            _exiting = true;
            KillServerTree();
            MessageBox.Show(msg, "PhenoBSA Launcher", MessageBoxButtons.OK, MessageBoxIcon.Warning);
            _trayIcon.Visible = false;
            _trayIcon.Dispose();
            Application.Exit();
        }
    }
}
