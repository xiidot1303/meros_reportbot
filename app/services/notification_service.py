import base64
import html
import re
from datetime import date

from core.celery import app
from app.models import Order, OrderTransport
from app.services.string_service import *
from app.services.error_service import notify_on_exception, report_exception
import requests
from config import NEWSLETTER_URL
from bot.models import Bot_user, Cabinet
from bot.resources.strings import Strings
from app.services.smartup_service import SmartUpApiClient, ApiMethods


def send_newsletter(user_id, text):
    response = requests.post(
        url=f"{NEWSLETTER_URL}/send-newsletter/",
        json={
            "user_id": user_id,
            "text": text
        }
    )
    response.raise_for_status()


def send_newsletter_rich_message(user_id, html, text=None):
    """Send a rich-message table, the way the debts menu does.

    `text` is the plain-HTML fallback the bot falls back to when Telegram
    refuses the rich message.
    """
    payload = {
        "user_id": user_id,
        "rich_message": {"html": html},
    }
    if text:
        payload["text"] = text
    response = requests.post(
        url=f"{NEWSLETTER_URL}/send-newsletter/",
        json=payload
    )
    response.raise_for_status()


def send_newsletter_with_document(user_id, document, document_name="report.xlsx", text=None):
    payload = {
        "user_id": user_id,
        "document": base64.b64encode(document).decode("utf-8"),
        "document_name": document_name,
    }
    if text:
        payload["text"] = text
    response = requests.post(
        url=f"{NEWSLETTER_URL}/send-newsletter/",
        json=payload
    )
    response.raise_for_status()


def get_order_report_bytes(order: Order):
    smartup_client = SmartUpApiClient(ApiMethods.order_report_template)
    report_template_id = smartup_client.save_report_template(order.deal_id)
    return smartup_client.download_order_report(report_template_id)


def _order_report_filename(order: Order) -> str:
    """Name the накладная after its TTN, which is what the client quotes.

    Falls back to the deal id for orders whose TTN has not been issued yet, and
    strips characters Telegram or a filesystem would object to.
    """
    reference = order.delivery_number or order.deal_id or "report"
    reference = re.sub(r"[^\w.-]+", "_", str(reference), flags=re.UNICODE).strip("_")
    return f"Накладная_{reference or 'report'}.xlsx"


def send_order_report_to_user(order: Order, bot_user: Bot_user):
    try:
        report_bytes = get_order_report_bytes(order)
    except Exception as exc:
        report_exception(
            exc,
            "app.services.notification_service.send_order_report_to_user",
            context={"deal_id": order.deal_id, "user_id": bot_user.user_id},
        )
        return

    if not report_bytes:
        return

    send_newsletter_with_document(
        bot_user.user_id,
        report_bytes,
        document_name=_order_report_filename(order),
    )


@app.task(name="app.services.notification_service.order_status_change_notify")
@notify_on_exception(reraise=False)
def order_status_change_notify(order_id=None, order_deal_id=None, status=None):
    """Tell the client an order reached a status.

    `status` names the step being announced. It is passed explicitly because an
    order can cross several statuses between two syncs: by the time this task
    runs the row already holds the *final* status, so an intermediate step could
    not be read back off the order. Callers that only care about where the order
    stands now can omit it.
    """
    if order_deal_id:
        order: Order = Order.objects.filter(deal_id = order_deal_id).first()
    else:
        order: Order = Order.objects.get(pk = order_id)

    if not order:
        return

    notified_status = status or order.status

    for cabinet in Cabinet.objects.filter(client=order.client):
        bot_user: Bot_user = cabinet.bot_user
        text = order_status_change_string(order, bot_user, status=notified_status)
        # send notification to user
        send_newsletter(bot_user.user_id, text)
        if notified_status == "A":
            send_order_report_to_user(order, bot_user)


@app.task(name="app.services.notification_service.order_price_change_notify")
@notify_on_exception(reraise=False)
def order_price_change_notify(order_id, old_price, new_price):
    order: Order = Order.objects.get(pk=order_id)
    for cabinet in Cabinet.objects.filter(client=order.client):
        bot_user: Bot_user = cabinet.bot_user
        text = order_price_change_string(order, bot_user, old_price, new_price)
        send_newsletter(bot_user.user_id, text)


@app.task(name="app.services.notification_service.order_delivery_date_change_notify")
@notify_on_exception(reraise=False)
def order_delivery_date_change_notify(order_id, old_date=None, new_date=None):
    """Tell the client their shipment was rescheduled.

    Dates cross the queue as ISO strings, since Celery serializes the payload
    as JSON and cannot carry a `date` object.
    """
    order: Order = Order.objects.filter(pk=order_id).select_related("client").first()
    if not order or not order.client:
        return

    old_date = date.fromisoformat(old_date) if old_date else None
    new_date = date.fromisoformat(new_date) if new_date else None

    for cabinet in Cabinet.objects.filter(client=order.client).select_related("bot_user"):
        bot_user: Bot_user = cabinet.bot_user
        if not bot_user or not bot_user.user_id:
            continue
        text = order_delivery_date_change_string(order, bot_user, old_date, new_date)
        send_newsletter(bot_user.user_id, text)


@app.task(name="app.services.notification_service.order_transport_notify")
@notify_on_exception(reraise=False)
def order_transport_notify(transport_id):
    transport: OrderTransport = OrderTransport.objects.filter(pk=transport_id).select_related("order").first()
    if not transport or not transport.order or not transport.order.client:
        return

    for cabinet in Cabinet.objects.filter(client=transport.order.client).select_related("bot_user"):
        bot_user: Bot_user = cabinet.bot_user
        if not bot_user or not bot_user.user_id:
            continue
        text = order_transport_string(transport, bot_user)
        send_newsletter(bot_user.user_id, text)


@app.task(name="app.services.notification_service.client_phone_changed_notify")
@notify_on_exception(reraise=False)
def client_phone_changed_notify(user_id, client_name):
    """Tell a user they were signed out because the client's phone changed in SmartUp."""
    text = Strings(user_id=user_id).signed_out_phone_changed.format(
        client_name=html.escape(client_name or ""))
    send_newsletter(user_id, text)
