$ErrorActionPreference='Stop'
Add-Type -TypeDefinition @"
using System;using System.Runtime.InteropServices;
public static class Drv{
 [DllImport("kernel32",CharSet=CharSet.Ansi)] public static extern IntPtr LoadLibrary(string n);
 [DllImport("kernel32")] public static extern bool SetDllDirectory(string n);
 [UnmanagedFunctionPointer(CallingConvention.Winapi)]
 public delegate int Gen(IntPtr o,ref int ol,IntPtr r,int rl);
 public static IntPtr Fn;
 public static byte[] Entropy(byte[] rnd){
  IntPtr pr=Marshal.AllocHGlobal(rnd.Length);Marshal.Copy(rnd,0,pr,rnd.Length);
  IntPtr po=Marshal.AllocHGlobal(64);int ol=64;
  var d=(Gen)Marshal.GetDelegateForFunctionPointer(Fn,typeof(Gen));
  int r=d(po,ref ol,pr,rnd.Length);
  byte[] o=null;
  if(r==0 && ol>0 && ol<=64){o=new byte[ol];Marshal.Copy(po,o,0,ol);}
  Marshal.FreeHGlobal(pr);Marshal.FreeHGlobal(po);return o;}
}
"@
$dll=Join-Path $PSScriptRoot 'driver\gfspi.dll'
[Drv]::SetDllDirectory((Split-Path $dll))|Out-Null
$h=[Drv]::LoadLibrary($dll); if($h -eq [IntPtr]::Zero){throw "LoadLibrary failed"}
[Drv]::Fn=[IntPtr]($h.ToInt64()+0x3F254)
Add-Type -AssemblyName System.Security
$cache=[IO.File]::ReadAllBytes("C:\ProgramData\Goodix\Goodix_Cache.bin")
function Try-Unseal($sealed,$seed){
 $ent=[Drv]::Entropy($seed); if($ent -eq $null -or $ent.Length -ne 48){return $null}
 try{ return [Security.Cryptography.ProtectedData]::Unprotect($sealed,$ent,'CurrentUser') }catch{ return $null }
}
# primary: seed = last 8 bytes, sealed = the rest
$seed=$cache[($cache.Length-8)..($cache.Length-1)]
$sealed=$cache[0..($cache.Length-9)]
$psk=Try-Unseal $sealed $seed
if($psk -ne $null -and $psk.Length -eq 32){
 $hex=([BitConverter]::ToString($psk) -replace '-','')
 Set-Content C:\ProgramData\Goodix\psk_recovered.txt ("psk="+$hex) -Encoding ascii
 Write-Host "RECOVERED (primary split). written to C:\ProgramData\Goodix\psk_recovered.txt" -ForegroundColor Green
 return
}
Write-Host "primary split failed; brute-forcing split point + 8-byte seed within the cache..." -ForegroundColor Yellow
for($sp=$cache.Length-8; $sp -ge 300; $sp--){
 $sealed=$cache[0..($sp-1)]
 for($i=0;$i -le $cache.Length-8;$i++){
  $seed=$cache[$i..($i+7)]
  $psk=Try-Unseal $sealed $seed
  if($psk -ne $null -and $psk.Length -eq 32){
   $hex=([BitConverter]::ToString($psk) -replace '-','')
   Set-Content C:\ProgramData\Goodix\psk_recovered.txt ("split=$sp seedoff=$i psk="+$hex) -Encoding ascii
   Write-Host ("RECOVERED split=$sp seedoff=$i -> psk_recovered.txt") -ForegroundColor Green
   return
  }
 }
}
Write-Host "Still not found." -ForegroundColor Red
