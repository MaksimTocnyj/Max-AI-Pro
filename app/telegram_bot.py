import logging
import httpx
from telegram import Update, InputFile, KeyboardButton, ReplyKeyboardMarkup, WebAppInfo, MenuButtonWebApp, InlineKeyboardMarkup, InlineKeyboardButton
from telegram.ext import Application,CommandHandler,MessageHandler,ContextTypes,filters
from . import config, store, media

def headers():
    if not config.MAX_API_KEYS: raise RuntimeError('Set shared MAX_API_KEYS in Railway Variables')
    return {'Authorization': f'Bearer {config.MAX_API_KEYS[0]}'}

def is_owner(update: Update) -> bool:
    user=update.effective_user
    return bool(user and str(user.id)==config.OWNER_TELEGRAM_ID)

def uid(update): return str(update.effective_user.id)


def main_keyboard():
    rows = []
    if config.TELEGRAM_WEBAPP_URL:
        rows.append([KeyboardButton("🚀 Открыть Max AI", web_app=WebAppInfo(url=config.TELEGRAM_WEBAPP_URL))])
    rows.extend([[KeyboardButton("🧹 Сбросить диалог"), KeyboardButton("🧠 Кабинет владельца")],
                 [KeyboardButton("❔ Помощь"), KeyboardButton("🎨 Создать изображение")]])
    return ReplyKeyboardMarkup(rows, resize_keyboard=True, is_persistent=True)


async def post_init(application):
    if config.TELEGRAM_WEBAPP_URL:
        try:
            await application.bot.set_chat_menu_button(
                menu_button=MenuButtonWebApp(text="Max AI", web_app=WebAppInfo(url=config.TELEGRAM_WEBAPP_URL))
            )
        except Exception:
            logging.exception("Could not configure Telegram Web App menu button")


async def keyboard_reset(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await reset(update, context)


async def keyboard_admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await admin(update, context)


async def keyboard_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await help_command(update, context)


async def keyboard_image(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Отправь команду /image и описание изображения.")


async def start(update:Update,context:ContextTypes.DEFAULT_TYPE):
    if update.message:
        await update.message.reply_text('Привет! Я Max AI — самостоятельный ИИ-помощник. Открой веб-приложение кнопкой ниже или пиши прямо в чат. Также можно отправить голос или фото.', reply_markup=main_keyboard())

async def help_command(update:Update,context:ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text('Я отвечаю на вопросы, учитываю контекст диалога и подключённую базу знаний.\n\n🚀 Открыть Max AI — полноценный веб-интерфейс.\n🧹 Сбросить диалог — очистить историю.\n/voice_consent — разрешить создание профиля собственного голоса.\n/voice_off — выключить голосовой профиль.\n/adult — настройки взрослого стиля.\n/image описание — создать изображение.\n/say текст — озвучить текст.', reply_markup=main_keyboard())

async def reset(update:Update,context:ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.effective_user: return
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            r=await client.post(f'{config.API_BASE_URL}/v1/sessions/reset',params={'client_id':'max-app' if store.get_setting('telegram',uid(update),'account_id') else 'telegram','user_id':store.get_setting('telegram',uid(update),'account_id') or uid(update)},headers=headers())
            r.raise_for_status()
        await update.message.reply_text('История очищена.')
    except Exception:
        logging.exception('Reset error')
        await update.message.reply_text('Не удалось очистить историю.')

async def voice_consent(update:Update,context:ContextTypes.DEFAULT_TYPE):
    store.set_setting('telegram',uid(update),'voice_consent','true')
    await update.message.reply_text('Подтверждено: это ваш голос или у вас есть разрешение владельца. Отправьте образец голосовым или аудиофайлом. Не клонируйте чужой голос без разрешения.')

async def voice_off(update:Update,context:ContextTypes.DEFAULT_TYPE):
    store.set_setting('telegram',uid(update),'voice_consent','false')
    store.set_setting('telegram',uid(update),'voice_id','')
    await update.message.reply_text('Клонирование выключено, ID голосового профиля очищен.')

async def adult(update:Update,context:ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text('Режим 18+ допускает крепкую лексику и взрослую тематику в рамках закона и правил безопасности. Для включения подтвердите совершеннолетие командой /adult_accept. Запрещены сексуальный контент с несовершеннолетними и интимные изображения без согласия.')

async def adult_accept(update:Update,context:ContextTypes.DEFAULT_TYPE):
    store.set_setting('telegram',uid(update),'adult_mode','true')
    await update.message.reply_text('Взрослый стиль общения включён. Это не отключает правила безопасности. Выключить: /adult_off.')

async def adult_off(update:Update,context:ContextTypes.DEFAULT_TYPE):
    store.set_setting('telegram',uid(update),'adult_mode','false')
    await update.message.reply_text('Обычный режим включён.')

async def image_command(update:Update,context:ContextTypes.DEFAULT_TYPE):
    prompt=' '.join(context.args).strip()
    if not prompt:
        await update.message.reply_text('Пример: /image футуристический город на закате')
        return
    try:
        data=await media.generate_image(prompt)
        await update.message.reply_photo(photo=InputFile(data,filename='max-ai.png'))
    except media.MediaUnavailable as exc: await update.message.reply_text(str(exc))
    except Exception:
        logging.exception('Image generation error')
        await update.message.reply_text('Не удалось создать изображение. Проверьте медиа-движок.')

async def audio_message(update:Update,context:ContextTypes.DEFAULT_TYPE):
    msg=update.message
    try:
        audio=msg.voice or msg.audio
        tg_file=await context.bot.get_file(audio.file_id)
        payload=bytes(await tg_file.download_as_bytearray())
        if store.get_setting('telegram',uid(update),'voice_consent')=='true':
            voice_id=await media.clone_voice(payload,True,'voice.ogg')
            store.set_setting('telegram',uid(update),'voice_id',voice_id)
            await msg.reply_text('Голосовой профиль создан. Команда /say ТЕКСТ озвучит текст этим голосом.')
        else:
            text=await media.transcribe(payload,'voice.ogg')
            await msg.reply_text('Распознано: '+text[:3500])
    except media.MediaUnavailable as exc: await msg.reply_text(str(exc))
    except Exception:
        logging.exception('Audio processing error')
        await msg.reply_text('Не удалось обработать аудио. Проверьте медиа-движок.')

async def say(update:Update,context:ContextTypes.DEFAULT_TYPE):
    text=' '.join(context.args).strip()
    voice_id=store.get_setting('telegram',uid(update),'voice_id')
    if not text:
        await update.message.reply_text('Использование: /say текст для озвучки')
        return
    if not voice_id:
        await update.message.reply_text('Сначала выполните /voice_consent и отправьте образец своего голоса.')
        return
    try:
        data=await media.speech(text,voice_id)
        await update.message.reply_voice(voice=InputFile(data,filename='max-ai.ogg'))
    except media.MediaUnavailable as exc: await update.message.reply_text(str(exc))
    except Exception:
        logging.exception('Speech generation error')
        await update.message.reply_text('Не удалось синтезировать голос.')

async def photo_message(update:Update,context:ContextTypes.DEFAULT_TYPE):
    msg=update.message
    prompt=(msg.caption or '').strip()
    if not prompt:
        await msg.reply_text('Добавьте к фото подпись с описанием правки.')
        return
    try:
        photo=msg.photo[-1]
        tg_file=await context.bot.get_file(photo.file_id)
        payload=bytes(await tg_file.download_as_bytearray())
        result=await media.edit_image(payload,prompt,'photo.jpg')
        await msg.reply_photo(photo=InputFile(result,filename='edited.png'))
    except media.MediaUnavailable as exc: await msg.reply_text(str(exc))
    except Exception:
        logging.exception('Image edit error')
        await msg.reply_text('Не удалось изменить фото. Проверьте медиа-движок.')

async def message(update:Update,context:ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.effective_user: return
    text=update.message.text or ''
    if not text.strip(): return
    if store.get_setting('telegram',uid(update),'adult_mode')=='true':
        text='[Свободный стиль общения: допустимы грубая лексика и взрослая тематика в рамках закона и правил безопасности.]\n'+text
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(330, connect=15)) as client:
            r=await client.post(f'{config.API_BASE_URL}/v1/chat/completions',json={'client_id':'max-app' if store.get_setting('telegram',uid(update),'account_id') else 'telegram','user_id':store.get_setting('telegram',uid(update),'account_id') or uid(update),'message':text},headers=headers())
            r.raise_for_status()
            answer=r.json()['choices'][0]['message']['content']
        await update.message.reply_text(answer[:4000])
    except httpx.HTTPStatusError as exc:
        logging.exception('AI API returned HTTP %s', exc.response.status_code)
        await update.message.reply_text(f'Max AI API вернул ошибку {exc.response.status_code}. Проверьте состояние модели и API.')
    except Exception:
        logging.exception('AI API connection or generation error')
        await update.message.reply_text('Модель не успела ответить или API временно недоступен. Попробуйте ещё раз через минуту.')

async def admin(update:Update,context:ContextTypes.DEFAULT_TYPE):
    if not update.message: return
    if not is_owner(update):
        await update.message.reply_text('Команда доступна только владельцу.')
        return
    keyboard = InlineKeyboardMarkup([[InlineKeyboardButton('Открыть профиль VK', url=config.OWNER_VK_PROFILE_URL)]])
    await update.message.reply_text(
        'Панель владельца Max AI\\nПубличный профиль: '+config.OWNER_VK_PROFILE_URL+'\\nПолный кабинет и циклы улучшения — кнопка «🚀 Открыть Max AI».',
        reply_markup=keyboard
    )

def main():
    store.init_db()
    if not config.TELEGRAM_BOT_TOKEN: raise SystemExit('Set TELEGRAM_BOT_TOKEN in Railway Variables')
    app=Application.builder().token(config.TELEGRAM_BOT_TOKEN).post_init(post_init).build()
    for name,handler in [('start',start),('help',help_command),('reset',reset),('admin',admin),('voice_consent',voice_consent),('voice_off',voice_off),('adult',adult),('adult_accept',adult_accept),('adult_off',adult_off),('image',image_command),('say',say)]:
        app.add_handler(CommandHandler(name,handler))
    app.add_handler(MessageHandler(filters.Regex("^🧹 Сбросить диалог$"),keyboard_reset))
    app.add_handler(MessageHandler(filters.Regex("^🧠 Кабинет владельца$"),keyboard_admin))
    app.add_handler(MessageHandler(filters.Regex("^❔ Помощь$"),keyboard_help))
    app.add_handler(MessageHandler(filters.Regex("^🎨 Создать изображение$"),keyboard_image))
    app.add_handler(MessageHandler(filters.VOICE | filters.AUDIO,audio_message))
    app.add_handler(MessageHandler(filters.PHOTO,photo_message))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND,message))
    app.run_polling()
