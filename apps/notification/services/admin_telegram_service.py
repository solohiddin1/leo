import json as json_lib
from concurrent.futures import ThreadPoolExecutor

import requests
from django.conf import settings

from apps.shared.middleware.middleware import get_logger

logger = get_logger()
executor = ThreadPoolExecutor(max_workers=2)


class AdminTelegramNotifier:

    @classmethod
    def get_token(cls) -> str:
        return settings.TELEGRAM_ADMIN_BOT_TOKEN or settings.TELEGRAM_BOT_TOKEN or ""

    @classmethod
    def get_chat_ids(cls) -> list[str]:
        raw = getattr(settings, "TELEGRAM_ADMIN_CHAT_ID", None)
        if not raw:
            return []
        if isinstance(raw, (list, tuple, set)):
            return [str(cid).strip() for cid in raw if str(cid).strip()]
        return [cid.strip() for cid in str(raw).split(",") if cid.strip()]

    @staticmethod
    def _read_photo_bytes(photo_file) -> tuple[bytes | None, str]:
        filename = "photo.jpg"
        if hasattr(photo_file, "path"):
            with open(photo_file.path, "rb") as f:
                return f.read(), photo_file.name.split("/")[-1]
        if isinstance(photo_file, str):
            with open(photo_file, "rb") as f:
                return f.read(), photo_file.split("/")[-1]
        if hasattr(photo_file, "read"):
            photo_file.seek(0)
            if hasattr(photo_file, "name"):
                filename = photo_file.name
            return photo_file.read(), filename
        return None, filename

    @staticmethod
    def send_heavy_request(url: str, data: dict):
        try:
            requests.post(url, json=data, timeout=10)
        except Exception as exc:
            logger.warning(f"Background HTTP request failed: {exc}")

    @staticmethod
    def send_photo_request(url: str, data: dict, files: dict):
        try:
            requests.post(url, data=data, files=files, timeout=15)
        except Exception as exc:
            logger.warning(f"Background HTTP sendPhoto request failed: {exc}")

    @classmethod
    def send(cls, text: str, reply_markup: dict = None) -> None:
        token = cls.get_token()
        chat_ids = cls.get_chat_ids()
        if not token or not chat_ids:
            return
        url = f"https://api.telegram.org/bot{token}/sendMessage"
        for chat_id in chat_ids:
            try:
                payload = {
                    "chat_id": chat_id,
                    "text": text,
                    "parse_mode": "HTML",
                }
                if reply_markup is not None:
                    payload["reply_markup"] = reply_markup
                executor.submit(cls.send_heavy_request, url, data=payload)
                logger.info(f"Notified admin telegram chat {chat_id}: {text}")
            except Exception as exc:
                logger.warning(f"Failed to notify admin telegram chat {chat_id}: {exc}")

    @classmethod
    def send_photo(cls, photo_file, caption: str = "", reply_markup: dict = None) -> None:
        token = cls.get_token()
        chat_ids = cls.get_chat_ids()
        if not token or not chat_ids:
            return
        try:
            file_content, filename = cls._read_photo_bytes(photo_file)
            if not file_content:
                return
            url = f"https://api.telegram.org/bot{token}/sendPhoto"
            for chat_id in chat_ids:
                data = {
                    "chat_id": chat_id,
                    "caption": caption,
                    "parse_mode": "HTML",
                }
                if reply_markup is not None:
                    data["reply_markup"] = json_lib.dumps(reply_markup)
                files = {"photo": (filename, file_content, "image/jpeg")}
                executor.submit(cls.send_photo_request, url, data=data, files=files)
                logger.info(f"Sent photo to admin telegram chat {chat_id}: {caption}")
        except Exception as exc:
            logger.warning(f"Failed to send photo to admin telegram chat: {exc}")

    @classmethod
    def send_photo_sync(cls, photo_file, caption: str = "", reply_markup: dict = None, chat_id: str = None) -> None:
        token = cls.get_token()
        target_ids = [chat_id] if chat_id else cls.get_chat_ids()
        if not token or not target_ids:
            return
        try:
            file_content, filename = cls._read_photo_bytes(photo_file)
            if not file_content:
                return
            url = f"https://api.telegram.org/bot{token}/sendPhoto"
            for target_id in target_ids:
                data = {
                    "chat_id": target_id,
                    "caption": caption,
                    "parse_mode": "HTML",
                }
                if reply_markup is not None:
                    data["reply_markup"] = json_lib.dumps(reply_markup)
                files = {"photo": (filename, file_content, "image/jpeg")}
                cls.send_photo_request(url, data=data, files=files)
                logger.info(f"Sent photo synchronously to admin telegram chat {target_id}: {caption}")
        except Exception as exc:
            logger.warning(f"Failed to send photo synchronously to admin telegram chat: {exc}")

    @classmethod
    def send_sync(cls, text: str, reply_markup: dict = None, chat_id: str = None) -> None:
        token = cls.get_token()
        target_ids = [chat_id] if chat_id else cls.get_chat_ids()
        if not token or not target_ids:
            return
        url = f"https://api.telegram.org/bot{token}/sendMessage"
        for target_id in target_ids:
            try:
                payload = {
                    "chat_id": target_id,
                    "text": text,
                    "parse_mode": "HTML",
                }
                if reply_markup is not None:
                    payload["reply_markup"] = reply_markup
                cls.send_heavy_request(url, data=payload)
                logger.info(f"Notified admin telegram chat {target_id} synchronously: {text}")
            except Exception as exc:
                logger.warning(f"Failed to notify admin telegram chat {target_id} synchronously: {exc}")

    @classmethod
    def send_media_and_message(cls, photos: list, text: str, reply_markup: dict = None) -> None:
        """
        Sends photos first in sequential order, then sends the text message with reply_markup.
        Runs in a single background thread so Telegram receives items in exact order per chat.
        """
        chat_ids = cls.get_chat_ids()
        if not chat_ids:
            return

        def _task():
            for chat_id in chat_ids:
                for photo, caption in photos:
                    cls.send_photo_sync(photo, caption=caption, chat_id=chat_id)
                cls.send_sync(text, reply_markup=reply_markup, chat_id=chat_id)

        executor.submit(_task)

    @classmethod
    def answer_callback_query(cls, callback_query_id: str, text: str = None, show_alert: bool = False):
        token = cls.get_token()
        if not token or not callback_query_id:
            return
        try:
            url = f"https://api.telegram.org/bot{token}/answerCallbackQuery"
            payload = {"callback_query_id": callback_query_id}
            if text:
                payload["text"] = text
                payload["show_alert"] = show_alert
            executor.submit(cls.send_heavy_request, url, data=payload)
        except Exception as exc:
            logger.warning(f"Failed to answer callback query: {exc}")

    @classmethod
    def edit_message_text(cls, chat_id, message_id, text: str, reply_markup: dict = None):
        token = cls.get_token()
        if not token or not chat_id or not message_id:
            return
        try:
            url = f"https://api.telegram.org/bot{token}/editMessageText"
            payload = {
                "chat_id": chat_id,
                "message_id": message_id,
                "text": text,
                "parse_mode": "HTML",
            }
            if reply_markup is not None:
                payload["reply_markup"] = reply_markup
            executor.submit(cls.send_heavy_request, url, data=payload)
        except Exception as exc:
            logger.warning(f"Failed to edit message text: {exc}")

    @classmethod
    def edit_message_caption(cls, chat_id, message_id, caption: str, reply_markup: dict = None):
        token = cls.get_token()
        if not token or not chat_id or not message_id:
            return
        try:
            url = f"https://api.telegram.org/bot{token}/editMessageCaption"
            payload = {
                "chat_id": chat_id,
                "message_id": message_id,
                "caption": caption,
                "parse_mode": "HTML",
            }
            if reply_markup is not None:
                payload["reply_markup"] = reply_markup
            executor.submit(cls.send_heavy_request, url, data=payload)
        except Exception as exc:
            logger.warning(f"Failed to edit message caption: {exc}")

    @classmethod
    def edit_message_reply_markup(cls, chat_id, message_id, reply_markup: dict = None):
        token = cls.get_token()
        if not token or not chat_id or not message_id:
            return
        try:
            url = f"https://api.telegram.org/bot{token}/editMessageReplyMarkup"
            payload = {
                "chat_id": chat_id,
                "message_id": message_id,
            }
            if reply_markup is not None:
                payload["reply_markup"] = reply_markup
            executor.submit(cls.send_heavy_request, url, data=payload)
        except Exception as exc:
            logger.warning(f"Failed to edit message reply markup: {exc}")
