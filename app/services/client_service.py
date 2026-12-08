import re

from app.services import *
from app.models import Client
from app.services.notification_service import client_phone_changed_notify
from bot.models import Cabinet, ClientStaff
from django.db import transaction


def parse_deferment_value(value, blank_default=None):
    if not value:
        return blank_default

    match = re.search(r"\d+", value)
    if match:
        return int(match.group())

    return 30


def _phone_tail(phone):
    """Last 9 digits: `Bot_user.phone` is not always normalized, so compare on these."""
    digits = "".join(ch for ch in str(phone or "") if ch.isdigit())
    return digits[-9:] if len(digits) >= 9 else None


def sign_out_old_phone_cabinets(client, old_phone):
    """Close the cabinets that were opened with the client's previous phone.

    Owner access comes from `Client.phone`, so once SmartUp holds a different
    number the old one must not keep the cabinet. A phone the owner also listed
    as staff of this client keeps its access. Returns the Telegram ids signed out.
    """
    tail = _phone_tail(old_phone)
    if not tail:
        return []
    if ClientStaff.objects.filter(client=client, phone__endswith=tail).exists():
        return []

    user_ids = []
    cabinets = Cabinet.objects.filter(
        client=client, bot_user__phone__endswith=tail).select_related("bot_user")
    for cabinet in cabinets:
        bot_user = cabinet.bot_user
        was_active = cabinet.is_active
        cabinet.delete()
        if was_active:
            # keep one of the remaining cabinets open, if the user has any
            other = Cabinet.objects.filter(bot_user=bot_user).first()
            if other:
                other.is_active = True
                other.save(update_fields=["is_active"])
        if bot_user.user_id:
            user_ids.append(bot_user.user_id)
    return user_ids


def update_clients_by_data(data):

    raw_items = data

    # Step 1 — Prepare data from API
    incoming_ids = [item[1] for item in raw_items]

    # Step 2 — Fetch existing clients in one query
    existing_clients = Client.objects.filter(external_id__in=incoming_ids)
    existing_map = {c.external_id: c for c in existing_clients}

    to_create = []
    to_update = []
    # (client, previous phone) for clients whose phone SmartUp changed
    phone_changes = []

    for name, external_id, phone, deferment_raw, secondary_deferment_raw, tin in raw_items:
        if phone:
            # Normalize phone number
            phone = phone.strip()
            phone = phone.replace(" ", "").replace("-", "").replace(
                "(", "").replace(")", "").replace(".", "").replace(",", "").replace(
                    ":", "")
            if "+998998" in phone and len(phone) == 16:
                phone = phone.replace("+998998", "+998")
            phone = phone.replace("+", "")
            if len(phone) == 9:
                phone = "998" + phone
            phone = phone[:12]
            if phone.isdigit():
                phone = "+" + phone
            else:
                phone = None

        deferment_days = parse_deferment_value(deferment_raw, blank_default=None)
        secondary_deferment_days = parse_deferment_value(
            secondary_deferment_raw,
            blank_default=30,
        )
        payment_deferment = deferment_days


        if external_id in existing_map:
            # Update existing object
            client = existing_map[external_id]
            if (
                client.name != name or
                client.phone != phone or
                client.payment_deferment != payment_deferment or
                client.deferment_days != deferment_days or
                client.secondary_deferment_days != secondary_deferment_days or
                client.tin != tin
            ):
                # an empty phone from SmartUp may be a glitch: don't sign anyone out on it
                if _phone_tail(phone) and _phone_tail(client.phone) != _phone_tail(phone):
                    phone_changes.append((client, client.phone))
                client.name = name
                client.phone = phone
                client.payment_deferment = payment_deferment
                client.deferment_days = deferment_days
                client.secondary_deferment_days = secondary_deferment_days
                client.tin = tin
                to_update.append(client)
        else:
            # Prepare new object
            to_create.append(
                Client(
                    external_id=external_id,
                    name=name,
                    phone=phone,
                    payment_deferment=payment_deferment,
                    deferment_days=deferment_days,
                    secondary_deferment_days=secondary_deferment_days,
                    tin=tin,
                )
            )

    # Step 3 — Perform bulk operations
    with transaction.atomic():
        if to_create:
            # deal by 500 to avoid too large queries
            for i in range(0, len(to_create), 500):
                Client.objects.bulk_create(
                    to_create[i:i+500], ignore_conflicts=True)

        if to_update:
            # Update existing clients by 500 to avoid too large queries
            for i in range(0, len(to_update), 500):
                Client.objects.bulk_update(
                    to_update[i:i+500],
                    [
                        "name",
                        "phone",
                        "payment_deferment",
                        "deferment_days",
                        "secondary_deferment_days",
                        "tin",
                    ],
                )

    # Step 4 — sign out whoever logged in with a phone the client no longer has
    for client, old_phone in phone_changes:
        for user_id in sign_out_old_phone_cabinets(client, old_phone):
            client_phone_changed_notify.delay(user_id, client.name)
