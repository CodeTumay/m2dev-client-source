using System;
using System.Collections.Generic;
using System.Drawing;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using System.Windows.Forms;

static class LauncherSettings
{
    sealed class Option
    {
        public readonly string Key, Turkish, English;
        public readonly int Default, Min, Max;
        public Option(string key,string turkish,string english,int value,int min=0,int max=1)
        {
            Key=key;Turkish=turkish;English=english;Default=value;Min=min;Max=max;
        }
    }

    static readonly Option[] Options = {
        new Option("VIEW_CHAT","Sohbeti göster","Show chat",1),
        new Option("ALWAYS_VIEW_NAME","İsimleri her zaman göster","Always show names",1),
        new Option("SHOW_DAMAGE","Hasar sayıları","Damage numbers",1,0,2),
        new Option("SHOW_SALESTEXT","Pazar isimlerini göster","Show shop names",1),
        new Option("SHOW_FLOATING_TEXT","Uçuşan metin","Floating text",1),
        new Option("SHOW_EMPIRE_FLAG","Krallık bayrakları","Kingdom flags",1),
        new Option("MAP_SHRINK","Mini haritayı küçült","Use the compact minimap",0),
        new Option("NIGHT_MODE","Gece modu (0 kapalı, 1 açık, 2 otomatik)","Night mode (0 off, 1 on, 2 automatic)",2,0,2),
        new Option("QUEST_TEXT_DELAY","Görev metni gecikmesi","Quest text delay",0,0,10),
        new Option("FONT_SIZE","Yazı boyutu","Font size",12,8,20),
        new Option("IS_SCALE_INTERFACE","Arayüz ölçeklendirmesi","Scale the interface",0),
        new Option("SCALE_INTERFACE","Arayüz ölçeği (1–3)","Interface scale (1–3)",1,1,3),
        new Option("TEXTURE_VIEW_TYPE","Doku görüntüleme kipi","Texture display mode",0,0,2),
        new Option("OBJECT_CULLING","Görüş dışı nesneleri çizme","Cull objects outside the view",1),
        new Option("DECOMPRESSED_TEXTURE","Dokuları sıkıştırmadan kullan","Use uncompressed textures",0),
        new Option("NO_SOUND_CARD","Sesi tamamen devre dışı bırak","Disable all sound",0),
    };

    static string Key(string line)
    {
        var parts=line.Trim().Split(new[]{' ','\t'},2,StringSplitOptions.RemoveEmptyEntries);
        return parts.Length==0 ? "" : parts[0];
    }

    internal static string Get(IEnumerable<string> lines,string name)
    {
        var line=lines.LastOrDefault(value=>Key(value).Equals(name,StringComparison.OrdinalIgnoreCase));
        if(line==null)return "";
        var parts=line.Trim().Split(new[]{' ','\t'},2,StringSplitOptions.RemoveEmptyEntries);
        return parts.Length==2 ? parts[1].Trim() : "";
    }

    static int Number(IEnumerable<string> lines,string name,int fallback)
    {
        int number;
        var value=Get(lines,name);
        if(int.TryParse(value,NumberStyles.Integer,CultureInfo.InvariantCulture,out number))return number;
        float parsed;
        return float.TryParse(value,NumberStyles.AllowDecimalPoint,CultureInfo.InvariantCulture,out parsed)
            && parsed>=int.MinValue && parsed<int.MaxValue ? (int)parsed : fallback;
    }

    static void Set(List<string> lines,string name,string value)
    {
        string entry=name+"\t"+value;
        int first=lines.FindIndex(line=>Key(line).Equals(name,StringComparison.OrdinalIgnoreCase));
        if(first<0)lines.Add(entry);
        else
        {
            for(int i=lines.Count-1;i>first;i--)
                if(Key(lines[i]).Equals(name,StringComparison.OrdinalIgnoreCase))lines.RemoveAt(i);
            if(!Get(lines,name).Equals(value,StringComparison.Ordinal))lines[first]=entry;
        }
    }

    public static void ApplyWindowPreset(List<string> lines)
    {
        if(Number(lines,"WINDOWED",-1)!=1 || Number(lines,"WIDTH",0)<=0 || Number(lines,"HEIGHT",0)<=0)return;
        // The game gives old custom dimensions precedence over the resolution selected in Config.
        Set(lines,"CUSTOM_WIDTH","0");
        Set(lines,"CUSTOM_HEIGHT","0");
    }

    public static void KeepAdvancedSettings(string path,string[] before)
    {
        if(!File.Exists(path))return;
        var current=File.ReadAllLines(path).ToList();
        var original=current.ToArray();
        foreach(var option in Options)
        {
            string value=Get(before,option.Key);
            if(value.Length>0)Set(current,option.Key,value);
        }
        if(!current.SequenceEqual(original))Save(path,current);
    }

    public static void ApplySavedDisplay(string path)
    {
        var lines=File.ReadAllLines(path).ToList();
        var original=lines.ToArray();
        ApplyWindowPreset(lines);
        if(!lines.SequenceEqual(original))Save(path,lines);
    }

    static void Save(string path,IEnumerable<string> lines)
    {
        var temporary=path+"."+Guid.NewGuid().ToString("N")+".tmp";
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

    public static void Edit(IWin32Window owner,string path,bool english)
    {
        var lines=File.Exists(path) ? File.ReadAllLines(path).ToList() : new List<string>();
        using(var dialog=new Form())
        {
            dialog.Text=english?"Advanced game settings":"Gelişmiş oyun ayarları";
            dialog.ClientSize=new Size(532,425);
            dialog.Font=new Font("Segoe UI",10);
            dialog.BackColor=Color.FromArgb(33,28,25);
            dialog.ForeColor=Color.FromArgb(244,232,213);
            dialog.StartPosition=FormStartPosition.CenterParent;
            dialog.FormBorderStyle=FormBorderStyle.FixedDialog;
            dialog.MinimizeBox=dialog.MaximizeBox=false;
            var list=new FlowLayoutPanel {Bounds=new Rectangle(16,14,500,355),
                FlowDirection=FlowDirection.TopDown,WrapContents=false,AutoScroll=true};
            var read=new Dictionary<Option,Func<int>>();
            foreach(var option in Options)
            {
                var row=new Panel {Size=new Size(465,31),Margin=new Padding(0,0,0,1)};
                string label=english?option.English:option.Turkish;
                int value=Math.Max(option.Min,Math.Min(option.Max,Number(lines,option.Key,option.Default)));
                if(option.Max==1)
                {
                    var check=new CheckBox {Text=label,Checked=value==1,Bounds=new Rectangle(0,0,459,28)};
                    row.Controls.Add(check);
                    read.Add(option,()=>check.Checked?1:0);
                }
                else
                {
                    var caption=new Label {Text=label,Bounds=new Rectangle(0,4,385,24)};
                    var number=new NumericUpDown {Minimum=option.Min,Maximum=option.Max,Value=value,
                        Bounds=new Rectangle(387,1,68,26),AccessibleName=label};
                    row.Controls.AddRange(new Control[]{caption,number});
                    read.Add(option,()=>(int)number.Value);
                }
                list.Controls.Add(row);
            }
            var accept=new Button {Text=english?"Save":"Kaydet",DialogResult=DialogResult.OK,
                Bounds=new Rectangle(399,380,115,34), BackColor=Color.FromArgb(123,42,28),FlatStyle=FlatStyle.Flat};
            var cancel=new Button {Text=english?"Cancel":"İptal",DialogResult=DialogResult.Cancel,
                Bounds=new Rectangle(275,380,115,34),BackColor=Color.FromArgb(49,37,32),FlatStyle=FlatStyle.Flat};
            dialog.Controls.AddRange(new Control[]{list,accept,cancel});
            dialog.AcceptButton=accept;
            dialog.CancelButton=cancel;
            if(dialog.ShowDialog(owner)!=DialogResult.OK)return;
            foreach(var option in Options)
                Set(lines,option.Key,read[option]().ToString(CultureInfo.InvariantCulture));
            Save(path,lines);
        }
    }
}
