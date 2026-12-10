import logging
from telegram import Update
from telegram.ext import Application,CommandHandler,MessageHandler,ContextTypes,filters
from . import config,store,engine
async def start(update:Update,context:ContextTypes.DEFAULT_TYPE): await update.message.reply_text('Привет! Я Max AI. Напиши сообщение.')
async def reset(update:Update,context:ContextTypes.DEFAULT_TYPE): store.clear('telegram',str(update.effective_user.id)); await update.message.reply_text('История очищена.')
async def message(update:Update,context:ContextTypes.DEFAULT_TYPE):
 try: await update.message.reply_text((await engine.reply('telegram',str(update.effective_user.id),update.message.text or ''))[:4000])
 except Exception: logging.exception('AI error'); await update.message.reply_text('Не удалось получить ответ. Проверьте подключение модели.')
def main():
 if not config.TELEGRAM_BOT_TOKEN: raise SystemExit('Set TELEGRAM_BOT_TOKEN')
 store.init_db(); app=Application.builder().token(config.TELEGRAM_BOT_TOKEN).build()
 app.add_handler(CommandHandler('start',start)); app.add_handler(CommandHandler('reset',reset)); app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND,message)); app.run_polling()
if __name__=='__main__': main()
