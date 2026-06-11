
import frappe
from frappe.model.document import Document
from frappe.utils import flt, today
from mlm_multilevel.ml_wallet.utils import get_or_create_ul_wallet
from mlm_multilevel.ml_network.doctype.ul_network_node.ul_network_node import (
    get_child_count_excluding_current,
    get_matrix_plan,
)

ACTIVE = "Active"
PENDING_KYC = "Pending KYC"


class ULDistributor(Document):
    
    def validate(self):
        self.set_join_date()
        self.set_kyc_audit_fields()
        self.set_membership_status_from_kyc()
        self.validate_sponsor()
        self.set_default_placement_parent()
        self.validate_placement_parent()

    def after_insert(self):
        self.create_user()
        self.create_membership_records()

    def on_update(self):
        self.create_membership_records()
        self.create_kyc_verification_records()

        if self.status == ACTIVE:
            check_and_update_ul_rank(self.name)

    def set_join_date(self):
        if not self.join_date:
            self.join_date = today()

    def set_kyc_audit_fields(self):
        for row in self.get("distributor_kyc") or []:
            if bool(row.get("verified")):
                row.verification_status = "Approved"
                row.verified_by = row.verified_by or frappe.session.user
                row.verified_on = row.verified_on or frappe.utils.now()
            elif row.verification_status == "Approved":
                row.verification_status = "Pending"

    def set_membership_status_from_kyc(self):
        if has_verified_kyc(self):
            self.status = ACTIVE
            self.is_active = 1
            return

        if self.is_new() or self.status == PENDING_KYC:
            self.status = PENDING_KYC
            self.is_active = 0


    def create_user(self):
        if frappe.db.exists("User", self.email):
            return

        user = frappe.get_doc({
            "doctype": "User",
            "email": self.email,
            "first_name": self.distributor_name,
            "enabled": 1,
            "send_welcome_email": 0,
            "roles": [
                {"role": "Distributor"}
            ]
        })
        user.insert(ignore_permissions=True)

    def validate_sponsor(self):
        if not self.sponsor:
            return

        if self.sponsor == self.name:
            frappe.throw("Distributor cannot sponsor themselves")

        if not frappe.db.exists("UL Distributor", self.sponsor):
            frappe.throw(f"Sponsor {self.sponsor} does not exist")

        sponsor_status = frappe.db.get_value(
            "UL Distributor",
            self.sponsor,
            ["status", "is_active"],
            as_dict=True,
        )
        if sponsor_status and (
            sponsor_status.status != ACTIVE or not bool(sponsor_status.is_active)
        ):
            frappe.throw("Sponsor must be an active KYC verified member")

        if self.name in get_sponsor_upline(self.sponsor):
            frappe.throw("Sponsor cannot be one of this distributor's downline members")

    def set_default_placement_parent(self):
        if self.status != ACTIVE:
            return

        if self.sponsor and not self.placement_parent:
            self.placement_parent = find_available_placement_parent(
                self.sponsor,
                self.plan_type,
            )

    def validate_placement_parent(self):
        if not self.placement_parent:
            return

        if self.placement_parent == self.name:
            frappe.throw("Distributor cannot be their own placement parent")

        if not frappe.db.exists("UL Distributor", self.placement_parent):
            frappe.throw(f"Placement Parent {self.placement_parent} does not exist")

        if self.name in get_placement_upline(self.placement_parent):
            frappe.throw("Placement parent cannot be one of this distributor's downline members")

        validate_placement_capacity(
            self.name,
            self.placement_parent,
            self.plan_type,
        )

    def create_network_node(self):
        create_network_node_for_distributor(self.name, self)

    def create_wallet(self):
        get_or_create_ul_wallet(self.name)

    def create_membership_records(self):
        if self.status != ACTIVE or not bool(self.is_active):
            return

        self.create_network_node()
        self.create_wallet()

        if self.sponsor:
            from mlm_multilevel.bonus.fast_start_bonus import process_fast_start_bonus

            process_fast_start_bonus(self.sponsor)

    def create_kyc_verification_records(self):

        for row in self.get("distributor_kyc"):

            if frappe.db.exists(
                "KYC Verification",
                {
                    "kyc_row_name": row.name
                }
            ):
                continue

            frappe.get_doc({
                "doctype": "KYC Verification",
                "distributor": self.name,
                "kyc_row_name": row.name,
                "id_type": row.id_type,
                "id_number": row.id_number,
                "id_document": row.id_document,
                "verification_status": "Pending"
            }).insert(ignore_permissions=True)

def create_network_node_for_distributor(distributor, distributor_doc=None, visited=None):
    if frappe.db.exists("UL Network Node", {"distributor": distributor}):
        return

    visited = visited or set()

    if distributor in visited:
        frappe.throw("Circular placement not allowed in MLM tree")

    visited.add(distributor)

    distributor_doc = distributor_doc or frappe.get_doc(
        "UL Distributor",
        distributor
    )

    parent_distributor = (
        distributor_doc.placement_parent
        or distributor_doc.sponsor
    )

    if parent_distributor:
        if not frappe.db.exists("UL Distributor", parent_distributor):
            frappe.throw(
                f"Placement Parent {parent_distributor} does not exist"
            )

        create_network_node_for_distributor(
            parent_distributor,
            visited=visited
        )

    frappe.get_doc(
        {
            "doctype": "UL Network Node",
            "distributor": distributor_doc.name,
            "distributor_name": distributor_doc.distributor_name,  # <-- ADD THIS
            "sponsor": distributor_doc.sponsor,
            "parent_distributor": parent_distributor,
            "commission_plan": distributor_doc.plan_type,
        }
    ).insert(ignore_permissions=True)

def has_verified_kyc(distributor_doc):
    for row in distributor_doc.get("distributor_kyc") or []:
        if bool(row.get("verified")):
            return True

    if distributor_doc.is_new():
        return False

    return bool(
        frappe.db.exists(
            "Distributor KYC",
            {
                "parenttype": "UL Distributor",
                "parent": distributor_doc.name,
                "verified": 1,
            },
        )
    )


def get_sponsor_upline(distributor):
    upline = []
    current = distributor
    visited = set()

    while current:
        if current in visited:
            frappe.throw("Circular sponsor relationship detected")

        visited.add(current)
        sponsor = frappe.db.get_value("UL Distributor", current, "sponsor")
        if not sponsor:
            break

        upline.append(sponsor)
        current = sponsor

    return upline


def get_sponsor_downline(distributor, max_depth=None):
    downline = []
    queue = [(distributor, 0)]
    visited = set()

    while queue:
        parent, depth = queue.pop(0)
        if max_depth and depth >= max_depth:
            continue

        children = frappe.get_all(
            "UL Distributor",
            filters={"sponsor": parent},
            pluck="name",
        )

        for child in children:
            if child in visited:
                frappe.throw("Circular sponsor relationship detected")

            visited.add(child)
            child_depth = depth + 1
            downline.append({"distributor": child, "level": child_depth})
            queue.append((child, child_depth))

    return downline


def check_and_update_ul_rank(distributor):
    if not distributor or not frappe.db.exists("UL Distributor", distributor):
        return

    personal_pv = get_ul_personal_pv(distributor)
    team_pv = get_ul_team_pv(distributor)
    qualified_rank = get_qualified_rank(personal_pv, team_pv)

    if not qualified_rank:
        return

    current_rank = frappe.db.get_value(
        "UL Distributor",
        distributor,
        "current_rank",
    )

    if current_rank == qualified_rank:
        return

    change_type = get_rank_change_type(current_rank, qualified_rank)
    frappe.db.set_value(
        "UL Distributor",
        distributor,
        "current_rank",
        qualified_rank,
        update_modified=False,
    )
    create_ul_rank_log(
        distributor=distributor,
        old_rank=current_rank,
        new_rank=qualified_rank,
        change_type=change_type,
        personal_pv=personal_pv,
        team_pv=team_pv,
    )


def check_and_update_ul_rank_for_upline(distributor):
    check_and_update_ul_rank(distributor)

    for sponsor in get_sponsor_upline(distributor):
        try:
            check_and_update_ul_rank(sponsor)
        except Exception:
            frappe.log_error(
                frappe.get_traceback(),
                f"UL rank check failed for {sponsor}",
            )


def get_ul_personal_pv(distributor):
    rows = frappe.get_all(
        "UL Volume Ledger",
        filters={
            "distributor": distributor,
            "volume_type": "Credit",
            "docstatus": 1,
        },
        fields=["pv"],
    )
    return sum(flt(row.pv) for row in rows)


def get_ul_team_pv(distributor):
    team_pv = 0

    for member in get_sponsor_downline(distributor):
        team_pv += get_ul_personal_pv(member.get("distributor"))

    return team_pv


def get_qualified_rank(personal_pv, team_pv):
    ranks = frappe.get_all(
        "Rank",
        filters={"is_active": 1},
        fields=["name", "min_pv", "min_team_pv", "priority"],
        order_by="priority desc",
    )

    for rank in ranks:
        if (
            personal_pv >= flt(rank.min_pv)
            and team_pv >= flt(rank.min_team_pv)
        ):
            return rank.name

    return None


def get_rank_change_type(old_rank, new_rank):
    old_priority = frappe.db.get_value("Rank", old_rank, "priority") or 0
    new_priority = frappe.db.get_value("Rank", new_rank, "priority") or 0

    return "Promotion" if new_priority > old_priority else "Demotion"


def create_ul_rank_log(
    distributor,
    old_rank,
    new_rank,
    change_type,
    personal_pv,
    team_pv,
    triggered_by="Transaction",
):
    rank_log = frappe.get_doc(
        {
            "doctype": "UL Rank Log",
            "distributor": distributor,
            "old_rank": old_rank,
            "new_rank": new_rank,
            "change_type": change_type,
            "personal_pv": personal_pv,
            "team_bv": team_pv,
            "triggered_by": triggered_by,
            "date": today(),
            "remarks": f"Auto rank update from {old_rank or '-'} to {new_rank}",
        }
    ).insert(ignore_permissions=True)

    if change_type == "Promotion" and new_rank:
        from mlm_multilevel.bonus.rank_bonus import process_rank_advancement_bonus

        process_rank_advancement_bonus(distributor, new_rank, rank_log=rank_log)


def get_placement_upline(distributor):
    upline = []
    current = distributor
    visited = set()

    while current:
        if current in visited:
            frappe.throw("Circular placement relationship detected")

        visited.add(current)
        parent = frappe.db.get_value("UL Distributor", current, "placement_parent")
        if not parent:
            break

        upline.append(parent)
        current = parent

    return upline


def find_available_placement_parent(start_distributor, commission_plan=None):
    matrix_plan = get_matrix_plan(commission_plan)
    if not matrix_plan:
        return start_distributor

    queue = [start_distributor]
    visited = set()

    while queue:
        distributor = queue.pop(0)

        if distributor in visited:
            frappe.throw("Circular placement relationship detected")

        visited.add(distributor)
        node = frappe.db.get_value(
            "UL Network Node",
            {"distributor": distributor},
            ["name", "depth_level"],
            as_dict=True,
        )

        if not node:
            return distributor

        if (
            node.depth_level < matrix_plan.matrix_depth
            and has_available_child_slot(distributor, matrix_plan.matrix_width)
        ):
            return distributor

        children = frappe.get_all(
            "UL Network Node",
            filters={"parent_distributor": distributor},
            fields=["distributor"],
            order_by="creation asc",
        )
        queue.extend(child.distributor for child in children)

    frappe.throw("No available placement position found in sponsor downline")


def has_available_child_slot(distributor, matrix_width):
    child_count = get_child_count_excluding_current(distributor)

    return child_count < matrix_width

def validate_placement_capacity(distributor, parent_distributor, commission_plan=None):
    matrix_plan = get_matrix_plan(commission_plan)
    if not matrix_plan:
        return

    parent_node = frappe.db.get_value(
        "UL Network Node",
        {"distributor": parent_distributor},
        ["depth_level"],
        as_dict=True,
    )

    if not parent_node:
        return

    if parent_node.depth_level >= matrix_plan.matrix_depth:
        frappe.throw(
            f"Maximum depth reached under {parent_distributor}. "
            f"Only {matrix_plan.matrix_depth} matrix levels are allowed."
        )


    current_node = frappe.db.get_value(
        "UL Network Node",
        {"distributor": distributor},
        "name",
    )
    child_count = get_child_count_excluding_current(parent_distributor, current_node)
    if child_count >= matrix_plan.matrix_width:
        frappe.throw(
            f"{parent_distributor} already has maximum "
            f"{matrix_plan.matrix_width} matrix children"
        )

