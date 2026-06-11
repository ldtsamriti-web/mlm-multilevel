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
	context.payouts = frappe.get_all(
		"UL Payout Request",
		filters={"distributor": distributor},
		fields=[
			"name",
			"request_date",
			"request_amount",
			"charges",
			"net_amount",
			"payout_method",
			"status",
			"approved_by",
			"approved_on",
		],
		order_by="request_date desc",
		limit=50,
	)
	context.total_requested = sum(row.request_amount or 0 for row in context.payouts)
	context.total_paid = sum(
		row.net_amount or 0 for row in context.payouts if row.status == "Paid"
	)
	context.pending_count = len(
		[row for row in context.payouts if row.status in ("Pending", "Approved")]
	)
