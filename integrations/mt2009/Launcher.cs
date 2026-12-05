using System;
using System.Collections.Generic;
using System.Collections.Concurrent;
using System.Diagnostics;
using System.Drawing;
using System.Globalization;
using System.IO;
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
    readonly Form settingsDialog=new Form();
    readonly ComboBox languages=new ComboBox(), frequency=new ComboBox();
    readonly RadioButton windowed=new RadioButton(), fullscreen=new RadioButton();
    readonly RadioButton gameIme=new RadioButton(), externalIme=new RadioButton();
    readonly ComboBox resolutions=new ComboBox();
    readonly Dictionary<string,NumericUpDown> numeric=new Dictionary<string,NumericUpDown>(StringComparer.OrdinalIgnoreCase);
    readonly Dictionary<string,ComboBox> choices=new Dictionary<string,ComboBox>(StringComparer.OrdinalIgnoreCase);
    readonly Dictionary<string,Tuple<CheckBox,TrackBar>> volume=new Dictionary<string,Tuple<CheckBox,TrackBar>>(StringComparer.OrdinalIgnoreCase);
    readonly Dictionary<string,CheckBox> toggles=new Dictionary<string,CheckBox>(StringComparer.OrdinalIgnoreCase);
    static readonly string[] localeIds={"tr","en"};
    static readonly string[] localeNames={"Türkçe","English"};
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
        trayMenu.Items.Add(UiLanguage.Text("Başlatıcıyı göster"),null,delegate { RestoreLauncher(); });
        tray.MouseDoubleClick+=delegate(object sender, MouseEventArgs e) {
            if(e.Button==MouseButtons.Left)RestoreLauncher();
        };
        var title=new Label {Text="AERVYRON",Font=new Font("Georgia",22,FontStyle.Bold),Location=new Point(59,14),AutoSize=true};
        var emblem=new PictureBox { Image=Icon.ToBitmap(),SizeMode=PictureBoxSizeMode.CenterImage };
        emblem.SetBounds(17,14,34,40);
        status.SetBounds(19,59,392,39);status.Text="Oyun dosyaları kontrol ediliyor…";
        retry.SetBounds(19,102,113,31);retry.Text="Yeniden dene";retry.Visible=false;retry.Click+=async delegate { if (updateRetry) await CheckUpdates(); else await Start(); };
        settings.SetBounds(185,102,84,31);settings.Text="Ayarlar";settings.Enabled=false;settings.Click+=delegate { OpenSettings(); };
        play.SetBounds(278,102,133,31);play.Text="Oyunu başlat";play.Enabled=false;play.Click+=async delegate {
            if(updatePending) await CheckUpdates();
            else await Start();
        };
        Controls.AddRange(new Control[]{emblem,title,status,retry,settings,play});
        AcceptButton=play;
        BuildSettingsDialog();
        UiLanguage.Apply(this);
        UiLanguage.Apply(settingsDialog);
        updateTimer.Tick+=async delegate { await LookForUpdate(); };
        Shown+=async delegate {
            if(Array.IndexOf(args,"--transport-only")>=0) await Start();
            else {
                await CheckUpdates();
                if(!IsDisposed && !closing) updateTimer.Start();
            }
        };
        FormClosing+=delegate(object sender,FormClosingEventArgs e) {
            if(updating || starting) { e.Cancel=true;return; }
            if(game!=null && !game.HasExited && !closing) { e.Cancel=true;SendToTray();return; }
            if(bridge!=null)bridge.Dispose();
        };
        FormClosed+=delegate {
            updateTimer.Dispose();
            tray.Visible=false;
            tray.Dispose();
            trayMenu.Dispose();
            settingsDialog.Dispose();
        };
        for(int i=0;i<args.Length-1;i++)if(args[i]=="--ready-file")readyFile=Path.GetFullPath(args[i+1]);
    }

    void BuildSettingsDialog()
    {
        settingsDialog.Text="Ayarlar";
        settingsDialog.ClientSize=new Size(525,457);
        settingsDialog.Font=new Font("Arial",9);
        settingsDialog.Icon=Icon;
        settingsDialog.StartPosition=FormStartPosition.CenterParent;
        settingsDialog.FormBorderStyle=FormBorderStyle.FixedDialog;
        settingsDialog.MaximizeBox=false;
        settingsDialog.MinimizeBox=false;
        settingsDialog.ShowInTaskbar=false;
        var display=AddGroup("Görüntü",12,9,232,114);
        var audio=AddGroup("Ses",12,128,232,81);
        var windowMode=AddGroup("Pencere modu",254,9,259,52);
        var imeMode=AddGroup("IME modu",254,66,259,52);
        var graphics=AddGroup("Grafik",254,128,259,110);
        var other=AddGroup("Diğer ayarlar",12,245,501,163);

        resolutions.Items.AddRange(new object[]{"800 x 600","1024 x 768","1280 x 720","1280 x 800","1366 x 768","1600 x 900","1920 x 1080","2560 x 1440"});
        PlaceField(display,"Çözünürlük",resolutions,108,20,111);
        frequency.Items.AddRange(new object[]{"0","50","60","75","100","120","144","165","240","360"});
        PlaceField(display,"Frekans (Hz)",frequency,108,49,111);
        frequency.DropDownStyle=ComboBoxStyle.DropDown;
        frequency.MaxLength=3;
        AddChoice(display,"GAMMA","Parlaklık",1,108,78,111,"0","1","2","3","4");
        AddVolume(audio,"MUSIC_VOLUME","Müzik",18);
        AddVolume(audio,"VOICE_VOLUME","Efekt",47);
        AddRadio(windowMode,windowed,"Pencere",13);
        AddRadio(windowMode,fullscreen,"Tam ekran",130);
        AddRadio(imeMode,gameIme,"Oyun IME",13);
        AddRadio(imeMode,externalIme,"Windows IME",130);
        AddChoice(graphics,"FOG_LEVEL","Sis",2,117,20,127,"0","1","2");
        AddChoice(graphics,"SOFTWARE_TILING","Arazi işleme",2,117,49,127,"GPU","CPU","Otomatik");
        AddChoice(graphics,"SHADOW_LEVEL","Gölge",3,117,78,127,"Kapalı","Zemin","Zemin ve karakter","Tümü","Yüksek","En yüksek");
        AddToggle(settingsDialog,"SOFTWARE_CURSOR","Yazılım imlecini kullan",false,16,215);

        languages.Items.AddRange(localeNames);
        PlaceField(other,"Oyun dili",languages,132,22,108);
        AddNumber(other,"BPP","Renk derinliği",16,32,32,16,52);
        AddNumber(other,"VISIBILITY","Görüş mesafesi",0,5,3,1,82);
        AddNumber(other,"PRE_LOADING_DELAY_TIME","Ön yükleme (sn)",0,120,20,1,112);
        AddToggle(other,"OBJECT_CULLING","Görünmeyen nesneleri ayıkla",true,253,19);
        AddToggle(other,"DECOMPRESSED_TEXTURE","Sıkıştırılmamış dokular",false,253,38);
        AddToggle(other,"NO_SOUND_CARD","Sesi tamamen kapat",false,253,57);
        AddToggle(other,"VIEW_CHAT","Sohbeti göster",true,253,76);
        AddToggle(other,"ALWAYS_VIEW_NAME","Karakter adlarını göster",true,253,95);
        AddToggle(other,"SHOW_DAMAGE","Hasar sayılarını göster",true,253,114);
        AddToggle(other,"SHOW_SALESTEXT","Pazar tabelalarını göster",true,253,133);
        var save=new Button {Text="Tamam",DialogResult=DialogResult.OK};
        var cancel=new Button {Text="İptal",DialogResult=DialogResult.Cancel};
        save.SetBounds(167,420,88,26);
        cancel.SetBounds(270,420,88,26);
        settingsDialog.AcceptButton=save;
        settingsDialog.CancelButton=cancel;
        settingsDialog.Controls.AddRange(new Control[]{save,cancel});
    }

    GroupBox AddGroup(string caption,int x,int y,int width,int height)
    {
        var group=new GroupBox {Text=caption,Bounds=new Rectangle(x,y,width,height)};
        settingsDialog.Controls.Add(group);
        return group;
    }

    static void PlaceField(Control group,string caption,Control field,int x,int y,int width)
    {
        var label=new Label {Text=caption,AutoSize=true,Location=new Point(12,y+4)};
        var combo=field as ComboBox;
        if(combo!=null) combo.DropDownStyle=ComboBoxStyle.DropDownList;
        field.AccessibleName=caption;
        field.SetBounds(x,y,width,23);
        group.Controls.Add(label);
        group.Controls.Add(field);
    }

    static void AddRadio(Control group,RadioButton button,string caption,int x)
    {
        button.Text=caption;
        button.SetBounds(x,19,116,21);
        group.Controls.Add(button);
    }

    void AddChoice(Control group,string key,string caption,int value,int x,int y,int width,params string[] items)
    {
        var control=new ComboBox {Tag=value};
        control.Items.AddRange(items);
        PlaceField(group,caption,control,x,y,width);
        choices.Add(key,control);
    }

    void AddVolume(Control group,string key,string caption,int y)
    {
        var label=new Label {Text=caption,AutoSize=true,Location=new Point(12,y+5)};
        var enabled=new CheckBox {AccessibleName=caption+" sesi açık"};
        enabled.SetBounds(68,y+2,20,22);
        var slider=new TrackBar {Maximum=100,TickFrequency=10,SmallChange=5,LargeChange=10,AutoSize=false,AccessibleName=caption+" ses düzeyi"};
        slider.SetBounds(91,y,128,26);
        enabled.CheckedChanged+=delegate {
            slider.Enabled=enabled.Checked;
            if(enabled.Checked && slider.Value==0)slider.Value=50;
        };
        volume.Add(key,Tuple.Create(enabled,slider));
        group.Controls.AddRange(new Control[]{label,enabled,slider});
    }

    void AddNumber(Control group,string key,string caption,decimal min,decimal max,decimal value,decimal step,int y)
    {
        var control=new NumericUpDown {Minimum=min,Maximum=max,Value=value,Tag=value,Increment=step};
        PlaceField(group,caption,control,132,y,108);
        numeric.Add(key,control);
    }

    void AddToggle(Control group,string key,string caption,bool enabled,int x,int y)
    {
        var control=new CheckBox {Text=caption,Checked=enabled,Tag=enabled};
        control.SetBounds(x,y,234,20);
        toggles.Add(key,control);
        group.Controls.Add(control);
    }

    void OpenSettings()
    {
        try
        {
            ReadSettings();
            if(settingsDialog.ShowDialog(this)==DialogResult.OK)
            {
                bool changed=UiLanguage.English != (languages.SelectedIndex==1);
                WriteSettings();
                if(changed && (game==null || game.HasExited)) Application.Restart();
            }
        }
        catch (Exception ex) { MessageBox.Show(this,ex.Message,"Ayarlar",MessageBoxButtons.OK,MessageBoxIcon.Warning); }
    }


    string Config(string name) { return Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"config",name); }
    string ReadConfigPath()
    {
        string active=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"game1.cfg");
        if(File.Exists(active)) return active;
        string config=Config("metin2.cfg");
        string legacy=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"metin2.cfg");
        if(File.Exists(legacy) && (!File.Exists(config) || File.GetLastWriteTimeUtc(legacy)>File.GetLastWriteTimeUtc(config)))
            return legacy;
        return config;
    }

    void ReadSettings()
    {
        foreach(var control in numeric.Values) control.Value=(decimal)control.Tag;
        foreach(var control in choices.Values) control.SelectedIndex=(int)control.Tag;
        foreach(var control in volume.Values)
        {
            control.Item1.Checked=false;
            control.Item2.Value=0;
            control.Item2.Enabled=false;
        }
        foreach(var control in toggles.Values) control.Checked=(bool)control.Tag;
        var locale=Config("locale.cfg");
        var selected=File.Exists(locale)?File.ReadAllText(locale).Trim():"tr";
        int index=Array.IndexOf(localeIds,selected);
        languages.SelectedIndex=index<0?0:index;
        string width="1024",height="768";
        windowed.Checked=true;
        gameIme.Checked=true;
        frequency.SelectedItem="60";
        string config=ReadConfigPath();
        if(File.Exists(config))foreach(var line in File.ReadAllLines(config))
        {
            var fields=line.Split(new[]{' ','\t'},StringSplitOptions.RemoveEmptyEntries);
            if(fields.Length<2)continue;
            switch(fields[0].ToUpperInvariant())
            {
                case "WIDTH": width=fields[1];break;
                case "HEIGHT": height=fields[1];break;
                case "WINDOWED":
                    if(fields[1]=="1")windowed.Checked=true;
                    else fullscreen.Checked=true;
                    break;
                case "USE_DEFAULT_IME":
                    if(fields[1]=="1")externalIme.Checked=true;
                    else gameIme.Checked=true;
                    break;
                case "FREQUENCY":
                    int hz;
                    if(int.TryParse(fields[1],out hz))
                    {
                        string rate=Math.Max(0,Math.Min(360,hz)).ToString(CultureInfo.InvariantCulture);
                        if(!frequency.Items.Contains(rate))frequency.Items.Add(rate);
                        frequency.SelectedItem=rate;
                    }
                    break;
            }
            NumericUpDown number; CheckBox toggle; ComboBox choice; Tuple<CheckBox,TrackBar> sound; decimal value;
            if(decimal.TryParse(fields[1],NumberStyles.Number,CultureInfo.InvariantCulture,out value))
            {
                if(numeric.TryGetValue(fields[0],out number))
                    number.Value=Math.Max(number.Minimum,Math.Min(number.Maximum,value));
                if(choices.TryGetValue(fields[0],out choice))
                    choice.SelectedIndex=(int)Math.Max(0,Math.Min(choice.Items.Count-1,value));
                if(volume.TryGetValue(fields[0],out sound))
                {
                    int level=(int)Math.Round(Math.Max(0,Math.Min(1,value))*100);
                    sound.Item1.Checked=level>0;
                    sound.Item2.Value=level;
                }
            }
            if(toggles.TryGetValue(fields[0],out toggle))toggle.Checked=fields[1]=="1";
        }
        string size=width+" x "+height;
        if(!resolutions.Items.Contains(size))resolutions.Items.Add(size);
        resolutions.SelectedItem=size;
    }
    void WriteSettings()
    {
        int hz;
        if(!int.TryParse(frequency.Text,out hz) || hz<0 || hz>360)
            throw new FormatException("Frekans 0 ile 360 Hz arasında olmalı.");
        Directory.CreateDirectory(Path.GetDirectoryName(Config("locale.cfg")));
        File.WriteAllText(Config("locale.cfg"),localeIds[languages.SelectedIndex]+Environment.NewLine,Encoding.ASCII);
        string file=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"game1.cfg");
        string previous=ReadConfigPath();
        var size=resolutions.Text.Split('x');
        var revised=new List<string>();
        if(File.Exists(previous))foreach(var line in File.ReadAllLines(previous))
        {
            var parts=line.Split(new[]{' ','\t'},StringSplitOptions.RemoveEmptyEntries);
            if(parts.Length!=2)continue;
            string key=parts[0].ToUpperInvariant();
            if(key!="WIDTH" && key!="HEIGHT" && key!="WINDOWED" && key!="FREQUENCY" && key!="USE_DEFAULT_IME" && key!="LANGUAGE" &&
                !numeric.ContainsKey(key) && !toggles.ContainsKey(key) && !choices.ContainsKey(key) && !volume.ContainsKey(key))
                revised.Add(line);
        }
        revised.Add("WIDTH\t"+size[0].Trim());revised.Add("HEIGHT\t"+size[1].Trim());
        revised.Add("WINDOWED\t"+(windowed.Checked?"1":"0"));
        revised.Add("LANGUAGE\t"+localeIds[languages.SelectedIndex]);
        revised.Add("USE_DEFAULT_IME\t"+(externalIme.Checked?"1":"0"));
        revised.Add("FREQUENCY\t"+hz.ToString(CultureInfo.InvariantCulture));
        foreach(var pair in numeric)revised.Add(pair.Key+"\t"+pair.Value.Value.ToString(CultureInfo.InvariantCulture));
        foreach(var pair in choices)revised.Add(pair.Key+"\t"+pair.Value.SelectedIndex.ToString(CultureInfo.InvariantCulture));
        foreach(var pair in volume)
        {
            decimal level=pair.Value.Item1.Checked ? pair.Value.Item2.Value/100m : 0;
            revised.Add(pair.Key+"\t"+level.ToString(CultureInfo.InvariantCulture));
        }
        foreach(var pair in toggles)revised.Add(pair.Key+"\t"+(pair.Value.Checked?"1":"0"));
        File.WriteAllLines(file,revised,new UTF8Encoding(false));
    }
    void SetStatus(string text)
    {
        if(IsDisposed)return;
        if(InvokeRequired){BeginInvoke(new Action<string>(SetStatus),text);return;}
        status.Text=UiLanguage.Text(text);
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
        if(updating || starting || checking || closing)return;
        if(updatePending)
        {
            if(game!=null) await StopGameForUpdate();
            return;
        }

        checking=true;
        try
        {
            var latest=await ClientUpdater.LatestManifest();
            if(IsDisposed || updating || starting || closing)return;
            var installed=installedManifest;
            bool needsUpdate=await Task.Run(() => ClientUpdater.RequiresUpdate(AppDomain.CurrentDomain.BaseDirectory,installed,latest));
            if(IsDisposed || updating || starting || closing || installedManifest!=installed)return;
            if(!needsUpdate)
            {
                installedManifest=latest;
                return;
            }
            updatePending=true;
            updateRetry=false;
            retry.Visible=false;
            play.Text=UiLanguage.Text("Güncelle");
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
        if(updating || starting || game!=null)return;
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
            play.Text=UiLanguage.Text("Oyunu başlat");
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
        if(updating || starting || game!=null || updatePending)return;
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
            ReadSettings();WriteSettings();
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
        play.Text=UiLanguage.Text(updatePending ? "Güncelle" : "Oyunu başlat");
        SetStatus(updatePending ? "Yeni güncelleme hazır." :
            (code==0 ? "Oyun hazır." : "Oyun kapandı. Windows çıkış kodu " + code + "."));
    }
}

static class UiLanguage
{
    public static readonly bool English = ReadEnglish();
    static readonly Dictionary<string,string> labels = new Dictionary<string,string> {
        {"Başlatıcıyı göster","Show launcher"}, {"Oyun dosyaları kontrol ediliyor…","Checking game files…"},
        {"Yeniden dene","Retry"}, {"Ayarlar","Settings"}, {"Oyunu başlat","Play"},
        {"Görüntü","Display"}, {"Ses","Audio"}, {"Pencere modu","Window mode"}, {"IME modu","IME mode"},
        {"Grafik","Graphics"}, {"Diğer ayarlar","Other settings"}, {"Çözünürlük","Resolution"},
        {"Frekans (Hz)","Refresh rate (Hz)"}, {"Parlaklık","Brightness"}, {"Müzik","Music"}, {"Efekt","Effects"},
        {"Pencere","Windowed"}, {"Tam ekran","Fullscreen"}, {"Oyun IME","Game IME"}, {"Sis","Fog"},
        {"Arazi işleme","Terrain rendering"}, {"Otomatik","Automatic"}, {"Gölge","Shadows"},
        {"Kapalı","Off"}, {"Zemin","Ground"}, {"Zemin ve karakter","Ground and character"},
        {"Tümü","All"}, {"Yüksek","High"}, {"En yüksek","Highest"}, {"Yazılım imlecini kullan","Use software cursor"},
        {"Oyun dili","Game language"}, {"Renk derinliği","Color depth"}, {"Görüş mesafesi","View distance"},
        {"Ön yükleme (sn)","Preload (sec)"}, {"Görünmeyen nesneleri ayıkla","Cull hidden objects"},
        {"Sıkıştırılmamış dokular","Uncompressed textures"}, {"Sesi tamamen kapat","Disable sound"},
        {"Sohbeti göster","Show chat"}, {"Karakter adlarını göster","Show character names"},
        {"Hasar sayılarını göster","Show damage numbers"}, {"Pazar tabelalarını göster","Show shop signs"},
        {"Tamam","OK"}, {"İptal","Cancel"}, {"Güncelle","Update"},
        {"Aervyron Güncelleme","Aervyron Update"}, {"İstemci güncelleme günlüğü","Client update log"},
        {"İlk kurulum için oyun dosyaları indiriliyor…","Downloading the game files for first-time setup…"},
        {"GitHub sürümü kontrol ediliyor…","Checking the GitHub release…"},
        {"İndiriliyor: ","Downloading: "}, {"Sürüm: ","Version: "},
        {"Yeni güncelleme hazır. Oyun kapatılıyor…","An update is available. Closing the game…"},
        {"Yeni güncelleme hazır.","An update is available."},
        {"Güncelleme hazır. Oyun henüz kapatılamadı.","The update is ready. The game is still open."},
        {"Başlatıcı yeniden açılıyor…","Restarting the launcher…"}, {"Oyun hazır.","The game is ready."},
        {"Güncelleme iptal edildi.","Update canceled."}, {"Güncelleme alınamadı. ","Update failed. "},
        {"Oyun dosyaları geri yüklenemedi. Güncellemeyi yeniden dene.","The game files could not be restored. Retry the update."},
        {"Sunucuya bağlanılıyor…","Connecting to the server…"}, {"Oyun dosyası bulunamadı.","The game executable was not found."},
        {"Bağlantı hazır. Tanılama modu çalışıyor.","Connection ready. Diagnostics mode is running."},
        {"Oyun açıldı.","The game started."}, {"Oyun başlatılamadı. ","The game could not start. "},
        {"Oyun kapandı. Windows çıkış kodu ","The game closed. Windows exit code "},
        {"Başlatıcı zaten açık.","The launcher is already open."},
        {"Frekans 0 ile 360 Hz arasında olmalı.","The refresh rate must be between 0 and 360 Hz."},
        {"GitHub sürümü alınamadı. İlk kurulum için bağlantıyı kontrol edip tekrar dene.","The GitHub release could not be reached. Check your connection and retry."},
        {"Kurulu Mt2009 paketinin SHA-256 kontrolü başarısız.","SHA-256 verification failed for the installed game."},
        {"Sunucu bağlantısı doğrulanamadı.","The game server connection could not be verified."},
        {"Yerel bağlantı açılamadı.","The local connection could not be opened."},
        {"Sunucu bağlantı protokolü uyuşmuyor.","The game server connection protocol does not match."},
        {"Bağlantı kesildi. Oyundan yeniden giriş yapabilirsiniz. (","Connection lost. You can log in again in the game. ("},
        {"GitHub yanıtı: HTTP ","GitHub returned HTTP "}, {"GitHub sürüm listesi geçersiz.","The GitHub release manifest is invalid."},
        {"GitHub sürüm listesi eksik.","The GitHub release manifest is incomplete."}, {"GitHub dosya tanımı geçersiz.","Invalid GitHub file entry."},
        {"Güncelleme adresi doğrulanamadı.","The update URL could not be verified."}, {"Güncelleme dizininde bağlantı bulundu: ","A link was found in the update folder: "},
        {"Başlatıcının dosya adı geçersiz.","The launcher filename is invalid."}, {"Güncelleme kurtarma kaydı geçersiz.","The update recovery journal is invalid."},
        {"GitHub çok fazla yönlendirme döndürdü.","GitHub returned too many redirects."}, {"Güncelleme dosyası beklenenden büyük.","The update file is larger than expected."},
        {"İlk kurulum listesi geçersiz.","The first-time setup manifest is invalid."}, {"İlk kurulum arşiv tanımı geçersiz.","Invalid first-time setup archive entry."},
        {"İlk kurulum arşivi doğrulanamadı: ","First-time setup archive could not be verified: "}, {"İlk kurulumda geçersiz dosya yolu: ","Invalid path in the first-time setup: "},
        {"İlk kurulum arşivi beklenenden büyük.","The first-time setup archive is larger than expected."},
        {"SHA-256 doğrulaması başarısız: ","SHA-256 verification failed: "}, {"Başlatıcı kapanmadı.","The launcher did not close."},
        {"Yeni başlatıcı doğrulanamadı.","The new launcher could not be verified."}
    };

    static bool ReadEnglish()
    {
        try
        {
            string path=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"config","locale.cfg");
            return File.Exists(path) && File.ReadAllText(path).Trim()=="en";
        }
        catch (IOException) { return false; }
        catch (UnauthorizedAccessException) { return false; }
    }

    public static string Text(string message)
    {
        if(!English || string.IsNullOrEmpty(message)) return message;
        string translated;
        if(labels.TryGetValue(message,out translated)) return translated;
        foreach(var item in labels)
            if(item.Key.EndsWith(" ",StringComparison.Ordinal) && message.StartsWith(item.Key,StringComparison.Ordinal))
                return item.Value+Text(message.Substring(item.Key.Length));
        return message;
    }

    public static void Apply(Control control)
    {
        control.Text=Text(control.Text);
        var combo=control as ComboBox;
        if(combo!=null && combo.DropDownStyle==ComboBoxStyle.DropDownList)
            for(int i=0;i<combo.Items.Count;i++)
                if(combo.Items[i] is string) combo.Items[i]=Text((string)combo.Items[i]);
        foreach(Control child in control.Controls) Apply(child);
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
            if(!created){MessageBox.Show(UiLanguage.Text("Başlatıcı zaten açık."),GameBrand.Name);return;}
            Application.EnableVisualStyles();Application.SetCompatibleTextRenderingDefault(false);Application.Run(new LauncherForm(args));
            mutex.ReleaseMutex();
        }
    }
}
