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

[assembly: AssemblyTitle("Metin2 Origins Launcher")]
[assembly: AssemblyProduct("Metin2 Origins")]
[assembly: AssemblyDescription("Metin2 Origins — Golden Age oyun başlatıcısı")]

static class GameBrand
{
    public const string Name = "Metin2 Origins";
    public const string Server = "Golden Age";
    public const string Website = "https://metin2origins.online/";
}

sealed class GameBridge : IDisposable
{
    const string Endpoint = "wss://oyun.droopshipping.com.tr";
    const string Protocol = "m2dev-tcp-v1";
    readonly int[] ports = {17105,13088,13098,13099,28000,28001,28002,28100,28101,28102,28200,28201,28202,28300,28301,28302};
    readonly string[] paths = {"/v1/mt2009/17105","/v1/mt2009/13088","/v1/mt2009/13098","/v1/mt2009/13099","/v1/mt2009/28000","/v1/mt2009/28001","/v1/mt2009/28002","/v1/mt2009/28100","/v1/mt2009/28101","/v1/mt2009/28102","/v1/mt2009/28200","/v1/mt2009/28201","/v1/mt2009/28202","/v1/mt2009/28300","/v1/mt2009/28301","/v1/mt2009/28302"};
    readonly List<TcpListener> listeners = new List<TcpListener>();
    readonly Dictionary<int,int> localPorts = new Dictionary<int,int>();
    readonly ConcurrentDictionary<TcpClient,byte> clients = new ConcurrentDictionary<TcpClient,byte>();
    readonly CancellationTokenSource lifetime = new CancellationTokenSource();
    readonly Action<string> status;
    readonly bool dynamicPorts;
    public GameBridge(Action<string> status,bool dynamicPorts) { this.status=status;this.dynamicPorts=dynamicPorts; }

    public static bool ClientSupportsDynamicPorts(string path)
    {
        var bytes=File.ReadAllBytes(path);
        var marker=Encoding.ASCII.GetBytes("M2O_LOOPBACK_%u\0");
        int offset=0;
        while((offset=Array.IndexOf(bytes,marker[0],offset))>=0)
        {
            if(offset+marker.Length>bytes.Length)return false;
            int i=1;
            while(i<marker.Length && bytes[offset+i]==marker[i])i++;
            if(i==marker.Length)return true;
            offset++;
        }
        return false;
    }

    public void ConfigureClient(ProcessStartInfo start)
    {
        foreach(var port in localPorts)
        {
            string key="M2O_LOOPBACK_"+port.Key.ToString(CultureInfo.InvariantCulture);
            if(dynamicPorts)start.EnvironmentVariables[key]=port.Value.ToString(CultureInfo.InvariantCulture);
            else start.EnvironmentVariables.Remove(key);
        }
    }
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
                var listener=new TcpListener(IPAddress.Loopback,dynamicPorts?0:ports[i]);
                listener.ExclusiveAddressUse=true;
                listeners.Add(listener);
                try { listener.Start(32); }
                catch(SocketException ex)
                {
                    if(!dynamicPorts && ex.SocketErrorCode==SocketError.AccessDenied)
                        throw new IOException("Bu eski istemcinin yerel bağlantı portunu Windows ayırmış. Patcher’dan güncellemeyi tamamla.",ex);
                    if(!dynamicPorts && ex.SocketErrorCode==SocketError.AddressAlreadyInUse)
                        throw new IOException("Eski istemcinin yerel "+ports[i]+" portu kullanımda. Patcher’dan güncellemeyi tamamla.",ex);
                    throw new IOException("Windows güvenli yerel oyun bağlantısını açamadı. Hata kodu: "+ex.NativeErrorCode+".",ex);
                }
                localPorts.Add(ports[i],((IPEndPoint)listener.LocalEndpoint).Port);
            }
            for(int i=0;i<listeners.Count;i++)Accept(listeners[i],paths[i]);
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
            tcp.NoDelay=true;clients.TryAdd(tcp,0);
            if(lifetime.IsCancellationRequested) {
                byte ignored;clients.TryRemove(tcp,out ignored);tcp.Close();break;
            }
            Relay(tcp,path);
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
    readonly Button play=new Button();readonly Button settings=new Button(), cancelUpdate=new Button();
    readonly ComboBox languages=new ComboBox { DropDownStyle=ComboBoxStyle.DropDownList };
    readonly FlowLayoutPanel news=new FlowLayoutPanel();
    readonly Label newsTitle=new Label();
    readonly LinkLabel advancedSettings=new LinkLabel();
    ClientUpdater.ReleaseNote[] visibleNotes=ClientUpdater.DefaultNotes;
    readonly Panel progressTrack=new Panel(), progressFill=new Panel();
    readonly Label progressCaption=new Label();
    PatchWindow patchWindow;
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
        this.args=args;Text=GameBrand.Name+" | "+GameBrand.Server;ClientSize=new Size(920,530);FormBorderStyle=FormBorderStyle.FixedDialog;
        MaximizeBox=false;StartPosition=FormStartPosition.CenterScreen;Font=new Font("Segoe UI",10);
        BackColor=Color.FromArgb(24,21,19);ForeColor=Color.FromArgb(244,232,213);
        Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        tray.Icon=Icon;
        tray.Text=GameBrand.Name;
        tray.ContextMenuStrip=trayMenu;
        trayMenu.Items.Add("Başlatıcıyı göster",null,delegate { RestoreLauncher(); });
        tray.MouseDoubleClick+=delegate(object sender, MouseEventArgs e) {
            if(e.Button==MouseButtons.Left)RestoreLauncher();
        };
        var hero=new Panel {Bounds=new Rectangle(0,0,559,402),BackColor=Color.FromArgb(38,30,25)};
        Image banner=null;
        using(var stream=typeof(LauncherForm).Assembly.GetManifestResourceStream("Aervyron.PatcherHero"))
            if(stream!=null)using(var picture=Image.FromStream(stream))banner=new Bitmap(picture);
        hero.Paint+=delegate(object sender,PaintEventArgs paint) {
            if(banner==null)return;
            float scale=Math.Max((float)hero.Width/banner.Width,(float)hero.Height/banner.Height);
            float w=banner.Width*scale,h=banner.Height*scale;
            paint.Graphics.InterpolationMode=System.Drawing.Drawing2D.InterpolationMode.HighQualityBicubic;
            paint.Graphics.DrawImage(banner,new RectangleF((hero.Width-w)/2,(hero.Height-h)/2,w,h));
            using(var shade=new System.Drawing.Drawing2D.LinearGradientBrush(hero.ClientRectangle,Color.FromArgb(195,20,15,13),Color.FromArgb(0,20,15,13),0f))
                paint.Graphics.FillRectangle(shade,hero.ClientRectangle);
        };
        hero.Disposed+=delegate { if(banner!=null)banner.Dispose(); };
        var title=HeroText(GameBrand.Name.ToUpperInvariant(),"Georgia",31,27,197,Color.FromArgb(255,241,215));
        var server=HeroText(GameBrand.Server.ToUpperInvariant(),"Georgia",24,30,254,Color.FromArgb(234,190,126));
        var era=HeroText("2009","Georgia",15,31,298,Color.FromArgb(255,241,215));
        var levels=HeroText("LEVEL 1 — 99","Segoe UI",10,32,329,Color.FromArgb(244,224,192));
        var motto=HeroText("RETURN TO THE GOLDEN DAYS","Segoe UI",10,32,353,Color.FromArgb(234,190,126));
        hero.Controls.AddRange(new Control[]{title,server,era,levels,motto});
        var sidebar=new Panel {Bounds=new Rectangle(559,0,361,402),BackColor=Color.FromArgb(33,28,25)};
        var languageLabel=new Label {Text="Oyun dili",AutoSize=true,Location=new Point(22,26),ForeColor=Color.FromArgb(205,193,179)};
        languages.SetBounds(232,20,105,27);
        languages.AccessibleName=languageLabel.Text;
        newsTitle.Text="Yenilikler";newsTitle.Font=new Font("Georgia",22,FontStyle.Bold);
        newsTitle.AutoSize=true;newsTitle.Location=new Point(19,65);
        news.SetBounds(21,115,319,266);
        news.FlowDirection=FlowDirection.TopDown;
        news.WrapContents=false;news.AutoScroll=true;news.TabStop=true;
        sidebar.Controls.AddRange(new Control[]{languageLabel,languages,newsTitle,news});
        status.SetBounds(24,421,532,28);status.AutoEllipsis=true;status.Text="Oyun dosyaları kontrol ediliyor…";
        progressCaption.SetBounds(24,479,532,23);progressCaption.AutoEllipsis=true;
        progressCaption.ForeColor=Color.FromArgb(189,175,159);
        progressTrack.SetBounds(24,458,529,6);progressTrack.BackColor=Color.FromArgb(60,49,42);
        progressFill.BackColor=Color.FromArgb(206,155,80);progressFill.Dock=DockStyle.Left;progressFill.Width=0;
        progressTrack.Controls.Add(progressFill);
        StyleButton(retry,new Rectangle(566,444,100,42),"Yeniden dene",false);
        retry.Visible=false;retry.Click+=async delegate { if (updateRetry) await CheckUpdates(); else await Start(); };
        StyleButton(cancelUpdate,retry.Bounds,"İptal",false);
        cancelUpdate.Visible=false;
        cancelUpdate.Click+=delegate {
            var patch=patchWindow;
            if(patch!=null) { patch.Stop.Cancel();cancelUpdate.Enabled=false; }
        };
        StyleButton(settings,new Rectangle(673,444,88,42),"Ayarlar",false);
        settings.Enabled=false;settings.Click+=async delegate { await OpenSettings(); };
        StyleButton(play,new Rectangle(768,444,128,42),"Oyunu başlat",true);
        play.Enabled=false;play.Click+=async delegate {
            if(updatePending) await CheckUpdates();
            else await Start();
        };
        languages.Items.AddRange(new object[]{"Türkçe","English"});
        languages.SelectedIndex=ReadGameLanguage(AppDomain.CurrentDomain.BaseDirectory)=="en" ? 1 : 0;
        DrawNotes(visibleNotes);
        languages.SelectedIndexChanged+=delegate {
            try { SaveGameLanguage(AppDomain.CurrentDomain.BaseDirectory,SelectedGameLanguage()); }
            catch(Exception ex) { MessageBox.Show(this,ex.Message,"Oyun dili",MessageBoxButtons.OK,MessageBoxIcon.Warning); }
            DrawNotes(visibleNotes);
        };
        advancedSettings.SetBounds(566,493,101,25);
        advancedSettings.LinkColor=Color.FromArgb(234,190,126);
        advancedSettings.TabStop=true;
        advancedSettings.LinkClicked+=delegate { OpenAdvancedSettings(); };
        var website = new LinkLabel {
            Text = "metin2origins.online", AccessibleName = "metin2origins.online",
            Bounds = new Rectangle(673, 493, 223, 25), TextAlign = ContentAlignment.MiddleRight,
            LinkColor = Color.FromArgb(234, 190, 126), ActiveLinkColor = Color.FromArgb(255, 241, 215),
            TabStop = true
        };
        website.LinkClicked += delegate {
            try {
                using (Process.Start(new ProcessStartInfo(GameBrand.Website) { UseShellExecute = true })) { }
            }
            catch (System.ComponentModel.Win32Exception) {
                MessageBox.Show(this, GameBrand.Website, GameBrand.Name, MessageBoxButtons.OK, MessageBoxIcon.Information);
            }
        };
        Controls.AddRange(new Control[]{hero,sidebar,status,progressTrack,progressCaption,cancelUpdate,retry,settings,play,advancedSettings,website});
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
            if(updating || starting || configuring) {
                if(updating && patchWindow!=null)patchWindow.Stop.Cancel();
                e.Cancel=true;return;
            }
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

    static Label HeroText(string text,string family,float size,int x,int y,Color color)
    {
        return new Label {Text=text,Font=new Font(family,size,FontStyle.Bold),ForeColor=color,
            BackColor=Color.Transparent,AutoSize=true,Location=new Point(x,y)};
    }

    static void StyleButton(Button button,Rectangle bounds,string caption,bool primary)
    {
        button.Bounds=bounds;button.Text=caption;button.FlatStyle=FlatStyle.Flat;
        button.FlatAppearance.BorderColor=primary?Color.FromArgb(227,172,91):Color.FromArgb(111,87,66);
        button.FlatAppearance.MouseOverBackColor=primary?Color.FromArgb(155,57,37):Color.FromArgb(64,48,39);
        button.BackColor=primary?Color.FromArgb(123,42,28):Color.FromArgb(49,37,32);
        button.ForeColor=Color.FromArgb(255,235,209);
        button.Font=new Font("Segoe UI",10,FontStyle.Bold);
    }

    void DrawNotes(ClientUpdater.ReleaseNote[] releases)
    {
        visibleNotes=releases;
        bool english=SelectedGameLanguage()=="en";
        newsTitle.Text=english?"Release notes":"Sürüm notları";
        news.AccessibleName=newsTitle.Text;
        advancedSettings.Text=english?"Advanced":"Gelişmiş";
        news.SuspendLayout();
        try
        {
            while(news.Controls.Count>0)news.Controls[0].Dispose();
            foreach(var release in releases)
            {
                string version=(english?"Version ":"Sürüm ")+release.version;
                var row=new Button {Size=new Size(news.ClientSize.Width-SystemInformation.VerticalScrollBarWidth-2,51),
                    Margin=new Padding(0,0,0,5),Text=version+"  ·  "+(english?release.titleEn:release.titleTr),
                    TextAlign=ContentAlignment.MiddleLeft,Padding=new Padding(8,0,8,0),TabStop=true,
                    AutoEllipsis=true,FlatStyle=FlatStyle.Flat,Font=new Font("Segoe UI",9,FontStyle.Bold),
                    BackColor=Color.FromArgb(44,36,31),ForeColor=Color.FromArgb(255,235,209)};
                row.FlatAppearance.BorderColor=Color.FromArgb(104,74,48);
                row.Click+=delegate { ShowReleaseNote(release); };
                news.Controls.Add(row);
            }
        }
        finally { news.ResumeLayout(true); }
    }

    void UpdateReleaseNotes(ClientUpdater.Manifest manifest)
    {
        var updated=ClientUpdater.ValidNotes(manifest.releaseNotes);
        if(updated.Length==0 || (visibleNotes.Length>0 && updated[0].version<visibleNotes[0].version))return;
        if(updated.Length==visibleNotes.Length && updated.Zip(visibleNotes,(a,b)=>a.version==b.version &&
            a.titleTr==b.titleTr && a.titleEn==b.titleEn &&
            a.descriptionTr==b.descriptionTr && a.descriptionEn==b.descriptionEn).All(same=>same))return;
        DrawNotes(updated);
    }

    void ShowReleaseNote(ClientUpdater.ReleaseNote release)
    {
        bool english=SelectedGameLanguage()=="en";
        using(var dialog=new Form())
        {
            dialog.Text=(english?"Version ":"Sürüm ")+release.version;
            dialog.StartPosition=FormStartPosition.CenterParent;
            dialog.ClientSize=new Size(492,278);
            dialog.FormBorderStyle=FormBorderStyle.FixedDialog;
            dialog.MinimizeBox=dialog.MaximizeBox=false;
            dialog.BackColor=Color.FromArgb(33,28,25);
            dialog.ForeColor=Color.FromArgb(244,232,213);
            var title=new Label {Bounds=new Rectangle(22,18,448,29),Text=english?release.titleEn:release.titleTr,
                Font=new Font("Segoe UI",13,FontStyle.Bold),AutoEllipsis=true};
            var details=new TextBox {Bounds=new Rectangle(22,57,448,153),Multiline=true,ReadOnly=true,
                ScrollBars=ScrollBars.Vertical,Text=english?release.descriptionEn:release.descriptionTr,
                Font=new Font("Segoe UI",10),BackColor=Color.FromArgb(44,36,31),ForeColor=dialog.ForeColor};
            var close=new Button {DialogResult=DialogResult.OK};
            StyleButton(close,new Rectangle(357,223,113,36),english?"Close":"Kapat",false);
            dialog.Controls.AddRange(new Control[]{title,details,close});
            dialog.AcceptButton=dialog.CancelButton=close;
            dialog.Shown+=delegate { close.Focus(); };
            dialog.ShowDialog(this);
        }
    }

    void OpenAdvancedSettings()
    {
        if(configuring || updating || starting || game!=null)return;
        configuring=true;
        try { LauncherSettings.Edit(this,PrepareGameConfig(AppDomain.CurrentDomain.BaseDirectory),SelectedGameLanguage()=="en"); }
        catch(Exception error) { MessageBox.Show(this,error.Message,advancedSettings.Text,MessageBoxButtons.OK,MessageBoxIcon.Warning); }
        finally { configuring=false; }
    }

    void SetPatchProgress(string file,long bytes,long total)
    {
        var fraction=total<=0?0:Math.Min(1,(double)bytes/total);
        progressFill.Width=(int)Math.Round(progressTrack.Width*fraction);
        progressCaption.Text=string.Format("{0}  ·  {1:N1} / {2:N1} MB  ·  {3:0%}",file,bytes/1048576.0,total/1048576.0,fraction);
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

    static async Task RunNativeConfig(string root,string language)
    {
        string executable=await ClientUpdater.EnsureConfigTool(root,language);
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
            string configPath=Path.Combine(root,"game1.cfg");
            var beforeConfig=File.ReadAllLines(configPath);
            DateTime beforeWrite=File.GetLastWriteTimeUtc(configPath);
            await RunNativeConfig(root,SelectedGameLanguage());
            bool savedDisplay=File.GetLastWriteTimeUtc(configPath)!=beforeWrite ||
                !File.ReadAllLines(configPath).SequenceEqual(beforeConfig);
            if(savedDisplay)
            {
                LauncherSettings.KeepAdvancedSettings(configPath,beforeConfig);
                LauncherSettings.ApplySavedDisplay(configPath);
            }
            var saved=File.ReadLines(Path.Combine(root,"game1.cfg")).LastOrDefault(IsLanguageSetting);
            if(saved!=null)
            {
                var fields=saved.Split(new[]{' ','\t'},StringSplitOptions.RemoveEmptyEntries);
                if(fields.Length==2)languages.SelectedIndex=fields[1].Equals("en",StringComparison.OrdinalIgnoreCase) ? 1 : 0;
            }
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
            UpdateReleaseNotes(latest);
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
        var patch=new PatchWindow(SetStatus,SetPatchProgress);
        patchWindow=patch;
        cancelUpdate.Visible=cancelUpdate.Enabled=true;
        progressFill.Width=0;
        progressCaption.Text="";
        try
        {
            ClientUpdater.Recover(root);
            restart=await ClientUpdater.Run(root,patch,manifest => { installedManifest=manifest;UpdateReleaseNotes(manifest); });
            updatePending=false;
            play.Text="Oyunu başlat";
            updateRetry=false;
            progressFill.Width=progressTrack.Width;
            progressCaption.Text="Oyun dosyaları güncel";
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
            cancelUpdate.Visible=false;
            patchWindow=null;
            patch.Dispose();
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
            bool dynamicPorts=transportOnly || await Task.Run(() => GameBridge.ClientSupportsDynamicPorts(exe));
            if(bridge!=null)bridge.Dispose();
            bridge=new GameBridge(SetStatus,dynamicPorts);
            await bridge.Start();
            if(readyFile!=null)File.WriteAllText(readyFile,"{\"ready\":true,\"protocol\":\"m2dev-tcp-v1\",\"dynamicPorts\":"+(dynamicPorts?"true":"false")+"}");
            if(transportOnly){SetStatus("Bağlantı hazır. Tanılama modu çalışıyor.");return;}
            WriteGameLanguage(root,SelectedGameLanguage());
            var start=new ProcessStartInfo(exe){WorkingDirectory=root,UseShellExecute=false};
            bridge.ConfigureClient(start);
            game=new Process {StartInfo=start,EnableRaisingEvents=true};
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
