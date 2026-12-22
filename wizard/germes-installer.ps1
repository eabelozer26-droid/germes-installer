# Гермес-Установщик: мастер установки агента Hermes (Windows)
# Запускается двойным нажатием START-WINDOWS.bat
# Ведёт человека по шагам и всё объясняет. Ничего не удаляет без подтверждения.

[CmdletBinding()]
param([switch]$Stage2Server)

$ErrorActionPreference = 'Continue'

# Скачивание идёт заметно быстрее без полосы хода выполнения.
$ProgressPreference = 'SilentlyContinue'
# Современная защита соединения: иначе часть сайтов не отвечает.
try { [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12 } catch {}

try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch {}
try { $Host.UI.RawUI.WindowTitle = 'Гермес: установщик агента' } catch {}

# ------------------------- служебное -------------------------

$script:HermesHomeExplicit = $env:HERMES_HOME

function Get-HomeDir {
  if ($script:HermesHomeExplicit) { return $script:HermesHomeExplicit }
  if ($env:LOCALAPPDATA) { return (Join-Path $env:LOCALAPPDATA 'hermes') }
  return (Join-Path $env:USERPROFILE '.hermes')
}

$LOG = Join-Path (Get-HomeDir) 'germes-install-log.txt'
function Log-Write([string]$text) {
  try {
    $dir = Split-Path $LOG -Parent
    if (-not (Test-Path $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }
    Add-Content -Path $LOG -Value ("[{0}] {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $text) -Encoding UTF8
  } catch {}
}

function Head([string]$t) {
  Write-Host ''
  Write-Host ('=' * 66) -ForegroundColor DarkMagenta
  Write-Host ("   " + $t) -ForegroundColor Magenta
  Write-Host ('=' * 66) -ForegroundColor DarkMagenta
  Log-Write ("== " + $t)
}
function Step([string]$t) {
  Write-Host ''
  Write-Host (">> " + $t) -ForegroundColor Yellow
  Log-Write ("ШАГ: " + $t)
}
function Info([string]$t) { Write-Host ("   " + $t); Log-Write ("   " + $t) }
function Good([string]$t) { Write-Host ("   OK  " + $t) -ForegroundColor Green; Log-Write ("OK: " + $t) }
function Warn([string]$t) { Write-Host ("   !   " + $t) -ForegroundColor Yellow; Log-Write ("ВНИМАНИЕ: " + $t) }
function Bad([string]$t)  { Write-Host ("   X   " + $t) -ForegroundColor Red; Log-Write ("ОШИБКА: " + $t) }
function Pause-Here([string]$t = 'Нажмите Enter, чтобы продолжить') {
  Write-Host ''
  Info 'Если окно не реагирует на Enter, щёлкните мышью внутрь окна и попробуйте снова.'
  Read-Host $t | Out-Null
}

function Ask-Yes([string]$q, [bool]$defaultYes = $true) {
  while ($true) {
    $a = Read-Host $q
    if ([string]::IsNullOrWhiteSpace($a)) { return $defaultYes }
    if ($a -match '^(д|да|y|yes|1|\+)$') { return $true }
    if ($a -match '^(н|нет|n|no|0|-)$') { return $false }
    Write-Host '   Ответьте, пожалуйста: д или н' -ForegroundColor Yellow
  }
}

function Ask-Text([string]$q, [string]$default = '') {
  while ($true) {
    if ($default) { $a = Read-Host ("$q [$default]") } else { $a = Read-Host $q }
    if ([string]::IsNullOrWhiteSpace($a)) { if ($default) { return $default } else { Write-Host '   Это поле нужно заполнить.' -ForegroundColor Yellow; continue } }
    return $a.Trim()
  }
}

function PSQuote([string]$s) { return ("'" + ($s -replace "'", "''") + "'") }

# ------------------------- Гермес -------------------------

function Refresh-Path {
  try {
    $m = [System.Environment]::GetEnvironmentVariable('Path', 'Machine')
    $u = [System.Environment]::GetEnvironmentVariable('Path', 'User')
    $env:Path = ($m, $u, $env:Path | Where-Object { $_ }) -join ';'
  } catch {}
}

function Resolve-Hermes {
  Refresh-Path
  $hh = Get-HomeDir
  $cands = @(
    (Join-Path $hh 'bin\hermes.exe'),
    (Join-Path $hh 'bin\hermes.cmd'),
    (Join-Path $hh 'bin\hermes.bat'),
    (Join-Path $hh 'bin\hermes')
  )
  foreach ($c in $cands) { if (Test-Path $c) { return $c } }
  $cmd = Get-Command hermes -ErrorAction SilentlyContinue
  if ($cmd) { return $cmd.Source }
  return $null
}

function Run-Hermes {
  param([string[]]$HermesArgs, [switch]$ShowOutput)
  $h = Resolve-Hermes
  if (-not $h) { Bad 'Запускатор Гермеса не найден. Похоже, установка не завершилась.'; return $false }
  try {
    if ($ShowOutput) { & $h @HermesArgs 2>&1 | ForEach-Object { Write-Host ("   " + $_) } }
    else { & $h @HermesArgs | ForEach-Object { Write-Host ("   " + $_) } }
    return ($LASTEXITCODE -eq 0 -or $null -eq $LASTEXITCODE)
  } catch {
    Bad ("Не удалось выполнить: " + $_.Exception.Message)
    Log-Write ("Исключение: " + $_.Exception.Message)
    return $false
  }
}

# Открывает отдельное окно: сначала объясняет шаг, потом запускает команду и ждёт человека.
function Start-GuidedWindow {
  param([string]$Title, [string[]]$Body, [string]$Command)
  $h = Resolve-Hermes
  if (-not $h) { Bad 'Гермес ещё не установлен, этот шаг пока невозможен.'; return }
  $wrapperPath = Join-Path $env:TEMP ('germes-step-' + [guid]::NewGuid().ToString('N') + '.ps1')
  $lines = New-Object System.Collections.Generic.List[string]
  $lines.Add("`$ErrorActionPreference = 'Continue'")
  $lines.Add('try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch {}')
  $lines.Add('try { $Host.UI.RawUI.WindowTitle = ' + (PSQuote $Title) + ' } catch {}')
  $lines.Add('Write-Host ' + (PSQuote ('=' * 62)) + ' -ForegroundColor DarkCyan')
  $lines.Add('Write-Host ' + (PSQuote ("   " + $Title)) + ' -ForegroundColor Cyan')
  $lines.Add('Write-Host ' + (PSQuote ('=' * 62)) + ' -ForegroundColor DarkCyan')
  foreach ($b in $Body) { $lines.Add('Write-Host ' + (PSQuote $b)) }
  $lines.Add('Write-Host ' + (PSQuote '--- Дальше работает Гермес. Следуйте его подсказкам. ---') + ' -ForegroundColor Yellow')
  $lines.Add('Write-Host ' + (PSQuote ''))
  $lines.Add($Command)
  $lines.Add('Write-Host ' + (PSQuote ''))
  $lines.Add('Read-Host ' + (PSQuote 'Готово. Нажмите Enter, чтобы вернуться в установщик') + ' | Out-Null')
  $lines.Add('exit')
  # заменяем подстановку запускатора Гермеса
  for ($i = 0; $i -lt $lines.Count; $i++) { $lines[$i] = $lines[$i].Replace('__HERMES__', (PSQuote $h)) }
  $enc = New-Object System.Text.UTF8Encoding($true)
  [System.IO.File]::WriteAllText($wrapperPath, ($lines -join "`r`n"), $enc)
  Start-Process -FilePath 'powershell.exe' -ArgumentList @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $wrapperPath) -Wait
  Remove-Item $wrapperPath -Force -ErrorAction SilentlyContinue
}

# ------------------------- экраны -------------------------

function Show-Hello {
  Clear-Host
  Write-Host ''
  Write-Host '   Г Е Р М Е С,  личный ИИ-агент на вашем компьютере' -ForegroundColor Magenta
  Write-Host '   установщик под ключ' -ForegroundColor DarkMagenta
  Write-Host ''
  Info 'Гермес: это ваш личный помощник с искусственным интеллектом. Он умеет:'
  Info '  •  писать и оформлять тексты, письма, объявления;'
  Info '  •  искать информацию в интернете и делать выжимку;'
  Info '  •  работать с файлами, таблицами, документами;'
  Info '  •  делать картинки, простые сайты и ботов;'
  Info '  •  запоминать вас: кто вы, чем занимаетесь, что важно.'
  Write-Host ''
  Info 'Важно честно понимать: пока агент живёт на этом компьютере,'
  Info 'он работает, только пока компьютер включён. Это нормально для старта.'
  Info 'Позже вы сможете подключить сервер, и тогда агент будет работать'
  Info 'круглосуточно, даже когда компьютер выключен. Это не обязательно.'
  Write-Host ''
  Info 'Установщик ничего не удалит с вашего компьютера и в любой момент'
  Info 'можно остановиться. Все шаги можно пропустить.'
  Info 'Если спешите: на любые вопросы можно отвечать «н», установка всё равно'
  Info 'дойдёт до конца, а модель, бота и остальное подключите позже, запустив'
  Info 'этот файл заново и выбрав пункт 1.'
  Info 'Сейчас откроется меню: выбирайте в нём пункт 1: установить Гермеса.'
  Pause-Here 'Нажмите Enter, чтобы начать'
}

function Show-Menu {
  Head 'Главное меню'
  Info 'Рекомендую начать с пункта 1, установить Гермеса. Если Гермес уже стоит'
  Info 'и нужно доделать что-то одно, выберите нужный пункт: установку Гермеса'
  Info 'он заново проходить не будет.'
  Write-Host ''
  Info '1: Установить Гермеса сейчас (рекомендую), агент будет жить на этом компьютере'
  Info '2: Подключить «мозг»: модель (OpenRouter или BeatAPI: вход, ключ, пополнение)'
  Info '3: Подключить Телеграм-бота: чтобы писать агенту из телефона'
  Info '4: Подключить сервер, чтобы агент работал круглосуточно (после установки)'
  Info '5: Проверить установку и починить (диагностика)'
  Info '0: Выйти'
  Write-Host ''
  $c = Read-Host 'Напишите номер пункта, для начала это 1 (просто Enter = 1)'
  if ([string]::IsNullOrWhiteSpace($c)) { $c = '1' }
  return $c
}

# ------------------------- шаги -------------------------

function Step-System-Check {
  Step 'Проверяем компьютер'
  $os = [System.Environment]::OSVersion.Version
  $isWin11 = ($os.Major -ge 10 -and $os.Build -ge 22000)
  $desktopOk = ($os.Build -ge 22621)
  Info ("Система: Windows " + $os.Major + "." + $os.Minor + ", сборка " + $os.Build)
  if ($desktopOk) { Good 'Этот компьютер подходит и для приложения Гермес (сборка 22621 и выше).' }
  else { Warn 'Для приложения Гермес нужна Windows 11 сборки 22621 или новее.'; Info 'Ничего страшного: агент установится и будет работать в текстовом окне.' }
  Info 'Проверяю связь с интернетом...'
  $site = 'https://hermesagent.com/install.ps1'
  $net = $false
  for ($i = 1; $i -le 3; $i++) {
    try {
      $r = Invoke-WebRequest -UseBasicParsing -Uri $site -Method Head -TimeoutSec 60
      $net = $true
      break
    } catch {
      try {
        & curl.exe -sS -f --max-time 60 -o NUL $site 2>$null
        if ($LASTEXITCODE -eq 0) { $net = $true; break }
      } catch { }
      if ($i -lt 3) { Info ('Попытка ' + $i + ' из 3 не удалась, пробую ещё раз...'); Start-Sleep -Seconds 3 }
    }
  }
  if ($net) {
    Good 'Интернет есть, сайт установки доступен.'
  } else {
    Warn 'Сайт установки не отвечает.'
    Info 'Проверьте по порядку:'
    Info '  1) Откройте в браузере адрес  https://hermesagent.com'
    Info '  2) Если и в браузере он не открывается, дело в сети или у провайдера.'
    Info '     Попробуйте другую сеть: например, интернет с телефона (режим модема)'
    Info '     или VPN. Потом запустите установщик заново.'
    Info '  3) Если в браузере страница открывается, а установщик нет:'
    Info '     перезапустите компьютер и повторите; часто помогает и запуск'
    Info '     от имени администратора.'
    Info 'Можно попробовать продолжить: связь проверится ещё раз на следующем шаге.'
    $keep = Ask-Yes 'Продолжить всё равно? (д/н)' $false
    if (-not $keep) { return $false }
  }
  # Отдельно проверяем GitHub: программу Гермес установщик тянет именно оттуда,
  # и у части провайдеров сайт открывается, а GitHub: нет.
  Info 'Проверяю связь с сайтом, откуда скачивается сама программа...'
  $gh = 'https://github.com'
  $ghOk = $false
  for ($i = 1; $i -le 2; $i++) {
    try {
      $r = Invoke-WebRequest -UseBasicParsing -Uri $gh -Method Head -TimeoutSec 30
      $ghOk = $true
      break
    } catch {
      try {
        & curl.exe -sS -f --max-time 30 -o NUL $gh 2>$null
        if ($LASTEXITCODE -eq 0) { $ghOk = $true; break }
      } catch { }
      if ($i -lt 2) { Start-Sleep -Seconds 3 }
    }
  }
  if ($ghOk) {
    Good 'Сайт программы тоже доступен.'
  } else {
    Warn 'Сайт, откуда скачивается сама программа, не отвечает.'
    Info 'Программа Гермес скачивается с GitHub. У некоторых провайдеров сайт'
    Info 'установки открывается, а GitHub: нет, и установка останавливается'
    Info 'на середине. Что сделать:'
    Info '  1) Включите VPN (если он у вас есть) и запустите установщик заново.'
    Info '  2) Или подключите интернет с телефона (режим модема).'
    Info '  3) Проверить самому: откройте в браузере адрес  https://github.com'
    $keepGh = Ask-Yes 'Продолжить всё равно? (д/н)' $false
    if (-not $keepGh) { return $false }
  }
  return $true
}

function Step-Install {
  Step 'Ставим Гермес'
  $existing = Resolve-Hermes
  if ($existing) {
    Good ("Гермес уже установлен: " + $existing)
    if (-not (Ask-Yes 'Обновить до последней версии? (д/н)')) { return $true }
    Info 'Обновляю Гермеса...'
    Run-Hermes -HermesArgs @('update') -ShowOutput | Out-Null
    return $true
  }
  Info 'Сейчас скачается официальный установщик и поставит агента.'
  Info 'Это займёт несколько минут. Ничего не нажимайте, просто подождите.'
  Write-Host ''
  $inst = Join-Path $env:TEMP 'hermes-install.ps1'
  $siteUrl = 'https://hermesagent.com/install.ps1'
  $got = $false
  try {
    Invoke-WebRequest -UseBasicParsing -Uri $siteUrl -OutFile $inst -TimeoutSec 300
    $got = $true
  } catch {
    Info 'Первым способом не получилось, пробую запасной...'
    try {
      & curl.exe -fsSL --max-time 300 -o $inst $siteUrl
      if ((Test-Path $inst) -and ((Get-Item $inst).Length -gt 200)) { $got = $true }
    } catch { }
  }
  if ($got) {
    Good 'Установщик скачан.'
  } else {
    Bad 'Не удалось скачать установщик: сайт установки недоступен.'
    Info 'Что делать: откройте в браузере https://hermesagent.com'
    Info 'Если он не открывается: проблема в сети или у провайдера: попробуйте'
    Info 'другую сеть (например, интернет с телефона) или VPN и запустите'
    Info 'установщик заново. Уже сделанные шаги повторяться не будут.'
    return $false
  }
  Pause-Here 'Нажмите Enter, чтобы начать установку'
  $ok = $false
  try {
    & $inst -NonInteractive
    $ok = ($LASTEXITCODE -eq 0 -or $null -eq $LASTEXITCODE)
  } catch {
    Warn ('Автоматический режим не сработал: ' + $_.Exception.Message)
    Info 'Запускаю установку в пошаговом режиме, отвечайте на вопросы Гермеса.'
    try { & $inst } catch { Bad ('Установка прервалась: ' + $_.Exception.Message) }
  }
  Refresh-Path
  $h = Resolve-Hermes
  if ($h) { Good ('Гермес установлен: ' + $h) }
  else { Bad 'Гермес пока не найден. Если установка ещё идёт, закройте установщик и запустите его снова.'; return $false }
  return $true
}

function Step-Desktop-App {
  Step 'Приложение Гермес (рабочий стол)'
  $os = [System.Environment]::OSVersion.Version
  if ($os.Build -lt 22621) {
    Warn 'На этой версии Windows приложение Гермес не поддерживается.'
    Info 'Ничего страшного: агент работает в текстовом окне. Запустить его можно так:'
    Info '    откройте Пуск, введите гермес, и запустите ярлык «Гермес» (или команду hermes).'
    return
  }
  Info 'Сейчас откроется окно. В нём запустится приложение Гермес.'
  Info 'Если приложение не появится: вернитесь сюда, это не ошибка:'
  Info 'агент всё равно установлен и работает в текстовом окне.'
  Write-Host ''
  Info 'При первом запуске приложение спросит несколько необязательных вещей.'
  Info 'Отвечайте так: всё это потом можно поменять, испортить тут нечего:'
  Info '  1) Внешний вид (светлая, тёмная, авто), просто оформление окна.'
  Info '     На работу не влияет, выберите то, что приятнее глазу.'
  Info '  2) «Запускать Гермес в фоне при входе», советуем оставить включённым:'
  Info '     тогда агент сам поднимается после включения компьютера.'
  Info '  3) Вопрос про передачу статистики: выбирайте «Нет, спасибо».'
  Info '     Личное никуда не уходит, а лишнее разрешение нам не нужно.'
  Info '  4) Дальше: обычный чат. Можно сразу написать агенту что-нибудь простое.'
  Info 'Настройки вроде темы, автозапуска или выбора модели меняются в приложении'
  Info 'в любой момент.'
  if (Ask-Yes 'Открыть установку приложения Гермес? (д/н)') {
    Start-GuidedWindow -Title 'Приложение Гермес' -Body @(
      'Сейчас запустится приложение Гермес.',
      'При первом запуске оно может подготавливаться 1-3 минуты.',
      'Когда приложение откроется, поработайте в нём, потом закройте его',
      'и нажмите Enter в этом окне, чтобы вернуться в установщик.'
    ) -Command '& __HERMES__ desktop'
  }
  Write-Host ''
  Info 'Если приложение написало, что не выбрана модель и просит подключить'
  Info 'провайдера: это не поломка, это ровно следующий шаг. В приложении можно'
  Info 'нажать «Пропустить настройку» и вернуться сюда: подключим всё здесь,'
  Info 'и вам останется только скопировать и вставить.'
  Info 'Если в приложении была кнопка «Использовать бесплатную модель» и вы её'
  Info 'нажали: тоже хорошо: агент уже живой, а платную модель подключим сейчас.'
}

function Step-Model {
  Step 'Подключаем «мозг»: модель'
  Info 'Мозг агенту даёт «модель»: большая нейросеть в интернете.'
  Info 'Есть два способа её подключить. Выберите, что удобнее для вас:'
  Info '  1. OpenRouter: передовые модели, нужна зарубежная карта.'
  Info '  2. BeatAPI: тот же принцип, а платить можно и зарубежной, и российской'
  Info '     картой: зарубежной от 10 долларов, российской от 50. Цены ниже,'
  Info '     и из России сервис открывается без обходов сети.'
  Write-Host ''
  $prov = Ask-Text 'Напишите 1 или 2 (Enter = 1)' '1'
  if ($prov -match '^\s*2') { Step-Model-BeatAPI; return }
}

function Step-Model-OpenRouter {
  Step 'Подключаем «мозг»: модель через OpenRouter'
  Info 'Агент: это тело. Мозг ему даёт «модель»: большая нейросеть.'
  Info 'Мы подключим её через сервис OpenRouter: одна регистрация открывает'
  Info 'доступ к передовым моделям, а пополнить счёт можно зарубежной картой.'
  Write-Host ''
  Info 'ШАГ 1 из 4. Регистрация в OpenRouter (бесплатно).'
  if (Ask-Yes 'Открыть сайт OpenRouter в браузере? (д/н)') {
    try { Start-Process 'https://openrouter.ai/' | Out-Null } catch { Warn 'Откройте сайт вручную: https://openrouter.ai/' }
  }
  Info 'Сайт OpenRouter: на английском. Чтобы читать по-русски: нажмите правой'
  Info 'кнопкой мыши по странице и выберите «Перевести на русский». Если такого'
  Info 'пункта нет: откройте страницу в браузере Microsoft Edge, он переведёт сам.'
  Info 'На странице входа проще всего нажать «Continue with Google»:'
  Info 'если браузер уже помнит ваш аккаунт Google, вход займёт пару секунд.'
  Info 'Либо укажите почту и придумайте пароль.'
  Pause-Here 'Зарегистрировались и вошли в аккаунт? Нажмите Enter'
  Write-Host ''
  Info 'ШАГ 2 из 4. Создаём ключ доступа.'
  Info '  1. Откройте раздел ключей: https://openrouter.ai/keys'
  Info '  2. Нажмите кнопку «Create Key» и дайте ключу имя, например «Гермес».'
  Info '  3. Скопируйте появившуюся длинную строку: это и есть ключ.'
  Info '     Показывается она один раз, поэтому скопируйте сразу.'
  if (Ask-Yes 'Открыть страницу создания ключа? (д/н)') {
    try { Start-Process 'https://openrouter.ai/keys' | Out-Null } catch { Warn 'Откройте вручную: https://openrouter.ai/keys' }
  }
  Write-Host ''
  Info 'ШАГ 3 из 4. Пополнение баланса, без него платные модели недоступны.'
  Info 'На сайте OpenRouter, раздел Credits:'
  Info '  • зарубежной картой Visa или Mastercard;'
  Info '  • если зарубежной карты нет, виртуальной картой от сервиса'
  Info '    «Плати по миру»: это приложение в Telegram, карта выпускается там же.'
  Info '  Карту пополняйте с небольшим запасом: за подписки списывают комиссию и НДС.'
  Info 'Минимальное пополнение, 5 долларов. Комиссия при оплате картой 5,5%,'
  Info 'минимум 80 центов, поэтому: 5 долларов обойдутся в 5,80; 10 долларов:'
  Info 'в 10,80; 20 долларов: в 21,10. Для старта разумно положить 10 долларов.'
  Info 'Ключ принадлежит вашему аккаунту, на котором лежат деньги: отдельно'
  Info 'соединять ключ и оплату не нужно, оно работает вместе.'
  Write-Host ''
  Info 'Если сейчас нет времени: можно ничего не вводить и просто нажать Enter:'
  Info 'шаг пропустится, а ключ добавим позже (запустите этот файл заново).'
  Info 'ШАГ 4 из 4. Вставьте ключ сюда: я запишу его в настройки'
  Info 'и соединю вашего Гермеса с OpenRouter. Если в приложении вы уже выбрали'
  Info 'бесплатную модель, ничего страшного: она просто работала до этого шага,'
  Info 'а сейчас подключится полноценная.'
  $orkey = Ask-Text 'Ключ OpenRouter (начинается с sk-or-v1...)' ''
  if ([string]::IsNullOrWhiteSpace($orkey)) {
    Warn 'Ключ не введён: можно добавить позже, запустив этот установщик снова.'
  } else {
    $ok = $false
    try {
      Run-Hermes -HermesArgs @('config', 'set', 'OPENROUTER_API_KEY', $orkey.Trim()) -ShowOutput | Out-Null
      $ok = $true
    } catch { Warn ('Не удалось записать ключ через агента: ' + $_.Exception.Message) }
    if (-not $ok) {
      try {
        $homeDir2 = Get-HomeDir
        $envFile2 = Join-Path $homeDir2 '.env'
        if (-not (Test-Path $homeDir2)) { New-Item -ItemType Directory -Path $homeDir2 -Force | Out-Null }
        if (-not (Test-Path $envFile2)) { New-Item -ItemType File -Path $envFile2 -Force | Out-Null }
        $have2 = (Get-Content $envFile2 -ErrorAction SilentlyContinue | Where-Object { $_ -like 'OPENROUTER_API_KEY=*' } | Select-Object -First 1) -ne $null
        if ($have2) { Warn 'Ключ уже есть в настройках, оставляю как было.' }
        else { Add-Content -Path $envFile2 -Value ('OPENROUTER_API_KEY=' + $orkey.Trim()) -Encoding UTF8; Good 'Ключ записан в файл настроек.' }
      } catch { Warn ('Не удалось записать ключ: ' + $_.Exception.Message) }
    } else { Good 'Ключ записан.' }
  }
  Write-Host ''
  Info 'Последнее: выберем, какая модель будет думать за вашего агента.'
  Info 'Сейчас откроется окно со списком, выбирайте стрелками, подтверждайте Enter.'
  Pause-Here 'Нажмите Enter, чтобы открыть выбор модели'
  Start-GuidedWindow -Title 'Выбор модели (мозга) для Гермеса' -Body @(
    'Здесь выбирается, какая нейросеть будет думать за вашего агента.',
    '',
    'Выберите провайдера OpenRouter и модель (для старта подойдёт любая',
    'из верхних: они современные и недорогие).',
    '',
    'Выбирайте стрелками вверх-вниз, подтверждайте Enter.',
    'Когда закончите: нажмите Enter в этом окне.'
  ) -Command '& __HERMES__ model'
  Info 'Проверяю, что мозг подключён...'
  Run-Hermes -HermesArgs @('doctor') -ShowOutput | Out-Null
}

function Step-Model-BeatAPI {
  Step 'Подключаем «мозг»: модель через BeatAPI'
  Info 'BeatAPI: один ключ и один баланс сразу на текстовые модели, картинки,'
  Info 'видео и поиск по интернету. Для нас важны две вещи: сервис открывается'
  Info 'из России без обходов сети, и пополнить его можно российской картой.'
  Write-Host ''
  Info 'ШАГ 1 из 4. Регистрация (бесплатно).'
  if (Ask-Yes 'Открыть страницу регистрации в браузере? (д/н)') {
    try { Start-Process 'https://beatapi.io/ru/sign-up' | Out-Null } catch { Warn 'Откройте вручную: https://beatapi.io/ru/sign-up' }
  }
  Info 'Страница на русском языке. Сначала галочка «Подтвердите, что вы человек»,'
  Info 'затем вход: почтой с кодом из письма либо через Google, GitHub или ВК.'
  Info 'Если есть пригласительная ссылка от того, кто вас рекомендовал, заходите'
  Info 'по ней: для вас цены и баланс одинаковые, а человеку начислят бонус.'
  Pause-Here 'Зарегистрировались? Нажмите Enter'
  Write-Host ''
  Info 'ШАГ 2 из 4. Создаём ключ.'
  Info '  1. Откройте раздел «Ключи API»: https://beatapi.io/dashboard/apikeys'
  Info '  2. Нажмите «Создать ключ API» и впишите только имя, например hermes.'
  Info '  3. Скопируйте строку, начинающуюся с sk-: её показывают один раз.'
  if (Ask-Yes 'Открыть страницу ключей? (д/н)') {
    try { Start-Process 'https://beatapi.io/dashboard/apikeys' | Out-Null } catch { Warn 'Откройте вручную: https://beatapi.io/dashboard/apikeys' }
  }
  Write-Host ''
  Info 'ШАГ 3 из 4. Пополняем баланс.'
  Info 'Оба способа рабочие, выбирайте удобный:'
  Info '  • зарубежной картой, Apple Pay, Google Pay или PayPal: минимум 10 долларов;'
  Info '  • российской картой, через СБП, СберПэй, Т-Банк или ЮMoney: минимум 50 долларов.'
  Info 'Зарубежная пополняется меньшей суммой, это приятнее; российская'
  Info 'выручит, когда зарубежной карты нет.'
  Info 'Пока баланс пустой, доступны бесплатные модели (их имена кончаются'
  Info 'на -free): одна просьба в минуту, для проверки этого хватает.'
  Info 'Баланс не сгорает, списание идёт по факту запросов.'
  Write-Host ''
  Info 'ШАГ 4 из 4. Вставляем ключ и настраиваем связь.'
  Info 'Если сейчас нет времени: ничего не вводите и нажмите Enter, шаг пропустится.'
  $bkey = Ask-Text 'Ключ BeatAPI (начинается с sk-)' ''
  if ([string]::IsNullOrWhiteSpace($bkey)) {
    Warn 'Ключ не введён: можно добавить позже, запустив установщик снова.'
  } else {
    $okb = $false
    try {
      Run-Hermes -HermesArgs @('config', 'set', 'BEATAPI_API_KEY', $bkey.Trim()) -ShowOutput | Out-Null
      $okb = $true
    } catch { Warn ('Не удалось записать ключ через агента: ' + $_.Exception.Message) }
    if (-not $okb) {
      try {
        $homeDir3 = Get-HomeDir
        $envFile3 = Join-Path $homeDir3 '.env'
        if (-not (Test-Path $homeDir3)) { New-Item -ItemType Directory -Path $homeDir3 -Force | Out-Null }
        if (-not (Test-Path $envFile3)) { New-Item -ItemType File -Path $envFile3 -Force | Out-Null }
        $have3 = (Get-Content $envFile3 -ErrorAction SilentlyContinue | Where-Object { $_ -like 'BEATAPI_API_KEY=*' } | Select-Object -First 1) -ne $null
        if ($have3) { Warn 'Ключ уже есть в настройках, оставляю как было.' }
        else { Add-Content -Path $envFile3 -Value ('BEATAPI_API_KEY=' + $bkey.Trim()) -Encoding UTF8; Good 'Ключ записан в файл настроек.' }
      } catch { Warn ('Не удалось записать ключ: ' + $_.Exception.Message) }
    } else { Good 'Ключ записан.' }
    Info 'Теперь скажем агенту, куда обращаться за моделью.'
    try {
      Run-Hermes -HermesArgs @('config', 'set', 'custom_providers.beatapi.api', 'https://direct.beatapi.io/v1') -ShowOutput | Out-Null
      Run-Hermes -HermesArgs @('config', 'set', 'custom_providers.beatapi.api_key', '${BEATAPI_API_KEY}') -ShowOutput | Out-Null
      Run-Hermes -HermesArgs @('config', 'set', 'custom_providers.beatapi.transport', 'chat_completions') -ShowOutput | Out-Null
      Run-Hermes -HermesArgs @('config', 'set', 'model.provider', 'custom:beatapi') -ShowOutput | Out-Null
      Run-Hermes -HermesArgs @('config', 'set', 'model.default', 'deepseek-v4.1-flash-free') -ShowOutput | Out-Null
      Good 'Связь с BeatAPI настроена. Модель по умолчанию: бесплатная, для проверки.'
      Info 'Самый простой путь напоследок: отправьте агенту одну строку'
      Info 'set up https://beatapi.io/skill.md, он прочитает инструкцию сервиса и настроит связь сам.'
      Info 'Инструменты BeatAPI (поиск по интернету, картинки, видео) подключаются через MCP,'
      Info 'адрес https://beatapi.io/mcp: скажите агенту «подключи BeatAPI» и он проведёт по шагам.'
    } catch { Warn ('Часть настроек не записалась: ' + $_.Exception.Message) }
    Write-Host ''
    Info 'Хорошая недорогая модель для работы: gpt-6.2-sol, около 50 центов за'
    Info 'миллион слов на входе. Самая сильная: gpt-6.3-astra. Список моделей'
    Info 'и цены: https://beatapi.io/pricing'
    $bm = Ask-Text 'Написать другую модель (Enter = оставить бесплатную)' ''
    if (-not [string]::IsNullOrWhiteSpace($bm)) {
      try {
        Run-Hermes -HermesArgs @('config', 'set', 'model.default', $bm.Trim()) -ShowOutput | Out-Null
        Good ('Модель по умолчанию: ' + $bm.Trim())
      } catch { Warn 'Не получилось записать модель, смените её позже в настройках.' }
    }
  }
  Write-Host ''
  Info 'Если агент сейчас открыт, закройте его и откройте заново: он читает'
  Info 'настройки при запуске.'
  Info 'Проверяю, что всё на месте...'
  Run-Hermes -HermesArgs @('doctor') -ShowOutput | Out-Null
}

function Step-Telegram {
  Step 'Телеграм-бот: чтобы агент жил и в мессенджере'
  Info 'Это очень удобно: пишете агенту из телефона, как человеку, и он отвечает.'
  Info 'Связь двусторонняя: вы пишете боту, агент отвечает, а ещё он может'
  Info 'написать вам первым, например напоминанием о деле. Бот только ваш:'
  Info 'токен это его пароль, никому не показывайте.'
  Info 'Бота создаёт BotFather, официальный бот самого Телеграма.'
  Info 'Сделаем бота в Телеграме и подключим его к Гермесу.'
  Write-Host ''
  Info 'Что нужно сделать (инструкция, всё бесплатно):'
  Info '  1. Откройте Телеграм, в поиске напишите: BotFather'
  Info '  2. Откройте переписку с @BotFather и нажмите «Начать» (/start).'
  Info '  3. Отправьте ему команду: /newbot'
  Info '  4. Он спросит имя бота (любое, например «Мой Гермес»), напишите его.'
  Info '  5. Затем спросит имя-ссылку. Оно должно заканчиваться на _bot,'
  Info '     например: moi_germes_bot'
  Info '  6. BotFather пришлёт ТОКЕН: длинную строку букв и цифр.'
  Info '     Скопируйте её целиком (это пароль бота, никому не показывайте).'
  Write-Host ''
  Info 'Дальше откроется окно Гермеса: выберите там Телеграм, вставьте токен'
  Info 'и завершите настройку. Затем напишите своему боту в Телеграме «привет».'
  Pause-Here 'Готовы? Нажмите Enter, чтобы открыть настройку Телеграма'
  Start-GuidedWindow -Title 'Подключение Телеграм-бота к Гермесу' -Body @(
    'Сейчас Гермес попросит выбрать платформу и вставить токен бота.',
    '',
    'Выберите: Telegram.  Затем вставьте токен, который прислал BotFather.',
    'После этого Гермес предложит запустить службу связи, согласитесь.',
    '',
    'Итог: напишите своему боту в Телеграме «привет» и получите ответ.',
    'Когда закончите: нажмите Enter в этом окне.'
  ) -Command '& __HERMES__ gateway setup'
  Info 'Запускаю службу связи (чтобы бот отвечал)...'
  Run-Hermes -HermesArgs @('gateway', 'start') -ShowOutput | Out-Null
  Run-Hermes -HermesArgs @('gateway', 'status') -ShowOutput | Out-Null
  Write-Host ''
  Info 'Хотите, чтобы бот сам включался после включения компьютера?'
  Info 'Через минуту напишите своему боту в Телеграме «привет»: он ответит.'
  Info 'Если ответа нет, запустите установщик снова и выберите пункт 5,'
  Info 'он покажет состояние связи и предложит починку.'
  if (Ask-Yes 'Включить автозапуск агента при входе в систему? (д/н)') {
    Run-Hermes -HermesArgs @('gateway', 'install', '--if-missing', '--start-on-login', '--no-start-now') -ShowOutput | Out-Null
    Good 'Автозапуск включён: бот будет оживать сам после входа в систему.'
  } else {
    Info 'Хорошо. Если понадобится: этот пункт можно включить позже, запустив этот установщик снова.'
  }
}

function Step-Obsidian {
  Step 'Память и заметки: Obsidian (второе место, куда всё складывается)'
  Info 'У агента есть память. Но чтобы ваши заметки, тексты и проекты'
  Info 'складывались ещё и в понятные файлы, мы подключим Obsidian.'
  Info 'Это бесплатное приложение для заметок. Все файлы лежат у вас.'
  Write-Host ''
  Info 'Плюс в том, что получается два места: у агента своя память,'
  Info 'а у вас: простая папка с файлами, которую видно своими глазами.'
  Write-Host ''
  if (Ask-Yes 'Подключить Obsidian сейчас? (д/н)') {
    $installed = $false
    if (Get-Command winget -ErrorAction SilentlyContinue) {
      if (Ask-Yes 'Установить приложение Obsidian через системный установщик? (д/н)') {
        Info 'Устанавливаю Obsidian, это займёт минуту...'
        try {
          & winget install --id Obsidian.Obsidian -e --accept-package-agreements --accept-source-agreements 2>&1 | ForEach-Object { Write-Host ("   " + $_) }
          $installed = $true
          Good 'Obsidian установлен.'
        } catch { Warn ('Не получилось автоматически: ' + $_.Exception.Message) }
      }
    }
    if (-not $installed) {
      Info 'Открою страницу загрузки Obsidian в браузере. Скачайте и установите:'
      Info 'это программа для заметок, устанавливается как любая другая.'
      Start-Process 'https://obsidian.md/download' | Out-Null
      $installed = $true
    }
    Write-Host ''
    Info 'Теперь выберем, где будет хранилище заметок. Два варианта:'
    Info '  1. Просто на этом компьютере: папка с файлами.'
    Info '  2. В облаке (Яндекс Диск, Google Drive, OneDrive, Dropbox), тогда'
    Info '     заметки не пропадут, если компьютер сломается.'
    Write-Host ''
    Info 'Совет по надёжности: хранить заметки лучше НЕ на том же сервере,'
    Info 'где живёт агент. Тогда одна поломка не уносит всё сразу.'
    Write-Host ''
    $defaultVault = Join-Path $env:USERPROFILE 'Documents\Мои заметки'
    $vault = Ask-Text 'Путь к папке заметок (можно указать папку внутри облака)' $defaultVault
    try {
      if (-not (Test-Path $vault)) { New-Item -ItemType Directory -Path $vault -Force | Out-Null }
      Good ('Папка заметок готова: ' + $vault)
    } catch { Warn ('Не удалось создать папку: ' + $_.Exception.Message) }

    # прописываем путь для агента
    $homeDir = Get-HomeDir
    $envFile = Join-Path $homeDir '.env'
    try {
      $line = 'OBSIDIAN_VAULT_PATH=' + $vault
      $have = $false
      if (Test-Path $envFile) {
        $have = (Get-Content $envFile -ErrorAction SilentlyContinue | Where-Object { $_ -like 'OBSIDIAN_VAULT_PATH=*' } | Select-Object -First 1) -ne $null
      } else { New-Item -ItemType Directory -Path $homeDir -Force | Out-Null }
      if ($have) {
        Warn 'Строка пути уже есть в настройках, оставляю как было (ничего не перезаписываю).'
      } else {
        Add-Content -Path $envFile -Value $line -Encoding UTF8
        Good 'Путь к заметкам записан для агента.'
      }
    } catch { Warn ('Не удалось записать путь: ' + $_.Exception.Message) }

    try {
      $agents = Join-Path $homeDir 'AGENTS.md'
      if (-not (Test-Path $agents)) {
        $text = "# Правила для агента`r`n`r`nХранилище заметок Obsidian: $vault`r`nВсе заметки и отчёты складывать туда, в понятной структуре папок.`r`n`r`nПеред новой задачей заглядывать в хранилище: в указатель и в нужную тему.`r`nПосле работы дописывать итог в запись дня.`r`n`r`nСначала опыт, потом работа: перед кодом и настройкой сервиса изучить свежую документацию этого года, найти ограничения и частые ошибки, показать человеку источники и согласовать план. Если доступа к сети нет, сказать прямо и не догадываться молча.`r`n`r`nНичего не удалять и не перезаписывать без прямого разрешения человека. Перед действием с последствиями (отправка людям, публикация, оплата) спросить и дождаться ответа. Перед правкой файла делать резервную копию.`r`n"
        $enc = New-Object System.Text.UTF8Encoding($true)
        [System.IO.File]::WriteAllText($agents, $text, $enc)
        Good 'Агенту объяснено, где хранить заметки.'
      } else {
        Info 'Файл правил уже есть, оставляю его как есть.'
      }
    } catch { Warn ('Не удалось записать правила: ' + $_.Exception.Message) }
  } else {
    Info 'Хорошо, пропускаем. Можно вернуться к этому шагу позже.'
  }
}

function Step-Skills {
  Step 'Навыки: то, что агент умеет дополнительно'
  Info 'Навык: это инструкция, как делать что-то хорошо. Гермес умеет искать'
  Info 'готовые навыки, а сейчас поставим свой набор, каждый навык про понятное дело:'
  Info '  правила помощника и правило «сначала опыт»; работа с заметками и с Notion;'
  Info '  оркестратор моделей; проверка фактов по источникам; чистый текст;'
  Info '  видео курса в конспект и методичку;'
  Info '  аккуратные таблицы и дашборды; одностраничники и лид-магниты одним'
  Info '  HTML-файлом; копирайтинг; вытаскивание знаний из выгрузок чатов;'
  Info '  сжатие длинной переписки в документ для другого агента;'
  Info '  BeatAPI: модели, поиск по интернету, картинки и видео по одному ключу;'
  Info '  быстрая проверка ключа BeatAPI без трат.'
  Info 'Ставлю базовый набор, чтобы всё работало сразу.'
  $h = Resolve-Hermes
  if (-not $h) { Warn 'Гермес ещё не установлен, пропускаю.'; return }

  $homeDir = Get-HomeDir
  $skillsDir = Join-Path $homeDir 'skills'
  $bundle = Join-Path $PSScriptRoot '..\skills'
  $copied = 0
  if (Test-Path $bundle) {
    foreach ($d in (Get-ChildItem $bundle -Directory -ErrorAction SilentlyContinue)) {
      if ($d.Name -eq '_Архив') { continue }
      $target = Join-Path $skillsDir $d.Name
      if (Test-Path $target) { Info ('Навык уже есть: ' + $d.Name) ; continue }
      try {
        New-Item -ItemType Directory -Path $target -Force | Out-Null
        Copy-Item (Join-Path $d.FullName '*') $target -Recurse -Force
        $copied++
        Good ('Навык поставлен: ' + $d.Name)
      } catch { Warn ('Не удалось поставить навык ' + $d.Name) }
    }
  }
  if ($copied -eq 0) { Info 'Дополнительные навыки из набора не понадобились.' }
  Write-Host ''
  Info 'Можно посмотреть и другие навыки: в окне Гермеса есть список.'
  if (Ask-Yes 'Открыть список доступных навыков? (д/н)', $false) {
    Start-GuidedWindow -Title 'Навыки Гермеса' -Body @(
      'Это список навыков. Можно посмотреть, что умеет агент,',
      'и поставить нужные. Закройте окно по Enter, когда посмотрите.'
    ) -Command '& __HERMES__ skills browse'
  }
}

function Step-Connections {
  Step 'Подключения: календарь и контакты'
  Info 'Агент умеет работать с вашим календарём и контактами, это очень удобно:'
  Info '«поставь встречу на четверг», «напомни про день рождения», «найди телефон».'
  Write-Host ''
  Info 'Честно предупреждаем: это подключение требует вашего личного входа'
  Info 'в аккаунт Google: автоматически за вас мы это сделать не можем'
  Info 'и не должны. Это безопасно: вход выполняется на сайте Google,'
  Info 'ваш пароль Гермес не видит.'
  Write-Host ''
  Info 'Порядок (коротко):'
  Info '  1. Навык для работы с Google уже поставлен вместе с другими.'
  Info '  2. В окне Гермеса попросите подключить календарь и контакты.'
  Info '  3. Вас проведут по входу в Google и спросят разрешение.'
  if (Ask-Yes 'Открыть инструкцию по подключению календаря и контактов? (д/н)') {
    $doc = Join-Path $PSScriptRoot '..\docs\05-Подключения.md'
    if (Test-Path $doc) { Start-Process 'notepad.exe' $doc | Out-Null } else { Start-Process 'https://hermesagent.com/docs' | Out-Null }
  }
  if (Ask-Yes 'Открыть окно Гермеса, чтобы подключить сейчас? (д/н)', $false) {
    Start-GuidedWindow -Title 'Подключение календаря и контактов' -Body @(
      'Напишите Гермесу, например:',
      '',
      '   «Подключи мой календарь и контакты Google. Проведи меня по шагам.»',
      '',
      'Он объяснит, какие разрешения дать. Ваш пароль вводится только',
      'на сайте Google, Гермес его не видит.'
    ) -Command '& __HERMES__'
  }
}

function Step-Finish {
  Step 'Проверяем всё вместе'
  Info 'Запускаю проверку. Она покажет, что настроено, а что осталось.'
  Run-Hermes -HermesArgs @('doctor') -ShowOutput | Out-Null
  Write-Host ''
  Head 'Готово!'
  Info 'Гермес установлен. Как с ним работать:'
  Info '  •  откройте приложение Гермес (или команду hermes), это чат с агентом;'
  Info '  •  или напишите своему боту в Телеграме, агент ответит там;'
  Info '  •  говорите своими словами. Если что-то непонятно: спросите агента,'
  Info '     он объяснит и поможет настроить остальное.'
  Write-Host ''
  Info 'Помните: пока агент живёт на этом компьютере, он работает,'
  Info 'пока компьютер включён. Хотите круглосуточно: запустите этот'
  Info 'установщик снова и выберите пункт 4 (подключение сервера).'
  Write-Host ''
  Info ('Все шаги записаны в файл: ' + $LOG)
  Log-Write 'Установка завершена.'
}

function Step-Server24 {
  Head 'Сервер: чтобы агент работал круглосуточно'
  Info 'Агент может жить не на вашем компьютере, а на сервере в интернете.'
  Info 'Тогда он работает постоянно: ночью, в поездке, когда компьютер выключен.'
  Info 'Нужно: арендовать сервер (это оплачивается помесячно) и перенести туда агента.'
  Write-Host ''
  Info 'Что делаем по шагам:'
  Info '  1. Арендуем сервер Linux (подойдёт самый простой, часто от 200-400 руб/мес).'
  Info '  2. Заходим на него и запускаем установщик Гермеса, он сам всё поставит.'
  Info '  3. Переносим вашего агента вместе с памятью и навыками.'
  Info '  4. Настраиваем Телеграм-бота: он останется тем же, но будет жить на сервере.'
  Write-Host ''
  Info 'Важно про надёжность: заметки (Obsidian) лучше хранить не на этом же'
  Info 'сервере, а отдельно: чтобы одна поломка не уносила всё сразу.'
  Write-Host ''
  $doc = Join-Path $PSScriptRoot '..\docs\02-Сервер-24-7.md'
  if (Test-Path $doc) { Info ('Пошаговая инструкция лежит рядом: ' + $doc) }
  if (Ask-Yes 'Открыть пошаговую инструкцию по серверу? (д/н)') {
    if (Test-Path $doc) { Start-Process 'notepad.exe' $doc | Out-Null }
  }
  if (Ask-Yes 'Перенести агента на сервер сейчас? (д/н)', $false) {
    Start-GuidedWindow -Title 'Перенос агента на сервер' -Body @(
      'Сейчас Гермес соберёт копию вашего агента (память, навыки, настройки),',
      'чтобы её можно было перенести на сервер.',
      '',
      'Ключи и пароли в копию не попадают, их нужно будет ввести заново',
      'на сервере. Это сделано специально, для безопасности.',
      '',
      'После сборки вы получите файл. Инструкция по серверу: в папке docs.',
      'Когда закончите: нажмите Enter в этом окне.'
    ) -Command '& __HERMES__ backup'
  }
}

function Step-Doctor {
  Step 'Диагностика'
  Info 'Проверяю установку Гермеса и подскажу, что починить.'
  Run-Hermes -HermesArgs @('doctor') -ShowOutput | Out-Null
  Write-Host ''
  Info ('Подробный журнал всех шагов: ' + $LOG)
  Pause-Here
}

# ------------------------- запуск -------------------------

try {
  Head 'Журнал установки'
  Log-Write ('Основание: ' + $PSCommandPath)
  Log-Write ('Система: ' + ([System.Environment]::OSVersion.VersionString))

  if ($Stage2Server) { Step-Server24; } else {
    Show-Hello
    while ($true) {
      $choice = Show-Menu
      $c = ($choice -as [string]).Trim().ToLower()
      if ($c -in @('д', 'да', 'y', 'yes', 'i', 'install', 'установить', 'ставь')) { $choice = '1' }
      elseif ($c -in @('н', 'нет', 'n', 'no', 'q', 'quit', 'exit', 'выход')) { $choice = '0' }
      elseif ($c -in @('модель', 'мозг', 'openrouter', 'open router', 'ключ')) { $choice = '2' }
      elseif ($c -in @('бот', 'телеграм', 'телеграм-бот', 'telegram', 'bot')) { $choice = '3' }
      elseif ($c -in @('сервер', 'server')) { $choice = '4' }
      elseif ($c -in @('диагностика', 'проверка', 'doctor', 'починка')) { $choice = '5' }
      switch ($choice) {
        '1' {
          $ok = Step-System-Check
          if (-not $ok) { continue }
          $installed = Step-Install
          if (-not $installed) { Pause-Here; continue }
          Step-Desktop-App
          Step-Model
          Step-Telegram
          Step-Obsidian
          Step-Skills
          Step-Connections
          Step-Finish
          Pause-Here 'Нажмите Enter, чтобы вернуться в меню'
        }
        '2' {
          if (-not (Resolve-Hermes)) {
            Warn 'Сначала нужно установить Гермеса, выберите пункт 1.'
          } else {
            Step-Model
          }
          Pause-Here 'Нажмите Enter, чтобы вернуться в меню'
        }
        '3' {
          if (-not (Resolve-Hermes)) {
            Warn 'Сначала нужно установить Гермеса, выберите пункт 1.'
          } else {
            Step-Telegram
          }
          Pause-Here 'Нажмите Enter, чтобы вернуться в меню'
        }
        '4' { Step-Server24; Pause-Here 'Нажмите Enter, чтобы вернуться в меню' }
        '5' { Step-Doctor }
        '0' { Write-Host ''; Info 'Всего доброго! Запустить Гермеса можно командой hermes или через ярлык.'; Log-Write 'Выход по выбору пользователя.'; return }
        default { Write-Host '   Такого пункта нет. Напишите, пожалуйста, цифру: 1: установить, 2: модель, 3: бот, 4: сервер, 5: проверка, 0: выйти.' -ForegroundColor Yellow }
      }
    }
  }
} catch {
  Bad ('Что-то пошло не так: ' + $_.Exception.Message)
  Info 'Ничего не потеряно. Запустите установщик заново: он продолжит с нужного места.'
  Log-Write ('Критическая ошибка: ' + $_.Exception.Message)
  Pause-Here
}
