# Builds a new versioned ISO: clean Melee copy + m-ex + the Sonic fighter package (+ Cloud's package from v91).
# Usage: powershell -File build_iso.ps1 -Version v01 -Package C:\adventure-melee\work\sonic_package_v01.zip
# Never overwrites an existing build and never touches base\Melee NTSC 1.02 clean.iso.
param([Parameter(Mandatory)][string]$Version, [string]$Package, [switch]$NoFighter, [switch]$NoIcon, [string]$SoundBank, [string]$IconPng, [string]$EmblemPng, [string]$CloudDat, [string]$CloudCsp, [string]$CloudStock, [string]$CloudPackage, [string]$CloudIconPng)
. C:\adventure-melee\scripts\mex_common.ps1
$out = "C:\adventure-melee\builds\Melee - Sonic $Version.iso"
if (Test-Path $out) { throw "Build already exists, refusing to overwrite: $out" }
$log = "C:\adventure-melee\work\dialogs_$Version.log"
Remove-Item $log -ErrorAction SilentlyContinue
$w = Start-DialogWatcher $log
try {
    Copy-Item 'C:\adventure-melee\base\Melee NTSC 1.02 clean.iso' 'C:\adventure-melee\work\work.iso' -Force
    Set-ItemProperty 'C:\adventure-melee\work\work.iso' -Name IsReadOnly -Value $false
    if (-not (Mex-Static 'InitFromISO' @('C:\adventure-melee\work\work.iso'))) { throw 'InitFromISO failed' }
    $fighters = Mex-Field 'Fighters'
    "fighters before: $($fighters.Count)"

    if (-not $NoFighter) {
    $ft = $MexAsm.GetType('mexTool.Core.MEXFighter')
    $ft.GetMethod('InstallFighterFromFile', $BF).Invoke($null, @($Package))
    "fighters after: $($fighters.Count)"
    $sonic = $fighters | Where-Object { $_.NameText -eq 'Sonic' } | Select-Object -First 1
    if (-not $sonic) { throw 'Sonic was not installed' }
    "Sonic internal index: " + $fighters.IndexOf($sonic) + "  files: $($sonic.FighterDataPath), $($sonic.AnimFile)  mex=$($sonic.IsMEXFighter)"
    # Kirby hat: the exported package has no Kirby costume entries, so copy Captain Falcon's (same hat file).
    $falconF = $fighters | Where-Object { $_.NameText -eq 'C. Falcon' } | Select-Object -First 1
    $kf = $sonic.GetType().GetField('KirbyCostumes', $BF)
    $srcK = $kf.GetValue($falconF.PSObject.BaseObject); $dstK = $kf.GetValue($sonic.PSObject.BaseObject)
    "Kirby hat entries: Falcon $($srcK.Count), Sonic $($dstK.Count)"
    if ($dstK.Count -eq 0 -and $srcK.Count -gt 0) {
        $oeK = $MexAsm.GetType('System.ObjectExtensions')
        foreach ($kc in $srcK) {
            $o = $kc.PSObject.BaseObject
            $cp = ($oeK.GetMethods($BF) | Where-Object { $_.Name -eq 'Copy' -and $_.IsGenericMethod } | Select-Object -First 1).MakeGenericMethod($o.GetType()).Invoke($null, [object[]]@($o))
            $dstK.Add($cp)
        }
        "Kirby hat entries copied to Sonic: $($dstK.Count)"
    }
    $i = 0; foreach ($x in $fighters) { if ($i -ge 24) { "  {0,2} {1}" -f $i, $x.NameText }; $i++ }

    if ($SoundBank) {
        # Sonic's own sound bank, built from a manifest of WAV files (index order = sound ID - 560000). A new bank, so Falcon's
        # captain.ssm is left as it is. Script settings are copied from Falcon's bank.
        $man = Get-Content $SoundBank -Raw | ConvertFrom-Json
        $banks = Mex-Field 'SoundBanks'
        $cap = $banks | Where-Object { $_.SoundBank.Name -eq 'captain.ssm' } | Select-Object -First 1
        $mm = [AppDomain]::CurrentDomain.GetAssemblies() | Where-Object { $_.GetName().Name -eq 'MeleeMedia' } | Select-Object -First 1
        $ssm = [Activator]::CreateInstance($mm.GetType('MeleeMedia.Audio.SSM'))
        $ssm.Name = 'sonic.ssm'
        $scripts = New-Object System.Collections.ArrayList
        $codeT = $mm.GetType('MeleeMedia.Audio.SEMCode'); $enumT = $mm.GetType('MeleeMedia.Audio.SEM_CODE')
        foreach ($e in $man) {
            $dsp = [Activator]::CreateInstance($mm.GetType('MeleeMedia.Audio.DSP'))
            $dsp.FromFormat([IO.File]::ReadAllBytes($e.wav), 'wav')
            $ssm.AddSound($dsp)
            $sc = [Activator]::CreateInstance($mm.GetType('MeleeMedia.Audio.SEMBankScript'))
            $sc.Name = 'SONIC_' + $e.name.ToUpper()
            foreach ($cv in @(@('SET_SFXID', [int]$e.index), @('SET_REVERB1', 1), @('SET_PRIORITY', 15), @('PLAY', 200), @('END_PLAYBACK', 0))) {
                $c = [Activator]::CreateInstance($codeT, [object[]]@([Enum]::Parse($enumT, $cv[0])))
                $c.Value = $cv[1]
                $sc.Codes.Add($c)
            }
            [void]$scripts.Add($sc)
        }
        $sem = [Activator]::CreateInstance($mm.GetType('MeleeMedia.Audio.SEMBank'))
        $arr = [Array]::CreateInstance($mm.GetType('MeleeMedia.Audio.SEMBankScript'), $scripts.Count)
        for ($k = 0; $k -lt $scripts.Count; $k++) { $arr[$k] = $scripts[$k] }
        $sem.Scripts = $arr
        $bankT = $MexAsm.GetType('mexTool.Core.MEXSoundBank')
        $nb = [Activator]::CreateInstance($bankT, [object[]]@($sem, $ssm))
        $nb.Group = $cap.Group; $nb.Flags = $cap.Flags; $nb.GroupFlags = $cap.GroupFlags
        $banks.Add($nb)
        $sonic.SoundBank = $nb
        $bi = $banks.IndexOf($nb)
        "Sonic sound bank: sonic.ssm, $($man.Count) sounds, bank index $bi (script IDs ${bi}0000+)"
        if ($bi -ne 56) { throw "sound bank index is $bi, but Sonic's scripts were built for 56" }
    }

    if (-not $NoIcon) {
    # Character-select icon: clone Captain Falcon's icon and place it in the gap right of Roy.
    $icons = Mex-Field 'FighterIcons'
    $src = $icons | Where-Object { $_.Fighter.NameText -eq 'C. Falcon' } | Select-Object -First 1
    # same steps as MexTool's own "add icon" button: copy an icon without its image, then copy the image
    $oe = $MexAsm.GetType('System.ObjectExtensions')
    function Copy-Obj($o) { $o = $o.PSObject.BaseObject; ($oe.GetMethods($BF) | Where-Object { $_.Name -eq 'Copy' -and $_.IsGenericMethod } | Select-Object -First 1).MakeGenericMethod($o.GetType()).Invoke($null, [object[]]@($o)) }
    $img = $src.Image; $src.Image = $null
    $icon = Copy-Obj $src
    $icon.Image = Copy-Obj $img
    $src.Image = $img
    $icon.Fighter = $sonic
    $roy = $icons | Where-Object { $_.Fighter.NameText -eq 'Roy' } | Select-Object -First 1
    "Roy icon at X=$($roy.X) Y=$($roy.Y) W=$($roy.Width);  Falcon icon at X=$($src.X) Y=$($src.Y)"
    # v76: in the empty slot at the left end of the bottom row (left of Pichu); right of Roy (v1-v75) is past the edge of
    # the grid, where the screen frame cut the icon off
    $pichu = $icons | Where-Object { $_.Fighter.NameText -eq 'Pichu' } | Select-Object -First 1
    $icon.X = $pichu.X - ($roy.X - ($icons | Where-Object { $_.Fighter.NameText -eq 'Marth' } | Select-Object -First 1).X); $icon.Y = $pichu.Y
    "Pichu icon at X=$($pichu.X) Y=$($pichu.Y)"
    $icon.StartX = $icon.X; $icon.StartY = $icon.Y
    if ($IconPng) {    # v67: Sonic's own picture instead of Captain Falcon's, same size and format as the slot's image
        Add-Type -AssemblyName System.Drawing
        $td = $icon.Image.ImageData
        $w = [int]$td.Width; $h = [int]$td.Height
        $bmp = New-Object System.Drawing.Bitmap($w, $h, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
        $gr = [System.Drawing.Graphics]::FromImage($bmp); $gr.InterpolationMode = 'HighQualityBicubic'
        $src0 = [System.Drawing.Image]::FromFile($IconPng); $gr.DrawImage($src0, 0, 0, $w, $h); $gr.Dispose(); $src0.Dispose()
        $bd = $bmp.LockBits((New-Object System.Drawing.Rectangle(0, 0, $w, $h)), 'ReadOnly', [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
        $bytes = New-Object byte[] ($w * $h * 4); [System.Runtime.InteropServices.Marshal]::Copy($bd.Scan0, $bytes, 0, $bytes.Length); $bmp.UnlockBits($bd); $bmp.Dispose()
        "icon image was $w x $h $($td.Format)"
        $icon.Image.EncodeImageData($bytes, $w, $h, [HSDRaw.GX.GXTexFmt]::RGB5A3, [HSDRaw.GX.GXTlutFmt]::RGB5A3)
        "icon image replaced from $IconPng"
    }
    $icons.Add($icon.PSObject.BaseObject)
    Add-Type -AssemblyName System.Drawing
    if ($EmblemPng) {   # v74: Sonic's own series emblem (white head silhouette), a copy of Falcon's emblem slot with a new image
        $emb = Mex-Field 'Emblems'
        $srcE = $emb[[int]$falconF.InsigniaID]
        $ed = $srcE.ImageData
        $ew = [int]$ed.Width; $eh = [int]$ed.Height
        $keepImg = $srcE.ImageData; $keepTlut = $srcE.TlutData
        $hashBefore = [BitConverter]::ToString((New-Object Security.Cryptography.MD5CryptoServiceProvider).ComputeHash($keepImg.ImageData))
        $srcE.ImageData = $null; $srcE.TlutData = $null
        $newE = Copy-Obj $srcE                      # without its image, so the new image never overwrites the original's
        $srcE.ImageData = $keepImg; $srcE.TlutData = $keepTlut
        $bmpE = New-Object System.Drawing.Bitmap($ew, $eh, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
        $grE = [System.Drawing.Graphics]::FromImage($bmpE); $grE.InterpolationMode = 'HighQualityBicubic'
        $srcImgE = [System.Drawing.Image]::FromFile($EmblemPng); $grE.DrawImage($srcImgE, 0, 0, $ew, $eh); $grE.Dispose(); $srcImgE.Dispose()
        $bdE = $bmpE.LockBits((New-Object System.Drawing.Rectangle(0, 0, $ew, $eh)), 'ReadOnly', [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
        $bytesE = New-Object byte[] ($ew * $eh * 4); [System.Runtime.InteropServices.Marshal]::Copy($bdE.Scan0, $bytesE, 0, $bytesE.Length); $bmpE.UnlockBits($bdE); $bmpE.Dispose()
        for ($i = 0; $i -lt $bytesE.Length; $i += 4) { $a = $bytesE[$i + 3]; $bytesE[$i] = $a; $bytesE[$i + 1] = $a; $bytesE[$i + 2] = $a }   # shape into intensity too
        "emblem image was $ew x $eh $($ed.Format), Falcon's emblem index $($falconF.InsigniaID)"
        $newE.EncodeImageData($bytesE, $ew, $eh, $ed.Format, [HSDRaw.GX.GXTlutFmt]::IA8)
        $emb.Add($newE)
        $sonic.InsigniaID = [byte]($emb.Count - 1)
        "Sonic emblem index $($sonic.InsigniaID) of $($emb.Count)"
        $hashAfter = [BitConverter]::ToString((New-Object Security.Cryptography.MD5CryptoServiceProvider).ComputeHash($emb[[int]$falconF.InsigniaID].ImageData.ImageData))
        "original emblem $($falconF.InsigniaID) unchanged: $($hashBefore -eq $hashAfter)"
        $fighters | Where-Object { $_.InsigniaID -eq $falconF.InsigniaID } | ForEach-Object { "  emblem $($falconF.InsigniaID) is used by: $($_.NameText)" }
    }
    "icons: $($icons.Count); Sonic icon at X=$($icon.X) Y=$($icon.Y)"

    }
    }
    if ($CloudDat) {
        # v86: Cloud (KH2) as Marth's 6th costume. New file PlMsCl.dat; Marth's five costumes, PlMs.dat and his
        # portraits/stock icons are not changed (the new entry gets copies of costume 0's image objects).
        Add-Type -AssemblyName System.Drawing
        $resC = Mex-Prop 'ImageResource'
        if (-not $resC.AddFile('PlMsCl.dat', [IO.File]::ReadAllBytes($CloudDat))) { "note: AddFile returned false (file may already exist)" }
        $marthF = $fighters | Where-Object { $_.NameText -eq 'Marth' } | Select-Object -First 1
        $c0 = $marthF.Costumes[0]
        $ct = $MexAsm.GetType('mexTool.Core.MEXCostume')
        $nc = [Activator]::CreateInstance($ct)
        $nc.FileName = 'PlMsCl.dat'; $nc.ModelSymbol = 'PlyMars5KCl_Share_joint'; $nc.MaterialSymbol = 'PlyMars5KCl_Share_matanim_joint'; $nc.VisibilityIndex = 0
        foreach ($pair in @(@('CSP', $CloudCsp), @('Icon', $CloudStock))) {
            $fld = $ct.GetField($pair[0], $BF); $src = $fld.GetValue($c0.PSObject.BaseObject)
            if (-not $src) { "costume 0 has no $($pair[0])"; continue }
            $hashB = [BitConverter]::ToString((New-Object Security.Cryptography.MD5CryptoServiceProvider).ComputeHash($src.ImageData.ImageData))
            $ki = $src.ImageData; $kt = $src.TlutData
            if ($pair[1]) { $src.ImageData = $null; $src.TlutData = $null }
            $cp = Copy-Obj $src
            $src.ImageData = $ki; $src.TlutData = $kt
            if ($pair[1]) {
                $iw = [int]$ki.Width; $ih = [int]$ki.Height
                $bmpC = New-Object System.Drawing.Bitmap($iw, $ih, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
                $grC = [System.Drawing.Graphics]::FromImage($bmpC); $grC.InterpolationMode = 'HighQualityBicubic'
                $imC = [System.Drawing.Image]::FromFile($pair[1]); $grC.DrawImage($imC, 0, 0, $iw, $ih); $grC.Dispose(); $imC.Dispose()
                $bdC = $bmpC.LockBits((New-Object System.Drawing.Rectangle(0, 0, $iw, $ih)), 'ReadOnly', [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
                $byC = New-Object byte[] ($iw * $ih * 4); [System.Runtime.InteropServices.Marshal]::Copy($bdC.Scan0, $byC, 0, $byC.Length); $bmpC.UnlockBits($bdC); $bmpC.Dispose()
                $cp.EncodeImageData($byC, $iw, $ih, [HSDRaw.GX.GXTexFmt]::RGB5A3, [HSDRaw.GX.GXTlutFmt]::RGB5A3)
                "Cloud $($pair[0]): $iw x $ih from $($pair[1]) (Marth's is $($ki.Format))"
            }
            $fld.SetValue($nc, $cp)
            $hashA = [BitConverter]::ToString((New-Object Security.Cryptography.MD5CryptoServiceProvider).ComputeHash($fld.GetValue($c0.PSObject.BaseObject).ImageData.ImageData))
            "Marth costume 0 $($pair[0]) unchanged: $($hashB -eq $hashA)"
        }
        $marthF.Costumes.Add($nc)
        "Marth costumes: $($marthF.Costumes.Count) (last: $($nc.FileName) $($nc.ModelSymbol))"
    }
    if ($CloudPackage) {
        # v91: Cloud (KH2 model) as his own fighter, a plain clone of Marth (his package from mex_export_marth.ps1, renamed
        # by make_cloud_package.py). Installed after Sonic so Sonic's fighter index and sound bank index stay as they were.
        $oeC = $MexAsm.GetType('System.ObjectExtensions')
        function Copy-ObjC($o) { $o = $o.PSObject.BaseObject; ($oeC.GetMethods($BF) | Where-Object { $_.Name -eq 'Copy' -and $_.IsGenericMethod } | Select-Object -First 1).MakeGenericMethod($o.GetType()).Invoke($null, [object[]]@($o)) }
        $ftC = $MexAsm.GetType('mexTool.Core.MEXFighter')
        $ftC.GetMethod('InstallFighterFromFile', $BF).Invoke($null, @($CloudPackage))
        $cloud = $fighters | Where-Object { $_.NameText -eq 'Cloud' } | Select-Object -First 1
        if (-not $cloud) { throw 'Cloud was not installed' }
        "Cloud internal index: " + $fighters.IndexOf($cloud) + "  files: $($cloud.FighterDataPath), $($cloud.AnimFile)  costumes: $($cloud.Costumes.Count)"
        $marthC = $fighters | Where-Object { $_.NameText -eq 'Marth' } | Select-Object -First 1
        $kfC = $cloud.GetType().GetField('KirbyCostumes', $BF)
        $srcKC = $kfC.GetValue($marthC.PSObject.BaseObject); $dstKC = $kfC.GetValue($cloud.PSObject.BaseObject)
        if ($dstKC.Count -eq 0) { foreach ($kc in $srcKC) { $dstKC.Add((Copy-ObjC $kc)) } }
        "Kirby hat entries: Marth $($srcKC.Count), Cloud $($dstKC.Count)"
        $iconsC = Mex-Field 'FighterIcons'
        $srcIC = $iconsC | Where-Object { $_.Fighter.NameText -eq 'Marth' } | Select-Object -First 1
        $royC = $iconsC | Where-Object { $_.Fighter.NameText -eq 'Roy' } | Select-Object -First 1
        $imgC = $srcIC.Image; $srcIC.Image = $null
        $iconC = Copy-ObjC $srcIC
        $iconC.Image = Copy-ObjC $imgC
        $srcIC.Image = $imgC
        $iconC.Fighter = $cloud
        $iconC.X = $royC.X + ($royC.X - $srcIC.X); $iconC.Y = $royC.Y      # right of Roy, in the Ganondorf / Young Link column
        $iconC.StartX = $iconC.X; $iconC.StartY = $iconC.Y
        if ($CloudIconPng) {
            Add-Type -AssemblyName System.Drawing
            $tdC = $iconC.Image.ImageData; $wC = [int]$tdC.Width; $hC = [int]$tdC.Height
            $bmpI = New-Object System.Drawing.Bitmap($wC, $hC, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
            $grI = [System.Drawing.Graphics]::FromImage($bmpI); $grI.InterpolationMode = 'HighQualityBicubic'
            $imI = [System.Drawing.Image]::FromFile($CloudIconPng); $grI.DrawImage($imI, 0, 0, $wC, $hC); $grI.Dispose(); $imI.Dispose()
            $bdI = $bmpI.LockBits((New-Object System.Drawing.Rectangle(0, 0, $wC, $hC)), 'ReadOnly', [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
            $byI = New-Object byte[] ($wC * $hC * 4); [System.Runtime.InteropServices.Marshal]::Copy($bdI.Scan0, $byI, 0, $byI.Length); $bmpI.UnlockBits($bdI); $bmpI.Dispose()
            $iconC.Image.EncodeImageData($byI, $wC, $hC, [HSDRaw.GX.GXTexFmt]::RGB5A3, [HSDRaw.GX.GXTlutFmt]::RGB5A3)
            "Cloud icon image: $wC x $hC from $CloudIconPng"
        }
        $iconsC.Add($iconC.PSObject.BaseObject)
        "Cloud icon at X=$($iconC.X) Y=$($iconC.Y); icons: $($iconsC.Count)"
    }
    $progress = [System.ComponentModel.ProgressChangedEventHandler] { param($s, $e) }
    Mex-Static 'PrepareSave' @($progress)
    # Same as MexTool's Save button: rebuild codes.gct from m-ex's base code plus the enabled codes in lib\codes.ini.
    $cpType = $MexAsm.GetType('mexTool.GUI.Pages.CodesPage')
    $codesPage = [Activator]::CreateInstance($cpType)
    $saveCodes = $cpType.GetMethod('SaveCodes', $BF)
    $codeArgs = [object[]]@($null)
    [void]$saveCodes.Invoke($codesPage, $codeArgs)
    $failed = $codeArgs[0]
    "codes.gct rebuilt; failed codes: " + $(if ($failed -and $failed.Length) { $failed -join ', ' } else { 'none' })
    $res = Mex-Prop 'ImageResource'
    $save = $res.GetType().GetMethod('Save', $BF)
    $save.Invoke($res, @($progress, $out, $true))
    # MexTool's rebuild can end the image a few bytes short of the last file, which Dolphin reports as a
    # disc read error. Pad to the standard GameCube disc size.
    $discSize = 1459978240
    $len = (Get-Item $out).Length
    if ($len -lt $discSize) {
        $fs = [IO.File]::Open($out, 'Open', 'Write'); $fs.SetLength($discSize); $fs.Close()
        "padded $len -> $discSize bytes"
    }
    "saved: $out  " + (Get-Item $out).Length + " bytes"
    Mex-Static 'Close'
} catch { "ERROR: " + $_.Exception.ToString(); if (Test-Path $out) { "partial output left at $out" } }
finally { Stop-Process -Id $w.Id -Force -ErrorAction SilentlyContinue; "--- dialogs answered ---"; if (Test-Path $log) { Get-Content $log } }
