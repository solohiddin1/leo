from datetime import timedelta

from zoneinfo import ZoneInfo

import requests
from django.conf import settings
from django.db import transaction
from django.utils import timezone as dj_timezone
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView


@extend_schema(exclude=True)
class BotBaseAPIView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = []

from apps.integrations.services import resolve_telegram_user
from apps.notification.services.admin_telegram_service import AdminTelegramNotifier
from apps.order.models import CartItem, Order, OrderItem
from apps.order.repositories.cart_repo import CartRepo
from apps.order.repositories.order_repo import OrderRepo
from apps.product.models import Category, Product, SubCategory
from apps.shared.models import AppInfo, Region, Store
from apps.transaction.services.bonus_service import BonusService
from apps.user.models import User


def _lang_from_kwargs(kwargs, request=None) -> str:
    lang = (kwargs.get("lang") or "").lower()
    if lang in ("uz", "ru"):
        return lang
    if request:
        header_lang = (request.headers.get("Accept-Language") or "").lower()
        if header_lang.startswith("ru"):
            return "ru"
    return "uz"


def _localized(obj, field: str, lang: str) -> str:
    val = getattr(obj, f"{field}_{lang}", None)
    if val:
        return val
    return getattr(obj, field, "") or ""


def _media_url(request, image_field, compressed_field=None) -> str:
    field = compressed_field if compressed_field else image_field
    if not field:
        return ""
    try:
        return request.build_absolute_uri(field.url)
    except Exception:
        return ""


def _extract_error_messages(err_response) -> tuple[str, str]:
    data = getattr(err_response, "data", None) or {}
    err = data.get("error") if isinstance(data.get("error"), dict) else data
    msg = err.get("message") if isinstance(err, dict) else {}
    if isinstance(msg, dict):
        return (
            msg.get("uz") or "Bunday code mavjud emas!",
            msg.get("ru") or "Такого кода не существует!",
        )
    return "Bunday code mavjud emas!", "Такого кода не существует!"


# ---------------------------------------------------------------------------
# User / Bot endpoints
# ---------------------------------------------------------------------------


class BotSendSmsView(BotBaseAPIView):

    def post(self, request, *args, **kwargs):
        return Response({"success": True})


class BotVerifyPhoneView(BotBaseAPIView):

    def post(self, request, *args, **kwargs):
        code = str(request.data.get("code") or "").strip()
        if not code:
            return Response({"success": False}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"success": True})


class BotUserCheckView(BotBaseAPIView):

    def get(self, request, chat_id, *args, **kwargs):
        exists = User.objects.filter(telegram_id=str(chat_id)).exists()
        if not exists:
            return Response(
                {"success": False, "message": "User not found!"},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response({"success": True, "message": "User found!"})


class BotUserView(BotBaseAPIView):

    def get(self, request, chat_id, *args, **kwargs):
        lang = _lang_from_kwargs(kwargs, request)
        user = User.objects.select_related("region").filter(telegram_id=str(chat_id)).first()
        if not user:
            return Response(
                {"success": False, "message": "User not found!"},
                status=status.HTTP_404_NOT_FOUND,
            )
        region_name = _localized(user.region, "name", lang) if user.region else ""
        return Response(
            {
                "name": user.first_name or user.username,
                "chat_id": str(chat_id),
                "phone": user.username,
                "region": region_name,
                "lang": user.lang or "uz",
                "summa": user.balance,
            }
        )

    def post(self, request, chat_id, *args, **kwargs):
        data = request.data
        region_val = data.get("region")
        region_id = int(region_val) if region_val and str(region_val).isdigit() else None
        user = resolve_telegram_user(
            telegram_chat_id=chat_id,
            phone=data.get("phone", ""),
            first_name=data.get("name", ""),
            lang=data.get("lang", "uz"),
            region_id=region_id,
        )
        return Response(
            {
                "name": user.first_name or user.username,
                "chat_id": str(chat_id),
                "phone": user.username,
                "region": user.region_id,
                "lang": user.lang,
                "summa": user.balance,
            }
        )

    def patch(self, request, chat_id, *args, **kwargs):
        user = User.objects.filter(telegram_id=str(chat_id)).first()
        if not user:
            return Response(
                {"success": False, "message": "User not found!"},
                status=status.HTTP_404_NOT_FOUND,
            )
        new_lang = request.data.get("lang")
        if new_lang in ("uz", "ru"):
            user.lang = new_lang
            user.save(update_fields=["lang"])
        return Response(
            {
                "name": user.first_name or user.username,
                "chat_id": str(chat_id),
                "phone": user.username,
                "region": user.region_id,
                "lang": user.lang,
                "summa": user.balance,
            }
        )


class BotRegionListView(BotBaseAPIView):

    def get(self, request, *args, **kwargs):
        regions = Region.objects.all().order_by("ordering", "id")
        return Response(
            [
                {
                    "id": r.id,
                    "name_uz": r.name_uz,
                    "name_ru": r.name_ru or r.name_uz,
                }
                for r in regions
            ]
        )


class BotInfoView(BotBaseAPIView):

    def get(self, request, *args, **kwargs):
        info = AppInfo.objects.first()
        if not info:
            return Response({"link": "", "phones": []})
        phones = info.call_center_phones if isinstance(info.call_center_phones, list) else []
        return Response(
            {
                "link": info.telegram_support_username or "",
                "phones": [{"phone": p} for p in phones],
            }
        )


class BotStoreListView(BotBaseAPIView):

    def get(self, request, chat_id, *args, **kwargs):
        user = User.objects.filter(telegram_id=str(chat_id)).first()
        if user and user.region_id:
            stores = Store.objects.filter(region_id=user.region_id)
        else:
            stores = Store.objects.all()
        return Response(
            [
                {
                    "id": s.id,
                    "name": s.name,
                    "longitude": float(s.long) if s.long is not None else None,
                    "latitude": float(s.lat) if s.lat is not None else None,
                }
                for s in stores
            ]
        )


class BotBonusView(BotBaseAPIView):

    def get(self, request, code, *args, **kwargs):
        resp = BonusService.check_code(code)
        if resp.status_code == 200:
            return Response({"success": True})
        msg_uz, msg_ru = _extract_error_messages(resp)
        return Response(
            {"success": False, "message_uz": msg_uz, "message_ru": msg_ru},
            status=status.HTTP_404_NOT_FOUND,
        )

    def post(self, request, code, *args, **kwargs):
        chat_id = request.data.get("chat_id") or request.data.get("telegram_chat_id")
        if not chat_id:
            return Response(
                {
                    "success": False,
                    "message_uz": "Foydalanuvchi topilmadi",
                    "message_ru": "Пользователь не найден",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        user = resolve_telegram_user(telegram_chat_id=chat_id)
        resp = BonusService.redeem_bonus_external(user, code)
        if resp.status_code == 200:
            payload = resp.data.get("data") if isinstance(resp.data.get("data"), dict) else resp.data
            awarded = payload.get("awarded", 0)
            return Response(
                {
                    "success": True,
                    "message_uz": (
                        f"Hisobingizga {awarded} so'm qo'shildi!\n"
                        f"Bu so'm 1 yil davomida amal qiladi\n"
                        f"Agar so'mdan foydalanmasangiz 1 yildan so'ng o'chib ketadi!"
                    ),
                    "message_ru": (
                        f"{awarded} сум добавлены к вашему счету!\n"
                        f" этот сум действителен в течение 1 года\n"
                        f"если вы не используете сум, он исчезнет через 1 год!"
                    ),
                }
            )
        msg_uz, msg_ru = _extract_error_messages(resp)
        return Response(
            {"success": False, "message_uz": msg_uz, "message_ru": msg_ru},
            status=status.HTTP_404_NOT_FOUND,
        )


# ---------------------------------------------------------------------------
# Product / Cart / Order endpoints (Telegram WebApp front)
# ---------------------------------------------------------------------------


class BotCategoryListView(BotBaseAPIView):

    def get(self, request, *args, **kwargs):
        lang = _lang_from_kwargs(kwargs, request)
        categories = Category.objects.prefetch_related("subcategories").order_by("order", "id")
        all_subs = list(SubCategory.objects.all())
        children_by_parent = {}
        for sub in all_subs:
            if sub.parent_id:
                children_by_parent.setdefault(sub.parent_id, []).append(sub)

        result = []
        for cat in categories:
            top_subs = [s for s in cat.subcategories.all() if s.parent_id is None]
            result.append(
                {
                    "id": cat.id,
                    "name": _localized(cat, "name", lang),
                    "icon": _media_url(request, cat.image, cat.image_compressed),
                    "sub_categories": [
                        {
                            "id": sub.id,
                            "name": _localized(sub, "name", lang),
                            "icon": _media_url(request, sub.image, sub.image_compressed),
                            "parent": sub.parent_id,
                            "children": [
                                {"id": ch.id, "name": _localized(ch, "name", lang)}
                                for ch in children_by_parent.get(sub.id, [])
                            ],
                        }
                        for sub in top_subs
                    ],
                }
            )
        return Response(result)


class BotProductListView(BotBaseAPIView):

    def get(self, request, subcategory_id, chat_id, *args, **kwargs):
        lang = _lang_from_kwargs(kwargs, request)
        user = User.objects.filter(telegram_id=str(chat_id)).first()
        cart_product_ids = set()
        if user:
            cart = CartRepo.get_or_create_cart(user)
            cart_product_ids = set(
                CartItem.objects.filter(cart=cart).values_list("product_id", flat=True)
            )

        products = (
            Product.objects.filter(category_id=subcategory_id, is_active=True)
            .prefetch_related("images", "bonuses")
            .order_by("ordering", "id")
        )
        data = []
        for p in products:
            first_bonus = p.bonuses.first()
            data.append(
                {
                    "id": p.id,
                    "name": _localized(p, "name", lang),
                    "bonus": first_bonus.summa if first_bonus else 0,
                    "price": p.price,
                    "description": _localized(p, "description", lang),
                    "images": [
                        {
                            "id": img.id,
                            "image": _media_url(request, img.image, img.image_compressed),
                        }
                        for img in p.images.all()
                    ],
                    "has_in_cart": p.id in cart_product_ids,
                }
            )
        return Response(data)


class BotProductDetailView(BotBaseAPIView):

    def get(self, request, pk, chat_id, *args, **kwargs):
        lang = _lang_from_kwargs(kwargs, request)
        product = Product.objects.prefetch_related("images", "bonuses").filter(pk=pk).first()
        if not product:
            return Response({"error": "Not found"}, status=status.HTTP_404_NOT_FOUND)
        user = User.objects.filter(telegram_id=str(chat_id)).first()
        in_cart = False
        if user:
            cart = CartRepo.get_or_create_cart(user)
            in_cart = CartItem.objects.filter(cart=cart, product_id=product.id).exists()
        first_bonus = product.bonuses.first()
        return Response(
            {
                "id": product.id,
                "name": _localized(product, "name", lang),
                "bonus": first_bonus.summa if first_bonus else 0,
                "price": product.price,
                "description": _localized(product, "description", lang),
                "images": [
                    {
                        "id": img.id,
                        "image": _media_url(request, img.image, img.image_compressed),
                    }
                    for img in product.images.all()
                ],
                "has_in_cart": in_cart,
            }
        )


class BotCartListView(BotBaseAPIView):

    def get(self, request, chat_id, *args, **kwargs):
        lang = _lang_from_kwargs(kwargs, request)
        user = User.objects.filter(telegram_id=str(chat_id)).first()
        if not user:
            return Response([])
        cart = CartRepo.get_or_create_cart(user)
        items = CartItem.objects.filter(cart=cart).select_related("product").prefetch_related("product__images")
        result = []
        for item in items:
            first_img = item.product.images.first()
            result.append(
                {
                    "id": str(item.product_id),
                    "name": _localized(item.product, "name", lang),
                    "image": _media_url(request, first_img.image, first_img.image_compressed) if first_img else "",
                    "price": str(item.product.price),
                    "count": item.quantity,
                }
            )
        return Response(result)

    def post(self, request, chat_id, *args, **kwargs):
        user = User.objects.filter(telegram_id=str(chat_id)).first()
        if not user:
            return Response({"error": "User not found"}, status=status.HTTP_404_NOT_FOUND)
        product_id = request.data.get("product")
        count = int(request.data.get("count", 1))
        product = Product.objects.filter(pk=product_id).first()
        if not product:
            return Response({"error": "Product not found"}, status=status.HTTP_404_NOT_FOUND)
        cart = CartRepo.get_or_create_cart(user)
        item, created = CartItem.objects.get_or_create(
            cart=cart,
            product=product,
            defaults={"quantity": count, "price": product.price},
        )
        if not created:
            item.quantity = count
            item.price = product.price
            item.save(update_fields=["quantity", "price"])
        return Response({"success": True})


class BotCartItemView(BotBaseAPIView):

    def patch(self, request, chat_id, product_id, *args, **kwargs):
        user = User.objects.filter(telegram_id=str(chat_id)).first()
        if not user:
            return Response({"error": "User not found"}, status=status.HTTP_404_NOT_FOUND)
        cart = CartRepo.get_or_create_cart(user)
        item = CartItem.objects.filter(cart=cart, product_id=product_id).first()
        if not item:
            return Response({"error": "Cart item not found"}, status=status.HTTP_404_NOT_FOUND)
        count = int(request.data.get("count", 1))
        if count < 1:
            item.delete()
            return Response({"success": True})
        item.quantity = count
        item.save(update_fields=["quantity"])
        return Response({"success": True})

    def delete(self, request, chat_id, product_id, *args, **kwargs):
        user = User.objects.filter(telegram_id=str(chat_id)).first()
        if not user:
            return Response({"error": "User not found"}, status=status.HTTP_404_NOT_FOUND)
        cart = CartRepo.get_or_create_cart(user)
        deleted, _ = CartItem.objects.filter(cart=cart, product_id=product_id).delete()
        if not deleted:
            return Response({"error": "Cart item not found"}, status=status.HTTP_404_NOT_FOUND)
        return Response({"success": True})


class BotOrderView(BotBaseAPIView):

    def post(self, request, chat_id, *args, **kwargs):
        user = User.objects.filter(telegram_id=str(chat_id)).first()
        if not user:
            return Response({"error": "User not found"}, status=status.HTTP_404_NOT_FOUND)

        store_id = request.data.get("store")
        products_payload = request.data.get("products") or []
        order_total = int(request.data.get("total") or 0)
        if not products_payload:
            return Response({"error": "No products provided"}, status=status.HTTP_400_BAD_REQUEST)

        # Debounce / Idempotency guard (30s)
        cutoff = dj_timezone.now() - timedelta(seconds=30)
        recent_order = Order.objects.filter(
            user=user,
            total_price=order_total,
            created_at__gte=cutoff,
        ).first()
        if recent_order:
            return Response(
                {"success": True, "order_id": recent_order.id, "duplicate_prevented": True}
            )

        with transaction.atomic():
            user = User.objects.select_for_update().filter(pk=user.pk).first()
            if user.balance < order_total:
                return Response(
                    {
                        "error": "Insufficient balance",
                        "message_uz": "Hisobingizda mablag' yetarli emas!",
                        "message_ru": "Недостаточно средств на счете!",
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            store = Store.objects.select_related("region").filter(pk=store_id).first() if store_id else None
            order = Order.objects.create(
                user=user,
                store=store,
                total_price=order_total,
            )
            for item in products_payload:
                prod = Product.objects.filter(pk=item.get("product")).first()
                if prod:
                    OrderItem.objects.create(
                        order=order,
                        user=user,
                        product=prod,
                        price=prod.price,
                        quantity=int(item.get("count", 1)),
                    )

            user.balance -= order.total_price
            user.save(update_fields=["balance"])
            cart = CartRepo.get_or_create_cart(user)
            CartItem.objects.filter(cart=cart).delete()
            BonusService._clear_user_balance_cache(user.id)

        # Send Telegram notifications asynchronously / safely
        try:
            self._notify_order(order, user, store)
        except Exception:
            pass

        return Response({"success": True, "order_id": order.id})

    @staticmethod
    def _notify_order(order: Order, user: User, store: Store | None):
        items = order.items.select_related("product").all()
        products_uz = "".join(
            f"Nomi: {i.product.name_uz or i.product.name}\nSoni: {i.quantity}\nNarxi: {i.price} so'm\n"
            for i in items
        )
        products_ru = "".join(
            f"Продукт: {i.product.name_ru or i.product.name}\nКоличество: {i.quantity}\nСтоимость: {i.price} Сум\n"
            for i in items
        )
        region_uz = (store.region.name_uz if store and store.region else "") or ""
        region_ru = (store.region.name_ru if store and store.region else region_uz) or ""
        store_name = store.name if store else ""
        phones = store.phone_number if store and store.phone_number else ""
        order_time = order.created_at.astimezone(ZoneInfo("Asia/Tashkent")).strftime("%d-%m-%Y %H:%M")

        admin_txt = (
            f"Buyurtma raqami: {order.id}\n"
            f"Foydalanuvchi: {user.username}\n"
            f"Viloyat: {region_uz}\n"
            f"Mahsulotlar: \n{products_uz}"
            f"Dukon: {store_name}\n"
            f"Buyurtma vaqti: {order_time}"
        )
        AdminTelegramNotifier.send(admin_txt)

        bot_token = settings.TELEGRAM_BOT_TOKEN or settings.TELEGRAM_ADMIN_BOT_TOKEN
        if bot_token and user.telegram_id:
            if user.lang == "ru":
                user_txt = (
                    f"Номер заказа: {order.id}\nПродукты:\n{products_ru}"
                    f"Название магазина: {store_name}\nРегион: {region_ru}\n"
                    f"Вы можете получить его через 5 дней\nИтого: {order.total_price} Сум\n"
                    f"Телефоны: {phones}\n"
                )
            else:
                user_txt = (
                    f"Buyurtma raqami: {order.id}\nMahsulotlar:\n{products_uz}"
                    f"Dukon nomi: {store_name}\nViloyat: {region_uz}\n"
                    f"Jami: {order.total_price} so'm\n5 kundan so'ng olishingiz mumkin\n"
                    f"Telefonlar: {phones}\n"
                )
            AdminTelegramNotifier.executor if hasattr(AdminTelegramNotifier, "executor") else None
            resp = requests.post(
                f"https://api.telegram.org/bot{bot_token}/sendMessage",
                json={"chat_id": user.telegram_id, "text": user_txt, "parse_mode": "HTML"},
                timeout=10,
            )
            if resp.status_code == 200 and store and store.lat is not None and store.long is not None:
                msg_id = resp.json().get("result", {}).get("message_id")
                if msg_id:
                    requests.post(
                        f"https://api.telegram.org/bot{bot_token}/sendLocation",
                        json={
                            "chat_id": user.telegram_id,
                            "latitude": float(store.lat),
                            "longitude": float(store.long),
                            "reply_parameters": {"message_id": msg_id},
                        },
                        timeout=10,
                    )


class BotOrderConfirmView(BotBaseAPIView):

    def post(self, request, chat_id, order_id, *args, **kwargs):
        order = Order.objects.filter(pk=order_id, user__telegram_id=str(chat_id)).first()
        if not order:
            return Response({"error": "Order not found"}, status=status.HTTP_404_NOT_FOUND)
        OrderRepo.complete_order(order)
        return Response({"success": True})
