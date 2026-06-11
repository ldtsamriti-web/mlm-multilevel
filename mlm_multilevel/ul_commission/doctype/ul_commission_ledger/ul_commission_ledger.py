# Copyright (c) 2026, samriti and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from frappe.utils import now
from mlm_multilevel.ml_wallet.utils import post_ul_wallet_transaction


class ULCommissionLedger(Document):
    def validate(self):
        self.validate_distributors()
        self.validate_amount()
        self.set_defaults()

    def on_submit(self):
        if not self.wallet_posted:
            post_ul_wallet_transaction(
                distributor=self.earning_distributor,
                transaction_type="Credit",
                amount=self.commission_amount,
                reference_type=self.doctype,
                reference_name=self.name,
                remarks=f"Commission ledger {self.name}",
            )
            self.db_set("wallet_posted", 1, update_modified=False)

        self.db_set("status", "Paid", update_modified=False)

        if self.commission_type not in ("Matching", "Generation", "Fast Start"):
            from mlm_multilevel.bonus.matching_bonus import process_matching_bonus

            process_matching_bonus(self)

    def on_cancel(self):
        if self.wallet_posted:
            post_ul_wallet_transaction(
                distributor=self.earning_distributor,
                transaction_type="Debit",
                amount=self.commission_amount,
                reference_type=self.doctype,
                reference_name=self.name,
                remarks=f"Reversal for commission ledger {self.name}",
            )
            self.db_set("wallet_posted", 0, update_modified=False)

        self.db_set("status", "Cancelled", update_modified=False)

    def validate_distributors(self):
        if not frappe.db.exists("UL Distributor", self.earning_distributor):
            frappe.throw(f"Earning Distributor {self.earning_distributor} does not exist")

        if not frappe.db.exists("UL Distributor", self.source_distributor):
            frappe.throw(f"Source Distributor {self.source_distributor} does not exist")

        if self.source_transaction and not frappe.db.exists(
            "UL Business Transaction",
            self.source_transaction,
        ):
            frappe.throw(f"Source Transaction {self.source_transaction} does not exist")

    def validate_amount(self):
        if not self.commission_amount or self.commission_amount <= 0:
            frappe.throw("Commission Amount must be greater than 0")

    def set_defaults(self):
        if not self.commission_type:
            self.commission_type = "Unilevel"

        if not self.status:
            self.status = "Pending"

        if not self.posting_date:
            self.posting_date = now()
