# Copyright (c) 2026, samriti and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from frappe.utils import now

from mlm_multilevel.ml_wallet.utils import (
    get_or_create_ul_wallet,
    post_ul_wallet_transaction,
)


class ULPayoutRequest(Document):
    def validate(self):
        self.set_defaults()
        self.validate_distributor()
        self.validate_amounts()
        self.validate_payout_method()
        self.validate_wallet_balance()
        self.validate_kyc()

    def on_submit(self):
        self.validate_not_already_paid()
        post_ul_wallet_transaction(
            distributor=self.distributor,
            transaction_type="Debit",
            amount=self.request_amount,
            reference_type=self.doctype,
            reference_name=self.name,
            remarks=f"UL payout request {self.name}",
        )
        self.db_set("status", "Paid", update_modified=False)
        self.db_set("approved_by", frappe.session.user, update_modified=False)
        self.db_set("approved_on", now(), update_modified=False)

    def on_cancel(self):
        post_ul_wallet_transaction(
            distributor=self.distributor,
            transaction_type="Credit",
            amount=self.request_amount,
            reference_type=self.doctype,
            reference_name=self.name,
            remarks=f"Reversal for UL payout request {self.name}",
        )
        self.db_set("status", "Pending", update_modified=False)

    def set_defaults(self):
        if not self.status:
            self.status = "Pending"

        if not self.request_date:
            self.request_date = now()

        if self.distributor and not self.wallet:
            self.wallet = get_or_create_ul_wallet(self.distributor)

        self.charges = self.charges or 0
        if self.request_amount:
            self.net_amount = self.request_amount - self.charges

    def validate_distributor(self):
        if not frappe.db.exists("UL Distributor", self.distributor):
            frappe.throw(f"UL Distributor {frappe.bold(self.distributor)} does not exist.")

        if not self.wallet:
            frappe.throw("UL Wallet is required.")

        wallet_distributor = frappe.db.get_value(
            "UL Wallet",
            self.wallet,
            "distributor",
        )
        if wallet_distributor != self.distributor:
            frappe.throw("Selected UL wallet does not belong to this distributor.")

    def validate_amounts(self):
        if not self.request_amount or self.request_amount <= 0:
            frappe.throw("Request Amount must be greater than zero.")

        if self.charges < 0:
            frappe.throw("Charges cannot be negative.")

        if self.charges > self.request_amount:
            frappe.throw("Charges cannot be greater than Request Amount.")

        self.net_amount = self.request_amount - self.charges

    def validate_payout_method(self):
        if self.payout_method == "UPI" and not self.upi_id:
            frappe.throw("UPI ID is required for UPI payout.")

        if self.payout_method == "Bank" and not self.bank_account:
            frappe.throw("Bank Account is required for Bank payout.")

    def validate_wallet_balance(self):
        balance = frappe.db.get_value(
            "UL Wallet",
            self.wallet,
            "current_balance",
        ) or 0
        if balance < self.request_amount:
            frappe.throw(
                "Insufficient Balance! Available balance is "
                f"INR {frappe.utils.fmt_money(balance)}. "
                "Please reduce your withdrawal amount."
            )

    def validate_kyc(self):
        if has_verified_ul_kyc(self.distributor):
            return

        frappe.throw("Verified KYC is required before payout.")

    def validate_not_already_paid(self):
        if frappe.db.exists(
            "UL Wallet Transaction",
            {
                "reference_type": self.doctype,
                "reference_name": self.name,
                "transaction_type": "Debit",
            },
        ):
            frappe.throw("UL wallet debit already exists for this payout request.")


def has_verified_ul_kyc(distributor):
    kyc_rows = frappe.get_all(
        "Distributor KYC",
        filters={
            "parenttype": "UL Distributor",
            "parent": distributor,
            "verified": 1,
        },
        limit=1,
    )
    return bool(kyc_rows)
