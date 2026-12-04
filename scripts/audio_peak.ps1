# Is any sound leaving the computer right now? Reads the peak meter of the default output device (read only).
#   powershell -ExecutionPolicy Bypass -File <skill>\scripts\audio_peak.ps1 [-Seconds 3]
# Prints the highest peak seen (0 = silence, 1 = full scale). Use it to check that pressing a sound button in the
# book's viewer really plays it. It hears every program, so take a silent reading first (nothing pressed).
param([double]$Seconds = 3)

Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;

[ComImport, Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")]
class MMDeviceEnumeratorCom { }

[Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IMMDeviceEnumerator {
    int NotImpl1();
    int GetDefaultAudioEndpoint(int dataFlow, int role, out IMMDevice device);
}

[Guid("D666063F-1587-4E43-81F1-B948E807363F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IMMDevice {
    int Activate(ref Guid iid, int clsCtx, IntPtr activationParams, [MarshalAs(UnmanagedType.IUnknown)] out object iface);
}

[Guid("C02216F6-8C67-4B5B-9D00-D008E73E0064"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IAudioMeterInformation {
    int GetPeakValue(out float peak);
}

public static class OutputMeter {
    public static float Peak(double seconds) {
        var enumerator = (IMMDeviceEnumerator)(new MMDeviceEnumeratorCom());
        IMMDevice device;
        enumerator.GetDefaultAudioEndpoint(0, 1, out device);   // eRender, eMultimedia
        Guid iid = typeof(IAudioMeterInformation).GUID;
        object o;
        device.Activate(ref iid, 23, IntPtr.Zero, out o);         // CLSCTX_ALL
        var meter = (IAudioMeterInformation)o;
        float best = 0;
        var end = DateTime.UtcNow.AddSeconds(seconds);
        while (DateTime.UtcNow < end) {
            float p;
            meter.GetPeakValue(out p);
            if (p > best) best = p;
            System.Threading.Thread.Sleep(40);
        }
        return best;
    }
}
'@

$peak = [OutputMeter]::Peak($Seconds)
"peak {0:N4} over {1} s" -f $peak, $Seconds
if ($peak -lt 0.001) { "silence: no sound left the computer" } else { "sound detected" }
