import frappe


@frappe.whitelist()
def get_tree():

    nodes = frappe.get_all(
        "UL Network Node",
        fields=[
            "distributor",
            "parent_distributor"
        ]
    )

    distributor_names = dict(
        frappe.get_all(
            "UL Distributor",
            fields=["name", "distributor_name"],
            as_list=True,
        )
    )

    tree = []

    # Invisible root node
    tree.append({
        "id": "ROOT",
        "name": "ROOT",
        "parent": ""
    })

    for node in nodes:

        tree.append({
            "id": node.distributor,
            "name": distributor_names.get(node.distributor),
            "parent": node.parent_distributor or "ROOT"
        })

    return tree