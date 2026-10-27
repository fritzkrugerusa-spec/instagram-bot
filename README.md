# SanaCore Instagram DM bot

Локальный Python starter для официального Instagram Messaging API. Бот не использует scraping или browser automation.

## Что уже работает

- `STORE` запускает сбор лида.
- Можно выбрать `1` / `EN` (English), `2` / `KK` / `Қазақша` (Kazakh), или `3` / `RU` / `Русский`.
- Собираются имя, ниша магазина, текущий сайт и основная потребность.
- Есть `HELP` и `STOP`.
- Webhook защищён проверочным токеном и `X-Hub-Signature-256`.
- Повторная доставка одного `mid` не отправляет повторный ответ.
- SQLite хранит лиды и обработанные message ids.
- Без токена Instagram работает безопасный dry-run: сообщения не уходят в Meta.
- `render.yaml` и `app.py` готовы для Render.

### Диагностика по логам

Ищите последовательность событий `http_request_received` → `webhook_received` → `webhook_payload_received` → `store_keyword_matched` → `reply_send_succeeded`. Если есть только `healthz`, Meta не доставляет webhook. Если есть `webhook_signature_rejected`, неверен `META_APP_SECRET`. Если есть `meta_send_http_error` или `meta_send_unreachable`, проверяйте токен, `INSTAGRAM_ACCOUNT_ID`, permission и версию Graph API. Полный текст сообщений и токены в логах не выводятся.

## Локальный запуск

Нужен Python 3.10+; runtime использует стандартную библиотеку.

```powershell
Copy-Item .env.example .env
& "C:\path\to\python.exe" -m unittest discover -s tests -v
& "C:\path\to\python.exe" app.py
```

Проверка здоровья: `GET http://localhost:10000/healthz`.

Для тестовой Meta-доставки нужен публичный HTTPS URL. Локальный сервер без туннеля Meta не увидит.

## Render

1. Создайте Web Service из этого репозитория.
2. `render.yaml` задаёт build command `pip install -r requirements.txt`, start command `python app.py` и health check `/healthz`.
3. Добавьте значения переменных из `.env.example` в Render Environment. Секреты не помещайте в git.
4. В Meta укажите `https://<render-host>/webhook/instagram` как callback URL и тот же `INSTAGRAM_VERIFY_TOKEN`.
5. Для сохранения SQLite между рестартами настройте persistent disk или замените store на внешнюю БД. При нескольких инстансах SQLite на локальном диске не является общей базой.

## Meta prerequisites

Проверьте текущие требования в официальной документации Meta перед подключением:

- [Meta Instagram API collection](https://www.postman.com/meta/instagram/documentation/6yqw8pt/instagram-api?entity=request-23987686-3fe78620-2258-44b6-893f-42d76c7200d7) — текущая коллекция Meta указывает Instagram Login и permission `instagram_business_manage_messages`.
- [Instagram Messaging API](https://developers.facebook.com/docs/messenger-platform/instagram/features/send-message) — отправлять сообщение можно в пользовательский инициированный диалог; нужен доступ/токен с соответствующим разрешением.
- [Instagram get started](https://developers.facebook.com/docs/messenger-platform/instagram/get-started/) — связывание Professional account и настройка продукта.
- [Graph API webhooks](https://developers.facebook.com/docs/graph-api/webhooks/getting-started) — verification token и подпись webhook.

Минимум до live-подключения:

1. Professional Instagram account и Meta app.
2. Разрешённый Messaging API access level и токен, который имеет право отправлять сообщения от этого аккаунта.
3. Публичный HTTPS callback URL и подписка на messaging webhook field.
4. Тестовый пользователь/роль, затем проверка App Review/Advanced Access требований для обычных пользователей.
5. Администраторский канал для `ADMIN_NOTIFICATION_URL` или просмотр структурированных логов.

## Архитектура

`sanacore_bot/web.py` принимает и проверяет webhook; `service.py` обрабатывает flow; `domain.py` содержит locale/keyword/state правила; `storage.py` — SQLite adapter; `meta_api.py` — официальный send adapter; `notifier.py` — admin handoff adapter.

## Ограничения starter-версии

Проект не подключён к SanaCore и не содержит Meta credentials. Встроенный `wsgiref` сервер достаточен для стартового Render prototype; перед публичной нагрузкой стоит перейти на production WSGI server, внешний/shared store, structured log sink и отдельный admin integration с retry policy.
