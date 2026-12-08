from bot import *
from telegram.ext import (
    CommandHandler,
    MessageHandler,
    filters,
    CallbackQueryHandler,
    TypeHandler,
    ConversationHandler
)

from bot.resources.conversationList import *

from bot.bot import (
    main, login, reconciliation_act, cabinet, orders, facturas, feedback, staff,
    price_list, admin_phones
)

exceptions_for_filter_text = (~filters.COMMAND) & (
    ~filters.Text(Strings.main_menu))

login_handler = ConversationHandler(
    entry_points=[
        CommandHandler("start", main.start),
        CallbackQueryHandler(main.start, pattern="main_menu"),
    ],
    states={
        SELECT_LANG: [
            CallbackQueryHandler(login.get_lang, pattern="^(uz|ru)$")
        ],
        ACCEPT_DISCLAIMER: [
            CallbackQueryHandler(login.accept_disclaimer, pattern="^accept_disclaimer$")
        ],
        GET_CONTACT_VIA_BUTTON: [
            MessageHandler(
                filters.CONTACT,
                login.get_contact_via_button
            ),
            # typed-in numbers are not accepted: ask for the contact button again
            MessageHandler(
                exceptions_for_filter_text & filters.TEXT,
                login._to_the_getting_contact_via_button
            ),
            CallbackQueryHandler(
                main.main_menu,
                pattern="^back$"
            )
        ],
        # manual phone entry was removed; users whose persisted state is still
        # GET_PHONE_NUMBER are sent back to the contact button
        GET_PHONE_NUMBER: [
            MessageHandler(
                exceptions_for_filter_text & filters.TEXT,
                login._to_the_getting_contact_via_button
            ),
            CallbackQueryHandler(
                login._to_the_getting_contact_via_button,
                pattern="^back$"
            )
        ],
        GET_BRANCH: [
            CallbackQueryHandler(
                login.get_branch,
                pattern="^\d+$"
            )
        ]
    },
    fallbacks=[
        CallbackQueryHandler(
            callback=main.main_menu,
            pattern="^main_menu$",
        ),
        CommandHandler('start', main.main_menu)
    ],
    allow_reentry=True,
    persistent=True,
    name="login_handler",
)

reconciliation_act_handler = ConversationHandler(
    entry_points=[
        CallbackQueryHandler(
            callback=main.reconciliation_act,
            pattern="reconciliation_act",
        )
    ],
    states={
        GET_RECONCILIATION_START_DATE: [
            MessageHandler(
                exceptions_for_filter_text & filters.TEXT,
                reconciliation_act.get_start_date
            )
        ],
        GET_RECONCILIATION_END_DATE: [
            MessageHandler(
                exceptions_for_filter_text & filters.TEXT,
                reconciliation_act.get_end_date
            )
        ]
    },
    fallbacks=[
        CallbackQueryHandler(
            callback=main.main_menu,
            pattern="^main_menu$",
        ),
        CommandHandler('start', main.main_menu)
    ],
    allow_reentry=False,
    persistent=True,
    name="reconciliation_act_handler",
    # per_message=True

)


cabinet_handler = ConversationHandler(
    entry_points=[
        CallbackQueryHandler(
            callback=main.switch_cabinet,
            pattern="switch_cabinet",
        )
    ],
    states={
        SELECT_CABINET: [
            CallbackQueryHandler(
                cabinet.get_cabinet,
                pattern="^switch_to-\d+$"
            ),
            CallbackQueryHandler(
                cabinet.sign_out,
                pattern="^sign_out$"
            ),
        ]
    },
    fallbacks=[
        CallbackQueryHandler(
            callback=main.main_menu,
            pattern="^main_menu$",
        ),
        CommandHandler('start', main.main_menu)
    ],
    allow_reentry=True,
    persistent=True,
    name="cabinet_handler",
)


orders_handler = ConversationHandler(
    entry_points=[
        CallbackQueryHandler(main.orders_history, pattern="^order_history$")
    ],
    states={
        LOAD_MORE_ORDERS: [
            CallbackQueryHandler(orders.show_completed_orders, pattern="^show_completed_orders$"),
            CallbackQueryHandler(orders.load_more_orders, pattern="^load_more_orders$")
        ]
    },
    fallbacks=[
        CallbackQueryHandler(
            callback=main.main_menu,
            pattern="^main_menu$",
        ),
        CommandHandler('start', main.main_menu)
    ],
    allow_reentry=True,
    persistent=True,
    name="orders_handler"
)


debts_handler = ConversationHandler(
    entry_points=[
        CallbackQueryHandler(main.client_debts, pattern="^client_debts$")
    ],
    states={},
    fallbacks=[
        CallbackQueryHandler(
            callback=main.main_menu,
            pattern="^main_menu$",
        ),
        CommandHandler('start', main.main_menu)
    ],
    allow_reentry=True,
    persistent=True,
    name="debts_handler"
)


facturas_handler = ConversationHandler(
    entry_points=[
        CallbackQueryHandler(main.client_facturas, pattern="^facturas$")
    ],
    states={},
    fallbacks=[
        CallbackQueryHandler(
            callback=main.main_menu,
            pattern="^main_menu$",
        ),
        CommandHandler('start', main.main_menu)
    ],
    allow_reentry=True,
    persistent=True,
    name="facturas_handler"
)


price_list_handler = ConversationHandler(
    entry_points=[
        CallbackQueryHandler(main.price_list, pattern="^price_list$")
    ],
    states={
        SELECT_WAREHOUSE: [
            CallbackQueryHandler(
                price_list.select_warehouse,
                pattern="^price_warehouse_\\d+$"
            )
        ],
        SELECT_PRICE_TYPE: [
            CallbackQueryHandler(
                price_list.send_price_list,
                pattern="^price_type_\\d+_\\d+$"
            ),
        ],
    },
    fallbacks=[
        CallbackQueryHandler(
            callback=main.main_menu,
            pattern="^main_menu$",
        ),
        CommandHandler('start', main.main_menu)
    ],
    allow_reentry=True,
    persistent=True,
    name="price_list_handler"
)


staff_handler = ConversationHandler(
    entry_points=[
        CallbackQueryHandler(main.staff, pattern="^staff$")
    ],
    states={
        STAFF_LIST: [
            CallbackQueryHandler(
                staff.staff_add,
                pattern="^staff_add$"
            ),
            CallbackQueryHandler(
                staff.staff_remove,
                pattern="^staff_remove-\d+$"
            ),
        ],
        GET_STAFF_PHONE: [
            MessageHandler(
                filters.CONTACT,
                staff.get_staff_phone
            ),
            MessageHandler(
                exceptions_for_filter_text & filters.TEXT,
                staff.get_staff_phone
            ),
        ],
    },
    fallbacks=[
        CallbackQueryHandler(
            callback=main.main_menu,
            pattern="^main_menu$",
        ),
        CommandHandler('start', main.main_menu)
    ],
    allow_reentry=True,
    persistent=True,
    name="staff_handler",
)


feedback_handler = ConversationHandler(
    entry_points=[
        CallbackQueryHandler(main.feedback, pattern="^feedback$")
    ],
    states={
        SELECT_FEEDBACK_TYPE: [
            CallbackQueryHandler(
                feedback.select_type,
                pattern="^feedback_type_"
            )
        ],
        GET_FEEDBACK_TTN: [
            CallbackQueryHandler(
                feedback.pick_order,
                pattern="^feedback_pick_\\d+$"
            ),
            CallbackQueryHandler(
                feedback.change_page,
                pattern="^feedback_page_(\\d+|noop)$"
            ),
            MessageHandler(
                exceptions_for_filter_text & filters.TEXT,
                feedback.get_ttn
            )
        ],
        GET_FEEDBACK_TEXT: [
            MessageHandler(
                exceptions_for_filter_text & filters.TEXT,
                feedback.get_text
            )
        ],
        GET_FEEDBACK_FILE: [
            CallbackQueryHandler(
                feedback.skip_file,
                pattern="^feedback_skip_file$"
            ),
            MessageHandler(
                (~filters.COMMAND) & (
                    filters.PHOTO | filters.VIDEO | filters.Document.ALL
                    | filters.AUDIO | filters.VOICE | filters.ANIMATION
                ),
                feedback.get_file
            ),
            MessageHandler(
                exceptions_for_filter_text & filters.TEXT,
                feedback.get_file
            ),
        ],
    },
    fallbacks=[
        CallbackQueryHandler(
            callback=main.main_menu,
            pattern="^main_menu$",
        ),
        CommandHandler('start', main.main_menu)
    ],
    allow_reentry=True,
    persistent=True,
    name="feedback_handler",
)


# admin-only bulk phone update; `is_admin` inside the callbacks is the real
# guard — the scoped command menu only hides it from everyone else
admin_phones_handler = ConversationHandler(
    entry_points=[
        CommandHandler("update_phones", admin_phones.ask_file)
    ],
    states={
        GET_PHONES_FILE: [
            MessageHandler(
                filters.Document.ALL,
                admin_phones.get_file
            ),
        ],
    },
    fallbacks=[
        CommandHandler("cancel", admin_phones.cancel),
        CommandHandler("start", main.main_menu),
    ],
    allow_reentry=True,
    persistent=True,
    name="admin_phones_handler",
)


# staff take a feedback with the button under its group message
admin_feedback_take_handler = CallbackQueryHandler(
    feedback.admin_take, pattern="^feedback_take_\\d+$"
)


# admins answer client feedback by replying to the group message with "@@@"
admin_feedback_reply_handler = MessageHandler(
    filters.ChatType.GROUPS & filters.REPLY & (~filters.COMMAND),
    feedback.admin_group_reply,
)


handlers = [
    login_handler,
    reconciliation_act_handler,
    cabinet_handler,
    orders_handler,
    debts_handler,
    facturas_handler,
    price_list_handler,
    staff_handler,
    feedback_handler,
    admin_phones_handler,

    TypeHandler(type=NewsletterUpdate, callback=main.newsletter_update),

    admin_feedback_take_handler,
    admin_feedback_reply_handler,
]
