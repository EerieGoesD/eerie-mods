# Put the test DuckStation's window off the visible desktop (not minimized), so PrintWindow can capture it
# without it ever being on the user's screen.
param([int]$ProcId, [int]$W = 1060, [int]$H = 860)
Add-Type @"
using System; using System.Runtime.InteropServices;
public class W2 {
  [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c);
  [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr a, int x, int y, int cx, int cy, uint f);
  [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc cb, IntPtr p);
  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
  [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
  public delegate bool EnumProc(IntPtr h, IntPtr p);
}
"@
[W2]::SetProcessDPIAware() | Out-Null
$found = @()
[W2]::EnumWindows({ param($h, $p) $pid2 = 0; [W2]::GetWindowThreadProcessId($h, [ref]$pid2) | Out-Null; if ($pid2 -eq $ProcId -and [W2]::IsWindowVisible($h)) { $script:found += $h }; $true }, [IntPtr]::Zero) | Out-Null
$h = $found[0]
[W2]::ShowWindow($h, 4) | Out-Null          # SW_SHOWNOACTIVATE: restore without taking focus
[W2]::SetWindowPos($h, [IntPtr]::Zero, -6000, -3000, $W, $H, 0x0014) | Out-Null   # NOZORDER | NOACTIVATE
"moved $h"
