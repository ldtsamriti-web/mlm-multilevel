# Copyright (c) 2026, samriti and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from frappe.utils import now
from mlm_multilevel.distributor_ml.doctype.ul_distributor.ul_distributor import (
    check_and_update_ul_rank_for_upline,
)


UNILEVEL = "Unilevel"
MATRIX = "Matrix"


class ULBusinessTransaction(Document):

    def validate(self):
        self.validate_distributor()
        self.validate_amounts()
        self.set_defaults()
        self.calculate_commissionable_pv()

    def on_submit(self):
        if self.commission_processed:
            return

        self.db_set("status", "Paid", update_modified=False)

        self.create_volume_ledger()

        plan = get_distributor_plan(
            self.distributor
        )

        if plan.plan_type == "Unilevel":
            self.create_unilevel_commission_ledgers()

        elif plan.plan_type == "Matrix":
            self.create_matrix_commission_ledgers()
        check_and_update_ul_rank_for_upline(self.distributor)

        self.db_set("commission_processed", 1)
        self.db_set("commission_processed_on", now())

    def on_cancel(self):
        check_ul_commissions_not_withdrawn(self.name)

        self.db_set("status", "Cancelled", update_modified=False)

        self.reverse_volume_ledger()
        self.cancel_commission_ledgers()
        self.cancel_bonus_ledgers()
        check_and_update_ul_rank_for_upline(self.distributor)

        self.db_set("commission_processed", 0)

    def validate_distributor(self):
        if not self.distributor:
            frappe.throw("Distributor is required")

        if not frappe.db.exists("UL Distributor", self.distributor):
            frappe.throw(f"Distributor {self.distributor} does not exist")

    def validate_amounts(self):
        if self.amount <= 0:
            frappe.throw("Amount must be greater than 0")

        if self.pv and self.pv < 0:
            frappe.throw("PV cannot be negative")

        if self.bv and self.bv < 0:
            frappe.throw("BV cannot be negative")

    def set_defaults(self):
        if not self.status:
            self.status = "Draft"

        if not self.pv:
            self.pv = self.amount

        if not self.bv:
            self.bv = self.pv

        if not self.product_commission_rate:
            plan =  get_distributor_plan(self.distributor)
            self.product_commission_rate = plan.default_product_commission_rate

    def calculate_commissionable_pv(self):
        self.commissionable_pv = (
            self.pv * self.product_commission_rate
        ) / 100

    def create_volume_ledger(self):
        if frappe.db.exists(
            "UL Volume Ledger",
            {
                "source_transaction": self.name,
                "volume_type": "Credit",
                "docstatus": 1,
            },
        ):
            return

        ledger = frappe.new_doc("UL Volume Ledger")
        ledger.distributor = self.distributor
        ledger.source_transaction = self.name
        ledger.posting_date = self.posting_date or now()
        ledger.pv = self.pv
        ledger.volume_type = "Credit"
        ledger.insert(ignore_permissions=True)
        ledger.submit()

    def reverse_volume_ledger(self):

        ledger_entries = frappe.get_all(
            "UL Volume Ledger",
            filters={
                "source_transaction": self.name,
                "docstatus": 1
            },
            pluck="name"
        )

        for ledger_name in ledger_entries:
            ledger = frappe.get_doc(
                "UL Volume Ledger",
                ledger_name
            )

            ledger.cancel()

    def create_unilevel_commission_ledgers(self):
        for payout in get_unilevel_payouts(self):
            if commission_ledger_exists(
                self.name,
                payout,
                "Unilevel"
            ):
                continue

            ledger = frappe.get_doc(
                {
                    "doctype": "UL Commission Ledger",
                    "earning_distributor": payout["distributor"],
                    "source_distributor": self.distributor,
                    "source_transaction": self.name,
                    "commission_type": "Unilevel",
                    "level": payout["level"],
                    "base_pv": self.pv,
                    "product_commission_rate": self.product_commission_rate,
                    "level_commission_percent": payout["level_percent"],
                    "commission_amount": payout["commission_amount"],
                    "posting_date": self.posting_date or now(),
                    "status": "Pending",
                    "wallet_posted": 0,
                    "remarks": f"Level {payout['level']} unilevel commission from {self.distributor}",
                }
            )
            ledger.insert(ignore_permissions=True)
            ledger.flags.ignore_permissions = True
            ledger.submit()

    def cancel_commission_ledgers(self):
        ledger_entries = frappe.get_all(
            "UL Commission Ledger",
            filters={
                "source_transaction": self.name,
                "docstatus": 1,
            },
            pluck="name",
        )

        for ledger_name in ledger_entries:
            ledger = frappe.get_doc("UL Commission Ledger", ledger_name)
            ledger.flags.ignore_permissions = True
            ledger.cancel()

    def cancel_bonus_ledgers(self):
        if not frappe.db.exists("DocType", "Bonus Ledger"):
            return

        ledger_entries = frappe.get_all(
            "Bonus Ledger",
            filters={
                "source_transaction": self.name,
                "docstatus": 1,
            },
            pluck="name",
        )

        for ledger_name in ledger_entries:
            ledger = frappe.get_doc("Bonus Ledger", ledger_name)
            ledger.flags.ignore_permissions = True
            ledger.cancel()
    
    def create_matrix_commission_ledgers(self):
        for payout in get_matrix_payouts(self):
            if commission_ledger_exists(
                    self.name,
                    payout,
                    "Matrix"
                ):
                continue

            ledger = frappe.get_doc(
                {
                    "doctype": "UL Commission Ledger",
                    "earning_distributor": payout["distributor"],
                    "source_distributor": self.distributor,
                    "source_transaction": self.name,
                    "commission_type": "Matrix",
                    "level": payout["level"],
                    "base_pv": self.pv,
                    "product_commission_rate": self.product_commission_rate,
                    "level_commission_percent": payout["level_percent"],
                    "commission_amount": payout["commission_amount"],
                    "posting_date": self.posting_date or now(),
                    "status": "Pending",
                    "wallet_posted": 0,
                    "remarks": f"Level {payout['level']} matrix commission from {self.distributor}",
                }
            )
            ledger.insert(ignore_permissions=True)
            ledger.flags.ignore_permissions = True
            ledger.submit()



def get_unilevel_payouts(transaction):
    plan = get_active_unilevel_commission_plan()
    level_rows = get_unilevel_level_rows(plan)
    if not level_rows:
        return []

    level_percent_by_no = {
        row.level_no: row.commission_percent
        for row in level_rows
    }
    minimum_rank_by_level = {
        row.level_no: row.minimum_rank
        for row in level_rows
        if row.minimum_rank
    }
    max_payout_depth = plan.max_payout_depth or max(level_percent_by_no)
    max_compression_depth = plan.max_compression_depth or max_payout_depth

    payouts = []
    paid_level = 1
    compression_depth = 0
    current = transaction.distributor

    while paid_level <= max_payout_depth:
        sponsor = frappe.db.get_value("UL Distributor", current, "sponsor")
        if not sponsor:
            break

        compression_depth += 1
        if compression_depth > max_compression_depth:
            break

        minimum_rank = minimum_rank_by_level.get(paid_level)
        if is_eligible_for_unilevel_commission(sponsor, minimum_rank=minimum_rank):
            level_percent = level_percent_by_no.get(paid_level, 0)
            commission_amount = get_commission_amount(transaction, level_percent)

            if commission_amount > 0:
                payouts.append(
                    {
                        "distributor": sponsor,
                        "level": paid_level,
                        "level_percent": level_percent,
                        "commission_amount": commission_amount,
                    }
                )

            paid_level += 1

        current = sponsor

    return payouts


def get_active_unilevel_commission_plan():
    plan_name = frappe.db.get_value(
        "Commission Plan",
        {"plan_type": UNILEVEL, "status": "Active"},
        "name",
        order_by="modified desc",
    )

    if not plan_name:
        frappe.throw("Please create one Active Unilevel Commission Plan before submitting UL transactions.")

    return frappe.get_doc("Commission Plan", plan_name)


def get_unilevel_level_rows(plan):
    rows = [
        row
        for row in (plan.commission_plan_level or [])
        if row.level_no and row.commission_percent
    ]
    return sorted(rows, key=lambda row: row.level_no)


def is_eligible_for_unilevel_commission(distributor, minimum_rank=None):
    member = frappe.db.get_value(
        "UL Distributor",
        distributor,
        ["status", "is_active", "current_rank"],
        as_dict=True,
    )

    if not member:
        return False

    if member.status != "Active" or not bool(member.is_active):
        return False

    if minimum_rank and not has_minimum_rank(member.current_rank, minimum_rank):
        return False

    return True


def has_minimum_rank(current_rank, minimum_rank):
    if not minimum_rank:
        return True

    if not current_rank:
        return False

    priorities = frappe.db.get_all(
        "Rank",
        filters={"name": ["in", [current_rank, minimum_rank]]},
        fields=["name", "priority"],
    )
    priority_by_rank = {row.name: row.priority for row in priorities}

    current_priority = priority_by_rank.get(current_rank)
    minimum_priority = priority_by_rank.get(minimum_rank)
    if current_priority is None or minimum_priority is None:
        return False

    return current_priority >= minimum_priority


def get_commission_amount(transaction, level_percent):
    commissionable_pv = transaction.commissionable_pv or (
        (transaction.pv or 0) * (transaction.product_commission_rate or 0) / 100
    )
    return commissionable_pv * (level_percent or 0) / 100


def commission_ledger_exists(
    source_transaction,
    payout,
    commission_type
):
    return frappe.db.exists(
        "UL Commission Ledger",
        {
            "source_transaction": source_transaction,
            "earning_distributor": payout["distributor"],
            "commission_type": commission_type,
            "level": payout["level"],
            "docstatus": ["!=", 2],
        },
    )


def check_ul_commissions_not_withdrawn(transaction_name):
    commission_ledgers = frappe.get_all(
        "UL Commission Ledger",
        filters={
            "source_transaction": transaction_name,
            "docstatus": 1,
            "wallet_posted": 1,
        },
        fields=["name", "earning_distributor", "commission_amount"],
    )

    for ledger in commission_ledgers:
        payout = frappe.get_all(
            "UL Payout Request",
            filters={
                "distributor": ledger.earning_distributor,
                "status": "Paid",
                "docstatus": 1,
            },
            limit=1,
        )
        if payout:
            frappe.throw(
                f"Cannot cancel because commission of {ledger.commission_amount} "
                f"for {frappe.bold(ledger.earning_distributor)} has already been paid out. "
                "Please reverse the UL payout first."
            )
def get_active_matrix_commission_plan():
    plan_name = frappe.db.get_value(
        "Commission Plan",
        {"plan_type": MATRIX, "status": "Active"},
        "name",
        order_by="modified desc",
    )

    if not plan_name:
        frappe.throw("Please create Active Matrix Commission Plan")

    plan = frappe.get_doc("Commission Plan", plan_name)

    if not plan.matrix_depth or not plan.matrix_width:
        frappe.throw("Matrix plan missing width/depth")

    return plan

def get_matrix_payouts(transaction):
    plan = get_active_matrix_commission_plan()

    distributor = transaction.distributor

    node_name = frappe.db.get_value(
        "UL Network Node",
        {"distributor": distributor},
        "name"
    )

    if not node_name:
        return []

    node = frappe.get_doc("UL Network Node", node_name)

    payouts = []
    current_node = node

    level = 1

    while level <= plan.matrix_depth:

        if not current_node.parent_distributor:
            break

        parent_node = frappe.db.get_value(
            "UL Network Node",
            {"distributor": current_node.parent_distributor},
            ["distributor", "depth_level"],
            as_dict=True
        )

        if not parent_node:
            break

        distributor_id = parent_node.distributor

        if not is_eligible_for_matrix_commission(distributor_id):
            current_node = frappe.get_doc(
                "UL Network Node",
                frappe.db.get_value(
                    "UL Network Node",
                    {"distributor": distributor_id},
                    "name"
                )
            )
            level += 1
            continue

        level_percent = get_level_percent(plan, level)

        if level_percent <= 0:
            current_node = frappe.get_doc(
                "UL Network Node",
                frappe.db.get_value(
                    "UL Network Node",
                    {"distributor": distributor_id},
                    "name"
                )
            )
            level += 1
            continue

        commission_amount = get_commission_amount(transaction, level_percent)

        payouts.append({
            "distributor": distributor_id,
            "level": level,
            "level_percent": level_percent,
            "commission_amount": commission_amount,
        })

        current_node = frappe.get_doc(
            "UL Network Node",
            frappe.db.get_value(
                "UL Network Node",
                {"distributor": distributor_id},
                "name"
            )
        )

        level += 1

    return payouts

def is_eligible_for_matrix_commission(distributor):
    member = frappe.db.get_value(
        "UL Distributor",
        distributor,
        ["status", "is_active"],
        as_dict=True,
    )

    if not member:
        return False

    return member.status == "Active" and bool(member.is_active)

def get_distributor_plan(distributor):
    plan_name = frappe.db.get_value(
        "UL Distributor",
        distributor,
        "plan_type"
    )

    if not plan_name:
        frappe.throw(
            f"No Commission Plan assigned to {distributor}"
        )

    return frappe.get_doc(
        "Commission Plan",
        plan_name
    )

def get_level_percent(plan, level):
    if not plan.commission_plan_level:
        return 0

    level_map = {
        row.level_no: row.commission_percent
        for row in plan.commission_plan_level
        if row.level_no
    }

    return level_map.get(level, 0)
