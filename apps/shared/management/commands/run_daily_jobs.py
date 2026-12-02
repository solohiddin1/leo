import datetime
import logging

import requests
from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.notification.services.notification_service import NotificationService
from apps.order.models import Order, OrderState
from apps.transaction.models import BonusClaimStatus, UserSumma
from apps.transaction.services.bonus_service import BonusService
from apps.user.models import User

logger = logging.getLogger(__name__)


def _send_telegram(chat_id: str, payload: dict) -> None:
    token = settings.TELEGRAM_BOT_TOKEN or settings.TELEGRAM_ADMIN_BOT_TOKEN
    if not token or not chat_id:
        return
    body = {"chat_id": chat_id, **payload}
    try:
        requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json=body,
            timeout=10,
        )
    except Exception as exc:
        logger.warning("Telegram sendMessage failed for %s: %s", chat_id, exc)


class Command(BaseCommand):
    help = (
        "Daily cron job for leo: "
        "1) 5-day order delivery confirmation survey, "
        "2) expire 365-day-old approved bonuses, "
        "3) remind users 7 days before bonuses expire."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Log what would happen without modifying balances or sending notifications.",
        )

    def handle(self, *args, **options):
        dry_run = options["dry_run"]
        self._send_order_surveys(dry_run=dry_run)
        self._expire_old_bonuses(dry_run=dry_run)
        self._remind_expiring_bonuses(dry_run=dry_run)
        self.stdout.write(self.style.SUCCESS("Daily jobs completed."))

    def _send_order_surveys(self, dry_run: bool = False):
        five_days_ago = timezone.now() - datetime.timedelta(days=5)
        orders = (
            Order.objects.filter(
                created_at__date=five_days_ago.date(),
                is_completed=False,
            )
            .exclude(state=OrderState.CANCELLED)
            .select_related("user", "store")
            .prefetch_related("items__product")
        )
        self.stdout.write(f"[survey] Found {orders.count()} orders from 5 days ago.")
        for order in orders:
            user = order.user
            lang = (user.lang or "uz").lower()
            store_name = order.store.name if order.store else "-"
            lines = ""
            for item in order.items.all():
                pname = (
                    (item.product.name_ru or item.product.name)
                    if lang == "ru"
                    else (item.product.name_uz or item.product.name)
                )
                if lang == "ru":
                    lines += f"Продукт: {pname}\nКоличество: {item.quantity}\nСтоимость: {item.price} Сум\n"
                else:
                    lines += f"Nomi: {pname}\nSoni: {item.quantity}\nNarxi: {item.price} so'm\n"

            if lang == "ru":
                text = (
                    f"Вы получили заказ <b>№{order.id}</b>?\n\n"
                    f"{lines}"
                    f"Магазин: {store_name}\n"
                    f"Итого: {order.total_price} Сум"
                )
                reply_markup = {
                    "inline_keyboard": [[
                        {"text": "Да✅", "callback_data": f"yes_{order.id}"},
                        {"text": "Нет❌", "callback_data": f"no_{order.id}"},
                    ]]
                }
                push_title = f"Заказ №{order.id}"
                push_body = "Вы получили свой заказ? Подтвердите в приложении."
            else:
                text = (
                    f"<b>{order.id}</b>-raqamli buyurtmani qabul qildingizmi?\n\n"
                    f"{lines}"
                    f"Do'kon: {store_name}\n"
                    f"Jami: {order.total_price} so'm"
                )
                reply_markup = {
                    "inline_keyboard": [[
                        {"text": "Ha✅", "callback_data": f"yes_{order.id}"},
                        {"text": "Yo'q❌", "callback_data": f"no_{order.id}"},
                    ]]
                }
                push_title = f"Buyurtma #{order.id}"
                push_body = "Buyurtmani qabul qildingizmi? Ilovada tasdiqlang."

            if dry_run:
                self.stdout.write(f"  [dry-run] Would notify user={user.id} for order=#{order.id}")
                continue

            if user.telegram_id:
                _send_telegram(
                    user.telegram_id,
                    {"text": text, "parse_mode": "HTML", "reply_markup": reply_markup},
                )
            try:
                NotificationService.send_to_user(
                    user=user,
                    title=push_title,
                    body=push_body,
                    notification_type="ORDER",
                    data={"order_id": str(order.id)},
                )
            except Exception as exc:
                logger.warning("Push notification failed for order #%s: %s", order.id, exc)

    def _expire_old_bonuses(self, dry_run: bool = False):
        one_year_ago = timezone.now() - datetime.timedelta(days=365)
        expired_points = UserSumma.objects.filter(
            created_at__lte=one_year_ago,
            is_expired=False,
            status=BonusClaimStatus.APPROVED,
        ).select_related("user")

        count = expired_points.count()
        self.stdout.write(f"[expire] Found {count} expired bonus claims (>365 days).")
        if dry_run:
            return

        for point in expired_points:
            with transaction.atomic():
                user = User.objects.select_for_update().filter(pk=point.user_id).first()
                if not user:
                    continue
                user.balance = max(0, user.balance - point.summa)
                user.save(update_fields=["balance"])
                point.is_expired = True
                point.save(update_fields=["is_expired"])
                BonusService._clear_user_balance_cache(user.id)

    def _remind_expiring_bonuses(self, dry_run: bool = False):
        one_week_left = timezone.now() - datetime.timedelta(days=365 - 7)
        soon_points = UserSumma.objects.filter(
            created_at__date=one_week_left.date(),
            is_expired=False,
            status=BonusClaimStatus.APPROVED,
        ).select_related("user")

        # Aggregate expiring amount per user so we send 1 reminder per user per day
        by_user: dict[int, tuple[User, int]] = {}
        for point in soon_points:
            if point.user_id not in by_user:
                by_user[point.user_id] = (point.user, point.summa)
            else:
                u, total = by_user[point.user_id]
                by_user[point.user_id] = (u, total + point.summa)

        self.stdout.write(f"[remind] Found {len(by_user)} users with bonuses expiring in 7 days.")
        for user, expiring_summa in by_user.values():
            lang = (user.lang or "uz").lower()
            if lang == "ru":
                tg_text = (
                    f"⏳ Напоминание: {expiring_summa} сум из ваших баллов истекают через 1 неделю. "
                    f"Используйте свои баллы, иначе они сгорят."
                )
                push_title = "Баллы скоро сгорят"
                push_body = f"Используйте {expiring_summa} сум в течение 7 дней, иначе они сгорят."
            else:
                tg_text = (
                    f"⏳ Eslatma: {expiring_summa} so'm bonus ballaringiz 1 haftadan keyin o'chib ketadi. "
                    f"Ballaringizdan foydalaning!"
                )
                push_title = "Bonus ballari muddati tugamoqda"
                push_body = f"{expiring_summa} so'm bonusingiz 7 kundan keyin o'chib ketadi. Foydalanib qoling!"

            if dry_run:
                self.stdout.write(
                    f"  [dry-run] Would remind user={user.id} about {expiring_summa} expiring"
                )
                continue

            if user.telegram_id:
                _send_telegram(user.telegram_id, {"text": tg_text})
            try:
                NotificationService.send_to_user(
                    user=user,
                    title=push_title,
                    body=push_body,
                    notification_type="BONUS",
                    data={"type": "bonus_expiring", "summa": str(expiring_summa)},
                )
            except Exception as exc:
                logger.warning("Expiring bonus push failed for user %s: %s", user.id, exc)
