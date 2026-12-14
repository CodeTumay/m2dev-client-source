using System;
using System.IO;
using System.Security.Cryptography;

static class LaunchChecks
{
    static void Main()
    {
        var root=Path.Combine(Path.GetTempPath(),"OriginsTest-"+Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(root);
        var file=Path.Combine(root,"Metin2_Release.exe");
        try
        {
            byte[] bytes={1,2,3};
            File.WriteAllBytes(file,bytes);
            string hash;
            using(var sha=SHA256.Create())hash=BitConverter.ToString(sha.ComputeHash(bytes)).Replace("-","");
            var manifest=new ClientUpdater.Manifest { files=new[] {
                new ClientUpdater.Entry { path="Metin2_Release.exe",size=3,sha256=hash }
            }};
            ClientUpdater.VerifyLaunch(root,manifest);
            File.WriteAllBytes(file,new byte[]{1,2,4});
            bool blocked=false;
            try { ClientUpdater.VerifyLaunch(root,manifest); }
            catch(InvalidDataException){blocked=true;}
            if(!blocked || !ClientUpdater.IsPolicyBlock(4551) || !ClientUpdater.IsPolicyBlock(1260) ||
                ClientUpdater.IsPolicyBlock(2)) throw new Exception("Verification failed");
            Console.WriteLine("Verified valid bytes, same-length corruption and policy errors");
        }
        finally { File.Delete(file); Directory.Delete(root); }
    }
}
