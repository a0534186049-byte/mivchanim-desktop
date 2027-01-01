$ErrorActionPreference = 'Stop'
$exe = (Resolve-Path 'dist/Mivchanim/Mivchanim.exe').Path
$previousAppData = $env:APPDATA
$isolated = Join-Path $env:RUNNER_TEMP ('mivchanim-smoke-' + [guid]::NewGuid().ToString())
$p = $null
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class MivchanimSmoke {
    [DllImport("user32.dll", SetLastError = true)]
    public static extern IntPtr SendMessageTimeout(IntPtr hwnd, uint msg, UIntPtr wParam, IntPtr lParam, uint flags, uint timeout, out UIntPtr result);
    [DllImport("user32.dll")]
    public static extern bool IsHungAppWindow(IntPtr hwnd);
    [DllImport("user32.dll", SetLastError = true)]
    public static extern bool PostMessage(IntPtr hwnd, uint msg, UIntPtr wParam, IntPtr lParam);
}
'@
function Assert-Responsive($Process) {
    $Process.Refresh()
    if ($Process.HasExited) { throw "Packaged application exited prematurely: $($Process.ExitCode)" }
    $hwnd = $Process.MainWindowHandle
    if ($hwnd -eq [IntPtr]::Zero) { throw "Packaged application has no visible main window" }
    $result = [UIntPtr]::Zero
    $responded = [MivchanimSmoke]::SendMessageTimeout($hwnd, 0, [UIntPtr]::Zero, [IntPtr]::Zero, 2, 2000, [ref]$result)
    if ($responded -eq [IntPtr]::Zero -or [MivchanimSmoke]::IsHungAppWindow($hwnd)) {
        throw "Packaged application main window is unresponsive"
    }
}
try {
    $env:APPDATA = $isolated
    $settingsFolder = Join-Path $isolated 'מערכת מבחנים'
    New-Item -ItemType Directory -Force -Path $settingsFolder | Out-Null
    @{last_excel = (Join-Path $isolated 'missing-smoke.xlsx')} | ConvertTo-Json | Set-Content -Encoding utf8NoBOM (Join-Path $settingsFolder 'settings.json')
    $log = Join-Path $settingsFolder 'מבחנון-errors.log'
    $p = Start-Process -FilePath $exe -PassThru
    $deadline = (Get-Date).AddSeconds(75)
    $ready = $false
    do {
        Start-Sleep -Seconds 1
        $p.Refresh()
        if ($p.HasExited) { throw "Packaged app exited on startup: $($p.ExitCode)" }
        if ($p.MainWindowHandle -ne [IntPtr]::Zero -and (Test-Path $log)) {
            $ready = (Get-Content $log -Raw) -match 'Frontend initialized'
        }
    } while (!$ready -and (Get-Date) -lt $deadline)
    if (!$ready) { throw "No packaged GUI/JS initialization signal within 75s (runner desktop, WebView2, or app startup unavailable)" }
    Assert-Responsive $p
    $end = (Get-Date).AddSeconds(120)
    do {
        Start-Sleep -Seconds 2
        Assert-Responsive $p
    } while ((Get-Date) -lt $end)
    if ((Get-Content $log -Raw) -match 'Windows detected unresponsive UI|WebView2 script completion timed out|WebView2 process failed:') {
        throw "Runtime diagnostics detected a hang/failure"
    }
    Write-Host 'Packaged GUI initialized and remained responsive for at least 120 seconds.'
    # WM_CLOSE is the normal Windows close path used by Alt+F4/window controls.
    $p.Refresh()
    if (![MivchanimSmoke]::PostMessage($p.MainWindowHandle, 0x0010, [UIntPtr]::Zero, [IntPtr]::Zero)) {
        throw 'Unable to send native WM_CLOSE to the packaged app.'
    }
    if (!$p.WaitForExit(15000)) { throw 'Native WM_CLOSE did not exit within 15s; possible confirmation dialog or shutdown hang.' }
    if ($p.ExitCode -ne 0) { throw "Native close returned unexpected exit code $($p.ExitCode)" }
    if ((Get-Content $log -Raw) -notmatch 'WebView loop exited') { throw 'No clean WebView shutdown signal.' }
    Write-Host 'Native WM_CLOSE exited normally without confirmation.'
} finally {
    if ($null -ne $p) {
        $p.Refresh()
        if (!$p.HasExited) { Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue }
    }
    if (Test-Path $isolated) {
        Get-ChildItem -Path $isolated -Recurse -Filter '*errors.log' | ForEach-Object { Get-Content $_.FullName }
        Remove-Item -Path $isolated -Recurse -Force -ErrorAction SilentlyContinue
    }
    $env:APPDATA = $previousAppData
}
