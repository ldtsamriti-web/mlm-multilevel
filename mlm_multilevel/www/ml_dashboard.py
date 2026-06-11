import json

import frappe
from frappe.utils import add_days, flt, today


def as_json(value):
    return json.dumps(value, default=str)


def date_range(days):
    return [add_days(today(), -i) for i in range(days - 1, -1, -1)]


def get_context(context):
    context.no_cache = 1

    distributor = frappe.form_dict.get("distributor")

    if not distributor:
        context.error = "Distributor not specified."
        return

    if not frappe.db.exists("UL Distributor", distributor):
        context.error = "Distributor not found."
        return

    dist = frappe.get_doc("UL Distributor", distributor)

    context.distributor       = distributor
    context.distributor_name  = dist.distributor_name
    context.current_rank      = dist.current_rank or "STR"
    context.status            = dist.status
    context.join_date         = dist.join_date
    context.sponsor_name      = dist.sponsor_name or dist.sponsor or "-"
    context.total_investment  = flt(dist.total_investment)
    context.active_investment = flt(dist.active_investment)

    wallet = frappe.db.get_value(
        "UL Wallet",
        {"distributor": distributor},
        ["name", "current_balance", "total_credit", "total_debit"],
        as_dict=True,
    ) or {}

    wallet_name          = wallet.get("name")
    context.balance      = flt(wallet.get("current_balance"))
    context.total_credit = flt(wallet.get("total_credit"))
    context.total_debit  = flt(wallet.get("total_debit"))

    commissions = frappe.get_all(
        "UL Commission Ledger",
        filters={"earning_distributor": distributor, "docstatus": 1},
        fields=["commission_amount", "commission_type", "status", "creation"],
        order_by="creation asc",
    )

    context.total_commission   = sum(flt(c.commission_amount) for c in commissions)
    context.direct_commission  = sum(flt(c.commission_amount) for c in commissions if c.commission_type == "Direct")
    context.binary_commission  = sum(flt(c.commission_amount) for c in commissions if c.commission_type == "Binary")
    context.pending_commission = sum(flt(c.commission_amount) for c in commissions if c.status == "Pending")
    context.paid_commission    = sum(flt(c.commission_amount) for c in commissions if c.status == "Paid")

    direct_downline = frappe.db.count(
        "UL Network Node",
        {"parent_distributor": distributor}
    )

    total_downline = direct_downline

    context.left_count     = 0
    context.right_count    = 0
    context.total_downline = total_downline
    context.balance_score  = 0
    context.weak_leg       = "-"

    context.recent_transactions = frappe.get_all(
        "UL Business Transaction",
        filters={"distributor": distributor},
        fields=["name", "posting_date", "transaction_type", "amount", "pv", "bv", "status"],
        order_by="posting_date desc, creation desc",
        limit=8,
    )

    context.recent_commissions = frappe.get_all(
        "UL Commission Ledger",
        filters={"earning_distributor": distributor, "docstatus": 1},
        fields=["name", "creation", "commission_type", "commission_amount", "status"],
        order_by="creation desc",
        limit=6,
    )

    trend_days    = date_range(14)
    income_values = []
    for day in trend_days:
        total = frappe.db.sql(
            """SELECT SUM(commission_amount)
               FROM `tabUL Commission Ledger`
               WHERE earning_distributor=%s AND DATE(creation)=%s AND docstatus=1""",
            (distributor, day),
        )[0][0] or 0
        income_values.append(flt(total))

    context.last_7_days_income  = sum(income_values[-7:])
    context.last_14_days_income = sum(income_values)
    context.income_chart_labels = as_json(trend_days)
    context.income_chart_values = as_json(income_values)

    amount_values, pv_values, bv_values = [], [], []
    for day in trend_days:
        row = frappe.db.sql(
            """SELECT SUM(amount), SUM(pv), SUM(bv)
               FROM `tabUL Business Transaction`
               WHERE distributor=%s AND DATE(posting_date)=%s AND docstatus < 2""",
            (distributor, day),
        )[0]
        amount_values.append(flt(row[0]))
        pv_values.append(flt(row[1]))
        bv_values.append(flt(row[2]))

    context.total_business         = sum(amount_values)
    context.total_pv               = sum(pv_values)
    context.total_bv               = sum(bv_values)
    context.business_chart_labels  = as_json(trend_days)
    context.business_amount_values = as_json(amount_values)
    context.business_pv_values     = as_json(pv_values)
    context.business_bv_values     = as_json(bv_values)

    commission_types = ["Direct", "Binary", "ROI", "Matching", "Generation"]
    context.commission_type_labels = as_json(commission_types)
    context.commission_type_values = as_json([
        sum(flt(c.commission_amount) for c in commissions if c.commission_type == ct)
        for ct in commission_types
    ])

    context.commission_status_labels = as_json(["Paid", "Pending"])
    context.commission_status_values = as_json([context.paid_commission, context.pending_commission])

    wallet_credit_values, wallet_debit_values = [], []
    if wallet_name:
        for day in trend_days:
            row = frappe.db.sql(
                """SELECT
                       SUM(CASE WHEN transaction_type='Credit' THEN amount ELSE 0 END),
                       SUM(CASE WHEN transaction_type='Debit'  THEN amount ELSE 0 END)
                   FROM `tabUL Wallet Transaction`
                   WHERE wallet=%s AND DATE(posting_date)=%s""",
                (wallet_name, day),
            )[0]
            wallet_credit_values.append(flt(row[0]))
            wallet_debit_values.append(flt(row[1]))
    else:
        wallet_credit_values = [0] * 14
        wallet_debit_values  = [0] * 14

    context.wallet_chart_labels  = as_json(trend_days)
    context.wallet_credit_values = as_json(wallet_credit_values)
    context.wallet_debit_values  = as_json(wallet_debit_values)
    context.wallet_mix_labels    = as_json(["Credited", "Debited", "Balance"])
    context.wallet_mix_values    = as_json([context.total_credit, context.total_debit, context.balance])

    context.network_labels = as_json(["Downline"])
    context.network_values = as_json([direct_downline])

    insights = []
    if total_downline == 0:
        insights.append("Build the first downline member to activate network growth analytics.")

    if context.last_7_days_income == 0:
        insights.append("No commission was generated in the last 7 days.")
    elif context.last_7_days_income > (context.last_14_days_income - context.last_7_days_income):
        insights.append("Income is improving compared with the previous 7 days.")

    if context.pending_commission > 0:
        insights.append(f"Pending commission available for follow-up: ₹{context.pending_commission}.")

    if context.balance < 100:
        insights.append("Wallet balance is low; review payout readiness before withdrawal.")

    if context.total_business == 0:
        insights.append("No business volume was posted in the last 14 days.")

    context.insights = insights