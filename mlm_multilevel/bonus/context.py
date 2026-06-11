import frappe


UL_SCHEME = "ul"
BINARY_SCHEME = "binary"


SCHEMES = {
	UL_SCHEME: frappe._dict(
		name=UL_SCHEME,
		plan_type=None,
		distributor_doctype="UL Distributor",
		transaction_doctype="UL Business Transaction",
		commission_ledger_doctype="UL Commission Ledger",
		volume_ledger_doctype="UL Volume Ledger",
		wallet_transaction_method="mlm_multilevel.ml_wallet.utils.post_ul_wallet_transaction",
	),
	BINARY_SCHEME: frappe._dict(
		name=BINARY_SCHEME,
		plan_type="Binary",
		distributor_doctype="Distributor",
		transaction_doctype="Business Transaction",
		commission_ledger_doctype="Commission Ledger",
		volume_ledger_doctype="Volume Ledger",
		wallet_transaction_method="mlm.wallet.utils.post_wallet_transaction",
	),
}


def get_bonus_context(scheme=None, distributor_doctype=None):
	if distributor_doctype == "Distributor" or scheme == BINARY_SCHEME:
		return SCHEMES[BINARY_SCHEME]

	return SCHEMES[UL_SCHEME]


def get_distributor_plan_type(distributor, scheme=None, distributor_doctype=None):
	context = get_bonus_context(scheme=scheme, distributor_doctype=distributor_doctype)

	if context.name == BINARY_SCHEME:
		return frappe.db.get_single_value("MLM Settings", "plan_type") or "Binary"

	plan_name = frappe.db.get_value(context.distributor_doctype, distributor, "plan_type")
	if not plan_name:
		return None

	return frappe.db.get_value("Commission Plan", plan_name, "plan_type")


def get_distributor_status(distributor, scheme=None, distributor_doctype=None):
	context = get_bonus_context(scheme=scheme, distributor_doctype=distributor_doctype)
	return frappe.db.get_value(
		context.distributor_doctype,
		distributor,
		["status", "is_active", "current_rank"],
		as_dict=True,
	)


def is_active_distributor(distributor, scheme=None, distributor_doctype=None):
	row = get_distributor_status(
		distributor,
		scheme=scheme,
		distributor_doctype=distributor_doctype,
	)
	return bool(row and row.status == "Active" and row.is_active)


def get_sponsor(distributor, scheme=None, distributor_doctype=None):
	context = get_bonus_context(scheme=scheme, distributor_doctype=distributor_doctype)
	return frappe.db.get_value(context.distributor_doctype, distributor, "sponsor")


def get_active_direct_count(distributor, scheme=None, distributor_doctype=None):
	context = get_bonus_context(scheme=scheme, distributor_doctype=distributor_doctype)
	return frappe.db.count(
		context.distributor_doctype,
		{
			"sponsor": distributor,
			"status": "Active",
			"is_active": 1,
		},
	)


def get_active_distributors(scheme=None, distributor_doctype=None, fields=None, pluck=None):
	context = get_bonus_context(scheme=scheme, distributor_doctype=distributor_doctype)
	return frappe.get_all(
		context.distributor_doctype,
		filters={"status": "Active", "is_active": 1},
		fields=fields,
		pluck=pluck,
	)


def get_sponsor_downline(distributor, scheme=None, distributor_doctype=None):
	context = get_bonus_context(scheme=scheme, distributor_doctype=distributor_doctype)
	if context.name == BINARY_SCHEME:
		from mlm.distributor.doctype.distributor.distributor import get_sponsor_downline

		return get_sponsor_downline(distributor)

	from mlm_multilevel.distributor_ml.doctype.ul_distributor.ul_distributor import (
		get_sponsor_downline,
	)

	return get_sponsor_downline(distributor)


def get_personal_pv(distributor, scheme=None, distributor_doctype=None):
	context = get_bonus_context(scheme=scheme, distributor_doctype=distributor_doctype)
	if context.name == BINARY_SCHEME:
		rows = frappe.get_all(
			"Volume Ledger",
			filters={"distributor": distributor},
			fields=["pv_credit"],
		)
		return sum(frappe.utils.flt(row.pv_credit) for row in rows)

	from mlm_multilevel.distributor_ml.doctype.ul_distributor.ul_distributor import (
		get_ul_personal_pv,
	)

	return get_ul_personal_pv(distributor)


def get_team_pv(distributor, scheme=None, distributor_doctype=None):
	context = get_bonus_context(scheme=scheme, distributor_doctype=distributor_doctype)
	if context.name == BINARY_SCHEME:
		total = 0
		for member in get_sponsor_downline(distributor, scheme=context.name):
			total += get_personal_pv(member.get("distributor"), scheme=context.name)
		return total

	from mlm_multilevel.distributor_ml.doctype.ul_distributor.ul_distributor import (
		get_ul_team_pv,
	)

	return get_ul_team_pv(distributor)


def post_bonus_wallet_transaction(context, distributor, transaction_type, amount, reference_type, reference_name, remarks):
	method = frappe.get_attr(context.wallet_transaction_method)
	return method(
		distributor=distributor,
		transaction_type=transaction_type,
		amount=amount,
		reference_type=reference_type,
		reference_name=reference_name,
		remarks=remarks,
	)
