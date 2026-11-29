# Возврат к полному меню — 29.11.2026

## Подтверждённые причины

Private pilot trace: «меню» в17:47 МСК/update809698181 выполнило editMessageText
для старого экрана14680 и deleteMessage для клиентского14690. Повторный запрос
редактировал тот же экран и получил message is not modified, затем удалился.
Нового sendMessage с меню не было. Нажатие back_to_main в17:50 также редактировало
старую карточку14693. Это объясняет визуальный симптом владельца.

Код: back_to_main вызывал show_main_menu без force_send_new; для bare «меню»
show_navigation оставался False, поэтому дополнительно скрывалось inline меню
полных разделов. Кнопка Mini App только закрывала окно или открывала голый t.me
чат: никакой команды меню боту она не передавала. Telegram SDK в текущем шаблоне
не подключён, поэтому обычный переход по URL — необходимый fallback.

## Правка

- back_to_main теперь по умолчанию показывает полную навигацию и всегда создаёт
  новый экран через существующий force_send_new. Текст «меню», /menu, постоянная
  reply-кнопка и callback возврата используют этот путь. Роли специалистов и
  проверка регистрации/согласия остаются прежними.
- _support_menu_exit всегда запрашивает show_navigation=True.
- Mini App открывает `https://t.me/SellerCrm_bot?start=menu`; если SDK доступен,
  используется openTelegramLink, иначе обычный переход. Больше нет ветки «просто
  закрыть окно и считать меню открытым».
- /start menu в обычном start_router обрабатывается как навигация до debounce и
  registration reset. В pilot gate такой payload и /menu также показывают полное
  новое меню. Корзина/история не очищаются.
- Asset version шаблона обновлена до20261129.2, чтобы получить новый JS при
  повторном открытии Mini App.

Ограничение платформы: [Telegram bot deep links](https://core.telegram.org/api/links#bot-links)
могут сначала показать кнопку Start. В таком клиенте нужно нажать её для отправки
/start menu; сам HTTP-переход не гарантирует автоматическую отправку команды.
Это не объявляется подтверждённым одношаговым mobile UI replay.

## Проверки

Профиль navigation/Smart Navigation/UIFlow/pilot/new menu handlers:152 PASS.
Целевая группа меню:4 PASS (три были в первом профиле, новый JS-тест добавлен
отдельно). Выполнены actual handler + UIFlow с транспортными mocks: текст и callback
отправляют новый screen300 вместо edit старого100, полный markup services/profile/
buy/c2:open, корзина сохранена. Deep-link handler обходит registration reset.
Node VM выполнил actual click handler в SDK и browser fallback: обе ветки передают
menu payload, ветка close-only отсутствует. node --check и git diff --check PASS.

Первый расширенный прогон:149 PASS/3 FAIL. Два failures — BOT_TOKEN отсутствовал
при import bot_main (повтор с явно фиктивным offline token PASS); третий — старое
ожидание вызова show_main_menu без нового force_send_new. Assertion обновлён на
требуемое новое поведение; повтор152 PASS. Оплата/LLM/KB не менялись.

## Runtime

После проверки отсутствия pending/processing AI и активных звонков штатно
перезапущены только CRM support и единственный pilot poller. API/DB/Qdrant/tunnel
не перезапускались, пользовательские сообщения для проверки не отправлялись.
CRM worker11232/launcher10620, poller15996/launcher23240. Source receipts77/77 оба;
health200/pilot/native_queue/delivery. Публичные HTML/JS200, версия20261129.2,
JS SHA совпал с диском и содержит menu link. [Evidence](menu_return_runtime.json).

Следующий шаг — owner replay «меню» → новый полный экран внизу; повтор из Mini App
после его переоткрытия (при появлении Start нажать). Visual LIVE ещё не заявлен
PASS. Commit/push нет; foundation IN PROGRESS, production NO-GO.
