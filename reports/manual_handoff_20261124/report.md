# Локальный запуск для ручной проверки — 24.11.2026

## Факты

- После запуска Docker владельцем возобновлены контейнеры `crm-rag-mysql` и `rag-qdrant-1`; штатный launcher поднял RAG API, CRM support и один poller существующего `@SellerCrm_bot`.
- `crm_rag_demo` изолирована; RAG API `127.0.0.1:8091`, CRM `127.0.0.1:8092`; прежний Telegram token прочитан из private `.env`, не копировался в код или отчёт.
- RAG `/readyz`: HTTP200, state OK, Qdrant green. CRM `/healthz`: HTTP200, `rag_enabled=true`, `pilot_mode=true`, `operator_mode=stub`, `delivery_enabled=true`. Telegram `getMe` OK, webhook пуст, pending updates0.
- Startup receipts: RAG API 42/42, CRM support 77/77, CRM poller 77/77 source SHA совпали с checkout. CRM `tools/check_rag_routes.py` дал 20/20 Telegram/MAX маршрутов.
- Временный HTTPS endpoint `https://16ee0aa1bada6b.app.lhr.life` на момент финальной проверки отдавал `/healthz` HTTP200. HTTPS `/support` и JS были проверены HTTP200 на предыдущем адресе этого же туннеля; публичный `/support/api/feed` с отдельным синтетическим токеном также дал HTTP200 и историю из MySQL. Токен и ссылка с ним в отчёт не записаны.

## Ограничения и отрицательные результаты

- `localhost.run` даёт временный домен и уже менял его во время работы. Старый URL в кнопке после смены отдавал HTTP502. Текущий адрес записан в private CRM `.local/crm.env`, CRM и poller перезапущены. При новой смене адреса Mini App снова потребует обновления. Стабильный HTTPS endpoint не настроен.
- Cloudflare quick tunnel не установил соединение с edge после ошибок DNS SRV, QUIC timeout и HTTP2 TLS EOF. Pinggy SSH отверг подключение. LocalTunnel возвратил HTTP511 browser interstitial. Эти попытки не считаются успешным доступом Mini App.
- OFD catalog connector по-прежнему получил HTTP400 и вернул пустой каталог. Оператор пилота — stub; реальные staff/MAX, оплата, звонок и полный owner Telegram↔Mini App replay не проверены. Factual quality и прежние ProgressLedger failures остаются открытыми. Production NO-GO.

## Передача владельцу

Открыть `https://t.me/SellerCrm_bot`, выполнить `/start`, затем писать обычный вопрос. После ответа проверить «объясни проще», «не помогло», явную просьбу специалиста. Команда `/chat` открывает карточку переписки; кнопка «Открыть переписку» ведёт в HTTPS Mini App с той же историей. Отдельно проверить `/shop` и возврат к консультации. При ошибке прислать время, точный шаг и скриншот; не передавать токен из URL. Если ссылка показывает502, это может быть ротация временного домена.

Код, commit и push не менялись; новые файлы в `.local` приватны и игнорируются Git. Следующий шаг — разобрать фактический ручной replay владельца в том же этапе foundation.
