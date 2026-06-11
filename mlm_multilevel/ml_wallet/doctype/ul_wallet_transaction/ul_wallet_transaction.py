# Copyright (c) 2026, samriti and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document


class ULWalletTransaction(Document):
    def validate(self):
        if self.transaction_type not in ("Credit", "Debit"):
            frappe.throw("Transaction Type must be Credit or Debit.")

        if not self.amount or self.amount <= 0:
            frappe.throw("UL Wallet Transaction amount must be greater than zero.")

        if self.wallet and not frappe.db.exists("UL Wallet", self.wallet):
            frappe.throw(f"UL Wallet {frappe.bold(self.wallet)} does not exist.")
