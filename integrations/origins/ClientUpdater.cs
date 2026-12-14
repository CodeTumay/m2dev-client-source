using System.IO.Compression;
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Net;
using System.Net.Http;
using System.Security.Cryptography;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows.Forms;

sealed class PatchWindow : IDisposable
{
    readonly Action<string> showStatus;
    readonly Action<string,long,long> showProgress;
    public readonly CancellationTokenSource Stop = new CancellationTokenSource();
    public PatchWindow(Action<string> showStatus,Action<string,long,long> showProgress)
    { this.showStatus=showStatus;this.showProgress=showProgress; }
    public void Say(string message) { showStatus(message); }
    public void Progress(string name,long bytes,long total) { showProgress(name,bytes,total); }
    public void Dispose() { Stop.Dispose(); }
}

static class ClientUpdater
{
    const string Releases = "https://github.com/CodeTumay/m2dev-client-source/releases/";
    const string WorkName = ".origins-patch";
    const long MaxFileBytes = 200L * 1024 * 1024;
    const long MaxManifestBytes = 256 * 1024;
    const RegexOptions IgnoreCase = RegexOptions.IgnoreCase | RegexOptions.CultureInvariant;
    static readonly JavaScriptSerializer Json = new JavaScriptSerializer { MaxJsonLength = (int)MaxManifestBytes };

    public sealed class Entry
    {
        public string path { get; set; }
        public string asset { get; set; }
        public string tag { get; set; }
        public string sha256 { get; set; }
        public long size { get; set; }
    }

    public sealed class Manifest
    {
        public int schema { get; set; }
        public string version { get; set; }
        public Entry[] files { get; set; }
        public ReleaseNote[] releaseNotes { get; set; }
    }

    public sealed class ReleaseNote
    {
        public int version { get; set; }
        public string titleTr { get; set; }
        public string titleEn { get; set; }
        public string descriptionTr { get; set; }
        public string descriptionEn { get; set; }
    }

    internal static ReleaseNote[] ValidNotes(IEnumerable<ReleaseNote> notes)
    {
        if(notes==null)return new ReleaseNote[0];
        return notes.Where(n=>n!=null && n.version>0 &&
            NoteField(n.titleTr,95) && NoteField(n.titleEn,95) &&
            NoteField(n.descriptionTr,1800) && NoteField(n.descriptionEn,1800))
            .OrderByDescending(n=>n.version).GroupBy(n=>n.version).Select(group=>group.First())
            .Take(20).ToArray();
    }

    static bool NoteField(string value,int maximum)
    {
        return !string.IsNullOrWhiteSpace(value) && value.Length<=maximum;
    }

    public static readonly ReleaseNote[] DefaultNotes = EmbeddedNotes();

    static ReleaseNote[] EmbeddedNotes()
    {
        using(var stream=typeof(ClientUpdater).Assembly.GetManifestResourceStream("Origins.ReleaseNotes"))
        using(var reader=new StreamReader(stream,System.Text.Encoding.UTF8))
            return ValidNotes(Json.Deserialize<ReleaseNote[]>(reader.ReadToEnd()));
    }

    static string ReleaseLabel(string version)
    {
        var match=Regex.Match(version,@"\Aclient-origins-(\d+)\z");
        return match.Success ? "Sürüm "+match.Groups[1].Value : "Metin2 Origins | Golden Age";
    }

    public sealed class JournalEntry
    {
        public string path { get; set; }
        public bool original { get; set; }
    }

    static bool ValidPath(string path)
    {
        return path == "pack/Index" || path == "Launcher.exe" || path == "Metin2_Release.exe" || path == "D3DCompiler_43.dll" || path == "D3DX9_43.dll"
            || (path != null && Regex.IsMatch(path, @"\Apack/[a-z0-9_-]{1,80}\.(?:index|data)\z", IgnoreCase));
    }

    static bool ValidTag(string tag)
    {
        return tag != null && Regex.IsMatch(tag, @"\Aclient-origins-[a-z0-9-]{1,68}\z", RegexOptions.CultureInvariant);
    }

    static string AssetName(string path, string hash)
    {
        return path.Replace('/', '-') + "-" + hash.Substring(0, 16);
    }

    static string Work(string root) { return Path.Combine(root, WorkName); }

    static string SafePath(string root, string path)
    {
        var current = root;
        foreach (string part in path.Split('/'))
        {
            current = Path.Combine(current, part);
            try
            {
                if ((File.GetAttributes(current) & FileAttributes.ReparsePoint) != 0)
                    throw new IOException("Güncelleme dizininde bağlantı bulundu: " + part);
            }
            catch (FileNotFoundException) { }
            catch (DirectoryNotFoundException) { }
        }
        return current;
    }

    static string Key(string path) { return path.Replace('/', '-'); }
    static string Data(string work, string path) { return SafePath(work, Key(path) + ".new"); }
    static string Backup(string work, string path) { return SafePath(work, Key(path) + ".old"); }

    static string LauncherPath(string root, string filename)
    {
        if (string.IsNullOrEmpty(filename) || filename.IndexOfAny(Path.GetInvalidFileNameChars()) >= 0
            || !string.Equals(Path.GetExtension(filename), ".exe", StringComparison.OrdinalIgnoreCase))
            throw new IOException("Başlatıcının dosya adı geçersiz.");
        return SafePath(root, filename);
    }

    static bool InstalledFileMatches(string root, Entry file)
    {
        var target = file.path == "Launcher.exe"
            ? LauncherPath(root, Path.GetFileName(Application.ExecutablePath))
            : SafePath(root, file.path);
        return Matches(target, file);
    }

    static bool Matches(string file, Entry entry)
    {
        var info = new FileInfo(file);
        if (!info.Exists || info.Length != entry.size) return false;
        using (var stream = File.OpenRead(file))
        using (var hash = SHA256.Create())
            return string.Equals(BitConverter.ToString(hash.ComputeHash(stream)).Replace("-", ""), entry.sha256, StringComparison.OrdinalIgnoreCase);
    }

    static void WriteJson(string file, object data)
    {
        var pending = SafePath(Path.GetDirectoryName(file), Path.GetFileName(file) + ".tmp");
        using (var stream = File.Create(pending))
        {
            var bytes = System.Text.Encoding.UTF8.GetBytes(Json.Serialize(data));
            stream.Write(bytes, 0, bytes.Length);
            stream.Flush(true);
        }
        if (File.Exists(file)) File.Replace(pending, file, null);
        else File.Move(pending, file);
    }

    public static void Recover(string root)
    {
        var work = SafePath(root, WorkName);
        var journal = SafePath(work, "journal.json");
        if (!File.Exists(journal)) return;
        var previous = Json.Deserialize<JournalEntry[]>(File.ReadAllText(journal));
        if (previous == null || previous.Any(entry => entry == null || !ValidPath(entry.path) || entry.path == "Launcher.exe"))
            throw new IOException("Güncelleme kurtarma kaydı geçersiz.");
        foreach (var entry in previous.Reverse())
        {
            var dest = SafePath(root, entry.path);
            var backup = Backup(work, entry.path);
            if (entry.original && File.Exists(backup))
            {
                if (File.Exists(dest)) File.Replace(backup, dest, null);
                else File.Move(backup, dest);
            }
            else if (!entry.original) File.Delete(dest);
        }
        File.Delete(journal);
    }

    static bool TrustedDownload(Uri url)
    {
        if (url.Scheme != "https" || !url.IsDefaultPort || url.UserInfo.Length != 0) return false;
        return url.Host == "github.com" || url.Host == "release-assets.githubusercontent.com"
            || url.Host == "objects.githubusercontent.com" || url.Host == "github-releases.githubusercontent.com";
    }

    static async Task<HttpResponseMessage> Download(HttpClient client, Uri url, CancellationToken cancel)
    {
        for (int i = 0; i < 6; i++)
        {
            if (!TrustedDownload(url)) throw new IOException("Güncelleme adresi doğrulanamadı.");
            var reply = await client.GetAsync(url, HttpCompletionOption.ResponseHeadersRead, cancel);
            int status = (int)reply.StatusCode;
            if (status >= 300 && status < 400 && reply.Headers.Location != null)
            {
                url = new Uri(url, reply.Headers.Location);
                reply.Dispose();
                continue;
            }
            if (reply.IsSuccessStatusCode) return reply;
            reply.Dispose();
            throw new IOException("GitHub yanıtı: HTTP " + status);
        }
        throw new IOException("GitHub çok fazla yönlendirme döndürdü.");
    }

    static async Task CopyDownload(HttpContent content, Stream to, long limit, Action<long> progress, CancellationToken cancel)
    {
        int count;
        long total = 0;
        byte[] buffer = new byte[65536];
        using (var from = await content.ReadAsStreamAsync())
        {
            while ((count = await from.ReadAsync(buffer, 0, buffer.Length, cancel)) > 0)
            {
                total += count;
                if (total > limit) throw new IOException("Güncelleme dosyası beklenenden büyük.");
                await to.WriteAsync(buffer, 0, count, cancel);
                if (progress != null) progress(total);
            }
        }
    }

    static Manifest Parse(string text)
    {
        var manifest = Json.Deserialize<Manifest>(text);
        if (manifest == null || manifest.schema != 1 || !ValidTag(manifest.version) || manifest.files == null || manifest.files.Length > 120)
            throw new IOException("GitHub sürüm listesi geçersiz.");
        var paths = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach (var f in manifest.files)
        {
            if (f == null || !ValidPath(f.path) || !paths.Add(f.path) || !ValidTag(f.tag) || f.sha256 == null
                || !Regex.IsMatch(f.sha256, @"\A[a-f0-9]{64}\z") || f.asset != AssetName(f.path, f.sha256)
                || f.size <= 0 || f.size > MaxFileBytes)
                throw new IOException("GitHub dosya tanımı geçersiz.");
        }
        if (!paths.Contains("Launcher.exe") || !paths.Contains("Metin2_Release.exe") || !paths.Contains("pack/root.index") || !paths.Contains("pack/root.data"))
            throw new IOException("GitHub sürüm listesi eksik.");
        return manifest;
    }

    static HttpClient CreateClient(HttpClientHandler handler)
    {
        var http = new HttpClient(handler);
        http.Timeout = TimeSpan.FromSeconds(30);
        http.DefaultRequestHeaders.UserAgent.ParseAdd("Metin2OriginsLauncher/2.1");
        http.DefaultRequestHeaders.CacheControl = new System.Net.Http.Headers.CacheControlHeaderValue { NoCache = true };
        return http;
    }

    static async Task<Manifest> FetchManifest(HttpClient http, CancellationToken stop)
    {
        using (var deadline = CancellationTokenSource.CreateLinkedTokenSource(stop))
        {
            deadline.CancelAfter(TimeSpan.FromSeconds(30));
            using (var response = await Download(http, new Uri(Releases + "download/client-origins-stable/client-update-origins.json?rollout="+Guid.NewGuid().ToString("N")), deadline.Token))
            using (var buffer = new MemoryStream())
            {
                await CopyDownload(response.Content, buffer, MaxManifestBytes, null, deadline.Token);
                return Parse(System.Text.Encoding.UTF8.GetString(buffer.ToArray()));
            }
        }
    }

    public static async Task<Manifest> LatestManifest()
    {
        ServicePointManager.SecurityProtocol = SecurityProtocolType.Tls12;
        using (var handler = new HttpClientHandler { AllowAutoRedirect = false, UseCookies = false, UseDefaultCredentials = false })
        using (var http = CreateClient(handler))
            return await FetchManifest(http, CancellationToken.None);
    }

    public static void VerifyLaunch(string root, Manifest manifest)
    {
        if (manifest == null || manifest.files == null)
            throw new InvalidDataException("Güncelleme doğrulanamadı.");
        foreach (var file in manifest.files)
        {
            if (file.path == "Metin2_Release.exe" || file.path == "Launcher.exe" ||
                file.path.EndsWith(".dll", StringComparison.OrdinalIgnoreCase))
                if (!InstalledFileMatches(root, file))
                    throw new InvalidDataException("SHA-256: " + file.path);
        }
        if (!manifest.files.Any(f => f.path == "Metin2_Release.exe"))
            throw new InvalidDataException("Metin2_Release.exe");
    }

    public static bool IsPolicyBlock(int code)
    {
        // Windows policy or image trust failure. Never retry with elevated rights.
        return code == 4551 || code == 1260 || code == 577 ||
            code == unchecked((int)0xC0000428);
    }

    public static string PolicyMessage(int code, bool english)
    {
        return (english ? "Windows blocked a game file. Code " : "Windows bir oyun dosyasını engelledi. Kod ")
            + code + (english
            ? ". Check the official signed update. If blocked, send the file name and event time to support. Keep Windows protection enabled."
            : ". Resmî imzalı güncellemeyi kontrol et. Engel sürerse dosya adını ve olay saatini desteğe ilet. Windows koruması açık kalsın.");
    }

    public static string StartupMessage(int code, bool english)
    {
        if (IsPolicyBlock(code)) return PolicyMessage(code, english);
        string reason;
        switch (code)
        {
            case 126:
            case unchecked((int)0xC0000135):
                reason = english ? "A required component is missing." : "Gerekli bir bileşen eksik.";
                break;
            case 193:
            case unchecked((int)0xC000007B):
                reason = english ? "A program or library is incompatible or damaged." : "Program veya bir kitaplık uyumsuz ya da bozuk.";
                break;
            case 32:
            case 33:
                return english ? "A file is locked. Close other game and launcher windows and retry."
                    : "Dosya kullanımda. Diğer oyun ve başlatıcı pencerelerini kapatıp tekrar dene.";
            default: return null;
        }
        return reason + " (0x" + code.ToString("X8") + ") " + (english
            ? "Verify the official game installation. Do not download individual DLL files. If this persists, send this code to support."
            : "Resmî oyun kurulumunu doğrula. Tek tek DLL indirme. Sorun sürerse bu kodu desteğe ilet.");
    }

    public static bool RequiresUpdate(string root, Manifest installed, Manifest latest)
    {
        if (installed == null)
            return latest.files.Any(file => !InstalledFileMatches(root, file));

        var previous = installed.files.ToDictionary(file => file.path, StringComparer.OrdinalIgnoreCase);
        return latest.files.Any(file => {
            Entry known;
            return !previous.TryGetValue(file.path, out known) || known.sha256 != file.sha256 || known.size != file.size;
        });
    }

    sealed class BaseCatalog
    {
        public int schema { get; set; }
        public string version { get; set; }
        public BaseBundle[] bundles { get; set; }
    }

    sealed class BaseBundle
    {
        public string asset { get; set; }
        public long size { get; set; }
        public string sha256 { get; set; }
    }

    public static async Task<string> EnsureConfigTool(string root,string language)
    {
        bool english=language=="en";
        string path=english?"config-en.exe":"config-tr.exe";
        string hash=english
            ?"825a5e0a2df66d9a16add8d896b766778e99ff028eb1d62158ddc07e7ad8ada1"
            :"2c93120fdc524877fb2144edf80ca2b9737a1e0099b8af65541161976766025d";
        var entry=new Entry {
            path=path,
            tag="client-origins-stable",
            asset=AssetName(path,hash),
            size=3805696,
            sha256=hash
        };
        string target=SafePath(root,entry.asset+".exe");
        if(Matches(target,entry))return target;
        string temporary=SafePath(root,"config-"+Guid.NewGuid().ToString("N")+".tmp");
        ServicePointManager.SecurityProtocol=SecurityProtocolType.Tls12;
        try
        {
            using(var handler=new HttpClientHandler {AllowAutoRedirect=false,UseCookies=false,UseDefaultCredentials=false})
            using(var http=CreateClient(handler))
            using(var deadline=new CancellationTokenSource(TimeSpan.FromMinutes(2)))
            using(var response=await Download(http,new Uri(Releases+"download/"+entry.tag+"/"+entry.asset),deadline.Token))
            using(var output=new FileStream(temporary,FileMode.CreateNew,FileAccess.Write,FileShare.None))
                await CopyDownload(response.Content,output,entry.size,null,deadline.Token);
            if(!Matches(temporary,entry))throw new IOException("Oyunun ayar aracı doğrulanamadı.");
            if(File.Exists(target))File.Replace(temporary,target,null);
            else File.Move(temporary,target);
            return target;
        }
        finally
        {
            if(File.Exists(temporary))File.Delete(temporary);
        }
    }

    static async Task EnsureBase(string root, string work, HttpClient http, PatchWindow window, CancellationToken stop)
    {
        if (File.Exists(SafePath(root, "pack/locale.data")) && File.Exists(SafePath(root, "pack/item.data"))
            && File.Exists(SafePath(root, "granny2.dll")) && Directory.Exists(SafePath(root, "lib"))) return;
        window.Say("İlk kurulum için oyun dosyaları indiriliyor…");
        var release = Releases + "download/client-origins-stable/";
        BaseCatalog catalog;
        using (var response = await Download(http, new Uri(release + "client-base-origins.json"), stop))
        using (var buffer = new MemoryStream())
        {
            await CopyDownload(response.Content, buffer, MaxManifestBytes, null, stop);
            catalog = Json.Deserialize<BaseCatalog>(System.Text.Encoding.UTF8.GetString(buffer.ToArray()));
        }
        if (catalog == null || catalog.schema != 1 || catalog.version != "origins-base-2-5"
            || catalog.bundles == null || catalog.bundles.Length < 1 || catalog.bundles.Length > 12)
            throw new IOException("İlk kurulum listesi geçersiz.");
        var names = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach (var bundle in catalog.bundles)
        {
            if (bundle == null || bundle.asset == null || !Regex.IsMatch(bundle.asset, @"\AMetin2-Origins-base-[0-9]{2}\.zip\z")
                || !names.Add(bundle.asset) || bundle.size < 1 || bundle.size > 1024L * 1024 * 1024
                || bundle.sha256 == null || !Regex.IsMatch(bundle.sha256, @"\A[a-f0-9]{64}\z"))
                throw new IOException("İlk kurulum arşiv tanımı geçersiz.");
        }
        var staging = SafePath(work, "base-origins");
        Directory.CreateDirectory(staging);
        foreach (var bundle in catalog.bundles)
        {
            stop.ThrowIfCancellationRequested();
            var cache = SafePath(staging, bundle.asset);
            var description = new Entry { size = bundle.size, sha256 = bundle.sha256 };
            if (!await Task.Run(() => Matches(cache, description), stop))
            {
                using (var deadline = CancellationTokenSource.CreateLinkedTokenSource(stop))
                {
                    deadline.CancelAfter(TimeSpan.FromMinutes(20));
                    window.Say("İndiriliyor: " + bundle.asset);
                    using (var response = await Download(http, new Uri(release + bundle.asset), deadline.Token))
                    using (var output = new FileStream(cache, FileMode.Create, FileAccess.Write, FileShare.None, 65536, true))
                        await CopyDownload(response.Content, output, bundle.size, n => window.Progress(bundle.asset, n, bundle.size), deadline.Token);
                }
                if (!await Task.Run(() => Matches(cache, description), stop))
                    throw new IOException("İlk kurulum arşivi doğrulanamadı: " + bundle.asset);
            }
        }
        await Task.Run(() => ExtractBase(root, staging, catalog, stop), stop);
    }

    static void ExtractBase(string root, string staging, BaseCatalog catalog, CancellationToken stop)
    {
        var files = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        var extracted = SafePath(staging, "extracted");
        Directory.CreateDirectory(extracted);
        foreach (var bundle in catalog.bundles)
        using (var archive = ZipFile.OpenRead(SafePath(staging, bundle.asset)))
        {
            long expanded = 0;
            foreach (var entry in archive.Entries)
            {
                stop.ThrowIfCancellationRequested();
                var path = entry.FullName;
                if (!Regex.IsMatch(path, @"\A[\p{L}\p{N} _.,()!+@'\[\]-]+(?:/[\p{L}\p{N} _.,()!+@'\[\]-]+)*\z")
                    || path.Split('/').Any(p => p == "." || p == ".." || p.EndsWith(".") || p.EndsWith(" "))
                    || path.Equals("Launcher.exe", StringComparison.OrdinalIgnoreCase)
                    || path.Equals("Metin2_Release.exe", StringComparison.OrdinalIgnoreCase)
                    || !files.Add(path)) throw new IOException("İlk kurulumda geçersiz dosya yolu: " + path);
                expanded += entry.Length;
                if (expanded > bundle.size) throw new IOException("İlk kurulum arşivi beklenenden büyük.");
                var file = SafePath(extracted, path);
                Directory.CreateDirectory(Path.GetDirectoryName(file));
                entry.ExtractToFile(file, true);
            }
        }
        // Move the sentinel files last so interrupted installs retry after startup.
        foreach (var path in files.OrderBy(p => p.Equals("pack/locale.data", StringComparison.OrdinalIgnoreCase) ? 1 : 0))
        {
            stop.ThrowIfCancellationRequested();
            var destination = SafePath(root, path);
            Directory.CreateDirectory(Path.GetDirectoryName(destination));
            var from = SafePath(extracted, path);
            if (File.Exists(destination)) File.Replace(from, destination, null);
            else File.Move(from, destination);
        }
        foreach (var bundle in catalog.bundles) File.Delete(SafePath(staging, bundle.asset));
    }

    public static async Task<bool> Run(string root, PatchWindow window, Action<Manifest> ready = null)
    {
        var work = SafePath(root, WorkName);
        Directory.CreateDirectory(work);
        var stop = window.Stop.Token;
        window.Say("GitHub sürümü kontrol ediliyor…");
        ServicePointManager.SecurityProtocol = SecurityProtocolType.Tls12;
        using (var handler = new HttpClientHandler { AllowAutoRedirect = false, UseCookies = false, UseDefaultCredentials = false })
        using (var http = CreateClient(handler))
        {
            Manifest manifest;
            try { manifest = await FetchManifest(http, stop); }
            catch (Exception error)
            {
                if (!(error is HttpRequestException) && (!(error is IOException) || error.Message != "GitHub yanıtı: HTTP 404")) throw;
                stop.ThrowIfCancellationRequested();
                var localManifest = SafePath(root, "client-update-origins.json");
                if (!File.Exists(localManifest))
                    throw new IOException("GitHub sürümü alınamadı. İlk kurulum için bağlantıyı kontrol edip tekrar dene.", error);
                manifest = Parse(File.ReadAllText(localManifest));
                if (manifest.files.Any(file => !InstalledFileMatches(root, file)))
                    throw new IOException("Kurulu Metin2 Origins paketinin SHA-256 kontrolü başarısız.");
            }
            await EnsureBase(root, work, http, window, stop);
            window.Say(ReleaseLabel(manifest.version));
            var changed = await Task.Run(() => manifest.files.Where(file => !InstalledFileMatches(root, file)).ToArray(), stop);
            var launcher = changed.FirstOrDefault(f => f.path == "Launcher.exe");
            // Install the launcher first, so new protocol support is active before game files are applied.
            if (launcher != null) changed = new[] { launcher };
            foreach (var file in changed)
            {
                stop.ThrowIfCancellationRequested();
                string dest = Data(work, file.path);
                if (await Task.Run(() => Matches(dest, file), stop)) continue;
                window.Say("İndiriliyor: " + file.path);
                using (var deadline = CancellationTokenSource.CreateLinkedTokenSource(stop))
                {
                    deadline.CancelAfter(TimeSpan.FromMinutes(10));
                    using (var response = await Download(http, new Uri(Releases + "download/" + file.tag + "/" + file.asset), deadline.Token))
                    using (var stream = new FileStream(dest, FileMode.Create, FileAccess.Write, FileShare.None, 65536, true))
                        await CopyDownload(response.Content, stream, file.size, count => window.Progress(file.path, count, file.size), deadline.Token);
                }
                if (!await Task.Run(() => Matches(dest, file), stop))
                {
                    File.Delete(dest);
                    throw new IOException("SHA-256 doğrulaması başarısız: " + file.path);
                }
            }
            stop.ThrowIfCancellationRequested();
            if (launcher != null)
            {
                var helper = SafePath(work, "restart-" + Guid.NewGuid().ToString("N") + ".exe");
                File.Copy(Application.ExecutablePath, helper);
                string ticket = SafePath(work, "launcher.json");
                WriteJson(ticket, launcher);
                var filename = Path.GetFileName(Application.ExecutablePath);
                Process.Start(new ProcessStartInfo(helper, "--replace-launcher " + Process.GetCurrentProcess().Id + " \"" + filename + "\"") {
                    UseShellExecute = false, WorkingDirectory = root
                }).Dispose();
                return true;
            }
            if (changed.Length != 0) Apply(root, work, changed);
            var savedManifest = SafePath(root, "client-update-origins.json");
            try { WriteJson(savedManifest, manifest); }
            catch (IOException) { /* A read-only cache must not block a verified installation. */ }
            catch (UnauthorizedAccessException) { /* Same behavior for a non-writable game directory. */ }
            if (ready != null) ready(manifest);
            return false;
        }
    }

    static void Apply(string root, string work, Entry[] files)
    {
        var journal = SafePath(work, "journal.json");
        var entries = files.Select(f => new JournalEntry { path = f.path, original = File.Exists(SafePath(root, f.path)) }).ToArray();
        foreach (var file in entries) File.Delete(Backup(work, file.path));
        WriteJson(journal, entries);
        try
        {
            foreach (var entry in entries)
            {
                var target = SafePath(root, entry.path);
                Directory.CreateDirectory(Path.GetDirectoryName(target));
                if (entry.original) File.Replace(Data(work, entry.path), target, Backup(work, entry.path));
                else File.Move(Data(work, entry.path), target);
            }
            File.Delete(journal);
        }
        catch { Recover(root); throw; }
        foreach (var entry in entries)
        {
            try { File.Delete(Backup(work, entry.path)); }
            catch (IOException) { }
            catch (UnauthorizedAccessException) { }
        }
    }

    public static void ReplaceLauncher(int pid, string filename)
    {
        string helper = Application.ExecutablePath;
        string work = Path.GetDirectoryName(helper);
        if (Path.GetFileName(work) != WorkName || !Regex.IsMatch(Path.GetFileName(helper), @"\Arestart-[a-f0-9]{32}\.exe\z")) return;
        string root = Directory.GetParent(work).FullName;
        try
        {
            string launcher = LauncherPath(root, filename);
            try
            {
                using (var parent = Process.GetProcessById(pid))
                    if (!parent.WaitForExit(20000)) throw new IOException("Başlatıcı kapanmadı.");
            }
            catch (ArgumentException) { }
            var ticket = SafePath(work, "launcher.json");
            var entry = Json.Deserialize<Entry>(File.ReadAllText(ticket));
            string next = Data(work, "Launcher.exe");
            if (entry == null || entry.path != "Launcher.exe" || !Matches(next, entry)) throw new IOException("Yeni başlatıcı doğrulanamadı.");
            string backup = Backup(work, "Launcher.exe");
            File.Delete(backup);
            File.Replace(next, launcher, backup);
            try { Process.Start(new ProcessStartInfo(launcher) { WorkingDirectory = root, UseShellExecute = false }).Dispose(); }
            catch { File.Replace(backup, launcher, null); throw; }
        }
        catch (Exception e)
        {
            var win = e as System.ComponentModel.Win32Exception;
            MessageBox.Show(win != null && IsPolicyBlock(win.NativeErrorCode)
                ? PolicyMessage(win.NativeErrorCode, false) : e.Message, GameBrand.Name + " Güncelleme");
        }
    }
}
