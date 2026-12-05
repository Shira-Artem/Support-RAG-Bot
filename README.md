# Support RAG Bot

Сервис поиска по утверждённой базе знаний и API поддержки для CRM. Векторный backend выбирается конфигурацией: внешний Qdrant Server (`QDRANT_MODE=server`, режим по умолчанию для старых конфигураций) или постоянное локальное хранилище Qdrant (`QDRANT_MODE=local`). Контракт API остаётся прежним.

## Быстрый старт без Docker

Для установки и запуска на Linux смотрите [развёртывание без Docker и Qdrant Server](docs/LOCAL_DEPLOYMENT.md). Кратко:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu
pip install --no-cache-dir -r requirements-embeddings.txt
cp support-api.env.example .env
```

Настройте `.env`, проверьте утверждённые документы в `data/knowledge`, затем создайте индекс и запустите API одним процессом:

```bash
python -m scripts.index_documents
uvicorn app.api:app --host 127.0.0.1 --port 8091 --workers 1 --no-access-log
```

При `QDRANT_MODE=local` `QDRANT_LOCAL_PATH` задаёт постоянный каталог относительно корня проекта (если путь не абсолютный). Рабочую коллекцию нужно индексировать до запуска API. Не запускайте индексатор, пока API использует локальный каталог.

## Проверки и интеграция

- `GET /healthz` — процесс API отвечает.
- `GET /readyz` — проверка настроек, состояния диалогов и индекса; требует Bearer-токен.
- CRM API и авторизация описаны в [CRM_INTEGRATION.md](docs/CRM_INTEGRATION.md).

Существующий внешний Qdrant сохраняется: задайте `QDRANT_MODE=server` и `QDRANT_URL`. Режимы не переносят данные друг в друга автоматически.

## Telegram

Для polling, Bot API и передачи обращения специалисту можно настроить `TELEGRAM_PROXY`, например `http://proxy.example:8080` или `socks5://proxy.example:1080`. SOCKS-прокси поддерживается установленной зависимостью `httpx[socks]`. Не записывайте секреты прокси в Git.

Настройки находятся в `.env.example` и `support-api.env.example`; локальные индексы и служебные данные в `.local/` исключены из Git.
