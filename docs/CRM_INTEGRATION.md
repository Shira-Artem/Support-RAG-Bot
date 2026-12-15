# Интеграция CRM с Support RAG API

Локальный или серверный способ хранения Qdrant — внутренняя деталь RAG-сервиса. CRM продолжает обращаться к тем же endpoints и передавать контракт версии `1`.

## Настройки

Скопируйте `support-api.env.example` в `.env` и задайте общий секрет `RAG_SERVICE_TOKEN`. В CRM укажите адрес API и тот же токен. Для локального Qdrant задайте `QDRANT_MODE=local`, `QDRANT_LOCAL_PATH` и имя уже проиндексированной `QDRANT_COLLECTION`. Для внешнего Qdrant задайте `QDRANT_MODE=server` и `QDRANT_URL`; если `QDRANT_MODE` отсутствует, используется `server`.

## Endpoints

| Метод и путь | Авторизация | Назначение |
|---|---|---|
| `GET /healthz` | Не требуется | Проверка HTTP-процесса |
| `GET /readyz` | Bearer | Проверка конфигурации, SQLite и существующей непустой коллекции |
| `POST /v1/support/reply` | Bearer | Получить ответ по новому ходу обращения |
| `GET /v1/support/state/{ticket}` | Bearer | Получить текущую ревизию обращения |
| `POST /v1/support/ack/{ticket}` | Bearer | Подтвердить или отклонить публикацию ответа |
| `POST /search` | Не требуется | Низкоуровневый поиск по базе знаний |

Заголовок защищённых endpoints:

```http
Authorization: Bearer <RAG_SERVICE_TOKEN>
```

### Запрос ответа

```json
{
  "contract_version": "1",
  "ticket_id": "case:123",
  "message_id": "message:456",
  "text": "Вопрос клиента",
  "expected_revision": 0,
  "context": {
    "channel": "telegram",
    "route": "technical_support",
    "router_version": "smart-navigation-v4"
  }
}
```

`ticket_id` — стабильный непрозрачный ключ обращения; `message_id` обеспечивает идемпотентность. Следующий ход передаёт `expected_revision`, полученный в предыдущем ответе. Повтор того же `message_id` не запускает повторную генерацию. Конфликт ревизии возвращает HTTP 409.

Ответ включает `contract_version`, `ticket_id`, `message_id`, `revision`, `reply_id`, `answer`, `status`, `sources`, `escalation_reason` и `diagnostics`. Допустимые `status`: `answered`, `clarify`, `escalate`, `error`.

### Подтверждение публикации

После публикации ответа CRM отправляет:

```http
POST /v1/support/ack/case:123
Authorization: Bearer <RAG_SERVICE_TOKEN>
Content-Type: application/json
```

```json
{"reply_id":"<reply_id из ответа>","accepted":true}
```

Подтверждение закрывает текущий ход перед приёмом следующего. Повторное одинаковое подтверждение идемпотентно; противоречивое подтверждение возвращает HTTP 409.

## Надёжность и режимы хранения

Диалоги хранятся в SQLite по `RAG_API_DB_PATH`; каталог должен быть постоянным и доступным на запись. API запускается с одним worker-процессом. В Local Mode Qdrant один процесс владеет каталогом `QDRANT_LOCAL_PATH`; индексатор работает только при остановленном API.

`/readyz` проверяет уже открытый клиент хранилища и не создаёт второе подключение. При отсутствии, пустоте или несовместимой размерности коллекции сервис остаётся неготовым; автоматического создания рабочей коллекции или переключения backend нет. CRM-контракт и структура данных CRM для Local Mode не меняются.

## Миграции CRM

Перед включением интеграции примените основную схему CRM и миграции поддержки командой
`tools/apply_support_schema.py --env-file <private-db-env>`, включая `0009_staff_notifications`,
`0010_crm_case_read_state` и `0011_bot_greetings`. Отдельную миграцию `0008_rag` примените
командой `tools/apply_rag_schema.py --env-file <private-db-env>`.

Для возврата из общей переписки настройте фактический `TG_REF_BOT_USERNAME` в контуре
Telegram и `MAX_BOT_NAME` в контуре MAX. После регистрации HTTPS-страницы `/support`
как Mini App нужного MAX-бота задайте ему `SUPPORT_MAX_NATIVE_APP=1`.
Обычный HTTPS-вход в ту же переписку доступен через кнопку до регистрации приложения.
[Локальные сценарии двух каналов](../reports/manual_system_test_20261212/probbot_tg_max_acceptance_20261214.md).
