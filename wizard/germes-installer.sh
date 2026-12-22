#!/bin/bash
# Гермес-Установщик: мастер установки агента Hermes (macOS / Linux)
# Запуск: двойное нажатие START-MAC.command или: bash wizard/germes-installer.sh

set -u
cd "$(dirname "$0")/.." 2>/dev/null || cd "$(dirname "$0")"

LOG="$HOME/.hermes/germes-install-log.txt"
mkdir -p "$(dirname "$LOG")" 2>/dev/null
log() { printf '[%s] %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$1" >>"$LOG" 2>/dev/null; }

hline() { printf '%s\n' "======================================================"; }
head_() { echo; hline; echo "   $1"; hline; log "== $1"; }
step()  { echo; printf '>> %s\n' "$1"; log "ШАГ: $1"; }
info()  { printf '   %s\n' "$1"; log "   $1"; }
good()  { printf '   OK  %s\n' "$1"; log "OK: $1"; }
warn()  { printf '   !   %s\n' "$1"; log "ВНИМАНИЕ: $1"; }
bad()   { printf '   X   %s\n' "$1"; log "ОШИБКА: $1"; }
pause_(){ echo; printf '%s\n' "$1"; read -r _; }
ask_yes(){ printf '%s (д/н) ' "$1"; read -r a; case "$a" in ""|[дДyY]*) return 0;; *) return 1;; esac; }

HERMES="$(command -v hermes 2>/dev/null || true)"
resolve_hermes() {
  if [ -z "$HERMES" ]; then
    for p in "$HOME/.local/bin/hermes" "$HOME/.hermes/bin/hermes" "/usr/local/bin/hermes"; do
      [ -x "$p" ] && HERMES="$p" && break
    done
  fi
  [ -n "$HERMES" ]
}

show_hello() {
  clear 2>/dev/null || true
  echo
  echo "   Г Е Р М Е С,  личный ИИ-агент на вашем компьютере"
  echo "   установщик под ключ"
  echo
  info "Гермес: ваш личный помощник с искусственным интеллектом. Он умеет:"
  info "  •  писать и оформлять тексты, письма, объявления;"
  info "  •  искать информацию в интернете и делать выжимку;"
  info "  •  работать с файлами, таблицами, документами;"
  info "  •  делать картинки, простые сайты и ботов;"
  info "  •  запоминать вас: кто вы, чем занимаетесь, что важно."
  echo
  info "Важно честно понимать: пока агент живёт на этом компьютере,"
  info "он работает, только пока компьютер включён. Позже можно подключить"
  info "сервер: и агент будет работать круглосуточно. Это не обязательно."
  pause_ "Нажмите Enter, чтобы начать"
}

step_install() {
  step "Ставим Гермес"
  if resolve_hermes; then
    good "Гермес уже установлен: $HERMES"
    if ask_yes "Обновить до последней версии?"; then
      "$HERMES" update || warn "Обновление не прошло, продолжаем со старой версией."
    fi
    return 0
  fi
  info "Сейчас скачается официальный установщик и поставит агента."
  info "Это займёт несколько минут."
  pause_ "Нажмите Enter, чтобы начать установку"
  if ! curl -fsSL https://hermesagent.com/install.sh | bash; then
    bad "Установка не завершилась. Проверьте интернет и запустите установщик снова."
    return 1
  fi
  export PATH="$HOME/.local/bin:$PATH"
  if resolve_hermes; then good "Гермес установлен: $HERMES"; else bad "Гермес пока не найден."; return 1; fi
  return 0
}

step_model() {
  step "Подключаем «мозг»: модель"
  info "Мозг агенту даёт «модель»: большая нейросеть в интернете."
  info "Есть два способа её подключить. Выберите, что удобнее для вас:"
  info "  1. OpenRouter: передовые модели, нужна зарубежная карта."
  info "  2. BeatAPI: тот же принцип, а платить можно и зарубежной, и российской"
  info "     картой: зарубежной от 10 долларов, российской от 50. Цены ниже,"
  info "     и из России сервис открывается без обходов сети."
  echo
  printf 'Напишите 1 или 2 (Enter = 1): '
  read -r prov
  case "$prov" in
    2*) step_model_beatapi ;;
    *) step_model_openrouter ;;
  esac
}

step_model_openrouter() {
  step "Подключаем «мозг»: модель через OpenRouter"
  info "Агент: это тело. Мозг ему даёт «модель»: большая нейросеть."
  info "Мы подключим её через сервис OpenRouter: одна регистрация открывает"
  info "доступ к передовым моделям, а пополнить счёт можно зарубежной картой."
  echo
  info "ШАГ 1 из 4. Регистрация в OpenRouter (бесплатно)."
  if ask_yes "Открыть сайт OpenRouter в браузере?"; then
    if command -v open >/dev/null 2>&1; then open "https://openrouter.ai/"
    elif command -v xdg-open >/dev/null 2>&1; then xdg-open "https://openrouter.ai/"
    else warn "Откройте вручную: https://openrouter.ai/"
    fi
  fi
  info "На странице входа проще всего нажать «Continue with Google»:"
  info "если браузер уже помнит ваш аккаунт Google, вход займёт пару секунд."
  info "Либо укажите почту и придумайте пароль."
  pause_ "Зарегистрировались и вошли в аккаунт? Нажмите Enter"
  echo
  info "ШАГ 2 из 4. Создаём ключ доступа."
  info "  1. Откройте раздел ключей: https://openrouter.ai/keys"
  info "  2. Нажмите «Create Key» и дайте ключу имя, например «Гермес»."
  info "  3. Скопируйте появившуюся длинную строку: это и есть ключ."
  info "     Показывается она один раз, поэтому скопируйте сразу."
  if ask_yes "Открыть страницу создания ключа?"; then
    if command -v open >/dev/null 2>&1; then open "https://openrouter.ai/keys"
    elif command -v xdg-open >/dev/null 2>&1; then xdg-open "https://openrouter.ai/keys"
    fi
  fi
  echo
  info "ШАГ 3 из 4. Пополнение баланса (по желанию): в разделе Credits"
  info "на сайте OpenRouter: оплата зарубежной картой. Если зарубежной карты"
  info "нет, её можно оформить через сервис «Плати по миру»: виртуальная карта,"
  info "работает как приложение в Telegram."
  info "Карту пополняйте с небольшим запасом: за подписки списывают"
  info "комиссию и НДС."
  echo
  info "ШАГ 4 из 4. Вставьте ключ сюда: я запишу его в настройки"
  info "и соединю вашего Гермеса с OpenRouter."
  printf 'Ключ OpenRouter (начинается с sk-or-v1...): '
  read -r orkey
  if [ -z "$orkey" ]; then
    warn "Ключ не введён: можно добавить позже, запустив установщик снова."
  else
    envfile="$HOME/.hermes/.env"
    mkdir -p "$(dirname "$envfile")" 2>/dev/null
    if [ -f "$envfile" ] && grep -q '^OPENROUTER_API_KEY=' "$envfile"; then
      warn "Ключ уже записан в настройках, оставляю как было."
    else
      printf 'OPENROUTER_API_KEY=%s\n' "$orkey" >>"$envfile" && good "Ключ записан."
    fi
    "$HERMES" config set OPENROUTER_API_KEY "$orkey" >/dev/null 2>&1 || true
  fi
  echo
  info "Последнее: выберем, какая модель будет думать за вашего агента."
  info "Сейчас откроется меню выбора. Провайдер: OpenRouter; модель можно"
  info "взять любую из верхних, они современные и недорогие."
  pause_ "Нажмите Enter, чтобы открыть выбор модели"
  "$HERMES" model
  info "Проверяю, что мозг подключён..."
  "$HERMES" doctor || true
}

step_model_beatapi() {
  step "Подключаем «мозг»: модель через BeatAPI"
  info "BeatAPI: один ключ и один баланс сразу на текстовые модели, картинки,"
  info "видео и поиск по интернету. Сервис открывается из России без обходов"
  info "сети, и пополнить его можно российской картой."
  echo
  info "ШАГ 1 из 4. Регистрация (бесплатно)."
  if ask_yes "Открыть страницу регистрации в браузере?"; then
    if command -v open >/dev/null 2>&1; then open "https://beatapi.io/ru/sign-up"
    elif command -v xdg-open >/dev/null 2>&1; then xdg-open "https://beatapi.io/ru/sign-up"
    else warn "Откройте вручную: https://beatapi.io/ru/sign-up"
    fi
  fi
  info "Страница на русском языке. Сначала галочка «Подтвердите, что вы человек»,"
  info "затем вход: почтой с кодом из письма либо через Google, GitHub или ВК."
  info "По пригласительной ссылке для вас цены и баланс одинаковые,"
  info "а человеку, который вас позвал, начислят бонус."
  pause_ "Зарегистрировались? Нажмите Enter"
  echo
  info "ШАГ 2 из 4. Создаём ключ."
  info "  1. Откройте раздел «Ключи API»: https://beatapi.io/dashboard/apikeys"
  info "  2. Нажмите «Создать ключ API» и впишите только имя, например hermes."
  info "  3. Скопируйте строку, начинающуюся с sk-: её показывают один раз."
  if ask_yes "Открыть страницу ключей?"; then
    if command -v open >/dev/null 2>&1; then open "https://beatapi.io/dashboard/apikeys"
    elif command -v xdg-open >/dev/null 2>&1; then xdg-open "https://beatapi.io/dashboard/apikeys"
    fi
  fi
  echo
  info "ШАГ 3 из 4. Пополняем баланс."
  info "Оба способа рабочие, выбирайте удобный:"
  info "  • зарубежной картой, Apple Pay, Google Pay или PayPal: минимум 10 долларов;"
  info "  • российской картой, через СБП, СберПэй, Т-Банк или ЮMoney: минимум 50 долларов."
  info "Зарубежная пополняется меньшей суммой, это приятнее; российская"
  info "выручит, когда зарубежной карты нет."
  info "Пока баланс пустой, доступны бесплатные модели (имена кончаются на -free):"
  info "одна просьба в минуту, для проверки этого хватает."
  echo
  info "ШАГ 4 из 4. Вставляем ключ и настраиваем связь."
  printf 'Ключ BeatAPI (начинается с sk-): '
  read -r bkey
  if [ -z "$bkey" ]; then
    warn "Ключ не введён: можно добавить позже, запустив установщик снова."
  else
    envfile="$HOME/.hermes/.env"
    mkdir -p "$(dirname "$envfile")" 2>/dev/null
    if [ -f "$envfile" ] && grep -q '^BEATAPI_API_KEY=' "$envfile"; then
      warn "Ключ уже записан в настройках, оставляю как было."
    else
      printf 'BEATAPI_API_KEY=%s\n' "$bkey" >>"$envfile" && good "Ключ записан."
    fi
    "$HERMES" config set BEATAPI_API_KEY "$bkey" >/dev/null 2>&1 || true
    info "Теперь скажем агенту, куда обращаться за моделью."
    "$HERMES" config set custom_providers.beatapi.api "https://direct.beatapi.io/v1" >/dev/null 2>&1 || true
    "$HERMES" config set custom_providers.beatapi.api_key '${BEATAPI_API_KEY}' >/dev/null 2>&1 || true
    "$HERMES" config set custom_providers.beatapi.transport "chat_completions" >/dev/null 2>&1 || true
    "$HERMES" config set model.provider "custom:beatapi" >/dev/null 2>&1 || true
    "$HERMES" config set model.default "deepseek-v4.1-flash-free" >/dev/null 2>&1 || true
    good "Связь с BeatAPI настроена. Модель по умолчанию: бесплатная, для проверки."
    info "Самый простой путь напоследок: отправьте агенту строку"
    info "set up https://beatapi.io/skill.md, он настроит связь сам."
    info "Инструменты BeatAPI (поиск, картинки, видео) через MCP:"
    info "адрес https://beatapi.io/mcp."
    echo
    info "Хорошая недорогая модель для работы: gpt-6.2-sol, около 50 центов за"
    info "миллион слов на входе. Самая сильная: gpt-6.3-astra."
    info "Список моделей и цены: https://beatapi.io/pricing"
    printf 'Написать другую модель (Enter = оставить бесплатную): '
    read -r bm
    if [ -n "$bm" ]; then
      "$HERMES" config set model.default "$bm" >/dev/null 2>&1 && good "Модель по умолчанию: $bm"
    fi
  fi
  echo
  info "Если агент сейчас открыт, закройте его и откройте заново."
  info "Проверяю, что всё на месте..."
  "$HERMES" doctor || true
}

step_telegram() {
  step "Телеграм-бот: чтобы агент жил и в мессенджере"
  info "Это очень удобно: пишете агенту из телефона, как человеку, и он отвечает."
  info "Связь двусторонняя: вы пишете боту, агент отвечает, а ещё он может"
  info "написать вам первым, например напоминанием о деле. Бот только ваш:"
  info "токен это его пароль, никому не показывайте."
  info "Бота создаёт BotFather, официальный бот самого Телеграма."
  echo
  info "Что нужно сделать (всё бесплатно):"
  info "  1. Откройте Телеграм, в поиске напишите: BotFather"
  info "  2. Нажмите «Начать» (/start)."
  info "  3. Отправьте команду: /newbot"
  info "  4. Придумайте имя бота (например «Мой Гермес»)."
  info "  5. Придумайте имя-ссылку, оно должно заканчиваться на _bot"
  info "  6. BotFather пришлёт ТОКЕН: длинную строку. Скопируйте её."
  echo
  info "Дальше в окне Гермеса: выберите Telegram, вставьте токен."
  pause_ "Готовы? Нажмите Enter, чтобы открыть настройку Телеграма"
  "$HERMES" gateway setup
  "$HERMES" gateway start || true
  "$HERMES" gateway status || true
  if ask_yes "Включить автозапуск агента при входе в систему?"; then
    "$HERMES" gateway install --if-missing --start-on-login --no-start-now || warn "Автозапуск не настроился, можно включить позже."
  fi
}

step_obsidian() {
  step "Память и заметки: Obsidian"
  info "Подключим бесплатное приложение для заметок, чтобы ваши тексты и"
  info "проекты складывались ещё и в понятные файлы, которые видно глазами."
  if ! ask_yes "Подключить Obsidian сейчас?"; then info "Хорошо, пропускаем: можно вернуться позже."; return 0; fi

  if [ -d "/Applications/Obsidian.app" ] || command -v obsidian >/dev/null 2>&1; then
    good "Obsidian уже установлен."
  else
    info "Открою страницу загрузки Obsidian. Скачайте и установите: это просто."
    if command -v open >/dev/null 2>&1; then open "https://obsidian.md/download"
    elif command -v xdg-open >/dev/null 2>&1; then xdg-open "https://obsidian.md/download"
    fi
  fi

  echo
  info "Совет по надёжности: храните заметки НЕ на том же сервере, где живёт"
  info "агент. Тогда одна поломка не уносит всё сразу."
  default_vault="$HOME/Documents/Мои заметки"
  printf 'Путь к папке заметок [%s]: ' "$default_vault"; read -r vault
  [ -z "$vault" ] && vault="$default_vault"
  mkdir -p "$vault" 2>/dev/null && good "Папка заметок готова: $vault"

  envfile="$HOME/.hermes/.env"
  mkdir -p "$(dirname "$envfile")" 2>/dev/null
  if [ -f "$envfile" ] && grep -q '^OBSIDIAN_VAULT_PATH=' "$envfile"; then
    warn "Строка пути уже есть в настройках, оставляю как было."
  else
    printf 'OBSIDIAN_VAULT_PATH=%s\n' "$vault" >>"$envfile" && good "Путь к заметкам записан для агента."
  fi

  agents="$HOME/.hermes/AGENTS.md"
  if [ ! -f "$agents" ]; then
    printf '# Правила для агента\n\nХранилище заметок Obsidian: %s\nВсе заметки и отчёты складывать туда, в понятной структуре папок.\n\nПеред новой задачей заглядывать в хранилище: в указатель и в нужную тему.\nПосле работы дописывать итог в запись дня.\n\nСначала опыт, потом работа: перед кодом и настройкой сервиса изучить свежую документацию этого года, найти ограничения и частые ошибки, показать человеку источники и согласовать план. Если доступа к сети нет, сказать прямо и не догадываться молча.\n\nНичего не удалять и не перезаписывать без прямого разрешения человека. Перед действием с последствиями (отправка людям, публикация, оплата) спросить и дождаться ответа. Перед правкой файла делать резервную копию.\n' "$vault" >"$agents"
    good "Агенту объяснено, где хранить заметки."
  else
    info "Файл правил уже есть: оставляю его как есть."
  fi
}

step_skills() {
  step "Навыки: то, что агент умеет дополнительно"
  info "Навык: это инструкция, как делать что-то хорошо. Гермес умеет искать"
  info "готовые навыки, а сейчас поставим свой набор, каждый навык про понятное дело:"
  info "  правила помощника и правило «сначала опыт»; работа с заметками и с Notion;"
  info "  оркестратор моделей; проверка фактов по источникам; чистый текст;"
  info "  видео курса в конспект и методичку;"
  info "  аккуратные таблицы и дашборды; одностраничники и лид-магниты одним"
  info "  HTML-файлом; копирайтинг; вытаскивание знаний из выгрузок чатов;"
  info "  сжатие длинной переписки в документ для другого агента."
  info "Ставлю базовый набор, чтобы всё работало сразу."
  src="$(dirname "$0")/../skills"
  [ -d "$src" ] || src="$(dirname "$0")/skills"
  if [ -d "$src" ]; then
    for d in "$src"/*/; do
      [ -d "$d" ] || continue
      name="$(basename "$d")"
      [ "$name" = "_Архив" ] && continue
      target="$HOME/.hermes/skills/$name"
      if [ -d "$target" ]; then info "Навык уже есть: $name"; continue; fi
      mkdir -p "$target" && cp -R "$d"* "$target/" 2>/dev/null && good "Навык поставлен: $name"
    done
  fi
  info "Другие навыки можно посмотреть в окне Гермеса: hermes skills browse"
}

step_connections() {
  step "Подключения: календарь и контакты"
  info "Агент умеет работать с календарём и контактами: «поставь встречу»,"
  info "«напомни про день рождения», «найди телефон»."
  info "Честно: для этого нужен ваш личный вход в Google, за вас мы этого"
  info "сделать не можем. Пароль вводится на сайте Google, агент его не видит."
  info "Просто попросите агента: «Подключи календарь и контакты, проведи по шагам»."
}

step_server() {
  head_ "Сервер: чтобы агент работал круглосуточно"
  info "Агент может жить на сервере в интернете, тогда он работает всегда."
  info "Нужно арендовать сервер Linux (оплата помесячно) и перенести агента."
  doc="$(dirname "$0")/../docs/02-Сервер-24-7.md"
  [ -f "$doc" ] && info "Пошаговая инструкция: $doc"
  if ask_yes "Собрать копию агента для переноса сейчас?"; then
    "$HERMES" backup || warn "Копия не собралась, попробуйте позже."
  fi
}

step_doctor() { step "Диагностика"; "$HERMES" doctor || true; info "Журнал: $LOG"; }

show_menu() {
  head_ "Главное меню"
  info "1: Установить Гермеса сейчас (рекомендую), агент будет жить на этом компьютере"
  info "2: Подключить «мозг»: модель (OpenRouter или BeatAPI: вход, ключ, пополнение)"
  info "3: Подключить Телеграм-бота: чтобы писать агенту из телефона"
  info "4: Подключить сервер, чтобы агент работал круглосуточно (после установки)"
  info "5: Проверить установку и починить (диагностика)"
  info "0: Выйти"
  echo
  printf 'Напишите номер пункта, для начала это 1 (просто Enter = 1): '; read -r c
  [ -z "$c" ] && c=1
  echo "$c"
}

show_hello
while true; do
  case "$(show_menu)" in
    1)
      if step_install; then
        step_model; step_telegram; step_obsidian; step_skills; step_connections
        head_ "Готово!"
        info "Гермес установлен. Откройте приложение или напишите боту в Телеграме."
        info "Пока агент живёт на компьютере, он работает, пока компьютер включён."
        info "Круглосуточно: запустите установщик снова и выберите пункт 4 (сервер)."
      fi
      pause_ "Нажмите Enter, чтобы вернуться в меню" ;;
    2)
     if resolve_hermes; then step_model; else warn "Сначала нужно установить Гермеса, выберите пункт 1."; fi
     pause_ "Нажмите Enter, чтобы вернуться в меню" ;;
    3)
     if resolve_hermes; then step_telegram; else warn "Сначала нужно установить Гермеса, выберите пункт 1."; fi
     pause_ "Нажмите Enter, чтобы вернуться в меню" ;;
    4) step_server; pause_ "Нажмите Enter, чтобы вернуться в меню" ;;
    5) step_doctor; pause_ "Нажмите Enter, чтобы вернуться в меню" ;;
    0) echo; info "Всего доброго!"; log "Выход по выбору пользователя."; exit 0 ;;
    *) warn "Такого пункта нет. Напишите цифру: 1 установить, 2 модель, 3 бот, 4 сервер, 5 проверка, 0 выйти." ;;
  esac
done
