# Запуск ручной приёмки — 29.11.2026

По запросу владельца запущен прежний локальный pilot: существующий Telegram бот,
CRM/Mini App и RAG с reviewed KB. Этап foundation IN PROGRESS, production NO-GO.
При старте сервисы/Python pollers отсутствовали, Docker engine был выключен.
Docker Desktop запущен, существующие контейнеры возобновлены штатным launcher.
Никакие процессы не останавливали, прежний auto-review отказ от restart не обходили.

## Факты

- API checkout `C:/Users/Shira/.codex/worktrees/crm-rag-api/Rag`, HEAD57757ba;
  основной checkout HEAD288e3ac; CRM HEAD38adfb6. Существующие локальные изменения
  сохранены. Application code не менялся.
- Один Telegram worker12268/launcher17948; API7396/24204; CRM24744/24160.
  Две строки Python на компонент — launcher и worker, а не два polling loop.
  Tunnel supervisor18072/его Python18916.
- Источники при старте совпадают: API42/42, CRM77/77, poller77/77. Прежнее
  `fresh_screen=True` загружено текущим poller, owner visual replay ещё нужен.
- RAG authenticated readyz200/state OK/index green; CRM health200 с
  rag_enabled/pilot_mode/delivery_enabled=true, operator_mode=native_queue.
- HTTPS healthz/support200, composer присутствует. Supervisor сохраняет адрес
  в private CRM `.local/webapp-url.txt`; домен временный. Использовать свежий /chat.
- Telegram getMe/getWebhookInfo200: SellerCrm_bot, webhook отсутствует,
  pending_updates0. Отдельный getUpdates не вызывали, сообщений не отправляли.
- Синтетический API-вопрос «Объясни в двух предложениях, что делает ОФД.»:
  HTTP200/status answered,10.62с, Hubris gpt-oss-20b, sources пусты,
  validation_status=general_knowledge_scope_checked. Ответ клиенту не публиковался,
  ack accepted=false. Это generation smoke, не factual quality/full-path PASS.
- `git diff --check` основного RAG и CRM PASS.

## Открытые проблемы и ограничения

OFD supplier снова HTTP400 при старте. Ручной FAIL25.11 не объявляется исправленным
по успешному API smoke: причина fallback полного CRM пути ещё не доказана. Action
handoff сам по себе не доказывает обход RAG: support_v2 — штатная часть интеграции.

В просмотренных Mini App template/JS нет пользовательского удаления сообщения
или вопроса. Cleanup меню, удаление Telegram реплики и удаление серверной истории
различны; синхронизация Telegram удаления не подтверждена. Реальный сотрудник,
звонок, оплата, MAX, телефонная клавиатура и owner replay не проверены.
Автотесты кода повторно не запускались: code не менялся.

Следующий шаг — [ручной checklist](manual_checklist.md): /start → вопрос об ОФД →
Telegram↔Mini App → меню/cleanup/история. Дефекты фиксировать с репликой и временем
МСК. Commit/push нет, истории и данные не удалялись, stage/quality gate сохранён.

Evidence: [preflight](preflight.json), [Telegram read-only](telegram_readonly.json).
