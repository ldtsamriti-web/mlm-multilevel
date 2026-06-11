import frappe


def get_context(context):
	context.no_cache = 1

	ref = frappe.form_dict.get("ref")
	context.ref = ref
	context.error = None
	context.sponsor_name = None

	if not ref:
		context.error = "Referral sponsor is missing."
		return

	if not frappe.db.exists("UL Distributor", ref):
		context.error = f"Sponsor {ref} does not exist."
		return

	context.sponsor_name = frappe.db.get_value(
		"UL Distributor",
		ref,
		"distributor_name"
	)


@frappe.whitelist(allow_guest=True)
def get_starter_packages():

	return frappe.get_all(
		"Starter Package",
		filters={"is_active": 1},
		fields=[
			"name",
			"package_name",
			"price",
			"pv",
			"bv"
		],
		order_by="price asc"
	)


@frappe.whitelist(allow_guest=True)
def register(
	distributor_name,
	mobile_number,
	email,
	country,
	sponsor,
	starter_package,
):

	if not sponsor:
		frappe.throw("Sponsor is required.")

	if not frappe.db.exists("UL Distributor", sponsor):
		frappe.throw(f"Sponsor {sponsor} does not exist.")

	doc = frappe.get_doc(
		{
			"doctype": "UL Distributor",
			"distributor_name": distributor_name,
			"mobile_number": mobile_number,
			"email": email,
			"country": country,
			"sponsor": sponsor,
			"starter_package": starter_package,
			"status": "Pending KYC",
			"is_active": 0,
		}
	)

	doc.insert(ignore_permissions=True)

	frappe.db.commit()

	return {
		"name": doc.name,
		"status": doc.status,
	}