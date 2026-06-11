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
	context.current_rank = frappe.db.get_value(
		"UL Distributor", distributor, "current_rank"
	) or "-"
	context.rank_logs = frappe.get_all(
		"UL Rank Log",
		filters={"distributor": distributor},
		fields=[
			"date",
			"old_rank",
			"new_rank",
			"change_type",
			"personal_pv",
			"team_bv",
			"triggered_by",
			"remarks",
		],
		order_by="date desc, creation desc",
		limit=50,
	)
