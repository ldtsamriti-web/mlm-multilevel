# Copyright (c) 2026, samriti and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from frappe.utils import nowdate


class BonusQualificationLog(Document):
	def before_validate(self):
		self.set_link_type_defaults()

	def validate(self):
		self.set_link_type_defaults()
		self.set_defaults()
		self.validate_distributor()

	def set_defaults(self):
		if not self.qualified_on:
			self.qualified_on = nowdate()

		if not self.period:
			self.period = (self.qualified_on or nowdate())[:7]

		if not self.status:
			self.status = "Qualified"

		# Auto-set bonus_category from linked Bonus Plan
		if not self.bonus_category and self.bonus_plan:
			bonus_type = frappe.db.get_value(
				"Bonus Plan", self.bonus_plan, "bonus_type"
			)
			if bonus_type:
				self.bonus_category = bonus_type

	def validate_distributor(self):
		if not self.distributor_type:
			self.distributor_type = "UL Distributor"

		if self.distributor and not frappe.db.exists(
			self.distributor_type, self.distributor
		):
			frappe.throw(
				f"{self.distributor_type} {frappe.bold(self.distributor)} does not exist."
			)

	def set_link_type_defaults(self):
		if not self.distributor_type:
			self.distributor_type = "UL Distributor"
