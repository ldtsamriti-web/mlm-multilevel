import frappe


def get_context(context):
	context.no_cache = 1

	distributor = frappe.form_dict.get("distributor")
	if not distributor:
		context.error = "Distributor not specified."
		return

	if not frappe.db.exists("UL Distributor", distributor):
		context.error = "Distributor not found."
		return

	context.distributor = distributor
	context.distributor_name = frappe.db.get_value(
		"UL Distributor", distributor, "distributor_name"
	)
	commissions = frappe.get_all(
		"UL Commission Ledger",
		filters={"earning_distributor": distributor},
		fields=[
			"name",
			"posting_date",
			"commission_type",
			"level",
			"base_pv",
			"product_commission_rate",
			"level_commission_percent",
			"commission_amount",
			"source_distributor",
			"source_transaction",
			"status",
			"wallet_posted",
		],
		order_by="posting_date desc, creation desc",
		limit=50,
	)

	for row in commissions:
		row.source_distributor_name = (
			frappe.db.get_value("UL Distributor", row.source_distributor, "distributor_name")
			if row.source_distributor
			else None
		) or row.source_distributor or "-"

	context.commissions = commissions
	context.total_commission = sum(row.commission_amount or 0 for row in commissions)
	context.paid_total = sum(
		row.commission_amount or 0 for row in commissions if row.status == "Paid"
	)
	context.pending_total = sum(
		row.commission_amount or 0 for row in commissions if row.status == "Pending"
	)
