import logging
from telegram import Update
from telegram.ext import Application,CommandHandler,MessageHandler,ContextTypes,filters
from . import config,store,engine

def is_owner(update: Update) -> bool:
    user = update.effective_user
    return bool(user and str(user.id) == config.OWNER_TELEGRAM_ID)

async def start(update:Update,context:ContextTypes.DEFAULT_TYPE):
    if update.message:
        await update.message.reply_text('Привет! Я Max AI. Напиши сообщение.')

async def reset(update:Update,context:ContextTypes.DEFAULT_TYPE):
    if update.message and update.effective_user:
        store.clear('telegram',str(update.effective_user.id))
        await update.message.reply_text('История очищена.')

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
        answer = await engine.reply('telegram',str(update.effective_user.id),update.message.text or '')
        await update.message.reply_text(answer[:4000])
    except Exception:
        logging.exception('AI error')
        await update.message.reply_text('Не удалось получить ответ. Проверьте подключение модели.')

def main():
    if not config.TELEGRAM_BOT_TOKEN:
        raise SystemExit('Set TELEGRAM_BOT_TOKEN in Railway Variables')
    store.init_db()
    app=Application.builder().token(config.TELEGRAM_BOT_TOKEN).build()
    app.add_handler(CommandHandler('start',start))
    app.add_handler(CommandHandler('reset',reset))
    app.add_handler(CommandHandler('admin',admin))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND,message))
    app.run_polling()

if __name__=='__main__':
    main()
