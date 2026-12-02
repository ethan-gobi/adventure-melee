. C:\adventure-melee\scripts\mex_common.ps1
$names = $MexAsm.GetTypes() | ForEach-Object {
  $t = $_
  $t.GetMethods($BF) | Where-Object { $_.DeclaringType -eq $t -and $_.Name -match 'Costume|CSP|Stock|Icon|AddFile|ImportFile|SetFile' } | ForEach-Object { "$($t.FullName)::$($_.ToString())" }
}
$names | Sort-Object -Unique
"--- MEXCostume members"
$ct = $MexAsm.GetType('mexTool.Core.MEXCostume'); $ct.GetMembers($BF) | ForEach-Object { "  $($_.MemberType) $($_.ToString())" }
