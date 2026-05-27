import frappe


@frappe.whitelist()
def get_tree():

    members = frappe.get_all(
        "ML Distributor",
        fields=[
            "name",
            "distributor_name",
            "placement_parent"
        ]
    )

    tree = []

    for member in members:

        tree.append({
            "id": member.name,
            "name": member.distributor_name,
            "parent": member.placement_parent
        })

    return tree