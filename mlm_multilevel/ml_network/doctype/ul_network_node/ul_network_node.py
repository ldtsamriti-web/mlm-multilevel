import frappe
from frappe.model.document import Document
from frappe.utils import now


class ULNetworkNode(Document):

    def validate(self):
        self.flags.was_new = self.is_new()

        self.set_root_status()
        self.set_commission_plan()
        self.validate_distributor()
        self.validate_parent()
        self.validate_unique_distributor()
        self.validate_not_circular()
        self.set_tree_details()
        self.set_position_index()
        self.set_children_count()

    def on_update(self):
        self.sync_distributor()
        self.create_log()
        self.refresh_upline_counts()

    def on_trash(self):
        self.validate_no_children()
        self.clear_distributor()
        self.create_log(is_delete=True)

    def set_root_status(self):
        self.is_root = 1 if not self.parent_distributor else 0

    def set_commission_plan(self):
        if self.commission_plan:
            return

        self.commission_plan = frappe.db.get_value(
            "UL Distributor",
            self.distributor,
            "plan_type",
        )

    def validate_distributor(self):
        if not self.distributor:
            frappe.throw("Distributor is required")

        if not frappe.db.exists("UL Distributor", self.distributor):
            frappe.throw(f"Distributor {self.distributor} does not exist")

        if self.sponsor and not frappe.db.exists("UL Distributor", self.sponsor):
            frappe.throw(f"Sponsor {self.sponsor} does not exist")

    def validate_parent(self):
        if self.is_root:
            return

        if not self.parent_distributor:
            frappe.throw("Parent distributor is required")

        if self.parent_distributor == self.distributor:
            frappe.throw("Distributor cannot be their own parent")

        if not frappe.db.exists("UL Distributor", self.parent_distributor):
            frappe.throw(f"Parent distributor {self.parent_distributor} does not exist")

        if not frappe.db.exists("UL Network Node", {"distributor": self.parent_distributor}):
            frappe.throw("Parent node does not exist in network")

        parent_node = get_node(self.parent_distributor)
        if not parent_node:
            frappe.throw("Parent node not found")

        matrix_plan = get_matrix_plan(self.commission_plan)
        if not matrix_plan:
            return

        if parent_node.depth_level >= matrix_plan.matrix_depth:
            frappe.throw(
                f"Maximum matrix depth reached under {self.parent_distributor}. "
                f"Only {matrix_plan.matrix_depth} levels are allowed."
            )

        child_count = get_child_count_excluding_current(
            self.parent_distributor,
            self.name,
        )
        if child_count >= matrix_plan.matrix_width:
            frappe.throw(
                f"{self.parent_distributor} already has maximum "
                f"{matrix_plan.matrix_width} matrix children"
            )

    def validate_unique_distributor(self):
        existing = frappe.db.exists(
            "UL Network Node",
            {
                "distributor": self.distributor,
                "name": ["!=", self.name],
            },
        )

        if existing:
            frappe.throw(f"Distributor already exists in network: {existing}")

    def validate_not_circular(self):
        if self.is_root:
            return

        parent_node = get_node(self.parent_distributor)
        if not parent_node:
            return

        if self.distributor in split_path(parent_node.tree_path):
            frappe.throw("Circular placement not allowed in MLM tree")

    def validate_no_children(self):
        child = frappe.db.exists(
            "UL Network Node",
            {"parent_distributor": self.distributor},
        )

        if child:
            frappe.throw("Cannot delete node with children")

    def set_tree_details(self):
        if self.is_root:
            self.tree_path = make_path([self.distributor])
            self.depth_level = 0
            return

        parent_node = get_node(self.parent_distributor)
        if not parent_node:
            frappe.throw("Parent node not found")

        parent_path = split_path(parent_node.tree_path)
        self.tree_path = make_path(parent_path + [self.distributor])
        self.depth_level = len(parent_path)

    def set_position_index(self):
        matrix_plan = get_matrix_plan(self.commission_plan)
        if self.is_root or not matrix_plan:
            self.position_index = None
            return

        if self.position_index:
            return

        self.position_index = get_child_count_excluding_current(
            self.parent_distributor,
            self.name,
        ) + 1

    def set_children_count(self):
        self.children_count = frappe.db.count(
            "UL Network Node",
            {"parent_distributor": self.distributor},
        )

    def sync_distributor(self):
        frappe.db.set_value(
            "UL Distributor",
            self.distributor,
            {
                "sponsor": self.sponsor,
                "placement_parent": self.parent_distributor,
            },
            update_modified=False,
        )

    def clear_distributor(self):
        frappe.db.set_value(
            "UL Distributor",
            self.distributor,
            {"placement_parent": None},
            update_modified=False,
        )

    def create_log(self, is_delete=False):
        if not frappe.db.exists("DocType", "ML Placement Log"):
            return

        old = self.get_doc_before_save()

        old_parent = old.parent_distributor if old else None
        new_parent = None if is_delete else self.parent_distributor

        old_depth = old.depth_level if old else None
        new_depth = None if is_delete else self.depth_level

        was_new = getattr(self.flags, "was_new", False)
        if old_parent == new_parent and not was_new and not is_delete:
            return

        frappe.get_doc(
            {
                "doctype": "ML Placement Log",
                "distributor": self.distributor,
                "changed_by": frappe.session.user,
                "changed_on": now(),
                "old_parent": old_parent,
                "new_parent": new_parent,
                "old_depth": old_depth,
                "new_depth": new_depth,
                "reason": (
                    "Deleted" if is_delete else
                    "Created" if was_new else
                    "Updated"
                ),
            }
        ).insert(ignore_permissions=True)

    def refresh_upline_counts(self):
        ancestors = get_ancestors(self.distributor)

        for distributor in ancestors:
            update_children_count(distributor)


def get_node(distributor):
    if not distributor:
        return None

    name = frappe.db.exists("UL Network Node", {"distributor": distributor})
    if not name:
        return None

    return frappe.get_doc("UL Network Node", name)


def get_matrix_plan(plan_name):
    if not plan_name:
        return None

    plan = frappe.db.get_value(
        "Commission Plan",
        plan_name,
        ["plan_type", "matrix_width", "matrix_depth"],
        as_dict=True,
    )

    if not plan or plan.plan_type != "Matrix":
        return None

    if not plan.matrix_width or plan.matrix_width <= 0:
        frappe.throw(f"Matrix Width is required for Commission Plan {plan_name}")

    if not plan.matrix_depth or plan.matrix_depth <= 0:
        frappe.throw(f"Matrix Depth is required for Commission Plan {plan_name}")

    return plan


def get_child_count_excluding_current(parent_distributor, current_node=None):
    filters = {"parent_distributor": parent_distributor}

    if current_node:
        filters["name"] = ["!=", current_node]

    return frappe.db.count("UL Network Node", filters)


def split_path(path):
    if not path:
        return []

    return [p for p in path.split("/") if p]


def make_path(parts):
    return "/" + "/".join(parts) + "/"


def get_ancestors(distributor):
    node = get_node(distributor)
    if not node:
        return []

    return split_path(node.tree_path)


def update_children_count(distributor):
    node_name = frappe.db.exists("UL Network Node", {"distributor": distributor})
    if not node_name:
        return

    count = frappe.db.count(
        "UL Network Node",
        {"parent_distributor": distributor},
    )

    frappe.db.set_value(
        "UL Network Node",
        node_name,
        "children_count",
        count,
        update_modified=False,
    )
