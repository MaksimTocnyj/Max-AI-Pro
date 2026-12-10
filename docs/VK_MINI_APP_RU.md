# Max AI во ВКонтакте

## Что создано
- Клиент VK Mini App на React + Vite, инициализирует VK Bridge событием VKWebAppInit.
- Backend endpoint POST /v1/vk/chat.
- Backend проверяет HMAC-SHA256 подпись launch-параметров VK, сверяет vk_app_id и срок действия vk_ts.
- Идентификатор vk_user_id хранится/передаётся как строка, не Int32.
- API-ключ Max AI не попадает в браузер.

## Настройка
1. Создайте приложение типа «Мини-приложение» в кабинете VK Developers.
2. Скопируйте ID приложения и защищённый ключ приложения.
3. В Railway → max-ai-api → Variables добавьте:
   - VK_APP_ID = ID приложения
   - VK_APP_SECRET = защищённый ключ (секрет не публиковать)
   - VK_LAUNCH_TTL_SECONDS = 900
4. Соберите frontend из каталога vk-mini-app:
   - npm install
   - VITE_MAX_AI_API_URL=https://max-ai-api-production.up.railway.app npm run build
5. Разместите содержимое dist на HTTPS-хостинге (VK Mini Apps Hosting или другом статическом хостинге).
6. Укажите production URL в настройках VK Mini App. Для разработки задайте отдельный URL.
7. Проверяйте запуск из интерфейса VK, а не только открытием локального URL.

## Безопасность
Не помещайте VK_APP_SECRET или MAX_API_KEYS в Vite env, HTML, JS, Git или публичный репозиторий. Backend принимает только launch-параметры с корректной подписью и свежим timestamp. Не добавляйте VK access token без отдельной необходимости и согласия пользователя.

## Важно
Пока владелец не зарегистрирует приложение и не добавит VK_APP_ID/VK_APP_SECRET, endpoint вернёт 503. Публикация требует подтверждения владельца в VK и размещения frontend.
