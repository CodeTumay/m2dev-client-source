using System;
using System.Collections.Generic;
using System.Collections.Concurrent;
using System.Diagnostics;
using System.Drawing;
using System.Globalization;
using System.IO;
using System.Net;
using System.Net.Sockets;
using System.Net.WebSockets;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;
using System.Web.Script.Serialization;

sealed class GameBridge : IDisposable
{
    const string Endpoint = "wss://oyun.droopshipping.com.tr";
    const string Protocol = "m2dev-tcp-v1";
    readonly int[] ports = {11000,11011,11012,11013,11991};
    readonly string[] paths = {"/v1/auth","/v1/ch1/core1","/v1/ch1/core2","/v1/ch1/core3","/v1/ch99/core1"};
    readonly List<TcpListener> listeners = new List<TcpListener>();
    readonly ConcurrentDictionary<TcpClient,byte> clients = new ConcurrentDictionary<TcpClient,byte>();
    readonly CancellationTokenSource lifetime = new CancellationTokenSource();
    readonly Action<string> status;
    public GameBridge(Action<string> status) { this.status=status; }
    public async Task Start()
    {
        ServicePointManager.SecurityProtocol = SecurityProtocolType.Tls12;
        var req=(HttpWebRequest)WebRequest.Create("https://oyun.droopshipping.com.tr/healthz");
        req.UserAgent="M2DevLauncher/1.0";req.Timeout=15000;req.ReadWriteTimeout=15000;req.Proxy=null;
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
    readonly Button play=new Button(); readonly ComboBox languages=new ComboBox(); readonly CheckBox windowed=new CheckBox();
    readonly ComboBox resolutions=new ComboBox();
    readonly Dictionary<string,NumericUpDown> numeric=new Dictionary<string,NumericUpDown>(StringComparer.OrdinalIgnoreCase);
    readonly Dictionary<string,CheckBox> toggles=new Dictionary<string,CheckBox>(StringComparer.OrdinalIgnoreCase);
    readonly Panel advanced=new Panel();
    static readonly string[] localeIds={"tr","en","de","fr","es","it","pl","pt","br","ru","ro","nl","cz","dk","gr","hu","ae"};
    static readonly string[] localeNames={"Türkçe","English","Deutsch","Français","Español","Italiano","Polski","Português","Português (Brasil)","Русский","Română","Nederlands","Čeština","Dansk","Ελληνικά","Magyar","العربية"};
    GameBridge bridge;Process game;bool closing, updating, updateRetry;string readyFile;
    public LauncherForm(string[] args)
    {
        this.args=args;Text="M2Dev — Oyun Başlatıcı";ClientSize=new Size(500,454);FormBorderStyle=FormBorderStyle.FixedDialog;
        MaximizeBox=false;StartPosition=FormStartPosition.CenterScreen;Font=new Font("Segoe UI",10);
        var title=new Label {Text="M2Dev",Font=new Font("Segoe UI",20,FontStyle.Bold),Location=new Point(24,15),AutoSize=true};
        status.SetBounds(24,65,430,45);status.Text="Oyun dosyaları kontrol ediliyor…";
        Controls.Add(new Label{Text="Oyun dili",Location=new Point(25,112),AutoSize=true});
        Controls.Add(new Label{Text="Çözünürlük",Location=new Point(252,112),AutoSize=true});
        languages.DropDownStyle=ComboBoxStyle.DropDownList;languages.Items.AddRange(localeNames);languages.SetBounds(24,136,205,26);
        resolutions.DropDownStyle=ComboBoxStyle.DropDownList;resolutions.Items.AddRange(new object[]{"800 x 600","1024 x 768","1280 x 720","1280 x 800","1366 x 768","1600 x 900","1920 x 1080","2560 x 1440"});
        resolutions.SetBounds(251,136,205,26);
        windowed.SetBounds(24,175,220,24);windowed.Text="Pencere modu";
        retry.SetBounds(195,409,133,32);retry.Text="Yeniden dene";retry.Visible=false;retry.Click+=async delegate { if (updateRetry) await CheckUpdates(); else await Start(); };
        play.SetBounds(345,409,130,32);play.Text="Oyunu başlat";play.Click+=async delegate { await Start(); };
        advanced.SetBounds(24,204,452,192);advanced.AutoScroll=true;advanced.BorderStyle=BorderStyle.FixedSingle;
        AddNumber("BPP","Renk derinliği",16,32,32,0,16);
        AddNumber("FREQUENCY","Yenileme hızı (Hz)",0,360,60,0,1);
        AddNumber("GAMMA","Parlaklık",0,4,1,0,1);
        AddNumber("VISIBILITY","Görüş mesafesi",0,5,3,0,1);
        AddNumber("MUSIC_VOLUME","Müzik sesi",0,1,0,2,0.05m);
        AddNumber("VOICE_VOLUME","Efekt sesi",0,1,0,2,0.05m);
        AddNumber("SHADOW_LEVEL","Gölge kalitesi",0,5,3,0,1);
        AddNumber("FOG_LEVEL","Sis seviyesi",0,2,2,0,1);
        AddNumber("SOFTWARE_TILING","Arazi işleme (0 GPU, 1 CPU, 2 otomatik)",0,2,2,0,1);
        AddNumber("PRE_LOADING_DELAY_TIME","Başlangıç ön yükleme süresi",0,120,20,0,1);
        AddToggle("SOFTWARE_CURSOR","Yazılım imleci",false);
        AddToggle("OBJECT_CULLING","Görünmeyen nesneleri ayıkla",true);
        AddToggle("DECOMPRESSED_TEXTURE","Sıkıştırılmamış dokular",false);
        AddToggle("USE_DEFAULT_IME","Windows giriş yöntemini kullan",false);
        AddToggle("NO_SOUND_CARD","Sesi tamamen kapat",false);
        AddToggle("VIEW_CHAT","Sohbeti göster",true);
        AddToggle("ALWAYS_VIEW_NAME","Karakter adlarını göster",true);
        AddToggle("SHOW_DAMAGE","Hasar sayılarını göster",true);
        AddToggle("SHOW_SALESTEXT","Pazar tabelalarını göster",true);
        Controls.AddRange(new Control[]{title,status,retry,play,languages,resolutions,windowed,advanced});
        ReadSettings();
        Shown+=async delegate {
            if(Array.IndexOf(args,"--transport-only")>=0) await Start();
            else await CheckUpdates();
        };
        FormClosing+=delegate(object sender,FormClosingEventArgs e) {
            if(updating) { e.Cancel=true;return; }
            if(game!=null && !game.HasExited && !closing) { e.Cancel=true;WindowState=FormWindowState.Minimized;return; }
            if(bridge!=null)bridge.Dispose();
        };
        for(int i=0;i<args.Length-1;i++)if(args[i]=="--ready-file")readyFile=Path.GetFullPath(args[i+1]);
    }
    void AddNumber(string key,string caption,decimal min,decimal max,decimal value,int digits,decimal step)
    {
        int y=8+(numeric.Count+toggles.Count)*27;
        var label=new Label{Text=caption,Location=new Point(9,y+3),AutoSize=true};
        var control=new NumericUpDown{Minimum=min,Maximum=max,Value=value,DecimalPlaces=digits,Increment=step};
        control.SetBounds(332,y,91,24);
        numeric.Add(key,control);advanced.Controls.Add(label);advanced.Controls.Add(control);
    }
    void AddToggle(string key,string caption,bool enabled)
    {
        int y=8+(numeric.Count+toggles.Count)*27;
        var control=new CheckBox{Text=caption,Checked=enabled};control.SetBounds(9,y,395,22);
        toggles.Add(key,control);advanced.Controls.Add(control);
    }
    string Config(string name) { return Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"config",name); }
    void ReadSettings()
    {
        var locale=Config("locale.cfg");
        var selected=File.Exists(locale)?File.ReadAllText(locale).Trim():"tr";
        int index=Array.IndexOf(localeIds,selected);
        languages.SelectedIndex=index<0?0:index;
        string width="1024",height="768";
        windowed.Checked=true;
        string config=Config("metin2.cfg");
        string legacy=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"metin2.cfg");
        if(File.Exists(legacy)&&(!File.Exists(config)||File.GetLastWriteTimeUtc(legacy)>File.GetLastWriteTimeUtc(config))) config=legacy;
        if(File.Exists(config))foreach(var line in File.ReadAllLines(config))
        {
            var fields=line.Split(new[]{' ','\t'},StringSplitOptions.RemoveEmptyEntries);
            if(fields.Length<2)continue;
            switch(fields[0].ToUpperInvariant())
            {
                case "WIDTH": width=fields[1];break;
                case "HEIGHT": height=fields[1];break;
                case "WINDOWED": windowed.Checked=fields[1]=="1";break;
            }
            NumericUpDown number; CheckBox toggle; decimal value;
            if(numeric.TryGetValue(fields[0],out number)&&decimal.TryParse(fields[1],NumberStyles.Number,CultureInfo.InvariantCulture,out value))
                number.Value=Math.Max(number.Minimum,Math.Min(number.Maximum,value));
            if(toggles.TryGetValue(fields[0],out toggle))toggle.Checked=fields[1]=="1";
        }
        string size=width+" x "+height;
        if(!resolutions.Items.Contains(size))resolutions.Items.Add(size);
        resolutions.SelectedItem=size;
    }
    void WriteSettings()
    {
        Directory.CreateDirectory(Path.GetDirectoryName(Config("locale.cfg")));
        File.WriteAllText(Config("locale.cfg"),localeIds[languages.SelectedIndex]+Environment.NewLine,Encoding.ASCII);
        string file=Config("metin2.cfg");
        var size=resolutions.Text.Split('x');
        var revised=new List<string>();
        if(File.Exists(file))foreach(var line in File.ReadAllLines(file))
        {
            var parts=line.Split(new[]{' ','\t'},StringSplitOptions.RemoveEmptyEntries);
            if(parts.Length!=2)continue;
            string key=parts[0].ToUpperInvariant();
            if(key!="WIDTH"&&key!="HEIGHT"&&key!="WINDOWED"&&!numeric.ContainsKey(key)&&!toggles.ContainsKey(key)) revised.Add(line);
        }
        revised.Add("WIDTH\t"+size[0].Trim());revised.Add("HEIGHT\t"+size[1].Trim());
        revised.Add("WINDOWED\t"+(windowed.Checked?"1":"0"));
        foreach(var pair in numeric)revised.Add(pair.Key+"\t"+pair.Value.Value.ToString(CultureInfo.InvariantCulture));
        foreach(var pair in toggles)revised.Add(pair.Key+"\t"+(pair.Value.Checked?"1":"0"));
        File.WriteAllLines(file,revised,new UTF8Encoding(false));
    }
    void SetStatus(string text)
    {
        if(IsDisposed)return;
        if(InvokeRequired){BeginInvoke(new Action<string>(SetStatus),text);return;}
        status.Text=text;
        try { File.AppendAllText(Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"launcher.log"),DateTime.Now.ToString("s")+" "+text+Environment.NewLine,Encoding.UTF8); } catch { }
    }
    async Task CheckUpdates()
    {
        updating=true;
        play.Enabled=false;
        retry.Visible=false;
        string root=AppDomain.CurrentDomain.BaseDirectory;
        bool restart=false, recoverable=true;
        var patch=new PatchWindow();
        try
        {
            patch.Show(this);
            ClientUpdater.Recover(root);
            restart=await ClientUpdater.Run(root,patch);
            updateRetry=false;
            SetStatus(restart ? "Başlatıcı yeniden açılıyor…" : "Oyun hazır. Dil ve ekran ayarlarını seçebilirsin.");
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
        play.Enabled=recoverable && File.Exists(Path.Combine(root,"Metin2_Release.exe"));
    }
    async Task Start()
    {
        retry.Visible=false;play.Enabled=false;SetStatus("Sunucuya bağlanılıyor…");
        try
        {
            if(bridge!=null)bridge.Dispose();bridge=new GameBridge(SetStatus);await bridge.Start();
            if(readyFile!=null)File.WriteAllText(readyFile,"{\"ready\":true,\"protocol\":\"m2dev-tcp-v1\"}");
            if(Array.IndexOf(args,"--transport-only")>=0){SetStatus("Bağlantı hazır. Tanılama modu çalışıyor.");return;}
            WriteSettings();
            string root=AppDomain.CurrentDomain.BaseDirectory;string exe=Path.Combine(root,"Metin2_Release.exe");
            if(!File.Exists(exe))throw new FileNotFoundException("Metin2_Release.exe bulunamadı. Paketi tamamen çıkarın.");
            game=new Process {StartInfo=new ProcessStartInfo(exe){WorkingDirectory=root,UseShellExecute=false},EnableRaisingEvents=true};
            game.Exited+=delegate {if(!IsDisposed)BeginInvoke(new Action(delegate {closing=true;Close();}));};
            game.Start();SetStatus("Oyun açıldı. Oyun açıkken bağlantı çalışmaya devam eder.");WindowState=FormWindowState.Minimized;
        }
        catch(Exception ex)
        {
            if(bridge!=null)bridge.Dispose();SetStatus("Oyun başlatılamadı: "+ex.Message);retry.Visible=true;play.Enabled=true;
        }
    }
}

static class Program
{
    [STAThread] static void Main(string[] args)
    {
        int parent;
        if (args.Length==2 && args[0]=="--replace-launcher" && int.TryParse(args[1],out parent))
        {
            ClientUpdater.ReplaceLauncher(parent);
            return;
        }
        bool created;
        using(var mutex=new Mutex(true,"Local\\Droopshipping.M2Dev.Launcher",out created))
        {
            if(!created){MessageBox.Show("Başlatıcı zaten açık.","M2Dev");return;}
            Application.EnableVisualStyles();Application.SetCompatibleTextRenderingDefault(false);Application.Run(new LauncherForm(args));
            mutex.ReleaseMutex();
        }
    }
}
