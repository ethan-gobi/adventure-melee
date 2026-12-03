# Exports Marth as a MexTool fighter package (zip) from a working copy of the clean ISO. Writes no ISO.
. C:\adventure-melee\scripts\mex_common.ps1
$log = 'C:\adventure-melee\work\dialogs_marth_export.log'
$w = Start-DialogWatcher $log
try {
    Copy-Item 'C:\adventure-melee\base\Melee NTSC 1.02 clean.iso' 'C:\adventure-melee\work\work.iso' -Force
    Set-ItemProperty 'C:\adventure-melee\work\work.iso' -Name IsReadOnly -Value $false
    [void](Mex-Static 'InitFromISO' @('C:\adventure-melee\work\work.iso'))
    $marth = (Mex-Field 'Fighters') | Where-Object { $_.FighterDataPath -eq 'PlMs.dat' } | Select-Object -First 1
    $out = 'C:\adventure-melee\work\marth_package.zip'
    Remove-Item $out -ErrorAction SilentlyContinue
    Obj-Call $marth 'SaveFighterToPackage' @($out)
    "exported: " + (Get-Item $out).Length + " bytes"
    Mex-Static 'Close'
} catch { "ERROR: " + $_.Exception.ToString() }
finally { Stop-Process -Id $w.Id -Force -ErrorAction SilentlyContinue }
