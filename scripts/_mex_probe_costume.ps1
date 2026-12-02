. C:\adventure-melee\scripts\mex_common.ps1
$w = Start-DialogWatcher 'C:\adventure-melee\work\dialogs_probe.log'
try {
    Copy-Item 'C:\adventure-melee\base\Melee NTSC 1.02 clean.iso' 'C:\adventure-melee\work\work.iso' -Force
    Set-ItemProperty 'C:\adventure-melee\work\work.iso' -Name IsReadOnly -Value $false
    [void](Mex-Static 'InitFromISO' @('C:\adventure-melee\work\work.iso'))
    $marth = (Mex-Field 'Fighters') | Where-Object { $_.NameText -eq 'Marth' } | Select-Object -First 1
    $marth.GetType().GetFields($BF) + $marth.GetType().GetProperties($BF) | Where-Object { $_.Name -match 'ostume|Kirby|CSP|Stock' } | ForEach-Object { "member $($_.Name) : $($_.ToString())" }
    $cf = $marth.GetType().GetField('Costumes', $BF); if (-not $cf) { $cf = $marth.GetType().GetProperty('Costumes', $BF) }
    $cs = $cf.GetValue($marth.PSObject.BaseObject)
    "count $($cs.Count) type $($cs.GetType().FullName)"
    foreach ($c in $cs) { $c.GetType().GetProperties($BF) | ForEach-Object { "  {0} = {1}" -f $_.Name, $_.GetValue($c) }; "  --" }
} catch { "ERROR: " + $_.Exception.ToString() } finally { Stop-Process -Id $w.Id -Force -ErrorAction SilentlyContinue }
