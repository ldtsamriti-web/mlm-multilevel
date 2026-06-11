import json

import frappe
from frappe.utils import flt, getdate, nowdate

from mlm_multilevel.bonus.context import (
    get_bonus_context,
    get_distributor_plan_type as get_context_distributor_plan_type,
    get_distributor_status,
    get_personal_pv,
    get_team_pv,
    is_active_distributor as is_context_active_distributor,
)


BONUS_PLAN_DOCTYPE = "Bonus Plan"
BONUS_LEDGER_DOCTYPE = "Bonus Ledger"
BONUS_QUALIFICATION_LOG_DOCTYPE = "Bonus Qualification Log"


# ---------------------------------------------------------------------------
# Plan lookup
# ---------------------------------------------------------------------------

def get_active_bonus_plans(bonus_type=None, plan_type=None, date=None):
    """Return all active Bonus Plan documents, optionally filtered by type."""
    filters = {"status": "Active", "docstatus": ["!=", 2]}
    if bonus_type:
        filters["bonus_type"] = bonus_type

    plans = frappe.get_all(
        BONUS_PLAN_DOCTYPE,
        filters=filters,
        fields=[
            "name",
            "bonus_name",
            "bonus_type",
            "applies_to_plan_type",
            "bonus_percent",
            "bonus_amount",
            "minimum_rank",
            "minimum_personal_pv",
            "minimum_team_pv",
            # Fast Start fields
            "fast_start_window_days",
            "fast_start_min_direct_sponsors",
            # Matching fields
            "matching_max_levels",
            # Generation fields
            "generation_boundary_rank",
            # Recurring (Car / Lifestyle) fields
            "minimum_consecutive_months",
            "recurring_monthly_amount",
            # Contest fields
            "contest_start_date",
            "contest_end_date",
            "contest_goal_type",
            "contest_goal_value",
            "contest_description",
        ],
    )

    return [
        plan
        for plan in plans
        if bonus_plan_applies_to_plan_type(plan, plan_type)
    ]


def bonus_plan_applies_to_plan_type(plan, plan_type):
    applies_to = plan.get("applies_to_plan_type")
    if not applies_to or applies_to in ("All", "Any"):
        return True

    return not plan_type or applies_to == plan_type


# ---------------------------------------------------------------------------
# Distributor helpers
# ---------------------------------------------------------------------------

def get_distributor_plan_type(distributor, scheme=None, distributor_doctype=None):
    return get_context_distributor_plan_type(
        distributor,
        scheme=scheme,
        distributor_doctype=distributor_doctype,
    )


def is_active_distributor(distributor, scheme=None, distributor_doctype=None):
    return is_context_active_distributor(
        distributor,
        scheme=scheme,
        distributor_doctype=distributor_doctype,
    )


def distributor_qualifies_for_plan(distributor, plan, scheme=None, distributor_doctype=None):
    """Check generic qualification: active status, rank, personal PV and team PV."""
    if not is_active_distributor(
        distributor,
        scheme=scheme,
        distributor_doctype=distributor_doctype,
    ):
        return False

    member = get_distributor_status(
        distributor,
        scheme=scheme,
        distributor_doctype=distributor_doctype,
    )

    if plan.get("minimum_rank") and not has_minimum_rank(
        member.current_rank,
        plan.minimum_rank,
    ):
        return False

    if flt(plan.get("minimum_personal_pv")):
        if get_personal_pv(
            distributor,
            scheme=scheme,
            distributor_doctype=distributor_doctype,
        ) < flt(plan.minimum_personal_pv):
            return False

    if flt(plan.get("minimum_team_pv")):
        if get_team_pv(
            distributor,
            scheme=scheme,
            distributor_doctype=distributor_doctype,
        ) < flt(plan.minimum_team_pv):
            return False

    return True


def has_minimum_rank(current_rank, minimum_rank):
    if not minimum_rank:
        return True

    if not current_rank:
        return False

    priorities = frappe.db.get_all(
        "Rank",
        filters={"name": ["in", [current_rank, minimum_rank]]},
        fields=["name", "priority"],
    )
    priority_by_rank = {row.name: row.priority for row in priorities}

    current_priority = priority_by_rank.get(current_rank)
    minimum_priority = priority_by_rank.get(minimum_rank)
    if current_priority is None or minimum_priority is None:
        return False

    return current_priority >= minimum_priority


# ---------------------------------------------------------------------------
# Bonus amount calculation
# ---------------------------------------------------------------------------

def get_bonus_amount(plan, base_amount=0):
    """Return the payout amount – fixed amount takes precedence over percent."""
    fixed_amount = flt(plan.get("bonus_amount"))
    if fixed_amount:
        return fixed_amount

    return flt(base_amount) * flt(plan.get("bonus_percent")) / 100


# ---------------------------------------------------------------------------
# Bonus Ledger creation
# ---------------------------------------------------------------------------

def create_bonus_ledger(
    plan,
    earning_distributor,
    source_distributor=None,
    source_transaction=None,
    base_amount=0,
    remarks=None,
    unique_key=None,
    submit=True,
    period=None,
    scheme=None,
    distributor_doctype=None,
    transaction_doctype=None,
):
    """Create a Bonus Ledger entry and a Qualification Log.

    If a ledger with the same unique_key already exists the function
    returns ``None`` (idempotent).
    """
    bonus_amount = get_bonus_amount(plan, base_amount=base_amount)
    if bonus_amount <= 0:
        return None

    context = get_bonus_context(scheme=scheme, distributor_doctype=distributor_doctype)
    distributor_doctype = distributor_doctype or context.distributor_doctype
    transaction_doctype = transaction_doctype or context.transaction_doctype

    if bonus_ledger_exists(
        plan.name,
        earning_distributor,
        source_distributor=source_distributor,
        source_transaction=source_transaction,
        unique_key=unique_key,
        distributor_doctype=distributor_doctype,
    ):
        return None

    bonus_category = plan.get("bonus_type") or ""

    ledger = frappe.get_doc(
        {
            "doctype": BONUS_LEDGER_DOCTYPE,
            "earning_distributor_type": distributor_doctype,
            "earning_distributor": earning_distributor,
            "source_distributor_type": distributor_doctype,
            "source_distributor": source_distributor,
            "source_transaction_type": transaction_doctype,
            "source_transaction": source_transaction,
            "bonus_type": plan.name,
            "bonus_category": bonus_category,
            "bonus_percent": plan.get("bonus_percent"),
            "bonus_amount": bonus_amount,
            "posting_date": nowdate(),
            "period": period or nowdate()[:7],
            "status": "Pending",
            "wallet_posted": 0,
            "remarks": remarks or make_bonus_remarks(plan, unique_key=unique_key),
        }
    )
    ledger.insert(ignore_permissions=True)

    if submit:
        ledger.flags.ignore_permissions = True
        ledger.submit()

    create_qualification_log(
        plan=plan,
        distributor=earning_distributor,
        bonus_amount=bonus_amount,
        status="Paid" if submit else "Qualified",
        remarks=remarks,
        period=period or nowdate()[:7],
        distributor_doctype=distributor_doctype,
    )

    return ledger


def bonus_ledger_exists(
    plan_name,
    earning_distributor,
    source_distributor=None,
    source_transaction=None,
    unique_key=None,
    distributor_doctype=None,
):
    filters = {
        "bonus_type": plan_name,
        "earning_distributor_type": distributor_doctype or "UL Distributor",
        "earning_distributor": earning_distributor,
        "docstatus": ["!=", 2],
    }

    if source_transaction:
        filters["source_transaction"] = source_transaction

    if source_distributor:
        filters["source_distributor"] = source_distributor

    if unique_key:
        filters["remarks"] = ["like", f"%{unique_key}%"]

    return frappe.db.exists(BONUS_LEDGER_DOCTYPE, filters)


# ---------------------------------------------------------------------------
# Qualification log
# ---------------------------------------------------------------------------

def create_qualification_log(
    plan,
    distributor,
    bonus_amount,
    status,
    remarks=None,
    period=None,
    evaluation_data=None,
    scheme=None,
    distributor_doctype=None,
):
    """Persist Bonus Qualification Log for audit trail."""
    bonus_category = plan.get("bonus_type") or ""
    context = get_bonus_context(scheme=scheme, distributor_doctype=distributor_doctype)
    distributor_doctype = distributor_doctype or context.distributor_doctype

    if frappe.db.exists(
        BONUS_QUALIFICATION_LOG_DOCTYPE,
        {
            "distributor_type": distributor_doctype,
            "bonus_plan": plan.name,
            "distributor": distributor,
            "status": status,
            "period": period,
        },
    ):
        return None

    eval_json = ""
    if evaluation_data:
        try:
            eval_json = json.dumps(evaluation_data, default=str)
        except Exception:
            eval_json = str(evaluation_data)

    return frappe.get_doc(
        {
            "doctype": BONUS_QUALIFICATION_LOG_DOCTYPE,
            "distributor_type": distributor_doctype,
            "distributor": distributor,
            "bonus_plan": plan.name,
            "bonus_category": bonus_category,
            "qualified_on": getdate(),
            "status": status,
            "bonus_amount": bonus_amount,
            "period": period or nowdate()[:7],
            "evaluation_data": eval_json,
            "remarks": remarks,
        }
    ).insert(ignore_permissions=True)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_bonus_remarks(plan, unique_key=None):
    label = plan.get("bonus_name") or plan.get("bonus_type") or plan.name
    if unique_key:
        return f"{label} | {unique_key}"

    return label


def get_consecutive_rank_months(distributor, minimum_rank, scheme=None, distributor_doctype=None):
    """Return the number of consecutive months (ending with the current month)
    that the distributor has held at least *minimum_rank*.

    Checks Bonus Qualification Logs of type Car Bonus / Lifestyle Bonus
    or, if none exist, walks UL Rank Logs backwards.
    """
    from frappe.utils import add_months, getdate, nowdate

    context = get_bonus_context(scheme=scheme, distributor_doctype=distributor_doctype)
    current_rank = frappe.db.get_value(context.distributor_doctype, distributor, "current_rank")
    if not has_minimum_rank(current_rank, minimum_rank):
        return 0

    # Walk backwards through monthly periods
    consecutive = 0
    period_date = getdate(nowdate())

    for _i in range(36):  # cap at 3 years
        period_str = str(period_date)[:7]  # e.g. "2026-06"

        # Check if a qualification log exists for this period
        qualified = frappe.db.exists(
            BONUS_QUALIFICATION_LOG_DOCTYPE,
                {
                    "distributor_type": context.distributor_doctype,
                    "distributor": distributor,
                "bonus_category": ["in", ["Car Bonus", "Lifestyle Bonus"]],
                "period": period_str,
                "status": ["in", ["Qualified", "Paid"]],
            },
        )

        if qualified:
            consecutive += 1
        else:
            # For the current month we always count it (it hasn't been logged yet)
            if _i == 0:
                consecutive += 1
            else:
                break

        period_date = add_months(period_date, -1)

    return consecutive
