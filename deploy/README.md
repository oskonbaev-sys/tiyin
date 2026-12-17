# Изменения на сервере (/opt/tiyin/tiyin-bot)

`2026-11-23-android-patch.py` — применён 23.11.2026, резервная копия: `/opt/tiyin/backup-20261123-223356`.

- `/start`: если телефон неизвестен — кнопка «Продолжить» открывает `/detect` (Telegram.WebApp.platform → sendData), платформа сохраняется в `users.settings.platform`.
- Android: приветствие с кнопками «Установить MacroDroid» и «Получить автозапись Tiyin»; `/setup` на Android присылает `Tiyin.macro` (шаблон `android/Tiyin.macro.tpl`, в адрес подставляется ключ пользователя).
- Сервер: `POST /api/ingest/<ключ>` (ключ в адресе, обычный текст пуша в теле), `GET /detect`.
- iOS: без изменений (шорткаты).

Откат: `cp -a /opt/tiyin/backup-20261123-223356/* /opt/tiyin/tiyin-bot/ && systemctl restart tiyin`

## 2026-11-24 — вход в приложение по коду
`2026-11-24-app-login-patch.py`, резервная копия: `/opt/tiyin/backup-login-20261124-202617`.
- Бот: `/login` выдаёт одноразовый 6-значный код (10 минут, таблица `app_codes`).
- Сервер: `POST /api/app/login {"code"}` → `{"token"}`; API мини-приложения принимает `Authorization: Bearer <token>`.
- Мини-приложение: берёт ключ из `#app_token=…`, хранит в localStorage.
- APK: экран входа по коду, мини-приложение в WebView, автозапись пушей на `/api/ingest` с этим ключом.

## 2026-11-24 — бот предлагает APK вместо MacroDroid
`2026-11-24-android-apk-in-bot.py`, копия до изменения: `/opt/tiyin/backup-login-20261124-202617/bot.py.before-p3`.
- Android: кнопки «Скачать Tiyin для Android» (Releases/latest) и «Получить код для входа»; /setup на Android — инструкция по APK.

## 2026-11-24 — чеки и скриншоты во вкладке AI
`2026-11-24-receipts-patch.py`, резервная копия: `/opt/tiyin/backup-receipt-20261124-205650`.
- Сервер: `POST /api/receipt {image, mime}` → черновики операций (Gemini через `vision.extract`, без сохранения); `POST /api/receipt/save {items}` → запись через `service.add_tx` (source=photo, проверка дублей, уведомление в бот).
- Мини-приложение, вкладка AI: «📎 Загрузить чек или скриншот», сжатие до 1280px, список с правкой (расход/доход, сумма, где, категория), «Записать».
- APK: выбор файла в WebView (onShowFileChooser).

## 2026-11-27 — валюта при вводе дохода (сом / $)
`2026-11-27-income-currency-patch.py`, резервная копия: `/opt/tiyin/backup-cur-20261126-190119` (время сервера UTC).
- Мини-приложение: в окне «Доход» переключатель «с | $»; сумма в $ показывается как «$500».
- Сервер: `POST /api/tx` принимает `currency`; доллары пересчитываются в сомы по курсу НБКР (`fx.py`), исходная сумма — в `orig_amount_minor/orig_currency`. Нет курса → ошибка 503, запись не создаётся.

Откат: `cp -a /opt/tiyin/backup-cur-20261126-190119/server.py tiyin/ && cp -a /opt/tiyin/backup-cur-20261126-190119/index.html webapp/ && systemctl restart tiyin`

## 2026-11-27 — Claude Haiku как запасной вариант распознавания чеков
- `tiyin/vision.py`: запрос к Anthropic теперь берёт `ANTHROPIC_API_KEY` (раньше по ошибке шёл ключ Gemini). Копия до правки: `/opt/tiyin/vision.py.bak-haiku-*`.
- В `.env` добавлен `ANTHROPIC_API_KEY` (вставлял владелец). Порядок: Gemini → при ошибке Haiku (`claude-haiku-5-5`, меняется через `VISION_MODEL`).

## 2026-11-27 — категории доходов в боте
`2026-11-27-income-categories-patch.py`, резервная копия: `/opt/tiyin/backup-inccat-20261126-194744`.
- «✏️ Категория» у дохода показывает категории доходов (CatCb.idx ≥ 1000 → INCOME_CATEGORIES). Для доходов обучение по магазину не включается.
- Чеки/скриншоты: в распознавание передаются и категории доходов; доход получает категорию из INCOME_CATEGORIES.

Откат: `cp -a /opt/tiyin/backup-inccat-20261126-194744/*.py tiyin/ && systemctl restart tiyin`

## 2026-12-08 — валюта (сом / $) и при вводе расхода
- `webapp/index.html`: переключатель «с | $» в окне ввода показывается и для расходов; `POST /api/tx` всегда получает `currency`. Сервер не менялся.
- Копия: `webapp/index.html.bak-expcur-20261207-220302`. Откат: `cp -a webapp/index.html.bak-expcur-20261207-220302 webapp/index.html`

## 2026-12-08 — свои категории расходов и доходов с иконкой
`2026-12-08-custom-categories-patch.py`, резервная копия: `/opt/tiyin/backup-ucats-20261208-121950` (service.py, server.py, views.py, bot.py, index.html).
- Хранение: `users.settings["ucats"] = {"expense": [[имя, иконка]], "income": [...]}` (до 40 на тип, имя до 30 символов).
- Сервер: `POST /api/categories {kind, name, icon}`, `DELETE /api/categories?kind=&name=`; `/api/state` отдаёт `custom_categories` и добавляет их в `categories`/`income_categories`; PATCH записи и лимиты принимают свои категории.
- Бот: «✏️ Категория» показывает свои категории (CatCb.idx 2000+ расход, 3000+ доход); карточка — со своей иконкой.
- Мини-приложение: «＋ Своя категория» в выборе категории (название + сетка иконок или свой эмодзи), блок «Мои категории» в Настройках с удалением. Удаление категории не трогает старые записи.

Откат: `cp -a /opt/tiyin/backup-ucats-20261208-121950/*.py tiyin/ && cp -a /opt/tiyin/backup-ucats-20261208-121950/index.html webapp/ && systemctl restart tiyin`

## 2026-12-14 — Tiyin на экране «Домой» iPhone (без App Store)
`2026-12-14-iphone-home-screen-patch.py`, сам делает резервную копию в `/opt/tiyin/backup-pwa-<время>/` (server.py, bot.py, index.html).
- `webapp/`: иконки из логотипа A (`apple-touch-icon.png`, `icon-192/512.png`, `icon-maskable-512.png`) и `manifest.webmanifest`; server.py отдаёт их (`_PWA_FILES`).
- `index.html`: теги для iPhone и экран входа: если страница открыта не в Telegram и токена нет, просит код из `/login` → `POST /api/app/login` → `localStorage.tiyin_app_token`. В Safari вне режима «Домой» показывает, как добавить иконку.
- Бот: в ответ на `/login` добавлена подсказка для iPhone.
- У приложения на экране «Домой» своё хранилище, отдельное от Safari, поэтому входить нужно уже из него.

Откат: команда печатается в конце работы патча.
- 14.12, исправление: цифры в поле кода были не видны, потому что стили мини-аппа (`input{color:inherit}`) делали их белыми на белом. Полю заданы свои цвета; на сервере правка внесена через sed, копия: `webapp/index.html.bak-pwa-input`.

## 2026-12-17 — безопасность входа, чеки, ежедневная копия базы
`2026-12-17-security-patch.py` (проверка: `2026-12-17-security-test.py` на копии кода), резервная копия: `/opt/tiyin/backup-sec-20261217-015759` (db.py, server.py, bot.py).
- Отдельный ключ приложения `users.app_token` («app_…»): API по `Authorization: Bearer` принимает только его. Ключ автозаписи (`users.token`, он в шорткате и макросе) данные больше не открывает, им можно только присылать пуши. `/api/ingest` принимает оба ключа. `/rotate` в боте меняет оба.
- `POST /api/app/login`: не больше 8 попыток за 10 минут с одного адреса (адрес из `X-Real-IP` от nginx); выдаёт ключ приложения. Раньше лимит был 60 в минуту и общий на всех (сервер видел только 127.0.0.1).
- Чеки (`/api/receipt/save`): одинаковые позиции одного чека больше не отбрасываются как дубли.
- После патча приложения, вошедшие по коду (APK, экран «Домой» iPhone), должны войти заново через `/login`.
- `data/tiyin.db`: права 600 (было 644).
- Ежедневная копия базы: `/usr/local/bin/tiyin-backup` (cron `/etc/cron.d/tiyin-backup`, 21:17 UTC = 03:17 Бишкек) → `/var/backups/tiyin/tiyin-ГГГГММДД.db.gz`, проверка целостности, хранится 30 дней. Копии лежат на том же сервере.

Откат: `cp -a /opt/tiyin/backup-sec-20261217-015759/*.py /opt/tiyin/tiyin-bot/tiyin/ && systemctl restart tiyin`

## 2026-12-17 — доллары в макросе, перезагрузка, git на сервере
- `android/Tiyin.macro.tpl` на сервере (и `server/tiyin_android.macro` в репозитории): триггер макроса ловит и суммы в долларах (`$12.34`, `20 USD`). Копия: `android/Tiyin.macro.tpl.bak-usd`. Уже установленный макрос нужно получить заново: `/setup`.
- Сервер перезагружен после обновлений безопасности (ядро 6.8.0-155); tiyin, ratecon-bot, nginx, postgresql, fail2ban поднялись сами.
- В `/opt/tiyin/tiyin-bot` создан локальный git (ветка main, первый коммит `8dfa1ed`). В `.gitignore`: `.env*` (кроме `.env.example`), `data/`, `.venv/`, `*.bak*`. Удалённого репозитория пока нет.

## 2026-12-17 — Android: очередь пушей, ключ вне резервной копии, подпись APK
- `Outbox.kt`: пуш банка сначала сохраняется на телефоне (до 50 штук) и удаляется после ответа сервера. Без сети траты досылаются при следующем пуше или при открытии приложения; время записи тогда будет временем доставки.
- `allowBackup="false"`: ключ входа не попадает в резервную копию Google.
- `apk.yml`: если заданы секреты `TIYIN_KEYSTORE_B64`, `TIYIN_KEYSTORE_PASSWORD`, `TIYIN_KEY_ALIAS`, оба APK подписываются ключом загрузки (подпись постоянная, обновление ставится поверх). Без секретов подпись отладочная, как раньше.
