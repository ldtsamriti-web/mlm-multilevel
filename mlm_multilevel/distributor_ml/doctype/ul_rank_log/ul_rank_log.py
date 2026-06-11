# Copyright (c) 2026, samriti and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document


class ULRankLog(Document):
    def validate(self):
        self.validate_distributor()
        self.validate_ranks()
        self.validate_change_type()

    def validate_distributor(self):
        if self.distributor and not frappe.db.exists("UL Distributor", self.distributor):
            frappe.throw(f"UL Distributor {frappe.bold(self.distributor)} does not exist.")

    def validate_ranks(self):
        for fieldname in ("old_rank", "new_rank"):
            rank = self.get(fieldname)
            if rank and not frappe.db.exists("Rank", rank):
                frappe.throw(f"Rank {frappe.bold(rank)} does not exist.")

    def validate_change_type(self):
        if self.change_type and self.change_type not in ("Promotion", "Demotion"):
            frappe.throw("Change Type must be Promotion or Demotion.")
