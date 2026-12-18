import base64, ctypes, faulthandler, json, logging, logging.handlers, os, platform, re, socket, subprocess, sys, threading, time, traceback
from pathlib import Path
from PySide6.QtCore import Qt, QThread, Signal, QPropertyAnimation, QByteArray, QLineF, QStandardPaths, QTimer, QtMsgType, qInstallMessageHandler
from PySide6.QtGui import QColor, QIcon, QLinearGradient, QPainter, QPen, QPixmap, QRadialGradient
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import *

VERSION = "5.1"
from compx import CompXPage
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)

def svg(path, size=32, color="#2f8cff"):
    data = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="{path}"/></svg>'
    pm = QPixmap(size, size); pm.fill(Qt.transparent)
    p = QPainter(pm); QSvgRenderer(QByteArray(data.encode())).render(p); p.end()
    return pm

LOGO = "M4 20V4l16 16V4"
CV = r"Software\Microsoft\Windows\CurrentVersion"
REG = r"""function NxSet($p,$n,$v,$t='DWord'){if(!(Test-Path $p)){New-Item $p -Force|Out-Null};New-ItemProperty $p -Name $n -Value $v -PropertyType $t -Force|Out-Null}
"""

def app(pid):
    return f"""winget list --id {pid} -e --accept-source-agreements | Out-Null
if($LASTEXITCODE -eq 0){{'Вже встановлено';exit 3}}
winget install --id {pid} -e --source winget --silent --accept-package-agreements --accept-source-agreements
if($LASTEXITCODE){{throw "winget: код $LASTEXITCODE"}}"""

GROUPS = [
 ("SYSTEM OPTIMIZATION", "M13 2 4 14h7l-1 8 9-12h-7z", [
  ("Точка відновлення", r"""Enable-ComputerRestore -Drive "$env:SystemDrive\"
Checkpoint-Computer -Description 'NEXUS' -WarningVariable w
if($w){throw "$w"}"""),
  ("Висока продуктивність", "powercfg /setactive 8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c\nif($LASTEXITCODE){throw 'План недоступний'}"),
  ("Панель завдань ліворуч (лише Windows 11)", REG + f"if([int](Get-CimInstance Win32_OperatingSystem).BuildNumber -lt 22000){{'Тільки для Windows 11';exit 3}}\nR 'HKCU:\\{CV}\\Explorer\\Advanced' TaskbarAl 0"),
  ("Темна тема", REG + f"NxSet 'HKCU:\\{CV}\\Themes\\Personalize' AppsUseLightTheme 0\nR 'HKCU:\\{CV}\\Themes\\Personalize' SystemUsesLightTheme 0"),
  ("Значок «Цей ПК»", REG + f"NxSet 'HKCU:\\{CV}\\Explorer\\HideDesktopIcons\\NewStartPanel' '{{20D04FE0-3AEA-1069-A2D8-08002B30309D}}' 0"),
 ]),
 ("DRIVER UPDATE", "M7 7h10v10H7zM9 2v5M15 2v5M9 17v5M15 17v5M2 9h5M2 15h5M17 9h5M17 15h5", [
  ("Драйвери з Windows Update", r"""$s=New-Object -ComObject Microsoft.Update.Session
$set=New-Object -ComObject Microsoft.Update.UpdateColl
foreach($u in $s.CreateUpdateSearcher().Search("IsInstalled=0 and Type='Driver'").Updates){
 if($u.DriverClass -eq 'Firmware' -or $u.Title -match 'BIOS|Firmware'){"MANUAL: пропущено прошивку $($u.Title)";continue}
 if(!$u.EulaAccepted){$u.AcceptEula()}; $u.Title; $set.Add($u)|Out-Null}
if(!$set.Count){'Нових драйверів у Windows Update немає';return}
$d=$s.CreateUpdateDownloader();$d.Updates=$set;$d.Download()|Out-Null
$i=$s.CreateUpdateInstaller();$i.Updates=$set;$r=$i.Install()
if($r.ResultCode -ne 2){throw "Код встановлення $($r.ResultCode)"}
if($r.RebootRequired){'MANUAL: потрібне перезавантаження'}"""),
  ("Відеокарта: офіційний драйвер", r"""foreach($g in Get-CimInstance Win32_VideoController){"$($g.Name), драйвер $($g.DriverVersion)"
 if($g.PNPDeviceID -match 'VEN_10DE'){Start-Process 'https://www.nvidia.com/en-us/software/nvidia-app/';'MANUAL: встановіть NVIDIA App і драйвер із відкритої сторінки'}
 if($g.PNPDeviceID -match 'VEN_1002'){Start-Process 'https://www.amd.com/en/support/download/drivers.html';'MANUAL: встановіть AMD Software із відкритої сторінки'}}"""),
  ("Перевірка пристроїв", r"""$bad=Get-CimInstance Win32_PnPEntity | Where-Object ConfigManagerErrorCode -ne 0
foreach($x in $bad){"MANUAL: $($x.Name), код помилки $($x.ConfigManagerErrorCode)"}
if(!$bad){'Помилок не знайдено'}"""),
 ]),
 ("SOFTWARE INSTALLATION", "M12 3v12m-5-5 5 5 5-5M4 21h16", [
  ("Google Chrome", app("Google.Chrome")), ("Discord", app("Discord.Discord")),
  ("Steam", app("Valve.Steam")), ("WinRAR", app("RARLab.WinRAR")),
 ]),
 ("SYSTEM CLEANUP", "M4 7h16M9 7V4h6v3M6 7l1 14h10l1-14", [
  ("Вимкнути автозапуск", REG + r"""$off=[byte[]](3,0,0,0,0,0,0,0,0,0,0,0)
foreach($h in 'HKCU:','HKLM:'){
 foreach($p in @(@('Software\Microsoft\Windows\CurrentVersion\Run','Run'),@('Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Run','Run32'))){
  if(Test-Path "$h\$($p[0])"){foreach($n in (Get-Item "$h\$($p[0])").Property){
   if($n -and $n -notmatch 'SecurityHealth|Rtk|RTHD|Realtek|Waves'){$k="$h\Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\$($p[1])"
    $v=(Get-ItemProperty $k -ErrorAction SilentlyContinue).$n
    if(!$v -or $v[0] -ne 3){Add-Content "$env:ProgramData\nexus-autostart.txt" "$k|$n" -Encoding UTF8}
    NxSet $k $n $off Binary;"Вимкнено: $n"}}}}}
'MANUAL: перевірте автозавантаження в Диспетчері завдань'"""),
  ("Видалити Edge (офіційно)", "winget uninstall --id Microsoft.Edge -e --silent --accept-source-agreements\nif($LASTEXITCODE){'MANUAL: система не дозволила видалити Edge';exit 3}"),
  ("Перевірка системних файлів", "sfc /verifyonly | Out-Null\n$c=$LASTEXITCODE\nif($c -eq 0){'Порушень цілісності не знайдено'}else{\"MANUAL: SFC повідомив про проблеми (код $c). Запустіть відновлення DISM+SFC; деталі в C:\\Windows\\Logs\\CBS\\CBS.log\"}"),
 ]),
 ("BOOST & PRIVACY", "M12 3l8 3v6c0 5-4 8-8 9-4-1-8-4-8-9V6z", [
  ("Вимкнути рекламу та поради", REG + f"""$c='HKCU:\\{CV}\\ContentDeliveryManager'
foreach($n in 'SilentInstalledAppsEnabled','SystemPaneSuggestionsEnabled','SubscribedContent-338388Enabled','SubscribedContent-338389Enabled'){{NxSet $c $n 0}}
NxSet 'HKCU:\\{CV}\\AdvertisingInfo' Enabled 0"""),
  ("Увімкнути ігровий режим", REG + r"NxSet 'HKCU:\Software\Microsoft\GameBar' AutoGameModeEnabled 1"),
  ("Прибрати зайві застосунки", "foreach($a in 'Microsoft.BingNews','Microsoft.GetHelp','Microsoft.Getstarted','Microsoft.MicrosoftSolitaireCollection','Microsoft.WindowsFeedbackHub','Clipchamp.Clipchamp'){Get-AppxPackage -Name $a | Remove-AppxPackage;\"Перевірено: $a\"}"),
  ("Очистити тимчасові файли (старші 7 днів)", r"""Get-ChildItem $env:TEMP,"$env:windir\Temp" -Recurse -File -Force -ErrorAction SilentlyContinue |
 Where-Object LastWriteTime -lt (Get-Date).AddDays(-7) | Remove-Item -Force -ErrorAction SilentlyContinue
'Очищення завершено, зайняті файли пропущено'"""),
  ("Оптимізувати системний диск (TRIM / дефрагментація)", "Optimize-Volume -DriveLetter $env:SystemDrive[0]"),
  ("Оновити встановлені програми", "winget upgrade --all --silent --accept-package-agreements --accept-source-agreements\nif($LASTEXITCODE){throw \"winget: код $LASTEXITCODE\"}"),
  ("Відновити системні файли (DISM + SFC)", "DISM /Online /Cleanup-Image /RestoreHealth\nif($LASTEXITCODE){throw 'DISM: помилка'}\nsfc /scannow | Out-Null\n$c=$LASTEXITCODE\nif($c -ne 0){\"MANUAL: SFC не зміг усе виправити (код $c), деталі в C:\\Windows\\Logs\\CBS\\CBS.log\"}"),
 ]),
 ("TOOLS & RECOVERY", "M14 6a4 4 0 0 0-5 5l-6 6 4 4 6-6a4 4 0 0 0 5-5l-3 3-4-4z", [
  ("Стан дисків", "foreach($d in Get-PhysicalDisk){\"MANUAL: $($d.FriendlyName): $($d.HealthStatus)\"}"),
  ("Звіт про батарею", r"""if(!(Get-CimInstance Win32_Battery)){'Батареї немає';exit 3}
$f="$([Environment]::GetFolderPath('Desktop'))\battery-report.html"
powercfg /batteryreport /output $f
if($LASTEXITCODE){throw 'Не вдалося створити звіт'}
"MANUAL: звіт про батарею: $f" """),
  ("Резервна копія драйверів", r"""$f="$([Environment]::GetFolderPath('Desktop'))\DriverBackup"
New-Item $f -ItemType Directory -Force | Out-Null
Export-WindowsDriver -Online -Destination $f | Out-Null
"MANUAL: драйвери збережено в $f" """),
  ("Очистити кеш DNS", "ipconfig /flushdns\nif($LASTEXITCODE){throw 'Помилка ipconfig'}"),
  ("Повернути автозапуск", REG + r"""$f="$env:ProgramData\nexus-autostart.txt"
if(!(Test-Path $f)){'Немає що повертати';exit 3}
foreach($l in Get-Content $f -Encoding UTF8){$k,$n=$l -split '\|',2
 NxSet $k $n ([byte[]](2,0,0,0,0,0,0,0,0,0,0,0)) Binary;"Увімкнено: $n"}
Remove-Item $f"""),
  ("Повернути світлу тему", REG + f"NxSet 'HKCU:\\{CV}\\Themes\\Personalize' AppsUseLightTheme 1\nR 'HKCU:\\{CV}\\Themes\\Personalize' SystemUsesLightTheme 1"),
 ]),
 ("PERFORMANCE & ACTIVATION", "M4 18a9 9 0 1 1 16 0M12 14l4-5", [
  ("Статус активації Windows", r"""$p=Get-CimInstance SoftwareLicensingProduct -Filter "ApplicationID='55c92734-d682-4d71-983e-d6ec3f16059f' AND PartialProductKey IS NOT NULL"
if($p.LicenseStatus -contains 1){'MANUAL: Windows активовано'}else{'MANUAL: Windows не активовано'}"""),
  ("Активувати заводським ключем ПК", r"""$k=(Get-CimInstance SoftwareLicensingService).OA3xOriginalProductKey
if(!$k){'MANUAL: заводського ключа в прошивці немає';exit 3}
cscript //nologo "$env:windir\System32\slmgr.vbs" /ipk $k | Out-Null
if($LASTEXITCODE){throw 'Ключ не підходить до цієї редакції Windows'}
cscript //nologo "$env:windir\System32\slmgr.vbs" /ato
if($LASTEXITCODE){throw 'Активація не вдалася'}"""),
  ("Ввести свій ключ (Параметри)", "Start-Process 'ms-settings:activation'\n'MANUAL: введіть ключ у вікні активації'"),
  ("Вимкнути ефекти прозорості", REG + f"NxSet 'HKCU:\\{CV}\\Themes\\Personalize' EnableTransparency 0"),
  ("Очистити старі компоненти Windows", "DISM /Online /Cleanup-Image /StartComponentCleanup\nif($LASTEXITCODE){throw 'DISM: помилка'}"),
  ("Очистити кеш оптимізації доставки", "Delete-DeliveryOptimizationCache -Force"),
  ("Вимкнути гібернацію (лише настільний ПК)", "if(Get-CimInstance Win32_Battery){'Це ноутбук, пропущено';exit 3}\npowercfg /hibernate off\nif($LASTEXITCODE){throw 'Помилка powercfg'}"),
 ]),
 ("WINDOWS CHECK", "M3 4h8v8H3zM13 4h8v8h-8zM3 14h8v6H3zM13 14h8v6h-8z", [
  ("Версія Windows і підтримка", r"""
$o=Get-CimInstance Win32_OperatingSystem
$b=[int]$o.BuildNumber
$v=if($b -ge 22000){'Windows 11'}else{'Windows 10'}
"MANUAL: $v, $($o.Caption), збірка $b, $($o.OSArchitecture), мова $((Get-Culture).Name)"
if($b -lt 22000){'MANUAL: Windows 10: перевірте на сайті Microsoft, чи система ще отримує оновлення безпеки або ESU'}
$p=Get-CimInstance SoftwareLicensingProduct -Filter "ApplicationID='55c92734-d682-4d71-983e-d6ec3f16059f' AND PartialProductKey IS NOT NULL"
if($p.LicenseStatus -contains 1){'MANUAL: активація: Windows активовано'}else{'MANUAL: активація: Windows не активовано'}
"""),
  ("Доступні оновлення Windows", r"""
$s=New-Object -ComObject Microsoft.Update.Session
$r=$s.CreateUpdateSearcher().Search("IsInstalled=0 and Type='Software'")
"MANUAL: доступно оновлень Windows: $($r.Updates.Count)"
foreach($u in $r.Updates){"MANUAL:  - $($u.Title)"}
"""),
  ("Стан захисту (Defender, Firewall, SmartScreen)", r"""
try{$d=Get-MpComputerStatus
"MANUAL: Defender: антивірус $($d.AntivirusEnabled), захист у реальному часі $($d.RealTimeProtectionEnabled), Tamper Protection $($d.IsTamperProtected)"
$t=Get-MpThreatDetection | Select-Object -First 5
if($t){foreach($x in $t){"MANUAL: загроза: $($x.ThreatID) $($x.InitialDetectionTime)"}}else{'MANUAL: журнал загроз порожній'}
}catch{'MANUAL: Defender недоступний (можливо, встановлено інший антивірус)'}
foreach($f in Get-NetFirewallProfile){"MANUAL: Firewall $($f.Name): $($f.Enabled)"}
$ss=(Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer' -ErrorAction SilentlyContinue).SmartScreenEnabled
"MANUAL: SmartScreen: $(if($ss){$ss}else{'за замовчуванням'})"
"""),
 ]),
 ("HARDWARE SCAN", "M5 4h14v12H5zM9 20h6M12 16v4", [
  ("Процесор", r"""
$c=Get-CimInstance Win32_Processor | Select-Object -First 1
"MANUAL: CPU: $($c.Name.Trim()), $($c.Manufacturer), ядер $($c.NumberOfCores), потоків $($c.NumberOfLogicalProcessors)"
"MANUAL: частота: база $($c.MaxClockSpeed) МГц, зараз $($c.CurrentClockSpeed) МГц, кеш L3 $($c.L3CacheSize) КБ"
'MANUAL: температура CPU недоступна без датчика виробника'
"""),
  ("Відеокарта", r"""
$k='HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}'
foreach($s in Get-ChildItem $k -ErrorAction SilentlyContinue){
 $p=Get-ItemProperty $s.PSPath -ErrorAction SilentlyContinue
 if($p.DriverDesc -and $p.'HardwareInformation.qwMemorySize'){
  $gb=[math]::Round($p.'HardwareInformation.qwMemorySize'/1GB,1)
  "MANUAL: GPU: $($p.DriverDesc), VRAM $gb ГБ, драйвер $($p.DriverVersion), дата $($p.DriverDate)"}}
foreach($g in Get-CimInstance Win32_VideoController){"MANUAL: адаптер: $($g.Name), драйвер $($g.DriverVersion), екран $($g.CurrentRefreshRate) Гц"}
'MANUAL: частоти й температура GPU недоступні без драйверного датчика'
"""),
  ("Оперативна пам'ять", r"""
$m=Get-CimInstance Win32_PhysicalMemory
$tot=[math]::Round(($m|Measure-Object Capacity -Sum).Sum/1GB)
"MANUAL: RAM: $tot ГБ, модулів $($m.Count)"
foreach($x in $m){"MANUAL:  - $($x.Manufacturer) $($x.PartNumber.Trim()), $([math]::Round($x.Capacity/1GB)) ГБ, заявлена $($x.Speed) МГц, працює $($x.ConfiguredClockSpeed) МГц"
 if($x.ConfiguredClockSpeed -and $x.Speed -and $x.ConfiguredClockSpeed -lt $x.Speed){'MANUAL:    можливо, не ввімкнено XMP/EXPO у BIOS'}}
"""),
  ("Плата та BIOS", r"""
$b=Get-CimInstance Win32_BaseBoard
$i=Get-CimInstance Win32_BIOS
"MANUAL: плата: $($b.Manufacturer) $($b.Product), ревізія $($b.Version)"
"MANUAL: BIOS: $($i.SMBIOSBIOSVersion), дата $($i.ReleaseDate)"
"""),
  ("Накопичувачі", r"""
foreach($d in Get-PhysicalDisk){
 $r=$d | Get-StorageReliabilityCounter -ErrorAction SilentlyContinue
 $t=if($r.Temperature){"$($r.Temperature) C"}else{'н/д'}
 $w=if($null -ne $r.Wear){"$($r.Wear)%"}else{'н/д'}
 "MANUAL: диск: $($d.FriendlyName), $($d.MediaType), $($d.BusType), $([math]::Round($d.Size/1GB)) ГБ, стан $($d.HealthStatus), темп. $t, знос $w"}
foreach($v in Get-Volume | Where-Object DriveLetter){"MANUAL: розділ $($v.DriveLetter): вільно $([math]::Round($v.SizeRemaining/1GB)) з $([math]::Round($v.Size/1GB)) ГБ"}
"""),
  ("Монітори та мережа", r"""
foreach($m in Get-CimInstance -Namespace root\wmi WmiMonitorID -ErrorAction SilentlyContinue){
 $n=-join ($m.UserFriendlyName | Where-Object {$_ -ne 0} | ForEach-Object {[char]$_})
 "MANUAL: монітор: $n"}
foreach($a in Get-NetAdapter | Where-Object Status -eq 'Up'){"MANUAL: мережа: $($a.Name), $($a.InterfaceDescription), $($a.LinkSpeed)"}
"""),
 ]),
 ("FACEIT READY", "M12 3l8 3v6c0 5-4 8-8 9-4-1-8-4-8-9V6zM9 12l2 2 4-4", [
  ("Перевірка вимог для FACEIT", r"""
$uefi=$true;$sb=$false
try{$sb=Confirm-SecureBootUEFI -ErrorAction Stop}catch{$uefi=$false}
$tp=Get-CimInstance -Namespace root\cimv2\security\microsofttpm Win32_Tpm -ErrorAction SilentlyContinue
$tpm2=($tp.SpecVersion -match '^2')
$virt=[bool](Get-CimInstance Win32_Processor | Select-Object -First 1).VirtualizationFirmwareEnabled
$dg=Get-CimInstance -Namespace root\Microsoft\Windows\DeviceGuard Win32_DeviceGuard -ErrorAction SilentlyContinue
$vbs=($dg.VirtualizationBasedSecurityStatus -eq 2)
"MANUAL: UEFI: $uefi"
"MANUAL: Secure Boot: $sb"
"MANUAL: TPM 2.0: $tpm2"
"MANUAL: віртуалізація в BIOS: $virt"
"MANUAL: VBS: $vbs (для інформації)"
'MANUAL: IOMMU автоматично не визначається, перевірте в BIOS (AMD-Vi або VT-d)'
if(!$uefi -or !$tpm2){$st='NOT SUPPORTED'}elseif(!$sb -or !$virt){$st='NEEDS ATTENTION'}else{$st='READY'}
"MANUAL: FACEIT статус: $st"
if(!$uefi){'MANUAL: порада: потрібен режим UEFI замість Legacy/CSM'}
if($uefi -and !$sb){'MANUAL: порада: увімкніть Secure Boot у BIOS'}
if(!$tpm2){'MANUAL: порада: увімкніть fTPM або PTT у BIOS, якщо плата підтримує'}
if(!$virt){'MANUAL: порада: увімкніть SVM або Intel VT-x у BIOS'}
'MANUAL: критерії наші; остаточні вимоги дивіться на faceit.com'
"""),
 ]),
]

BACKUPS = Path(os.environ.get("ProgramData", r"C:\ProgramData")) / "NEXUS" / "backups"
IRREVERSIBLE = ("застосунки", "тимчасові", "Оновити", "Відновити системні", "Edge", "Оптимізувати", "кеш", "компоненти", "Драйвери з Windows", "Встановлення", "Chrome", "Discord", "Steam", "WinRAR", "гібернац")
TRACKED = (
    [(f"HKCU:\\{CV}\\Themes\\Personalize", n) for n in ("AppsUseLightTheme", "SystemUsesLightTheme", "EnableTransparency")]
    + [(f"HKCU:\\{CV}\\Explorer\\HideDesktopIcons\\NewStartPanel", "{20D04FE0-3AEA-1069-A2D8-08002B30309D}")]
    + [(f"HKCU:\\{CV}\\Explorer\\Advanced", n) for n in ("TaskbarAl", "ShowTaskViewButton")]
    + [(f"HKCU:\\{CV}\\Search", "SearchboxTaskbarMode")]
    + [(f"HKCU:\\{CV}\\ContentDeliveryManager", n) for n in ("SilentInstalledAppsEnabled", "SystemPaneSuggestionsEnabled", "SubscribedContent-338388Enabled", "SubscribedContent-338389Enabled")]
    + [(f"HKCU:\\{CV}\\AdvertisingInfo", "Enabled"), ("HKCU:\\Software\\Microsoft\\GameBar", "AutoGameModeEnabled")]
)

SNAPSHOT = r"""$d='@@DIR@@'
New-Item $d -ItemType Directory -Force | Out-Null
$out=@()
foreach($i in @(@@ITEMS@@)){
 $v=Get-ItemProperty -Path $i[0] -Name $i[1] -ErrorAction SilentlyContinue
 if($v){$out+=[pscustomobject]@{path=$i[0];name=$i[1];exists=$true;value=$v.($i[1]);kind=(Get-Item $i[0]).GetValueKind($i[1]).ToString()}}
 else{$out+=[pscustomobject]@{path=$i[0];name=$i[1];exists=$false;value=$null;kind='DWord'}}
}
ConvertTo-Json -InputObject @($out) | Set-Content "$d\snapshot.json" -Encoding UTF8
(powercfg /getactivescheme) -replace '.*: (\S+).*','$1' | Set-Content "$d\power.txt"
reg export "HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced" "$d\advanced.reg" /y | Out-Null
reg export "HKCU\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize" "$d\personalize.reg" /y | Out-Null
"Копію збережено: $d"
"""

RESTORE = r"""$d='@@DIR@@'
$s=Get-Content "$d\snapshot.json" -Raw -Encoding UTF8 | ConvertFrom-Json
foreach($i in $s){
 if($i.exists){
  if(!(Test-Path $i.path)){New-Item $i.path -Force | Out-Null}
  New-ItemProperty $i.path -Name $i.name -Value $i.value -PropertyType $i.kind -Force | Out-Null
  "Відновлено: $($i.name)"
 }else{
  Remove-ItemProperty -Path $i.path -Name $i.name -ErrorAction SilentlyContinue
  "Видалено доданий параметр: $($i.name)"
 }
}
if(Test-Path "$d\power.txt"){$g=(Get-Content "$d\power.txt").Trim();if($g){powercfg /setactive $g;"План живлення: $g"}}
$f="$env:ProgramData\nexus-autostart.txt"
if(Test-Path $f){
 foreach($l in Get-Content $f -Encoding UTF8){$k,$n=$l -split '\|',2
  New-ItemProperty $k -Name $n -Value ([byte[]](2,0,0,0,0,0,0,0,0,0,0,0)) -PropertyType Binary -Force | Out-Null}
 Remove-Item $f; 'Автозапуск повернуто'
}
'MANUAL: застосунки, видалені цією програмою, очищені файли та DISM/SFC не відновлюються'
'MANUAL: перезавантажте ПК, щоб побачити всі зміни'
"""

def snapshot_code(d):
    items = ",".join(f"@('{p}','{n}')" for p, n in TRACKED)
    return SNAPSHOT.replace("@@DIR@@", d).replace("@@ITEMS@@", items)

def restore_code(d):
    return RESTORE.replace("@@DIR@@", d)

def list_sessions():
    if not BACKUPS.exists(): return []
    return sorted([p for p in BACKUPS.iterdir() if (p / "snapshot.json").exists()], reverse=True)

def describe_session(p):
    try: j = json.loads((p / "journal.json").read_text(encoding="utf-8"))
    except (OSError, ValueError): return "Журнал для цієї копії відсутній."
    out = [f"Час: {j.get('time', '')}", ""]
    for t in j.get("tasks", []):
        note = "без відкату" if any(k in t["name"] for k in IRREVERSIBLE) else "відновлюється"
        out.append(f"{t['result']:10} {t['name']}  [{note}]")
    return "\n".join(out)

LOGDIR = Path(os.environ.get("ProgramData", r"C:\ProgramData")) / "NEXUS" / "logs"
LOGFILE = LOGDIR / "nexus.log"
FLAG = LOGDIR / "running.flag"
log = logging.getLogger("nexus")
CRASH_FH = None
ENTRY = re.compile(r"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d")

EVENTS = r"""$since=(Get-Date).AddDays(-7)
'=== Системні помилки Windows (критичні й помилки) ==='
foreach($x in Get-WinEvent -FilterHashtable @{LogName='System';Level=1,2;StartTime=$since} -MaxEvents 40 -ErrorAction SilentlyContinue){
 "$($x.TimeCreated) [$($x.ProviderName) $($x.Id)] $(($x.Message -split '\r?\n')[0])"}
'=== Збої застосунків ==='
foreach($x in Get-WinEvent -FilterHashtable @{LogName='Application';ProviderName='Application Error','Windows Error Reporting';StartTime=$since} -MaxEvents 30 -ErrorAction SilentlyContinue){
 "$($x.TimeCreated) [$($x.ProviderName) $($x.Id)] $(($x.Message -split '\r?\n')[0])"}
"""

def startup_log():
    global CRASH_FH
    try:
        LOGDIR.mkdir(parents=True, exist_ok=True)
        h = logging.handlers.RotatingFileHandler(LOGFILE, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
        h.setFormatter(logging.Formatter("%(asctime)s %(levelname)-8s %(message)s"))
        log.setLevel(logging.DEBUG); log.addHandler(h)
        CRASH_FH = open(LOGDIR / "crash.log", "a", encoding="utf-8"); faulthandler.enable(CRASH_FH)
        def hook(t, v, tb): log.critical("Необроблений виняток:\n%s", "".join(traceback.format_exception(t, v, tb)))
        sys.excepthook = hook; threading.excepthook = lambda a: hook(a.exc_type, a.exc_value, a.exc_traceback)
        def qt_message(mode, ctx, msg):
            lvl = {QtMsgType.QtWarningMsg: logging.WARNING, QtMsgType.QtCriticalMsg: logging.ERROR, QtMsgType.QtFatalMsg: logging.CRITICAL}.get(mode)
            if lvl: log.log(lvl, "Qt: %s", msg)
        qInstallMessageHandler(qt_message)
        if FLAG.exists(): log.error("Попередній сеанс завершився аварійно (можливо, краш програми або системи)")
        FLAG.write_text(time.strftime("%Y-%m-%d %H:%M:%S"), encoding="utf-8")
        log.info("NEXUS v%s запущено; %s", VERSION, platform.platform())
    except OSError:
        pass

def clean_exit():
    try:
        log.info("Закриття програми"); FLAG.unlink(missing_ok=True)
    except OSError:
        pass

def read_log(mode):
    try: raw = LOGFILE.read_text(encoding="utf-8", errors="replace")[-400_000:]
    except OSError: raw = ""
    entries, cur = [], []
    for line in raw.splitlines():
        if ENTRY.match(line) and cur: entries.append("\n".join(cur)); cur = []
        cur.append(line)
    if cur: entries.append("\n".join(cur))
    if mode == 1: entries = [e for e in entries if any(k in e[:45] for k in (" ERROR ", " CRITICAL ", " WARNING "))]
    if mode == 2:
        entries = [e for e in entries if " CRITICAL " in e[:45] or "аварійно" in e]
        try: crash = (LOGDIR / "crash.log").read_text(encoding="utf-8", errors="replace")[-20000:].strip()
        except OSError: crash = ""
        if crash: entries.append("--- crash.log (faulthandler) ---\n" + crash)
    return "\n".join(entries) or "Записів немає."

class Runner(QThread):
    ready = Signal(str)
    def __init__(self, code):
        super().__init__(); self.code = code
    def run(self):
        try: out = subprocess.run(ps(self.code), capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=NOWIN, timeout=180).stdout.strip()
        except Exception as e: out = f"Не вдалося зібрати події: {e}"
        self.ready.emit(out)

def ps(code):
    full = "$ProgressPreference='SilentlyContinue';[Console]::OutputEncoding=[Text.Encoding]::UTF8\n$ErrorActionPreference='Stop'\ntry{\n" + code + "\n}catch{\"$_\";exit 1}"
    return ["powershell", "-NoProfile", "-EncodedCommand", base64.b64encode(full.encode("utf-16le")).decode()]

def online():
    try:
        socket.create_connection(("www.microsoft.com", 443), 5).close(); return True
    except OSError:
        return False

class Worker(QThread):
    status = Signal(int, str); line = Signal(str)
    def __init__(self, tasks):
        super().__init__(); self.tasks = tasks; self.proc = None
    def run(self):
        for i, (name, code) in enumerate(self.tasks):
            if self.isInterruptionRequested():
                self.status.emit(i, "Skipped"); continue
            if any(k in code for k in ("winget install", "winget upgrade", "Update.Session", "RestoreHealth")) and not online():
                self.line.emit(f"{name}: немає інтернету"); log.warning("Завдання «%s» пропущено: немає інтернету", name); self.status.emit(i, "Failed"); continue
            self.status.emit(i, "Running"); self.line.emit(f"--- {name}")
            try:
                self.proc = p = subprocess.Popen(ps(code), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace", creationflags=NOWIN)
                buf = []
                for s in p.stdout:
                    if s.strip(): self.line.emit(s.rstrip()); buf.append(s.rstrip())
                rc = p.wait()
                result = {0: "Completed", 3: "Skipped"}.get(rc, "Failed")
                if result == "Failed": log.error("Завдання «%s» не виконано (код %s). Вивід:\n%s", name, rc, "\n".join(buf[-40:]))
                else: log.info("Завдання «%s»: %s", name, result)
            except Exception as e:
                self.line.emit(str(e)); result = "Failed"; log.exception("Завдання «%s»: виняток запуску", name)
            self.status.emit(i, result)

class Info(QThread):
    ready = Signal(str)
    def run(self):
        code = r"""$o=Get-CimInstance Win32_OperatingSystem
"$($o.Caption) (збірка $($o.BuildNumber))"
"CPU: $((Get-CimInstance Win32_Processor).Name)"
"GPU: $((Get-CimInstance Win32_VideoController).Name -join ', ')"
"RAM: $([math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory/1GB)) ГБ"
$b=Get-CimInstance Win32_BaseBoard;"Плата: $($b.Manufacturer) $($b.Product) $($b.Version)"
"Диски: $((Get-CimInstance Win32_DiskDrive|%{'{0:N0} ГБ' -f ($_.Size/1GB)}) -join ', ')"
"""
        try: out = subprocess.run(ps(code), capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=NOWIN).stdout.strip()
        except Exception as e: out = str(e)
        self.ready.emit(out + "\nІнтернет: " + ("є" if online() else "немає"))

def label(text, name=""):
    w = QLabel(text); w.setObjectName(name); w.setWordWrap(True); return w

def button(text, slot, name=""):
    b = QPushButton(text); b.setObjectName(name); b.setCursor(Qt.PointingHandCursor); b.clicked.connect(slot); return b

class Main(QMainWindow):
    def __init__(self):
        super().__init__(); self.setWindowTitle("NEXUS Windows Setup"); self.resize(1320, 880)
        self.setWindowIcon(QIcon(svg(LOGO, 256))); self.backdrop = Backdrop(); lay = QVBoxLayout(self.backdrop); lay.setContentsMargins(0, 0, 0, 0); self.stack = QStackedWidget(); lay.addWidget(self.stack); self.setCentralWidget(self.backdrop)
        self.worker = None; self.groups = []
        self.build_home(); self.build_run(); self.build_done(); self.build_backup(); self.build_logs(); self.build_compx(); self.build_settings(); self.build_tweaks(); self.build_dashboard(); self.apply_theme(load_theme())
        self.probe = Info(); self.probe.ready.connect(self.info.setText); self.probe.start()

    def page(self):
        w = QWidget(); v = QVBoxLayout(w); v.setContentsMargins(28, 24, 28, 24); v.setSpacing(16); self.stack.addWidget(w); return v

    def build_home(self):
        outer = QWidget(); row = QHBoxLayout(outer); row.setContentsMargins(0, 0, 0, 0); row.setSpacing(0)
        side = QFrame(); side.setObjectName("side"); side.setFixedWidth(230); nav = QVBoxLayout(side)
        main = QWidget(); v = QVBoxLayout(main); v.setContentsMargins(24, 20, 24, 20); v.setSpacing(14)
        row.addWidget(side); row.addWidget(main, 1); self.stack.addWidget(outer); self.cards = []
        nav.addWidget(label("NEXUS", "title"))
        for i, title in enumerate(["Усі функції"] + [g[0] for g in GROUPS]):
            b = button(title.capitalize() if i else title, lambda _=False, n=i - 1: self.filter_cards(n), "nav")
            b.setCheckable(True); b.setAutoExclusive(True); b.setChecked(i == 0); nav.addWidget(b)
        nav.addStretch(); nav.addWidget(button("Backup & Restore", self.open_backup, "nav")); nav.addWidget(button("Логи та помилки", self.open_logs, "nav")); nav.addWidget(button("CompX: послуги, контакти, Windows", lambda: self.show_page(5), "nav")); nav.addWidget(button("Панель стану (Dashboard)", self.open_dashboard, "nav")); nav.addWidget(button("Твіки та відкат", lambda: self.open_tweaks(), "nav")); nav.addWidget(button("Налаштування", lambda: self.show_page(6), "nav")); head = QHBoxLayout(); logo = QLabel(); logo.setPixmap(svg(LOGO, 44))
        head.addWidget(logo); head.addWidget(label("NEXUS Windows Setup", "title"), 1); head.addWidget(label("v" + VERSION, "dim")); v.addLayout(head)
        self.info = label("Визначення системи…", "panel"); v.addWidget(self.info)
        search = QLineEdit(); search.setPlaceholderText("Пошук функції…"); search.textChanged.connect(self.search_tasks); v.addWidget(search)
        area = QScrollArea(); area.setWidgetResizable(True); area.setFrameShape(QFrame.NoFrame); inner = QWidget(); grid = QGridLayout(inner); grid.setSpacing(14); area.setWidget(inner); v.addWidget(area, 1)
        for n, (title, icon, tasks) in enumerate(GROUPS):
            card = QFrame(); card.setObjectName("card"); c = QVBoxLayout(card)
            h = QHBoxLayout(); pic = QLabel(); pic.setPixmap(svg(icon)); h.addWidget(pic); h.addWidget(label(title, "head"), 1); c.addLayout(h)
            boxes = []
            for name, code in tasks:
                b = QCheckBox(name); b.setChecked(not any(k in name for k in ("Стан", "Звіт", "Резервна", "DNS", "Повернути", "Edge", "застосунки", "тимчасові", "Оновити", "Відновити"))); c.addWidget(b); boxes.append((b, name, code))
            c.addStretch(); c.addWidget(button("Запустити модуль", lambda _=False, g=n: self.start([g])))
            [b.setChecked(False) for b, _, _ in boxes if n in (5, 6)]; self.groups.append(boxes); self.cards.append(card); grid.addWidget(card, n // 2, n % 2)
        big = button("START FULL SETUP", lambda: self.start(range(5)), "primary")
        glow = QGraphicsDropShadowEffect(blurRadius=36, color=QColor("#2f8cff")); glow.setOffset(0, 0); big.setGraphicsEffect(glow); v.addWidget(big)

    def filter_cards(self, n):
        self.stack.setCurrentIndex(0)
        for i, c in enumerate(self.cards): c.setVisible(n < 0 or i == n)

    def search_tasks(self, text):
        for boxes in self.groups:
            for b, name, _ in boxes: b.setVisible(text.lower() in name.lower())

    def build_backup(self):
        v = self.page(); v.addWidget(label("Резервні копії та відновлення", "title"))
        v.addWidget(label("Перед кожним запуском зберігаються поточні значення параметрів, які змінює програма. Видалені застосунки, очищені файли та DISM/SFC не відновлюються.", "dim"))
        self.sessions = QListWidget(); self.sessions.currentRowChanged.connect(self.show_session); v.addWidget(self.sessions, 1)
        self.detail = QPlainTextEdit(); self.detail.setReadOnly(True); v.addWidget(self.detail, 1)
        v.addWidget(button("Відновити вибрану копію", lambda: self.restore(False)))
        v.addWidget(button("RESTORE DEFAULT SETTINGS (найстаріша копія)", lambda: self.restore(True), "primary"))
        v.addWidget(button("← На головну", lambda: self.show_page(0)))

    def open_backup(self):
        self.dirs = list_sessions(); self.sessions.clear(); self.detail.clear()
        self.sessions.addItems([p.name for p in self.dirs] or ["Копій поки немає"])
        if self.dirs: self.sessions.setCurrentRow(0)
        self.show_page(3)

    def show_session(self, row):
        if 0 <= row < len(self.dirs): self.detail.setPlainText(describe_session(self.dirs[row]))

    def restore(self, oldest):
        if not self.dirs: return
        row = self.sessions.currentRow()
        target = self.dirs[-1] if oldest else (self.dirs[row] if row >= 0 else None)
        if target is None or not self.ask(f"Відновити параметри з копії {target.name}? Програма змінить налаштування Windows."): return
        self.unchecked = 0; self.session = BACKUPS / (time.strftime("%Y%m%d-%H%M%S") + "-restore")
        self.begin([(f"Відновлення з {target.name}", restore_code(str(target)))])

    def build_logs(self):
        v = self.page(); v.addWidget(label("Логи та помилки", "title")); v.addWidget(label(f"Файл журналу: {LOGFILE}", "dim"))
        row = QHBoxLayout(); self.logmode = QComboBox(); self.logmode.addItems(["Усі записи", "Помилки й попередження", "Краші програми"])
        self.logmode.currentIndexChanged.connect(self.refresh_logs); row.addWidget(self.logmode, 1)
        for text, fn in (("Оновити", self.refresh_logs), ("Копіювати", self.copy_logs), ("Зберегти на стіл", self.export_logs), ("Папка", self.open_logdir)): row.addWidget(button(text, fn))
        v.addLayout(row)
        self.logview = QPlainTextEdit(); self.logview.setReadOnly(True); self.logview.setLineWrapMode(QPlainTextEdit.NoWrap); v.addWidget(self.logview, 1)
        v.addWidget(button("Зібрати помилки Windows за 7 днів (краші, BSOD, збої застосунків)", self.collect_events))
        v.addWidget(button("← На головну", lambda: self.show_page(0)))

    def open_logs(self):
        self.refresh_logs(); self.show_page(4)

    def refresh_logs(self, *_):
        self.logview.setPlainText(read_log(self.logmode.currentIndex()))
        self.logview.verticalScrollBar().setValue(self.logview.verticalScrollBar().maximum())

    def copy_logs(self):
        QApplication.clipboard().setText(self.logview.toPlainText())

    def export_logs(self):
        desk = Path(QStandardPaths.writableLocation(QStandardPaths.DesktopLocation)); f = desk / f"nexus-log-{time.strftime('%Y%m%d-%H%M%S')}.txt"
        head = f"NEXUS v{VERSION}\n{platform.platform()}\n{time.strftime('%Y-%m-%d %H:%M:%S')}\n\n"
        try: f.write_text(head + read_log(0) + "\n\n=== Краші ===\n" + read_log(2), encoding="utf-8-sig"); QMessageBox.information(self, "NEXUS", f"Збережено: {f}")
        except OSError as e: QMessageBox.warning(self, "NEXUS", f"Не вдалося зберегти: {e}")

    def open_logdir(self):
        LOGDIR.mkdir(parents=True, exist_ok=True); os.startfile(str(LOGDIR))

    def collect_events(self):
        self.logview.setPlainText("Збираю події Windows, зачекайте…"); self.runner = Runner(EVENTS)
        self.runner.ready.connect(self.events_done); self.runner.start()

    def events_done(self, text):
        log.info("Події Windows за 7 днів:\n%s", text); self.logview.setPlainText(text or "Подій не знайдено.")

    def build_compx(self):
        v = self.page(); v.addWidget(label("CompX", "title")); self.compx = CompXPage(self.run_code); v.addWidget(self.compx, 1)
        v.addWidget(button("← На головну", lambda: self.show_page(0)))

    def run_code(self, code, cb):
        self.runner2 = Runner(code); self.runner2.ready.connect(cb); self.runner2.start()

    def build_settings(self):
        v = self.page(); v.addWidget(label("Налаштування", "title")); v.addWidget(label("Тема оформлення", "head"))
        self.themebox = QComboBox(); self.themebox.addItems(list(THEMES)); self.themebox.setCurrentText(load_theme())
        self.themebox.currentTextChanged.connect(self.apply_theme); v.addWidget(self.themebox); v.addStretch(1)
        v.addWidget(button("← На головну", lambda: self.show_page(0)))

    def apply_theme(self, name):
        t = THEMES.get(name, THEMES["Nexus Blue"]); self.backdrop.t = t; self.backdrop.update()
        QApplication.instance().setStyleSheet(STYLE.replace("@ACC2", t["accent2"]).replace("@ACC", t["accent"]))
        save_theme(name)

    def build_tweaks(self):
        v = self.page(); v.addWidget(label("Твіки та відкат", "title")); self.tx = None
        try:
            from nexus_core import db as ncdb, paths as ncpaths, profiles as ncprof, registry as ncreg, tweaks as nct, transactions as nctx
            self.nct, self.ncprof = nct, ncprof
            self.core_db = ncdb.Database(ncpaths.data_dir() / "nexus.db")
            self.tx = nctx.OperationManager(self.core_db, ncreg.WinRegistry(), build=sys.getwindowsversion().build)
        except Exception:
            log.exception("Ядро NEXUS недоступне")
            v.addWidget(label("Ядро NEXUS недоступне на цій системі. Деталі в розділі «Логи та помилки».")); v.addWidget(button("← На головну", lambda: self.show_page(0))); return
        v.addWidget(label("Кожна зміна зберігає початкове значення, перевіряється після запису й може бути відкочена.", "dim"))
        row = QHBoxLayout(); self.profbox = QComboBox(); self.profbox.addItems(list(ncprof.load_all(self.core_db))); row.addWidget(self.profbox, 1)
        row.addWidget(button("Застосувати профіль", self.apply_profile_ui)); v.addLayout(row)
        self.twlist = QListWidget(); self.twlist.setSelectionMode(QAbstractItemView.MultiSelection); self.twlist.currentRowChanged.connect(self.show_tweak); v.addWidget(self.twlist, 2)
        self.twinfo = QPlainTextEdit(); self.twinfo.setReadOnly(True); v.addWidget(self.twinfo, 1)
        v.addWidget(button("Застосувати вибрані", self.apply_tweaks_ui)); v.addWidget(button("Відкотити вибрані", self.rollback_tweaks_ui))
        v.addWidget(button("← На головну", lambda: self.show_page(0)))

    def open_tweaks(self):
        if self.tx: self.refresh_tweaks()
        self.show_page(7)

    def refresh_tweaks(self):
        names = {"applied": "застосовано", "not_applied": "не застосовано", "incompatible": "недоступно на цій збірці"}
        self.twlist.clear(); self.twlist.addItems([f"{t.title}  [{names[self.tx.state(t)]}]" for t in self.nct.CATALOG])

    def show_tweak(self, row):
        if not self.tx or not 0 <= row < len(self.nct.CATALOG): return
        t = self.nct.CATALOG[row]; ops = "\n".join(f"  {o.hive}\\{o.path}\\{o.name} = {o.data}" for o in t.ops)
        last = self.tx.last_applied(t.id)
        self.twinfo.setPlainText(f"{t.title}\n\n{t.description}\n\nРизик: {t.risk}. Права адміністратора: {'так' if t.admin else 'ні'}.\nЗмінюється:\n{ops}\n\nВідкат: {'доступний' if last else 'немає застосованої операції'}")

    def apply_tweaks_ui(self):
        rows = sorted(i.row() for i in self.twlist.selectedIndexes()); items = [self.nct.CATALOG[r] for r in rows]
        if not items or not self.ask("Буде застосовано:\n\n" + "\n".join(t.title for t in items) + "\n\nПродовжити?"): return
        report = []
        for t in items:
            try: self.tx.apply(t); report.append(f"OK: {t.title}")
            except Exception as e:
                log.error("Твік %s не застосовано: %s", t.id, e); report.append(f"ПОМИЛКА: {t.title}: {e}")
        self.refresh_tweaks(); QMessageBox.information(self, "NEXUS", "\n".join(report))

    def rollback_tweaks_ui(self):
        rows = sorted(i.row() for i in self.twlist.selectedIndexes()); report = []
        for r in rows:
            t = self.nct.CATALOG[r]; op = self.tx.last_applied(t.id)
            if not op: report.append(f"Немає що відкочувати: {t.title}"); continue
            try: self.tx.rollback(op); report.append(f"Відкочено: {t.title}")
            except Exception as e:
                log.error("Відкат %s: %s", t.id, e); report.append(f"ПОМИЛКА відкату: {t.title}: {e}")
        if report: self.refresh_tweaks(); QMessageBox.information(self, "NEXUS", "\n".join(report))

    def apply_profile_ui(self):
        prof = self.ncprof.load_all(self.core_db)[self.profbox.currentText()]
        if not prof.tweaks: QMessageBox.information(self, "NEXUS", "Профіль нічого не змінює."); return
        if not self.ask(f"Профіль «{prof.name}» застосує:\n\n" + "\n".join(self.nct.BY_ID[i].title for i in prof.tweaks) + "\n\nПродовжити?"): return
        res = self.ncprof.apply_profile(self.tx, prof); self.refresh_tweaks()
        QMessageBox.information(self, "NEXUS", "\n".join(f"{k}: {'OK' if not v.startswith('ПОМИЛКА') else v}" for k, v in res.items()))

    def build_dashboard(self):
        v = self.page(); v.addWidget(label("Панель стану системи", "title")); self.dash = None
        try:
            from nexus_core import health, live, sysinfo
            self.dash = (health, live, sysinfo); self.live = live.LiveMetrics()
        except Exception:
            log.exception("Модулі Dashboard недоступні"); v.addWidget(label("Dashboard недоступний. Деталі в журналі.")); return
        self.dinfo = label("Збираю інформацію про систему…", "panel"); v.addWidget(self.dinfo)
        self.dbars = {}
        for key, name in (("cpu", "CPU"), ("ram", "RAM"), ("disk", "Диск"), ("net_down", "Мережа ↓")):
            row = QHBoxLayout(); lab = QLabel(name); lab.setMinimumWidth(80); bar = QProgressBar(); spark = Sparkline(); val = QLabel("Недоступно"); val.setMinimumWidth(150)
            for w in (lab, bar, spark, val): row.addWidget(w, 3 if w is spark else 0)
            v.addLayout(row); self.dbars[key] = (bar, spark, val)
        self.dhealth = label("", "head"); v.addWidget(self.dhealth)
        self.dlist = QListWidget(); self.dlist.currentRowChanged.connect(self.show_rec); v.addWidget(self.dlist, 1)
        self.ddetail = QPlainTextEdit(); self.ddetail.setReadOnly(True); v.addWidget(self.ddetail, 1)
        v.addWidget(button("Оновити дані", self.collect_dashboard)); v.addWidget(button("← На головну", lambda: self.show_page(0)))
        self.recs = []; self.dtimer = QTimer(self); self.dtimer.setInterval(2000); self.dtimer.timeout.connect(self.dash_tick)
        self.stack.currentChanged.connect(lambda i: self.dtimer.start() if i == 8 else self.dtimer.stop())

    def open_dashboard(self):
        self.show_page(8)
        if self.dash and not self.recs and not getattr(self, "collecting", False): self.collect_dashboard()

    def collect_dashboard(self):
        if not self.dash: return
        self.collecting = True; self.dinfo.setText("Збираю інформацію про систему…"); self.drun = Runner(self.dash[2].COLLECT_PS)
        self.drun.ready.connect(self.dash_collected); self.drun.start()

    def dash_collected(self, text):
        self.collecting = False; health, _, sysinfo = self.dash
        try: snap = sysinfo.parse_snapshot(text)
        except sysinfo.SnapshotError as e:
            log.error("Dashboard: %s", e); self.dinfo.setText(f"Не вдалося отримати дані: {e}"); return
        na = "Недоступно"; o, c = snap.get("os") or {}, snap.get("cpu") or {}
        gpus = ", ".join(g.get("name") or na for g in snap["gpus"]) or na; disks = ", ".join(f"{d['letter']}: {d['free'] / 1024**3:.0f} з {d['size'] / 1024**3:.0f} ГБ вільно" for d in snap["volumes"] if d.get("size")) or na
        up = f"{snap['uptime_days']:.1f} дн." if snap.get("uptime_days") is not None else na
        self.dinfo.setText(f"{o.get('caption', na)} · збірка {o.get('build', na)} · {o.get('arch', na)}\nCPU: {c.get('name', na)} ({c.get('cores', '?')} ядер, {c.get('threads', '?')} потоків)\nGPU: {gpus}\nRAM: {snap['ram_gb'] or na} ГБ · Диски: {disks}\nПлата: {(snap.get('board') or {}).get('vendor', na)} {(snap.get('board') or {}).get('product', '')} · BIOS: {(snap.get('bios') or {}).get('version', na)} · Аптайм: {up}\nТемператури: {na} (потрібен датчик виробника)")
        value, parts = health.score(snap); self.recs = health.analyze(snap)
        why = "; ".join(f"{t} (−{p})" for t, p in parts) or "знижувальних факторів не виявлено"
        self.dhealth.setText(f"Стан системи: {value}/100, {health.label(value)}. Оцінка за відкритими критеріями: {why}")
        self.dlist.clear(); self.dlist.addItems([f"{'Проблема' if r.kind == 'problem' else 'Рекомендація'}: {r.title}" for r in self.recs] or ["Проблем не виявлено"])

    def show_rec(self, row):
        if not 0 <= row < len(self.recs): return
        r = self.recs[row]
        self.ddetail.setPlainText(f"{r.title}\n\n{r.description}\n\nВиявлено: {r.condition}\nСвідчення: {r.evidence}\nРизик: {r.risk}\nРішення: {r.solution}\nПрава адміністратора: {'так' if r.admin else 'ні'}. Відновлення: {'підтримується' if r.restorable else 'не застосовується'}")

    def dash_tick(self):
        _, live, _ = self.dash; m = self.live.sample()
        for key, (bar, spark, val) in self.dbars.items():
            x = m.get(key)
            if key == "net_down":
                bar.setValue(0); val.setText(f"↓ {live.human_rate(x)}  ↑ {live.human_rate(m.get('net_up'))}")
            else:
                bar.setValue(int(x) if x is not None else 0)
                val.setText("Недоступно" if x is None else f"{x:.0f}%" + (f" · {m['cpu_mhz']} МГц" if key == "cpu" and m.get("cpu_mhz") else "") + (f" · {m['ram_used_gb']}/{m['ram_total_gb']} ГБ" if key == "ram" else ""))
            spark.set_values(self.live.history[key])

    def build_run(self):
        v = self.page(); self.current = label("", "title"); v.addWidget(self.current)
        self.bar = QProgressBar(); v.addWidget(self.bar); self.anim = QPropertyAnimation(self.bar, b"value"); self.anim.setDuration(500)
        self.stop = button("Зупинити після поточного завдання", self.cancel); v.addWidget(self.stop)
        self.list = QListWidget(); v.addWidget(self.list, 1); self.log = QPlainTextEdit(); self.log.setReadOnly(True); v.addWidget(self.log, 1)

    def build_done(self):
        v = self.page(); self.done_title = label("", "title"); v.addWidget(self.done_title)
        self.summary = QPlainTextEdit(); self.summary.setReadOnly(True); v.addWidget(self.summary, 1)
        v.addWidget(button("На головну", lambda: self.stack.setCurrentIndex(0)))
        v.addWidget(button("Restart Computer", self.restart, "primary"))

    def cancel(self):
        self.worker.requestInterruption(); self.stop.setEnabled(False); self.stop.setText("Зупиняю після поточного завдання…")

    def show_page(self, n):
        self.stack.setCurrentIndex(n); w = self.stack.currentWidget()
        fx = QGraphicsOpacityEffect(w); w.setGraphicsEffect(fx)
        self.fade = QPropertyAnimation(fx, b"opacity"); self.fade.setDuration(350)
        self.fade.setStartValue(0.0); self.fade.setEndValue(1.0)
        self.fade.finished.connect(lambda: w.setGraphicsEffect(None)); self.fade.start()

    def ask(self, text):
        return QMessageBox.question(self, "NEXUS", text) == QMessageBox.Yes

    def start(self, ids):
        chosen = [(n, c) for g in ids for b, n, c in self.groups[g] if b.isChecked()]
        self.unchecked = sum(not b.isChecked() for g in ids for b, _, _ in self.groups[g])
        if not chosen or not self.ask("Буде виконано:\n\n" + "\n".join(n for n, _ in chosen) + "\n\nПродовжити?"): return
        self.session = BACKUPS / time.strftime("%Y%m%d-%H%M%S")
        chosen = [("Резервна копія поточних налаштувань", snapshot_code(str(self.session)))] + chosen
        self.begin(chosen)

    def begin(self, chosen):
        log.info("Сеанс: %s", ", ".join(n for n, _ in chosen))
        self.tasks = chosen; self.results = ["Waiting"] * len(chosen); self.list.clear(); self.log.clear(); self.bar.setValue(0)
        self.list.addItems([f"Waiting   {n}" for n, _ in chosen]); self.show_page(1); self.stop.setEnabled(True); self.stop.setText("Зупинити після поточного завдання")
        self.worker = Worker(chosen); self.worker.status.connect(self.update_task); self.worker.line.connect(self.log.appendPlainText)
        self.worker.finished.connect(self.finish); self.worker.start()

    def update_task(self, i, state):
        self.results[i] = state; name = self.tasks[i][0]; self.list.item(i).setText(f"{state}   {name}")
        self.list.item(i).setForeground(QColor({"Running": "#2f8cff", "Completed": "#4cd487", "Failed": "#ff5d6c"}.get(state, "#9aa4b2")))
        done = sum(r not in ("Waiting", "Running") for r in self.results)
        self.current.setText(f"{name} · {100 * done // len(self.tasks)}%")
        self.anim.stop(); self.anim.setStartValue(self.bar.value()); self.anim.setEndValue(100 * done // len(self.tasks)); self.anim.start()

    def finish(self):
        r = self.results; log = self.log.toPlainText()
        lines = [f"Успішно: {r.count('Completed')}", f"Помилок: {r.count('Failed')}", f"Пропущено: {r.count('Skipped') + self.unchecked}", ""]
        lines += [f"{s}: {n}" for s, (n, _) in zip(r, self.tasks)]
        lines += [""] + [x for x in log.splitlines() if x.startswith("MANUAL:")]
        if "Failed" in r: lines += ["", "Деталі помилок дивіться в меню «Логи та помилки»."]
        text = "\n".join(lines); self.summary.setPlainText(text)
        self.done_title.setText("YOUR SYSTEM IS READY" if "Failed" not in r and not self.worker.isInterruptionRequested() else "ЗАВЕРШЕНО НЕ ПОВНІСТЮ")
        try:
            desk = Path(QStandardPaths.writableLocation(QStandardPaths.DesktopLocation))
            (desk / f"nexus-report-{time.strftime('%Y%m%d-%H%M%S')}.txt").write_text(text + "\n\n" + log, encoding="utf-8-sig")
        except OSError as e: self.summary.appendPlainText(f"Звіт не збережено: {e}")
        try:
            self.session.mkdir(parents=True, exist_ok=True)
            (self.session / "journal.json").write_text(json.dumps({"time": time.strftime("%Y-%m-%d %H:%M:%S"), "tasks": [{"name": n, "result": x} for x, (n, _) in zip(r, self.tasks)], "log": log}, ensure_ascii=False, indent=1), encoding="utf-8")
        except (OSError, AttributeError): pass
        self.show_page(2)

    def restart(self):
        if self.ask("Перезавантажити комп’ютер зараз? Збережіть відкриті файли."): subprocess.run(["shutdown", "/r", "/t", "5"], creationflags=NOWIN)

    def closeEvent(self, e):
        if self.worker and self.worker.isRunning():
            if not self.ask("Зараз виконується завдання. Перервати його й закрити програму?"): e.ignore(); return
            self.worker.requestInterruption()
            try: self.worker.proc.kill()
            except Exception: pass
            log.warning("Користувач закрив програму під час виконання завдань")
            self.worker.wait(5000)

SETTINGS = Path(os.environ.get("ProgramData", r"C:\ProgramData")) / "NEXUS" / "settings.json"
THEMES = {
    "Nexus Blue": {"bg": ("#0a1330", "#0f2a52", "#0c1a3a"), "accent": "#2f8cff", "accent2": "#1673f0", "glow": "#6a3dff"},
    "Purple Neon": {"bg": ("#150a2e", "#2c1058", "#0f1030"), "accent": "#b25cff", "accent2": "#9b3df0", "glow": "#ff4fd8"},
    "Cyber Teal": {"bg": ("#06202a", "#0a3d48", "#0b1b2e"), "accent": "#19d3c5", "accent2": "#0fb8ab", "glow": "#2f8cff"},
    "Graphite Gradient": {"bg": ("#14161b", "#262a33", "#1a1d23"), "accent": "#6aa2ff", "accent2": "#4f86e6", "glow": "#8a63ff"},
}

def load_theme():
    try: return json.loads(SETTINGS.read_text(encoding="utf-8")).get("theme", "Nexus Blue")
    except (OSError, ValueError): return "Nexus Blue"

def save_theme(name):
    try:
        SETTINGS.parent.mkdir(parents=True, exist_ok=True); SETTINGS.write_text(json.dumps({"theme": name}), encoding="utf-8")
    except OSError: pass

class Sparkline(QWidget):
    def __init__(self):
        super().__init__(); self.values = []; self.setMinimumHeight(46)
    def set_values(self, values):
        self.values = list(values); self.update()
    def paintEvent(self, e):
        if len(self.values) < 2: return
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing); w, h = self.width(), self.height(); top = max(max(self.values), 1.0)
        pts = [(w * i / (len(self.values) - 1), h - 4 - (h - 8) * v / top) for i, v in enumerate(self.values)]
        p.setPen(QPen(QColor(self.palette().highlight().color()), 2))
        for a, b in zip(pts, pts[1:]): p.drawLine(QLineF(a[0], a[1], b[0], b[1]))

class Backdrop(QWidget):
    def __init__(self):
        super().__init__(); self.t = THEMES["Nexus Blue"]
    def paintEvent(self, e):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing); r = self.rect(); w, h = r.width(), r.height()
        g = QLinearGradient(0, 0, w, h)
        for pos, c in zip((0, 0.55, 1), self.t["bg"]): g.setColorAt(pos, QColor(c))
        p.fillRect(r, g)
        for cx, cy, rad, col in ((0.88, 0.08, 0.5, self.t["accent"]), (0.08, 0.95, 0.55, self.t["glow"])):
            c = QColor(col); c.setAlpha(55); rg = QRadialGradient(w * cx, h * cy, max(w, h) * rad); rg.setColorAt(0, c); c.setAlpha(0); rg.setColorAt(1, c); p.fillRect(r, rg)
        p.setPen(QPen(QColor(255, 255, 255, 12), 1))
        for i in range(9): x = w * i / 8; p.drawLine(QLineF(x, 0, x - h * 0.4, h))
        p.setPen(QPen(QColor(255, 255, 255, 20), 1)); p.drawEllipse(int(w * 0.62), int(h * 0.55), int(w * 0.5), int(w * 0.5))

STYLE = """
QWidget{background:transparent;color:#e6e9ef;font-family:'Segoe UI';font-size:14px}
QLabel,QCheckBox{background:transparent}
#title{font-size:26px;font-weight:600}#head{font-weight:600;color:#fff}#dim{color:#8a93a3}
#card,#panel{background:#1a1d23;border:1px solid #2a2f38;border-radius:14px;padding:8px}#card:hover{border-color:#2f8cff}
#card QLabel{border:0}
#side{background:#0b0d10;border-right:1px solid #232831}#side QLabel{color:#2f8cff;padding:10px}
#nav{text-align:left;background:transparent;border:0;padding:12px;color:#9aa4b2}
#nav:hover{background:#171a20;color:#fff}#nav:checked{background:#14233a;color:#fff;border-left:3px solid #2f8cff}
QLineEdit{background:#0b0d10;border:1px solid #2a2f38;border-radius:9px;padding:9px}QLineEdit:focus{border-color:#2f8cff}
QCheckBox{spacing:9px;padding:3px}QCheckBox::indicator{width:16px;height:16px;border:1px solid #414a5c;border-radius:4px}
QCheckBox::indicator:checked{background:#2f8cff;border-color:#8cc0ff}
QPushButton{background:#232831;border:1px solid #313847;border-radius:9px;padding:9px}
QPushButton:hover{border-color:#2f8cff}QPushButton:pressed{background:#171a20}
#primary{background:#1673f0;font-size:17px;font-weight:700;padding:14px}#primary:hover{background:#2f8cff}
QListWidget,QPlainTextEdit{background:#0b0d10;border:1px solid #2a2f38;border-radius:10px;padding:8px}
QProgressBar{background:#0b0d10;border:0;border-radius:7px;height:14px;text-align:center}
QProgressBar::chunk{background:#2f8cff;border-radius:7px}
"""

STYLE = (STYLE.replace("#1a1d23", "rgba(14,18,34,150)").replace("#0b0d10", "rgba(6,9,18,175)").replace("#232831", "rgba(255,255,255,20)")
         .replace("#2f8cff", "@ACC").replace("#1673f0", "@ACC2").replace("#8cc0ff", "@ACC")
         + """QDialog,QMessageBox,QMenu{background:#12161f}
QToolTip{background:#12161f;color:#e6e9ef;border:1px solid #2a2f38}
QComboBox{background:rgba(6,9,18,175);border:1px solid #2a2f38;border-radius:9px;padding:8px}
QComboBox QAbstractItemView{background:#12161f;selection-background-color:@ACC}
QTabWidget::pane{border:0}QTabBar::tab{padding:10px 16px;color:#9aa4b2}QTabBar::tab:selected{color:#fff;border-bottom:2px solid @ACC}
QScrollBar:vertical{background:transparent;width:10px}QScrollBar::handle:vertical{background:rgba(255,255,255,40);border-radius:5px}
""")

if __name__ == "__main__":
    qt = QApplication(sys.argv)
    if "--make-icon" in sys.argv:
        sys.exit(0 if svg(LOGO, 256).save("nexus.ico", "ICO") else 1)
    startup_log()
    if os.name != "nt" or not ctypes.windll.shell32.IsUserAnAdmin():
        log.warning("Запуск без прав адміністратора або не в Windows")
        QMessageBox.warning(None, "NEXUS", "Запустіть програму у Windows від імені адміністратора."); sys.exit(1)
    qt.aboutToQuit.connect(clean_exit); qt.setStyle("Fusion"); w = Main(); w.show(); sys.exit(qt.exec())
