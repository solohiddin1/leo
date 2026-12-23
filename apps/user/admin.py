from django.contrib import admin
from django.contrib.admin.utils import unquote
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, render
from django.urls import path, reverse
from django.utils.html import format_html
from modeltranslation.admin import TabbedTranslationAdmin

from apps.user.models import Device, Job, Otp, TelegramLoginToken, User


def _build_user_timeline(claims, orders, training_videos, challenges, notifications, devices, otps):
    timeline = []

    for claim in claims:
        store_name = f" at {claim.store.name}" if claim.store else ""
        timeline.append({
            "timestamp": claim.created_at,
            "type": "Bonus Claim",
            "badge": "success" if claim.status == "approved" else ("danger" if claim.status == "rejected" else "warning"),
            "summary": f"Code {claim.code.code} ({claim.summa} pts){store_name}",
            "status": claim.get_status_display(),
            "url": reverse("admin:transaction_usersumma_change", args=[claim.pk]),
        })

    for order in orders:
        store_name = f" ({order.store.name})" if order.store else ""
        timeline.append({
            "timestamp": order.created_at,
            "type": "Order",
            "badge": "primary",
            "summary": f"Order #{order.pk} — {order.total_price}{store_name}",
            "status": order.get_state_display(),
            "url": reverse("admin:order_order_change", args=[order.pk]),
        })

    for vid in training_videos:
        timeline.append({
            "timestamp": vid.created_at,
            "type": "Training Video",
            "badge": "info",
            "summary": f"{vid.name} (awarded: {vid.awarded_points if vid.points_awarded else 0})",
            "status": vid.get_status_display(),
            "url": reverse("admin:shared_trainingvideo_change", args=[vid.pk]),
        })

    for ch in challenges:
        timeline.append({
            "timestamp": ch.completed_at or ch.updated_at,
            "type": "Challenge",
            "badge": "success" if ch.is_completed else "secondary",
            "summary": f"{ch.challenge.title}: {ch.current_count}/{ch.challenge.target_count}",
            "status": "Completed" if ch.is_completed else "In Progress",
            "url": reverse("admin:transaction_challenge_change", args=[ch.challenge_id]),
        })

    for notif in notifications:
        timeline.append({
            "timestamp": notif.created_at,
            "type": f"Notification ({notif.notification_type})",
            "badge": "secondary",
            "summary": notif.title,
            "status": "Read" if notif.is_read else "Unread",
            "url": None,
        })

    for device in devices:
        timeline.append({
            "timestamp": device.created_at,
            "type": "Device",
            "badge": "dark",
            "summary": f"{device.name} ({device.device_type})",
            "status": "Active" if device.is_active else "Inactive",
            "url": None,
        })

    for otp in otps:
        timeline.append({
            "timestamp": otp.created_at,
            "type": "OTP",
            "badge": "light",
            "summary": f"OTP sent to {otp.phone_number}",
            "status": "Verified" if otp.is_verified else ("Used" if otp.is_used else "Pending"),
            "url": None,
        })

    timeline.sort(key=lambda item: item["timestamp"], reverse=True)
    return timeline


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = (
        "username",
        "first_name",
        "last_name",
        "balance",
        "region",
        "is_verified",
        "activity_link",
    )
    list_filter = ("is_verified", "lang", "region")
    list_select_related = ("region", "job")
    search_fields = ("username", "first_name", "last_name", "telegram_id", "telegram_username")
    exclude = ('password',)
    change_form_template = "admin/user/user/change_form.html"

    @admin.display(description="Activity")
    def activity_link(self, obj):
        url = reverse("admin:user_user_activity", args=[obj.pk])
        return format_html('<a class="button" href="{}">Activity</a>', url)

    def get_urls(self):
        custom_urls = [
            path(
                "<path:object_id>/activity/",
                self.admin_site.admin_view(self.user_activity_view),
                name="user_user_activity",
            ),
        ]
        return custom_urls + super().get_urls()

    def user_activity_view(self, request, object_id):
        if not self.has_view_permission(request):
            raise PermissionDenied

        from apps.notification.models import Notification
        from apps.order.models import CartItem, Order
        from apps.shared.models import TrainingVideo
        from apps.transaction.models import BonusClaimStatus, UserChallengeProgress, UserSumma

        user_obj = get_object_or_404(
            User.objects.select_related("region", "job"),
            pk=unquote(object_id),
        )

        claims = list(
            UserSumma.objects.filter(user=user_obj)
            .select_related("bonus", "code", "store", "product", "reviewed_by")
            .prefetch_related("images")
            .order_by("-created_at")
        )
        orders = list(
            Order.objects.filter(user=user_obj)
            .select_related("store")
            .prefetch_related("items__product", "problem_images")
            .order_by("-created_at")
        )
        cart_items = list(
            CartItem.objects.filter(cart__user=user_obj)
            .select_related("product")
            .order_by("-created_at")
        )
        challenges = list(
            UserChallengeProgress.objects.filter(user=user_obj)
            .select_related("challenge", "challenge__product")
            .order_by("-updated_at")
        )
        training_videos = list(
            TrainingVideo.objects.filter(user=user_obj).order_by("-created_at")
        )
        notifications_qs = Notification.objects.filter(user=user_obj).order_by("-created_at")
        notifications_total = notifications_qs.count()
        notifications = list(notifications_qs[:50])

        devices = list(Device.objects.filter(user=user_obj).order_by("-created_at"))
        otps_qs = Otp.objects.filter(user=user_obj).order_by("-created_at")
        otps_total = otps_qs.count()
        otps = list(otps_qs[:30])
        tg_tokens = list(
            TelegramLoginToken.objects.filter(user=user_obj).order_by("-created_at")[:20]
        )

        approved_claims = [c for c in claims if c.status == BonusClaimStatus.APPROVED]
        pending_claims = [c for c in claims if c.status == BonusClaimStatus.PENDING]
        rejected_claims = [c for c in claims if c.status == BonusClaimStatus.REJECTED]

        stats = {
            "claims_total": len(claims),
            "claims_approved": len(approved_claims),
            "claims_pending": len(pending_claims),
            "claims_rejected": len(rejected_claims),
            "approved_summa": sum(c.summa for c in approved_claims),
            "claim_images_total": sum(len(c.images.all()) for c in claims),
            "orders_total": len(orders),
            "orders_summa": sum(o.total_price for o in orders),
            "challenges_videos_total": len(challenges) + len(training_videos),
            "notifications_total": notifications_total,
            "otps_total": otps_total,
        }

        timeline = _build_user_timeline(
            claims=claims,
            orders=orders,
            training_videos=training_videos,
            challenges=challenges,
            notifications=notifications,
            devices=devices,
            otps=otps,
        )

        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "title": f"{user_obj.username} — Activity",
            "user_obj": user_obj,
            "claims": claims,
            "orders": orders,
            "cart_items": cart_items,
            "challenges": challenges,
            "training_videos": training_videos,
            "notifications": notifications,
            "devices": devices,
            "otps": otps,
            "tg_tokens": tg_tokens,
            "stats": stats,
            "timeline": timeline,
        }
        return render(request, "admin/user/user_activity.html", context)


@admin.register(Otp)
class OtpAdmin(admin.ModelAdmin):
    list_display = ("user", "code", "phone_number", "created_at", "expires_at")
    search_fields = ("user__username", "user__first_name", "user__last_name", "code",
                     "phone_number")


@admin.register(TelegramLoginToken)
class TelegramLoginTokenAdmin(admin.ModelAdmin):
    list_display = ("user", "token", "status", "created_at", "updated_at")
    search_fields = ("user__username", "token")


@admin.register(Job)
class JobAdmin(TabbedTranslationAdmin):
    list_display = ("id", "title")
    search_fields = ("title", "title_uz", "title_ru")


@admin.register(Device)
class DeviceAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "name", "device_type", "is_active", "created_at")
    list_filter = ("device_type", "is_active")
    search_fields = ("user__username", "name")
