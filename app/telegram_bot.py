import logging
import httpx
from telegram import Update
from telegram.ext import Application,CommandHandler,MessageHandler,ContextTypes,filters
from . import config

def headers():
    if not config.MAX_API_KEYS:
        raise RuntimeError('Set shared MAX_API_KEYS in Railway Variables')
    return {'Authorization': f'Bearer {config.MAX_API_KEYS[0]}'}

def is_owner(update: Update) -> bool:
    user = update.effective_user
    return bool(user and str(user.id) == config.OWNER_TELEGRAM_ID)

async def start(update:Update,context:ContextTypes.DEFAULT_TYPE):
    if update.message:
        await update.message.reply_text('Привет! Я Max AI. Напиши сообщение.')

async def reset(update:Update,context:ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.effective_user:
        return
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            response=await client.post(
                f'{config.API_BASE_URL}/v1/sessions/reset',
                params={'client_id':'telegram','user_id':str(update.effective_user.id)},
                headers=headers()
            )
            response.raise_for_status()
        await update.message.reply_text('История очищена.')
    except Exception:
        logging.exception('Reset error')
        await update.message.reply_text('Не удалось очистить историю. Проверьте подключение Max AI API.')

async def admin(update:Update,context:ContextTypes.DEFAULT_TYPE):
    if not update.message:
        return
    if not is_owner(update):
        await update.message.reply_text('Команда доступна только владельцу.')
        return
    await update.message.reply_text(
        'Панель владельца Max AI\\n'
        f'Telegram ID: {config.OWNER_TELEGRAM_ID}\\n'
        'Статус: бот запущен.\\n'
        'Команды: /start, /reset, /admin'
    )

async def message(update:Update,context:ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.effective_user:
        return
    try:
        async with httpx.AsyncClient(timeout=120) as client:
            response=await client.post(
                f'{config.API_BASE_URL}/v1/chat/completions',
                json={'client_id':'telegram','user_id':str(update.effective_user.id),'message':update.message.text or ''},
                headers=headers()
            )
            response.raise_for_status()
            answer=response.json()['choices'][0]['message']['content']
        await update.message.reply_text(answer[:4000])
    except Exception:
        logging.exception('AI API error')
        await update.message.reply_text('Не удалось получить ответ. Проверьте Max AI API и подключение модели.')

def main():
    if not config.TELEGRAM_BOT_TOKEN:
        raise SystemExit('Set TELEGRAM_BOT_TOKEN in Railway Variables')
    app=Application.builder().token(config.TELEGRAM_BOT_TOKEN).build()
    app.add_handler(CommandHandler('start',start))
    app.add_handler(CommandHandler('reset',reset))
    app.add_handler(CommandHandler('admin',admin))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND,message))
    app.run_polling()

if __name__=='__main__':
    main()
