# Max AI Plugin Contract

Любой бот или продукт работает как адаптер: получает событие платформы, передаёт `client_id`, `user_id`, `message` в Max AI и возвращает ответ через официальный API платформы.

`POST /v1/chat/completions` с `Authorization: Bearer <client-key>` и JSON `{"client_id":"ai-blogger","user_id":"user-42","message":"Привет"}`.

Каждой интеграции выдаётся отдельный ключ и `client_id`. История разделяется по client_id + user_id. Каждая соцсеть требует собственного адаптера, разрешений и соблюдения лимитов API.
