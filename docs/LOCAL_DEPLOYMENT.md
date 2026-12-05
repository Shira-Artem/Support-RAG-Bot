# Развёртывание без Docker и Qdrant Server

Инструкция предназначена для Ubuntu 24.04 LTS, x86_64 и Python 3.12. Целевой профиль из ТЗ: 2 vCPU с AVX2, 4 ГБ RAM, 2–4 ГБ swap и около 14 ГБ свободного места до установки. Фактический запас диска нужно проверить после установки модели и индекса.

Локальный Qdrant хранит индекс в каталоге `QDRANT_LOCAL_PATH`; одновременно открывать этот каталог может только один процесс.

## Установка

```bash
git clone https://github.com/Shira-Artem/Support-RAG-Bot.git
cd Support-RAG-Bot
python3 -m venv .venv
source .venv/bin/activate
pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu
pip install --no-cache-dir -r requirements-embeddings.txt
cp support-api.env.example .env
```

Заполните `.env`: установите `QDRANT_MODE=local`, путь `QDRANT_LOCAL_PATH`, имя коллекции, параметры LLM и секрет `RAG_SERVICE_TOKEN`. Относительный путь локального хранилища разрешается от корня проекта. `QDRANT_URL` при локальном режиме игнорируется. Для ограничения потоков на небольшом сервере задайте `OMP_NUM_THREADS=1`, `MKL_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`, `TOKENIZERS_PARALLELISM=false`.

## Индексация и запуск

Положите утверждённые документы в `data/knowledge` и убедитесь, что у каждого есть `status: approved` и корректный `verified_at` в метаданных. Первичное создание коллекции выполняется явной командой:

```bash
python -m scripts.index_documents
uvicorn app.api:app --host 127.0.0.1 --port 8091 --workers 1 --no-access-log
```

Не запускайте индексатор, пока работает API. Проверки `GET /healthz` и авторизованный `GET /readyz` должны вернуть статус `ok`. CRM продолжает использовать прежние адреса API и Bearer-авторизацию.

Проверка текущей рабочей копии 5 декабря 2026 года обнаружила 269 документов: 204 `approved` и 65 `draft`. Текущий `Chunker` выдаёт для утверждённого набора 833 чанка, для черновиков — ещё 335. Обычная индексация намеренно остановилась на проверке статусов с сообщением `Unapproved or unverified documents require --draft-collection`; рабочий индекс не создавался и файлы базы знаний не менялись. До первого production-индекса владелец должен отдельно определить судьбу черновиков, не меняя их статус автоматически. Для изолированной проверки черновиков используйте отдельную коллекцию и, при необходимости, `--local-qdrant-path`.

## systemd

Создайте `/etc/systemd/system/support-rag.service`, подставив путь установки и пользователя сервиса:

```ini
[Unit]
Description=Support RAG API
After=network.target

[Service]
Type=simple
User=support-rag
WorkingDirectory=/opt/Support-RAG-Bot
EnvironmentFile=/opt/Support-RAG-Bot/.env
Environment=OMP_NUM_THREADS=1
Environment=MKL_NUM_THREADS=1
Environment=OPENBLAS_NUM_THREADS=1
Environment=TOKENIZERS_PARALLELISM=false
ExecStart=/opt/Support-RAG-Bot/.venv/bin/uvicorn app.api:app --host 127.0.0.1 --port 8091 --workers 1 --no-access-log
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
```

Затем выполните `sudo systemctl daemon-reload` и `sudo systemctl enable --now support-rag`.

## Обновление базы знаний

Сначала сохраните резервную копию, затем остановите API, запустите индексатор и снова запустите API:

```bash
sudo systemctl stop support-rag
tar -C /opt/Support-RAG-Bot -czf /var/backups/support-rag-qdrant-$(date +%F-%H%M).tar.gz .local/qdrant
cd /opt/Support-RAG-Bot
.venv/bin/python -m scripts.index_documents
sudo systemctl start support-rag
```

Повторная индексация сверяет идентификаторы и payload чанков, поэтому неизменённые документы не требуют пересчёта эмбеддингов. Храните резервную копию вне каталога проекта. Для восстановления остановите сервис, сохраните повреждённый каталог под другим именем и извлеките архив:

```bash
sudo systemctl stop support-rag
mv /opt/Support-RAG-Bot/.local/qdrant /opt/Support-RAG-Bot/.local/qdrant.failed
tar -C /opt/Support-RAG-Bot -xzf /var/backups/support-rag-qdrant-YYYY-MM-DD-HHMM.tar.gz
sudo systemctl start support-rag
```

Укажите фактическое имя резервной копии. Не удаляйте повреждённое хранилище до проверки восстановления.

## Ограничения и возврат к серверу

Локальный режим рассчитан на один процесс API (`--workers 1`) и один владеющий каталогом процесс; индексация выполняется офлайн. Второй процесс получит ошибку блокировки. Размер коллекции и нагрузка на память зависят от реальной базы знаний и модели; измеряйте их на целевом VPS.

Для возврата на Qdrant Server остановите API, установите `QDRANT_MODE=server` и задайте `QDRANT_URL`, где уже доступна совместимая проиндексированная коллекция. Перезапустите API. Переключение не переносит данные между режимами и не удаляет локальный каталог.
