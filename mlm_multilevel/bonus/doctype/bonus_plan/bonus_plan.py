# Copyright (c) 2026, samriti and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from frappe.utils import cint, flt, getdate


class BonusPlan(Document):
	def validate(self):
		if not self.bonus_name:
			self.bonus_name = self.bonus_type

		if not self.status:
			self.status = "Active"

		if not self.bonus_amount and not self.bonus_percent:
			frappe.throw("Either Bonus Amount or Bonus Percent is required.")

		if self.bonus_amount and self.bonus_amount < 0:
			frappe.throw("Bonus Amount cannot be negative.")

		if self.bonus_percent and self.bonus_percent < 0:
			frappe.throw("Bonus Percent cannot be negative.")

		self.validate_fast_start_fields()
		self.validate_matching_fields()
		self.validate_recurring_fields()
		self.validate_contest_fields()

	def validate_fast_start_fields(self):
		if self.bonus_type != "Fast Start":
			return

		if cint(self.fast_start_window_days) <= 0:
			self.fast_start_window_days = 30

		if cint(self.fast_start_min_direct_sponsors) <= 0:
			self.fast_start_min_direct_sponsors = 3

	def validate_matching_fields(self):
		if self.bonus_type != "Matching":
			return

		if cint(self.matching_max_levels) <= 0:
			self.matching_max_levels = 1

	def validate_recurring_fields(self):
		if self.bonus_type not in ("Car Bonus", "Lifestyle Bonus"):
			return

		if cint(self.minimum_consecutive_months) <= 0:
			self.minimum_consecutive_months = 1

		if flt(self.recurring_monthly_amount) < 0:
			frappe.throw("Recurring Monthly Amount cannot be negative.")

	def validate_contest_fields(self):
		if self.bonus_type != "Contest Bonus":
			return

		if self.contest_start_date and self.contest_end_date:
			if getdate(self.contest_start_date) > getdate(self.contest_end_date):
				frappe.throw("Contest Start Date cannot be after Contest End Date.")

		if flt(self.contest_goal_value) < 0:
			frappe.throw("Contest Goal Value cannot be negative.")
