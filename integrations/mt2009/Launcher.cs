using System;
using System.Collections.Generic;
using System.Collections.Concurrent;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Globalization;
using System.Net;
using System.Net.Http;
using System.Net.Sockets;
using System.Net.WebSockets;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;
using System.Web.Script.Serialization;

[assembly: AssemblyTitle("Aervyron Launcher")]
[assembly: AssemblyProduct("Aervyron")]
[assembly: AssemblyDescription("Aervyron oyun başlatıcısı")]

static class GameBrand
{
    public const string Name = "Aervyron";
}

sealed class GameBridge : IDisposable
{
    const string Endpoint = "wss://oyun.droopshipping.com.tr";
    const string Protocol = "m2dev-tcp-v1";
    readonly int[] ports = {17105,13088,13098,13099,28000,28001,28002,28100,28101,28102,28200,28201,28202,28300,28301,28302};
    readonly string[] paths = {"/v1/mt2009/17105","/v1/mt2009/13088","/v1/mt2009/13098","/v1/mt2009/13099","/v1/mt2009/28000","/v1/mt2009/28001","/v1/mt2009/28002","/v1/mt2009/28100","/v1/mt2009/28101","/v1/mt2009/28102","/v1/mt2009/28200","/v1/mt2009/28201","/v1/mt2009/28202","/v1/mt2009/28300","/v1/mt2009/28301","/v1/mt2009/28302"};
    readonly List<TcpListener> listeners = new List<TcpListener>();
    readonly ConcurrentDictionary<TcpClient,byte> clients = new ConcurrentDictionary<TcpClient,byte>();
    readonly CancellationTokenSource lifetime = new CancellationTokenSource();
    readonly Action<string> status;
    public GameBridge(Action<string> status) { this.status=status; }
    public async Task Start()
    {
        ServicePointManager.SecurityProtocol = SecurityProtocolType.Tls12;
        var req=(HttpWebRequest)WebRequest.Create("https://oyun.droopshipping.com.tr/healthz");
        req.UserAgent="AervyronLauncher/1.0";req.Timeout=15000;req.ReadWriteTimeout=15000;req.Proxy=null;
        using(var response=await req.GetResponseAsync())
        using(var reader=new StreamReader(response.GetResponseStream()))
        {
            var data=new JavaScriptSerializer().Deserialize<Dictionary<string,object>>(await reader.ReadToEndAsync());
            if(!data.ContainsKey("status") || (string)data["status"]!="ok" || !data.ContainsKey("protocol") || (string)data["protocol"]!=Protocol)
                throw new InvalidOperationException("Sunucu bağlantısı doğrulanamadı.");
        }
        try
        {
            for(int i=0;i<ports.Length;i++)
            {
                var listener=new TcpListener(IPAddress.Loopback,ports[i]);listener.ExclusiveAddressUse=true;
                try { listener.Start(32); } catch(SocketException) { throw new InvalidOperationException("Yerel " + ports[i] + " portu kullanılıyor. Açık olan diğer başlatıcıyı kapatın."); }
                listeners.Add(listener);Accept(listener,paths[i]);
            }
        }
        catch { Dispose();throw; }
    }
    async void Accept(TcpListener listener,string path)
    {
        while(!lifetime.IsCancellationRequested)
        {
            TcpClient tcp;
            try { tcp=await listener.AcceptTcpClientAsync(); }
            catch(ObjectDisposedException) { break; }
            catch(SocketException) { if(lifetime.IsCancellationRequested)break;status("Yerel bağlantı açılamadı.");break; }
            tcp.NoDelay=true;clients.TryAdd(tcp,0);Relay(tcp,path);
        }
    }
    async void Relay(TcpClient tcp,string path)
    {
        using(var ws=new ClientWebSocket())
        using(var cancel=CancellationTokenSource.CreateLinkedTokenSource(lifetime.Token))
        {
            try
            {
                ws.Options.AddSubProtocol(Protocol);
                ws.Options.Proxy=null;ws.Options.KeepAliveInterval=TimeSpan.FromSeconds(20);
                cancel.CancelAfter(15000);await ws.ConnectAsync(new Uri(Endpoint+path),cancel.Token);
                cancel.CancelAfter(Timeout.Infinite);
                if(ws.SubProtocol!=Protocol)throw new InvalidOperationException("Sunucu bağlantı protokolü uyuşmuyor.");
                var stream=tcp.GetStream();
                Task tx=Send(stream,ws,cancel.Token);Task rx=Receive(stream,ws,cancel.Token);
                Task done=await Task.WhenAny(tx,rx);await done;
                cancel.Cancel();ws.Abort();tcp.Close();
                try { await Task.WhenAll(tx,rx); } catch { }
            }
            catch(OperationCanceledException) { }
            catch(Exception ex)
            {
                try { File.AppendAllText(Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"transport.log"),DateTime.Now.ToString("s")+" "+path+" "+ex.ToString()+Environment.NewLine,Encoding.UTF8); } catch { }
                if(!lifetime.IsCancellationRequested)status("Bağlantı kesildi. Oyundan yeniden giriş yapabilirsiniz. ("+ex.GetType().Name+")");
            }
            finally { cancel.Cancel();ws.Abort();tcp.Close();byte ignored;clients.TryRemove(tcp,out ignored); }
        }
    }
    static async Task Send(NetworkStream stream,ClientWebSocket ws,CancellationToken token)
    {
        var buffer=new byte[16384];int n;
        while((n=await stream.ReadAsync(buffer,0,buffer.Length,token))>0)
            await ws.SendAsync(new ArraySegment<byte>(buffer,0,n),WebSocketMessageType.Binary,true,token);
    }
    static async Task Receive(NetworkStream stream,ClientWebSocket ws,CancellationToken token)
    {
        var buffer=new byte[65536];int messageBytes=0;
        while(!token.IsCancellationRequested)
        {
            var data=await ws.ReceiveAsync(new ArraySegment<byte>(buffer),token);
            if(data.MessageType==WebSocketMessageType.Close)return;
            if(data.MessageType!=WebSocketMessageType.Binary)throw new InvalidDataException("Binary transport required");
            messageBytes+=data.Count;if(messageBytes>65536)throw new InvalidDataException("Transport message too large");
            if(data.Count>0)await stream.WriteAsync(buffer,0,data.Count,token);
            if(data.EndOfMessage)messageBytes=0;
        }
    }
    public void Dispose()
    {
        if(lifetime.IsCancellationRequested)return;
        lifetime.Cancel();foreach(var l in listeners)l.Stop();foreach(var c in clients.Keys)c.Close();
    }
}

sealed class LauncherForm : Form
{
    readonly Label status=new Label();readonly Button retry=new Button();readonly string[] args;
    readonly Button play=new Button();readonly Button settings=new Button();
    readonly ComboBox languages=new ComboBox { DropDownStyle=ComboBoxStyle.DropDownList };
    static readonly string[] localeIds={"tr","en"};
    bool configuring;
    readonly System.Windows.Forms.Timer updateTimer = new System.Windows.Forms.Timer { Interval = 60000 };
    readonly NotifyIcon tray = new NotifyIcon();
    readonly ContextMenuStrip trayMenu = new ContextMenuStrip();
    ClientUpdater.Manifest installedManifest;
    GameBridge bridge;Process game;bool closing, updating, starting, updateRetry, updatePending, checking, stoppingGame;string readyFile;

    [DllImport("user32.dll", CharSet=CharSet.Unicode)]
    static extern uint RegisterWindowMessage(string name);
    [DllImport("user32.dll")]
    static extern bool PostMessage(IntPtr window, uint message, IntPtr wParam, IntPtr lParam);
    static readonly uint UpdateExitMessage = RegisterWindowMessage("Aervyron.Launcher.UpdateExit");
    public LauncherForm(string[] args)
    {
        this.args=args;Text=GameBrand.Name;ClientSize=new Size(430,149);FormBorderStyle=FormBorderStyle.FixedDialog;
        MaximizeBox=false;StartPosition=FormStartPosition.CenterScreen;Font=new Font("Segoe UI",10);
        Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        tray.Icon=Icon;
        tray.Text=GameBrand.Name;
        tray.ContextMenuStrip=trayMenu;
        trayMenu.Items.Add("Başlatıcıyı göster",null,delegate { RestoreLauncher(); });
        tray.MouseDoubleClick+=delegate(object sender, MouseEventArgs e) {
            if(e.Button==MouseButtons.Left)RestoreLauncher();
        };
        var title=new Label {Text="AERVYRON",Font=new Font("Georgia",22,FontStyle.Bold),Location=new Point(59,14),AutoSize=true};
        var emblem=new PictureBox { Image=Icon.ToBitmap(),SizeMode=PictureBoxSizeMode.CenterImage };
        emblem.SetBounds(17,14,34,40);
        status.SetBounds(19,59,392,39);status.Text="Oyun dosyaları kontrol ediliyor…";
        retry.SetBounds(19,102,113,31);retry.Text="Yeniden dene";retry.Visible=false;retry.Click+=async delegate { if (updateRetry) await CheckUpdates(); else await Start(); };
        settings.SetBounds(185,102,84,31);settings.Text="Ayarlar";settings.Enabled=false;settings.Click+=async delegate { await OpenSettings(); };
        play.SetBounds(278,102,133,31);play.Text="Oyunu başlat";play.Enabled=false;play.Click+=async delegate {
            if(updatePending) await CheckUpdates();
            else await Start();
        };
        var languageLabel=new Label {Text="Oyun dili",AutoSize=true,Location=new Point(245,24)};
        languages.SetBounds(315,20,96,25);
        languages.AccessibleName=languageLabel.Text;
        languages.Items.AddRange(new object[]{"Türkçe","English"});
        languages.SelectedIndex=ReadGameLanguage(AppDomain.CurrentDomain.BaseDirectory)=="en" ? 1 : 0;
        languages.SelectedIndexChanged+=delegate {
            try { SaveGameLanguage(AppDomain.CurrentDomain.BaseDirectory,SelectedGameLanguage()); }
            catch(Exception ex) { MessageBox.Show(this,ex.Message,"Oyun dili",MessageBoxButtons.OK,MessageBoxIcon.Warning); }
        };
        Controls.AddRange(new Control[]{emblem,title,languageLabel,languages,status,retry,settings,play});
        AcceptButton=play;
        updateTimer.Tick+=async delegate { await LookForUpdate(); };
        Shown+=async delegate {
            if(Array.IndexOf(args,"--transport-only")>=0) await Start();
            else {
                await CheckUpdates();
                if(!IsDisposed && !closing) updateTimer.Start();
            }
        };
        FormClosing+=delegate(object sender,FormClosingEventArgs e) {
            if(updating || starting || configuring) { e.Cancel=true;return; }
            if(game!=null && !game.HasExited && !closing) { e.Cancel=true;SendToTray();return; }
            if(bridge!=null)bridge.Dispose();
        };
        FormClosed+=delegate {
            updateTimer.Dispose();
            tray.Visible=false;
            tray.Dispose();
            trayMenu.Dispose();
        };
        for(int i=0;i<args.Length-1;i++)if(args[i]=="--ready-file")readyFile=Path.GetFullPath(args[i+1]);
    }

    string SelectedGameLanguage()
    {
        return localeIds[Math.Max(languages.SelectedIndex,0)];
    }

    static string ReadGameLanguage(string root)
    {
        string preference=Path.Combine(root,"config","locale.cfg");
        try
        {
            if(File.Exists(preference) && string.Equals(File.ReadAllText(preference).Trim(),"en",StringComparison.OrdinalIgnoreCase))
                return "en";
        }
        catch(IOException) { }
        catch(UnauthorizedAccessException) { }
        return "tr";
    }

    static void SaveGameLanguage(string root,string language)
    {
        string folder=Path.Combine(root,"config");
        Directory.CreateDirectory(folder);
        File.WriteAllText(Path.Combine(folder,"locale.cfg"),language+Environment.NewLine,Encoding.ASCII);
    }

    static string PrepareGameConfig(string root)
    {
        string active=Path.Combine(root,"game1.cfg");
        if(!File.Exists(active))
        {
            var legacy=new[]{Path.Combine(root,"metin2.cfg"),Path.Combine(root,"config","metin2.cfg")}
                .Where(File.Exists).OrderByDescending(File.GetLastWriteTimeUtc).FirstOrDefault();
            if(legacy!=null)File.Copy(legacy,active);
        }
        return active;
    }

    static void WriteGameLanguage(string root,string language)
    {
        string path=PrepareGameConfig(root);
        var lines=File.Exists(path) ? File.ReadAllLines(path).ToList() : new List<string>();
        var original=lines.ToArray();
        for(int i=0;i<lines.Count;i++)
        {
            var fields=lines[i].TrimStart().Split(new[]{' ','\t'},2,StringSplitOptions.RemoveEmptyEntries);
            if(fields.Length==0 || !fields[0].Equals("VOICE_VOLUME",StringComparison.OrdinalIgnoreCase))continue;
            string value=fields.Length==2 ? fields[1].Trim().Replace(',','.') : "";
            int grade;
            if(!int.TryParse(value,NumberStyles.Integer,CultureInfo.InvariantCulture,out grade))
            {
                // Older launchers saved an audio ratio, but the native configuration requires a grade from 0 to 5.
                decimal level;
                grade=decimal.TryParse(value,NumberStyles.Number,CultureInfo.InvariantCulture,out level)
                    ? (int)Math.Round(Math.Max(0,Math.Min(1,level))*5,MidpointRounding.AwayFromZero)
                    : 5;
            }
            grade=Math.Max(0,Math.Min(5,grade));
            if(fields.Length!=2 || fields[1].Trim()!=grade.ToString(CultureInfo.InvariantCulture))
                lines[i]="VOICE_VOLUME\t"+grade.ToString(CultureInfo.InvariantCulture);
        }
        string entry="LANGUAGE\t"+language;
        int index=lines.FindIndex(IsLanguageSetting);
        if(index<0 || lines[index]!=entry || lines.Count(IsLanguageSetting)!=1)
        {
            lines.RemoveAll(IsLanguageSetting);
            lines.Insert(index<0 ? lines.Count : index,entry);
        }
        if(lines.SequenceEqual(original))return;
        string temporary=path+"."+Guid.NewGuid().ToString("N")+".tmp";
        try
        {
            File.WriteAllLines(temporary,lines,new UTF8Encoding(false));
            if(File.Exists(path))File.Replace(temporary,path,null);
            else File.Move(temporary,path);
        }
        finally
        {
            if(File.Exists(temporary))File.Delete(temporary);
        }
    }

    static bool IsLanguageSetting(string line)
    {
        var fields=line.TrimStart().Split(new[]{' ','\t'},2,StringSplitOptions.RemoveEmptyEntries);
        return fields.Length>0 && fields[0].Equals("LANGUAGE",StringComparison.OrdinalIgnoreCase);
    }

    static async Task RunNativeConfig(string root)
    {
        string executable=await ClientUpdater.EnsureConfigTool(root);
        using(var config=new Process {
            StartInfo=new ProcessStartInfo(executable){WorkingDirectory=root,UseShellExecute=false},
            EnableRaisingEvents=true
        })
        {
            var closed=new TaskCompletionSource<bool>();
            config.Exited+=delegate { closed.TrySetResult(true); };
            if(!config.Start())throw new IOException("Oyunun ayar aracı açılamadı.");
            await closed.Task;
            int code=config.ExitCode;
            if(code!=0 && code!=1 && code!=2)
                throw new IOException("Oyunun ayar aracı beklenmedik şekilde kapandı (0x"+code.ToString("X8") + ").");
        }
    }

    async Task OpenSettings()
    {
        if(configuring || updating || starting || game!=null)return;
        configuring=true;
        bool couldPlay=play.Enabled;
        bool retryEnabled=retry.Enabled;
        string previousStatus=status.Text;
        settings.Enabled=play.Enabled=retry.Enabled=languages.Enabled=false;
        try
        {
            string root=AppDomain.CurrentDomain.BaseDirectory;
            WriteGameLanguage(root,SelectedGameLanguage());
            SetStatus("Oyun ayarları açılıyor…");
            await RunNativeConfig(root);
            WriteGameLanguage(root,SelectedGameLanguage());
            SetStatus(previousStatus);
        }
        catch(Exception ex)
        {
            SetStatus("Oyun ayarları açılamadı.");
            MessageBox.Show(this,ex.Message,"Ayarlar",MessageBoxButtons.OK,MessageBoxIcon.Warning);
        }
        finally
        {
            configuring=false;
            settings.Enabled=languages.Enabled=true;
            play.Enabled=couldPlay || updatePending;
            retry.Enabled=retryEnabled;
        }
    }

    void SetStatus(string text)
    {
        if(IsDisposed)return;
        if(InvokeRequired){BeginInvoke(new Action<string>(SetStatus),text);return;}
        status.Text=text;
        try { File.AppendAllText(Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"launcher.log"),DateTime.Now.ToString("s")+" "+text+Environment.NewLine,Encoding.UTF8); } catch { }
    }

    void SendToTray()
    {
        tray.Visible=true;
        Hide();
    }

    void RestoreLauncher()
    {
        WindowState=FormWindowState.Normal;
        Show();
        Activate();
    }

    async Task LookForUpdate()
    {
        if(updating || starting || configuring || checking || closing)return;
        if(updatePending)
        {
            if(game!=null) await StopGameForUpdate();
            return;
        }

        checking=true;
        try
        {
            var latest=await ClientUpdater.LatestManifest();
            if(IsDisposed || updating || starting || configuring || closing)return;
            var installed=installedManifest;
            bool needsUpdate=await Task.Run(() => ClientUpdater.RequiresUpdate(AppDomain.CurrentDomain.BaseDirectory,installed,latest));
            if(IsDisposed || updating || starting || configuring || closing || installedManifest!=installed)return;
            if(!needsUpdate)
            {
                installedManifest=latest;
                return;
            }
            updatePending=true;
            updateRetry=false;
            retry.Visible=false;
            play.Text="Güncelle";
            play.Enabled=game==null;
            SetStatus(game==null ? "Yeni güncelleme hazır." : "Yeni güncelleme hazır. Oyun kapatılıyor…");
            if(game!=null) await StopGameForUpdate();
        }
        catch (HttpRequestException) { }
        catch (IOException) { }
        catch (UnauthorizedAccessException) { }
        catch (OperationCanceledException) { }
        catch (ArgumentException) { }
        catch (InvalidOperationException) { }
        finally { checking=false; }
    }

    async Task StopGameForUpdate()
    {
        if(stoppingGame || game==null)return;
        var launched=game;
        stoppingGame=true;
        try
        {
            var handle=launched.MainWindowHandle;
            if(handle==IntPtr.Zero || UpdateExitMessage==0 ||
                !PostMessage(handle,UpdateExitMessage,IntPtr.Zero,IntPtr.Zero))
                launched.CloseMainWindow();

            var timeout=Stopwatch.StartNew();
            while(game==launched && timeout.Elapsed<TimeSpan.FromSeconds(8))
                await Task.Delay(250);
            if(game==launched && !launched.HasExited) launched.Kill();
        }
        catch (System.ComponentModel.Win32Exception)
        {
            if(game==launched)SetStatus("Güncelleme hazır. Oyun henüz kapatılamadı.");
        }
        catch (InvalidOperationException)
        {
            if(game==launched)SetStatus("Güncelleme hazır. Oyun henüz kapatılamadı.");
        }
        finally { stoppingGame=false; }
    }

    async Task CheckUpdates()
    {
        if(updating || starting || configuring || game!=null)return;
        updating=true;
        play.Enabled=false;
        settings.Enabled=false;
        retry.Visible=false;
        string root=AppDomain.CurrentDomain.BaseDirectory;
        bool restart=false, recoverable=true;
        var patch=new PatchWindow();
        try
        {
            Hide();
            patch.Show();
            ClientUpdater.Recover(root);
            restart=await ClientUpdater.Run(root,patch,manifest => installedManifest=manifest);
            updatePending=false;
            play.Text="Oyunu başlat";
            updateRetry=false;
            SetStatus(restart ? "Başlatıcı yeniden açılıyor…" : "Oyun hazır.");
        }
        catch (Exception e)
        {
            try { ClientUpdater.Recover(root); }
            catch { recoverable=false; }
            updateRetry=true;
            retry.Visible=true;
            retry.Text="Yeniden dene";
            SetStatus(recoverable
                ? (patch.Stop.IsCancellationRequested ? "Güncelleme iptal edildi." : "Güncelleme alınamadı. " + e.Message)
                : "Oyun dosyaları geri yüklenemedi. Güncellemeyi yeniden dene.");
        }
        finally
        {
            patch.Finish();
            updating=false;
        }
        if (restart) { closing=true;Close();return; }
        play.Enabled=updatePending || (recoverable && File.Exists(Path.Combine(root,"Metin2_Release.exe")));
        settings.Enabled=true;
        Show();
        Activate();
        play.Select();
    }
    async Task Start()
    {
        if(updating || starting || configuring || game!=null || updatePending)return;
        starting=true;
        updateRetry=false;
        retry.Visible=false;play.Enabled=false;settings.Enabled=false;SetStatus("Sunucuya bağlanılıyor…");
        try
        {
            bool transportOnly=Array.IndexOf(args,"--transport-only")>=0;
            string root=AppDomain.CurrentDomain.BaseDirectory;string exe=Path.Combine(root,"Metin2_Release.exe");
            if(!transportOnly && !File.Exists(exe))throw new FileNotFoundException("Oyun dosyası bulunamadı.");
            if(bridge!=null)bridge.Dispose();bridge=new GameBridge(SetStatus);await bridge.Start();
            if(readyFile!=null)File.WriteAllText(readyFile,"{\"ready\":true,\"protocol\":\"m2dev-tcp-v1\"}");
            if(transportOnly){SetStatus("Bağlantı hazır. Tanılama modu çalışıyor.");return;}
            WriteGameLanguage(root,SelectedGameLanguage());
            game=new Process {StartInfo=new ProcessStartInfo(exe){WorkingDirectory=root,UseShellExecute=false},EnableRaisingEvents=true};
            var launched=game;
            launched.Exited+=delegate { if(!IsDisposed)BeginInvoke(new Action(() => GameExited(launched))); };
            game.Start();SetStatus("Oyun açıldı.");SendToTray();
        }
        catch(Exception ex)
        {
            if(game!=null){game.Dispose();game=null;}
            if(bridge!=null){bridge.Dispose();bridge=null;}
            SetStatus("Oyun başlatılamadı. "+ex.Message);retry.Visible=true;play.Enabled=true;settings.Enabled=true;
        }
        finally { starting=false; }
    }

    void GameExited(Process launched)
    {
        if(game!=launched)return;
        int code=launched.ExitCode;
        game=null;
        launched.Dispose();
        if(bridge!=null){bridge.Dispose();bridge=null;}
        tray.Visible=false;
        RestoreLauncher();
        play.Enabled=true;
        settings.Enabled=true;
        retry.Visible=!updatePending && code!=0;
        play.Text=updatePending ? "Güncelle" : "Oyunu başlat";
        SetStatus(updatePending ? "Yeni güncelleme hazır." :
            (code==0 ? "Oyun hazır." : "Oyun kapandı. Windows çıkış kodu " + code + "."));
    }
}

static class Program
{
    [STAThread] static void Main(string[] args)
    {
        int parent;
        if (args.Length==3 && args[0]=="--replace-launcher" && int.TryParse(args[1],out parent))
        {
            ClientUpdater.ReplaceLauncher(parent,args[2]);
            return;
        }
        bool created;
        using(var mutex=new Mutex(true,"Local\\Droopshipping.M2Dev.Launcher",out created))
        {
            if(!created){MessageBox.Show("Başlatıcı zaten açık.",GameBrand.Name);return;}
            Application.EnableVisualStyles();Application.SetCompatibleTextRenderingDefault(false);Application.Run(new LauncherForm(args));
            mutex.ReleaseMutex();
        }
    }
}
