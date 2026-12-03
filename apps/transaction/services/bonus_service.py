from datetime import timedelta

from django.core.cache import cache
from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone
from rest_framework.request import Request

from apps.notification.services.admin_telegram_service import AdminTelegramNotifier
from apps.shared.middleware.middleware import get_logger
from apps.shared.repositories.store_repo import StoreRepo
from apps.shared.utils.result_codes import ResultCodes
from apps.shared.utils.utils import error_response, success_response
from apps.transaction.models import BonusClaimStatus, BonusCode, UserSumma
from apps.transaction.repositories.bonus_repo import BonusRepo
from apps.transaction.repositories.challenge_repo import ChallengeRepo
from apps.user.models import User

logger = get_logger()


class BonusService:
    PENDING_BALANCE_CACHE_KEY = "user_{user_id}_pending_balance"
    TOTAL_EARNED_CACHE_KEY = "user_{user_id}_total_earned"
    CACHE_TIMEOUT = 3600  # 1 hour

    @staticmethod
    def _clear_user_balance_cache(user_id: int):
        from apps.transaction.services.leaderboard_service import LeaderboardService
        cache.delete(BonusService.PENDING_BALANCE_CACHE_KEY.format(user_id=user_id))
        cache.delete(BonusService.TOTAL_EARNED_CACHE_KEY.format(user_id=user_id))
        cache.delete(LeaderboardService.CACHE_KEY)



    @staticmethod
    def check_code(raw_code: str):
        raw_code = raw_code.strip().upper()
        if not raw_code:
            return error_response(ResultCodes.BONUS_CODE_INVALID)

        bonus_code = BonusRepo.get_by_code(raw_code)
        if not bonus_code:
            return error_response(ResultCodes.BONUS_CODE_NOT_FOUND)
        if bonus_code.is_used:
            return error_response(ResultCodes.BONUS_CODE_ALREADY_USED)
        if not bonus_code.bonus or not bonus_code.bonus.is_active:
            return error_response(ResultCodes.BONUS_CODE_NOT_FOUND)

        return success_response({'summa': bonus_code.bonus.summa,
                                 'product': bonus_code.bonus.product.name})

    @staticmethod
    def redeem_bonus(user: User, raw_code: str, store_id: int = None, images=None):
        raw_code = raw_code.strip().upper()

        required_count = 3

        images = images or []
        if len(images) < required_count:
            return error_response(ResultCodes.BONUS_CODE_IMAGE_REQUIRED)

        with transaction.atomic():
            bonus_code = BonusRepo.lock_by_code(raw_code)

            if not bonus_code:
                return error_response(ResultCodes.BONUS_CODE_NOT_FOUND)

            if bonus_code.is_used:
                return error_response(ResultCodes.BONUS_CODE_ALREADY_USED)

            bonus = bonus_code.bonus
            if not bonus or not bonus.is_active:
                return error_response(ResultCodes.BONUS_CODE_NOT_FOUND)

            store = None
            if store_id:
                store = StoreRepo.get_by_id(store_id)
                if not store:
                    return error_response(ResultCodes.STORE_NOT_FOUND)


            user_summa = BonusRepo.create_claim(user, bonus, bonus_code, store)

            if images:
                BonusRepo.bulk_create_images(user_summa, images)

            BonusRepo.mark_used(bonus_code)

            BonusService._clear_user_balance_cache(user.id)

            transaction.on_commit(
                lambda: BonusService._notify_bonus_code_registered(user, bonus_code, user_summa.summa, claim_id=user_summa.id)
            )

            return success_response({
                'balance': user.balance,
                'pending_balance': BonusService.get_user_pending_balance(user),
                'awarded': user_summa.summa
            })

    @staticmethod
    def redeem_bonus_external(user: User, raw_code: str):
        """Redeem a code on behalf of a channel with no photo/store step (the usta-source
        Telegram bot). Unlike `redeem_bonus`, the claim is auto-approved and `balance` is
        credited immediately — mirrors how migrated legacy usta-source redemptions are
        treated (see apps/shared/management/commands/migrate_from_usta.py)."""
        raw_code = raw_code.strip().upper()

        with transaction.atomic():
            bonus_code = BonusRepo.lock_by_code(raw_code)

            if not bonus_code:
                return error_response(ResultCodes.BONUS_CODE_NOT_FOUND)

            if bonus_code.is_used:
                return error_response(ResultCodes.BONUS_CODE_ALREADY_USED)

            bonus = bonus_code.bonus
            if not bonus or not bonus.is_active:
                return error_response(ResultCodes.BONUS_CODE_NOT_FOUND)

            user_summa = BonusRepo.create_claim(user, bonus, bonus_code, store=None)
            BonusRepo.mark_used(bonus_code)
            BonusRepo.approve(user_summa, admin_user=None, now=timezone.now())

            user.balance += user_summa.summa
            user.save(update_fields=['balance'])

            BonusService._clear_user_balance_cache(user.id)

            transaction.on_commit(
                lambda: BonusService._notify_bonus_code_registered(
                    user, bonus_code, user_summa.summa, notify_admin=False
                )
            )

            return success_response({
                'balance': user.balance,
                'awarded': user_summa.summa,
            })

    @staticmethod
    def _notify_bonus_code_registered(
        user: User,
        bonus_code: BonusCode,
        awarded_summa: int,
        claim_id: int = None,
        notify_admin: bool = True,
    ) -> None:
        from apps.notification.messages import NotificationMessages
        from apps.notification.services.notification_service import NotificationService

        msg = NotificationMessages.bonus_create_msg
        title, body = msg.render(user.lang, code=bonus_code.code, summa=awarded_summa)
        NotificationService.send_to_user(
            user=user,
            title=title,
            body=body,
            notification_type="BONUS",
            data={
                "type": msg.type.value,
                "code": bonus_code.code,
                "awarded": awarded_summa,
                "status": BonusClaimStatus.PENDING,
            },
        )
        if notify_admin:
            BonusService.notify_code_used(bonus_code, user, claim_id=claim_id)

    @staticmethod
    def approve_claim(claim_id: int, admin_user: User):
        from apps.notification.messages import NotificationMessages
        from apps.notification.services.notification_service import NotificationService
        from apps.transaction.services.challenge_service import ChallengeService

        with transaction.atomic():
            claim = BonusRepo.get_pending_claim(claim_id)
            if not claim:
                return error_response(ResultCodes.CLAIM_NOT_FOUND)

            user = claim.user
            BonusRepo.approve(claim, admin_user, timezone.now())

            user.balance += claim.summa
            user.save(update_fields=['balance'])

            ChallengeService.update_challenge_progress(user)

            BonusService._clear_user_balance_cache(user.id)

            title, body = NotificationMessages.bonus_approved_msg.render(user.lang, summa=claim.summa)
            NotificationService.send_to_user(
                user=user,
                title=title,
                body=body,
                notification_type="BONUS",
                data={
                    "type": NotificationMessages.bonus_approved_msg.type.value,
                    "claim_id": claim.id,
                    "awarded": claim.summa,
                    "status": BonusClaimStatus.APPROVED,
                },
            )

            return success_response({'status': 'approved'})

    @staticmethod
    def reject_claim(claim_id: int, admin_user: User, reason: str):
        from apps.notification.messages import NotificationMessages
        from apps.notification.services.notification_service import NotificationService

        with transaction.atomic():
            claim = BonusRepo.get_pending_claim(claim_id)
            if not claim:
                return error_response(ResultCodes.CLAIM_NOT_FOUND)

            user = claim.user
            BonusRepo.reject(claim, admin_user, reason, timezone.now())

            BonusService._clear_user_balance_cache(user.id)

            title, body = NotificationMessages.bonus_rejected_msg.render(user.lang, reason=reason or "")
            NotificationService.send_to_user(
                user=user,
                title=title,
                body=body,
                notification_type="BONUS",
                data={
                    "type": NotificationMessages.bonus_rejected_msg.type.value,
                    "claim_id": claim.id,
                    "reason": reason or "",
                    "status": BonusClaimStatus.REJECTED,
                },
            )

            return success_response({'status': 'rejected'})

    @staticmethod
    def get_user_pending_balance(user: User):
        cache_key = BonusService.PENDING_BALANCE_CACHE_KEY.format(user_id=user.id)
        cached_value = cache.get(cache_key)
        if cached_value is not None:
            return cached_value

        value = BonusRepo.sum_pending(user)
        cache.set(cache_key, value, BonusService.CACHE_TIMEOUT)
        return value

    @staticmethod
    def get_user_total_earned(user: User):
        cache_key = BonusService.TOTAL_EARNED_CACHE_KEY.format(user_id=user.id)
        cached_value = cache.get(cache_key)
        if cached_value is not None:
            return cached_value

        claims_total = BonusRepo.sum_approved(user)
        challenges_total = ChallengeRepo.sum_completed_reward(user)

        value = claims_total + challenges_total
        cache.set(cache_key, value, BonusService.CACHE_TIMEOUT)
        return value

    @staticmethod
    def get_summary(user: User):
        return success_response({
            'balance': user.balance,
            'pending_balance': BonusService.get_user_pending_balance(user),
            'total_earned': BonusService.get_user_total_earned(user),
        })

    @staticmethod
    def notify_code_used(code: BonusCode, user: User = None, claim_id: int = None):

        if not user and hasattr(code, "redemption") and code.redemption:
            user = code.redemption.user

        if not claim_id and hasattr(code, "redemption") and code.redemption:
            claim_id = code.redemption.id

        user_name = f"{user.first_name} {user.last_name}".strip() if user else "N/A"
        user_phone = user.username if user else "N/A"

        product_name = "N/A"
        if hasattr(code, "redemption") and code.redemption and code.redemption.product:
            product_name = code.redemption.product.name
        elif code.bonus and code.bonus.product:
            product_name = code.bonus.product.name

        summa = code.bonus.summa if code.bonus else 0

        msg = (
            f"🔑 Bonus code used:\n"
            f"• Code: {code.code}\n"
            f"• Product: {product_name}\n"
            f"• Bonus Summa: {summa}\n"
            f"• User: {user_name or 'N/A'}\n"
            f"• Phone: {user_phone}"
        )
        if claim_id:
            msg += f"\n• Claim ID: #{claim_id}"

        reply_markup = None
        if claim_id:
            reply_markup = {
                "inline_keyboard": [
                    [
                        {"text": "✅ Tasdiqlash", "callback_data": f"approve_bonus_{claim_id}"},
                        {"text": "❌ Bekor qilish", "callback_data": f"reject_bonus_{claim_id}"},
                    ]
                ]
            }

        # Collect user-uploaded bonus redemption images if available
        photos_to_send = []
        claim = None
        if claim_id:
            claim = UserSumma.objects.filter(id=claim_id).prefetch_related("images").first()
        elif hasattr(code, "redemption") and code.redemption:
            claim = code.redemption

        if claim:
            for idx, img_obj in enumerate(claim.images.all(), start=1):
                if img_obj.image:
                    img_caption = f"📷 Bonus #{claim.id} rasm {idx} ({code.code})"
                    photos_to_send.append((img_obj.image, img_caption))

        # Send all photos first sequentially, then send the message with buttons
        AdminTelegramNotifier.send_media_and_message(
            photos=photos_to_send,
            text=msg,
            reply_markup=reply_markup,
        )

    @staticmethod
    def get_user_bonuses(user: User, request: Request):
        status = request.query_params.get('status')
        search = request.query_params.get('search')
        from_datetime = request.query_params.get('from_datetime')
        to_datetime = request.query_params.get('to_datetime')
        store = request.query_params.get('store')

        claims = BonusRepo.get_claims_for_user(user)
        claims = claims.select_related('bonus__product', 'bonus')
        if status:
            claims = claims.filter(status=status)
        if search:
            claims = claims.filter(product__name__icontains=search)
        if from_datetime:
            claims = claims.filter(created_at__gte=from_datetime)
        if to_datetime:
            claims = claims.filter(created_at__lte=to_datetime)
        if store:
            claims = claims.filter(store_id=store)
        return claims

    @staticmethod
    def get_user_bonus_analytics(user: User, request: Request) -> dict:
        from_datetime = request.query_params.get('from_datetime')
        to_datetime = request.query_params.get('to_datetime')
        search = request.query_params.get('search')
        store = request.query_params.get('store')

        claims = BonusRepo.get_claims_for_user(user)

        if search:
            claims = claims.filter(product__name__icontains=search)
        if store:
            claims = claims.filter(store_id=store)

        if from_datetime or to_datetime:
            if from_datetime:
                claims = claims.filter(created_at__gte=from_datetime)
            if to_datetime:
                claims = claims.filter(created_at__lte=to_datetime)
        else:
            now = timezone.now()
            start_of_month = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            claims = claims.filter(created_at__gte=start_of_month)

        stats = claims.aggregate(
            total=Count('id'),
            pending=Count('id', filter=Q(status=BonusClaimStatus.PENDING)),
            approved=Count('id', filter=Q(status=BonusClaimStatus.APPROVED)),
            rejected=Count('id', filter=Q(status=BonusClaimStatus.REJECTED)),
        )

        total = stats['total'] or 0
        pending = stats['pending'] or 0
        approved = stats['approved'] or 0
        rejected = stats['rejected'] or 0

        def calc_pct(val: int, total_val: int) -> float:
            if not total_val:
                return 0.0
            return round((val / total_val) * 100, 2)

        return {
            'total_redeemed': total,
            'pending_count': pending,
            'pending_percentage': calc_pct(pending, total),
            'approved_count': approved,
            'approved_percentage': calc_pct(approved, total),
            'rejected_count': rejected,
            'rejected_percentage': calc_pct(rejected, total),
        }

    SIGNUP_BONUS_AMOUNT = 50_000

    @staticmethod
    def award_signup_bonus(user: User, amount: int = SIGNUP_BONUS_AMOUNT) -> None:
        from apps.notification.messages import NotificationMessages, NotificationType
        from apps.notification.services.notification_service import NotificationService

        user.balance += amount
        user.save(update_fields=['balance'])
        BonusService._clear_user_balance_cache(user.id)

        try:
            title, body = NotificationMessages.signup_bonus_msg.render(user.lang, summa=amount)
            NotificationService.send_to_user(
                user=user,
                title=title,
                body=body,
                notification_type="BONUS",
                data={
                    "type": NotificationType.SIGNUP_BONUS.value,
                    "summa": amount,
                },
            )
        except Exception:
            logger.error(f"Error in awarding sign up bonus for user: {user}")

    @staticmethod
    def process_expired_points(cutoff_date=None) -> dict:
        from apps.notification.messages import NotificationMessages, NotificationType
        from apps.notification.services.notification_service import NotificationService

        now = timezone.now()
        one_year_ago = cutoff_date or (now - timedelta(days=365))
        one_week_left = (now - timedelta(days=365 - 7)).date()

        expired_points = UserSumma.objects.filter(
            status=BonusClaimStatus.APPROVED,
            created_at__lte=one_year_ago,
            is_expired=False,
        ).select_related('user')

        expired_count = 0
        expired_summa = 0

        for point in expired_points:
            with transaction.atomic():
                user = point.user
                user.balance = max(0, user.balance - point.summa)
                user.save(update_fields=['balance'])
                point.is_expired = True
                point.save(update_fields=['is_expired'])
                BonusService._clear_user_balance_cache(user.id)

                expired_count += 1
                expired_summa += point.summa

                try:
                    title, body = NotificationMessages.points_expired_msg.render(
                        user.lang, summa=point.summa
                    )
                    NotificationService.send_to_user(
                        user=user,
                        title=title,
                        body=body,
                        notification_type="BONUS",
                        data={
                            "type": NotificationType.POINTS_EXPIRED.value,
                            "summa": point.summa,
                            "claim_id": point.id,
                        },
                    )
                except Exception as e:
                    logger.exception(
                        f"Failed to send points expired notification for user #{user.id} (claim #{point.id}): {e}"
                    )

        # Warn users whose points expire in 7 days
        points_soon_to_expire = UserSumma.objects.filter(
            status=BonusClaimStatus.APPROVED,
            created_at__date=one_week_left,
            is_expired=False,
        ).select_related('user')

        warned_count = 0
        for point in points_soon_to_expire:
            try:
                user = point.user
                title, body = NotificationMessages.points_expiring_warning_msg.render(
                    user.lang, summa=point.summa
                )
                NotificationService.send_to_user(
                    user=user,
                    title=title,
                    body=body,
                    notification_type="BONUS",
                    data={
                        "type": NotificationType.POINTS_EXPIRING_WARNING.value,
                        "summa": point.summa,
                        "claim_id": point.id,
                    },
                )
                warned_count += 1
            except Exception as e:
                logger.exception(
                    f"Failed to send points expiration warning for user #{user.id} (claim #{point.id}): {e}"
                )

        return {
            "expired_count": expired_count,
            "expired_summa": expired_summa,
            "warned_count": warned_count,
        }
