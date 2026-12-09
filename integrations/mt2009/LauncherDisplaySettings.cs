using System;
using System.Collections.Generic;
using System.Drawing;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Windows.Forms;

static class LauncherDisplaySettings
{
    static readonly Size Fallback = new Size(1024,768);

    [StructLayout(LayoutKind.Sequential, CharSet=CharSet.Unicode)]
    struct DisplayMode
    {
        [MarshalAs(UnmanagedType.ByValTStr,SizeConst=32)] public string Device;
        public ushort Spec, Driver, Size, Extra;
        public uint Fields;
        public int X, Y, Orientation, FixedOutput;
        public short Color, Duplex, YResolution, TTOption, Collate;
        [MarshalAs(UnmanagedType.ByValTStr,SizeConst=32)] public string FormName;
        public ushort LogPixels;
        public uint Depth, Width, Height, Flags, Frequency, ICMMethod, ICMIntent, MediaType,
            DitherType, Reserved1, Reserved2, PanningWidth, PanningHeight;
    }

    [DllImport("user32.dll",CharSet=CharSet.Unicode)]
    static extern bool EnumDisplaySettings(string device,int index,ref DisplayMode mode);

    static bool Blocked(Size size)
    {
        return size.Width==800 && size.Height==600;
    }

    static int Value(IEnumerable<string> cfg,string key,int fallback)
    {
        int parsed;
        return int.TryParse(LauncherSettings.Get(cfg,key),NumberStyles.Integer,CultureInfo.InvariantCulture,out parsed)
            ? parsed : fallback;
    }

    static Size Dimensions(IEnumerable<string> cfg,string prefix)
    {
        return new Size(Value(cfg,prefix+"WIDTH",0),Value(cfg,prefix+"HEIGHT",0));
    }

    public static void NormalizeLegacy(List<string> cfg)
    {
        var selected=Dimensions(cfg,"");
        var custom=Dimensions(cfg,"CUSTOM_");
        var effective=new Size(custom.Width>0?custom.Width:selected.Width,custom.Height>0?custom.Height:selected.Height);
        bool legacyWindow=Value(cfg,"WINDOWED",1)==1 && Blocked(effective);
        if(Blocked(selected) || legacyWindow)
        {
            LauncherSettings.Set(cfg,"WIDTH","1024");
            LauncherSettings.Set(cfg,"HEIGHT","768");
        }
        if(Blocked(custom) || legacyWindow)
        {
            LauncherSettings.Set(cfg,"CUSTOM_WIDTH","0");
            LauncherSettings.Set(cfg,"CUSTOM_HEIGHT","0");
        }
    }

    static DisplayMode[] Modes()
    {
        var modes=new List<DisplayMode>();
        for(int i=0;i<4096;i++)
        {
            var mode=new DisplayMode {Size=(ushort)Marshal.SizeOf(typeof(DisplayMode))};
            if(!EnumDisplaySettings(null,i,ref mode))break;
            var size=new Size((int)mode.Width,(int)mode.Height);
            if(!Blocked(size) && size.Width>=1024 && size.Height>=720 && mode.Depth==32)
                modes.Add(mode);
        }
        return modes.ToArray();
    }

    public static bool Edit(IWin32Window owner,string path,bool english)
    {
        var cfg=File.Exists(path)?File.ReadAllLines(path).ToList():new List<string>();
        NormalizeLegacy(cfg);
        Size selected=Dimensions(cfg,"");
        var modes=Modes();
        var resolutions=modes.Select(m=>new Size((int)m.Width,(int)m.Height)).ToList();
        if(selected.Width>=1024 && selected.Height>=720)resolutions.Add(selected);
        resolutions.Add(Fallback);
        resolutions=resolutions.Distinct().OrderBy(s=>s.Width).ThenBy(s=>s.Height).ToList();
        using(var form=new Form())
        {
            form.Text=english?"Game settings":"Oyun ayarları";
            form.ClientSize=new Size(518,460);
            form.StartPosition=FormStartPosition.CenterParent;
            form.FormBorderStyle=FormBorderStyle.FixedDialog;
            form.MinimizeBox=form.MaximizeBox=false;
            form.Font=new Font("Segoe UI",10);
            form.BackColor=Color.FromArgb(33,28,25);
            form.ForeColor=Color.FromArgb(244,232,213);
            var layout=new TableLayoutPanel {Bounds=new Rectangle(22,18,470,384),
                ColumnCount=2,AutoScroll=true,Padding=new Padding(0,0,10,0)};
            layout.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,45));
            layout.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,55));
            int row=0;
            Action<string,Control> add=(label,control)=>{
                layout.RowStyles.Add(new RowStyle(SizeType.Absolute,32));
                layout.Controls.Add(new Label {Text=label,AutoSize=true,Anchor=AnchorStyles.Left},0,row);
                control.Anchor=AnchorStyles.Left|AnchorStyles.Right;
                control.AccessibleName=label;
                layout.Controls.Add(control,1,row++);
            };
            var display=new ComboBox {DropDownStyle=ComboBoxStyle.DropDownList,Name="Resolution"};
            display.Items.AddRange(resolutions.Select(s=>(object)(s.Width+" × "+s.Height)).ToArray());
            display.SelectedIndex=resolutions.Contains(selected)?resolutions.IndexOf(selected):resolutions.IndexOf(Fallback);
            add(english?"Resolution":"Çözünürlük",display);
            var modeSelect = new ComboBox {DropDownStyle=ComboBoxStyle.DropDownList,Name="WindowMode"};
            modeSelect.Items.AddRange(english?new object[]{"Fullscreen","Windowed","Borderless fullscreen"}:
                                               new object[]{"Tam ekran","Pencere","Kenarlıksız tam ekran"});
            modeSelect.SelectedIndex=Math.Max(0,Math.Min(2,Value(cfg,"WINDOWED",1)));
            add(english?"Display mode":"Pencere modu",modeSelect);
            var frequency=new ComboBox {DropDownStyle=ComboBoxStyle.DropDownList,Name="RefreshRate"};
            Action updateFrequency=()=>{
                var res=resolutions[display.SelectedIndex];
                var available=modes.Where(m=>m.Width==res.Width && m.Height==res.Height && m.Frequency>=30)
                                   .Select(m=>(int)m.Frequency).Distinct().OrderBy(hz=>hz).ToArray();
                frequency.BeginUpdate();
                frequency.Items.Clear();
                frequency.Items.Add(english?"Automatic":"Otomatik");
                foreach(var hz in available)frequency.Items.Add(hz);
                int desired=Value(cfg,"FREQUENCY",0);
                frequency.SelectedIndex=available.Contains(desired)?Array.IndexOf(available,desired)+1:0;
                frequency.EndUpdate();
            };
            display.SelectedIndexChanged+=delegate { updateFrequency(); };
            updateFrequency();
            add(english?"Refresh rate (Hz)":"Yenileme hızı (Hz)",frequency);

            var values=new Dictionary<string,Func<int>>();
            Action<string,string,int,int,int> slider=(key,label,fallback,min,max)=>{
                TrackBar track;
                add(label,LauncherSettings.Slider(key,label,min,max,Value(cfg,key,fallback),
                    n=>n.ToString(CultureInfo.InvariantCulture),out track));
                values.Add(key,()=>track.Value);
            };
            Action<string,string,int,string[]> choice=(key,label,selectedValue,labels)=>{
                var field=LauncherSettings.Choices(key,label,selectedValue,labels);
                add(label,field);
                values.Add(key,()=>field.SelectedIndex);
            };
            double savedMusic;
            var musicText=LauncherSettings.Get(cfg,"MUSIC_VOLUME");
            if(!double.TryParse(musicText,NumberStyles.Number,CultureInfo.InvariantCulture,out savedMusic))savedMusic=1;
            else if(!musicText.Contains("."))savedMusic=savedMusic==0?0:Math.Pow(10,-1+savedMusic/5);
            if(double.IsNaN(savedMusic))savedMusic=1;
            string musicLabel=english?"Music volume":"Müzik sesi";
            TrackBar music;
            add(musicLabel,LauncherSettings.Slider("MUSIC_VOLUME",musicLabel,0,100,
                (int)Math.Round(100*Math.Max(0,Math.Min(1,savedMusic))),n=>n+"%",out music));
            slider("VOICE_VOLUME",english?"Effects volume":"Efekt sesi",5,0,5);
            slider("GAMMA",english?"Brightness":"Parlaklık",3,0,5);
            slider("VISIBILITY",english?"Draw distance":"Görüş mesafesi",3,0,4);
            choice("SOFTWARE_TILING",english?"Terrain rendering":"Arazi işleme",Value(cfg,"SOFTWARE_TILING",0),
                english?new[]{"Automatic","Software","Hardware"}:new[]{"Otomatik","Yazılım","Donanım"});
            choice("SHADOW_LEVEL",english?"Shadows":"Gölgeler",Value(cfg,"SHADOW_LEVEL",7),
                english?new[]{"Off","Ground only","Ground and player","Ground and characters","Low","Medium","High","Very high"}:
                    new[]{"Kapalı","Yalnızca zemin","Zemin ve oyuncu","Zemin ve karakterler","Düşük","Orta","Yüksek","Çok yüksek"});
            int antialiasing=Value(cfg,"ANTIALIASING_LEVEL",2);
            choice("ANTIALIASING_LEVEL",english?"Antialiasing":"Kenar yumuşatma",
                antialiasing>=0 && antialiasing<=3?antialiasing:0,
                english?new[]{"Off","2×","4×","8×"}:new[]{"Kapalı","2×","4×","8×"});
            var cursor=new CheckBox {Checked=Value(cfg,"SOFTWARE_CURSOR",0)!=0};
            add(english?"Software cursor":"Yazılım imleci",cursor);
            var ime=new CheckBox {Checked=Value(cfg,"USE_DEFAULT_IME",0)!=0};
            add(english?"Windows input method":"Windows giriş yöntemi",ime);

            var save=new Button {Text=english?"Save":"Kaydet",DialogResult=DialogResult.OK,
                Bounds=new Rectangle(380,413,110,33),BackColor=Color.FromArgb(123,42,28),FlatStyle=FlatStyle.Flat};
            var cancel=new Button {Text=english?"Cancel":"İptal",DialogResult=DialogResult.Cancel,
                Bounds=new Rectangle(258,413,110,33),BackColor=Color.FromArgb(49,37,32),FlatStyle=FlatStyle.Flat};
            form.Controls.AddRange(new Control[]{layout,save,cancel});
            form.AcceptButton=save;form.CancelButton=cancel;
            if(form.ShowDialog(owner)!=DialogResult.OK)return false;

            var resolution=resolutions[display.SelectedIndex];
            LauncherSettings.Set(cfg,"WIDTH",resolution.Width.ToString(CultureInfo.InvariantCulture));
            LauncherSettings.Set(cfg,"HEIGHT",resolution.Height.ToString(CultureInfo.InvariantCulture));
            LauncherSettings.Set(cfg,"WINDOWED",modeSelect.SelectedIndex.ToString(CultureInfo.InvariantCulture));
            LauncherSettings.Set(cfg,"CUSTOM_WIDTH","0");
            LauncherSettings.Set(cfg,"CUSTOM_HEIGHT","0");
            LauncherSettings.Set(cfg,"BPP","32");
            LauncherSettings.Set(cfg,"FREQUENCY",frequency.SelectedItem is int ?
                ((int)frequency.SelectedItem).ToString(CultureInfo.InvariantCulture) : "0");
            LauncherSettings.Set(cfg,"MUSIC_VOLUME",(music.Value/100.0).ToString("0.000",CultureInfo.InvariantCulture));
            LauncherSettings.Set(cfg,"SOFTWARE_CURSOR",cursor.Checked?"1":"0");
            LauncherSettings.Set(cfg,"USE_DEFAULT_IME",ime.Checked?"1":"0");
            foreach(var pair in values)
                LauncherSettings.Set(cfg,pair.Key,pair.Value().ToString(CultureInfo.InvariantCulture));
            LauncherSettings.Save(path,cfg);
            return true;
        }
    }
}
