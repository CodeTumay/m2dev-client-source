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
            foreach(int code in new[]{4551,1260,577,unchecked((int)0xc0000428),126,193,32,33,
                unchecked((int)0xc0000135),unchecked((int)0xc000007b)})
            {
                string en=ClientUpdater.StartupMessage(code,true),tr=ClientUpdater.StartupMessage(code,false);
                if(string.IsNullOrEmpty(en)||string.IsNullOrEmpty(tr)||en==tr)throw new Exception("Message "+code);
            }
            if(ClientUpdater.StartupMessage(0,true)!=null || ClientUpdater.StartupMessage(9876,false)!=null)
                throw new Exception("Unexpected message");
            Console.WriteLine("Verified game integrity and bilingual Windows startup errors");
        }
        finally { File.Delete(file); Directory.Delete(root); }
    }
}
