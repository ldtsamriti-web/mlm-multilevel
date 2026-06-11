# Copyright (c) 2026, samriti and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from frappe.utils import now, nowdate

from mlm_multilevel.bonus.context import get_bonus_context, post_bonus_wallet_transaction


class BonusLedger(Document):
	def before_validate(self):
		self.set_link_type_defaults()

	def validate(self):
		self.set_link_type_defaults()
		self.validate_distributors()
		self.validate_bonus_amount()
		self.set_defaults()

	def on_submit(self):
		if not self.wallet_posted:
			context = get_bonus_context(distributor_doctype=self.earning_distributor_type)
			post_bonus_wallet_transaction(
				context=context,
				distributor=self.earning_distributor,
				transaction_type="Credit",
				amount=self.bonus_amount,
				reference_type=self.doctype,
				reference_name=self.name,
				remarks=f"Bonus ledger {self.name}",
			)
			self.db_set("wallet_posted", 1, update_modified=False)

		self.db_set("status", "Paid", update_modified=False)

	def on_cancel(self):
		if self.wallet_posted:
			context = get_bonus_context(distributor_doctype=self.earning_distributor_type)
			post_bonus_wallet_transaction(
				context=context,
				distributor=self.earning_distributor,
				transaction_type="Debit",
				amount=self.bonus_amount,
				reference_type=self.doctype,
				reference_name=self.name,
				remarks=f"Reversal for bonus ledger {self.name}",
			)
			self.db_set("wallet_posted", 0, update_modified=False)

		self.db_set("status", "Cancelled", update_modified=False)

	def validate_distributors(self):
		if not self.earning_distributor:
			frappe.throw("Earning Distributor is required")

		if not frappe.db.exists(self.earning_distributor_type, self.earning_distributor):
			frappe.throw(f"Earning Distributor {self.earning_distributor} does not exist")

		if self.source_distributor and not frappe.db.exists(
			self.source_distributor_type,
			self.source_distributor,
		):
			frappe.throw(f"Source Distributor {self.source_distributor} does not exist")

		if self.source_transaction and not frappe.db.exists(
			self.source_transaction_type,
			self.source_transaction,
		):
			frappe.throw(f"Source Transaction {self.source_transaction} does not exist")

	def validate_bonus_amount(self):
		if not self.bonus_amount or self.bonus_amount <= 0:
			frappe.throw("Bonus Amount must be greater than 0")

	def set_defaults(self):
		if not self.status:
			self.status = "Pending"

		if not self.posting_date:
			self.posting_date = nowdate()

		if not self.period:
			self.period = (self.posting_date or nowdate())[:7]

		# Auto-set bonus_category from linked Bonus Plan
		if not self.bonus_category and self.bonus_type:
			bonus_type = frappe.db.get_value(
				"Bonus Plan", self.bonus_type, "bonus_type"
			)
			if bonus_type:
				self.bonus_category = bonus_type

	def set_link_type_defaults(self):
		if not self.earning_distributor_type:
			self.earning_distributor_type = "UL Distributor"

		if not self.source_distributor_type:
			self.source_distributor_type = self.earning_distributor_type

		if not self.source_transaction_type:
			context = get_bonus_context(distributor_doctype=self.earning_distributor_type)
			self.source_transaction_type = context.transaction_doctype
