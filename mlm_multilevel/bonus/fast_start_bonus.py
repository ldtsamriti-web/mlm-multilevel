import frappe
from frappe.utils import add_days, cint, getdate, nowdate

from mlm_multilevel.bonus.context import (
    get_active_direct_count,
    get_active_distributors,
    get_bonus_context,
)
from mlm_multilevel.bonus.engine import (
    create_bonus_ledger,
    create_qualification_log,
    distributor_qualifies_for_plan,
    get_active_bonus_plans,
    get_distributor_plan_type,
)


# Default fall-backs when the Bonus Plan fields are empty
DEFAULT_WINDOW_DAYS = 30
DEFAULT_MIN_DIRECT_SPONSORS = 3


def process_fast_start_bonus(distributor, scheme=None):
    """Award Fast Start Bonus to a distributor who meets early milestones
    within the configured time window after enrollment.

    This is typically called
      - from a doc_event on UL Distributor (after_insert / on_update), or
      - from the daily scheduler to sweep all recent joiners.
    """
    context = get_bonus_context(scheme=scheme)
    member = frappe.db.get_value(
        context.distributor_doctype,
        distributor,
        ["join_date"],
        as_dict=True,
    )
    if not member or not member.join_date:
        return

    plan_type = get_distributor_plan_type(distributor, scheme=context.name)

    for plan in get_active_bonus_plans("Fast Start", plan_type=plan_type):
        window_days = cint(plan.get("fast_start_window_days")) or DEFAULT_WINDOW_DAYS
        min_sponsors = (
            cint(plan.get("fast_start_min_direct_sponsors"))
            or DEFAULT_MIN_DIRECT_SPONSORS
        )

        # ---- Time-window check ----
        deadline = add_days(member.join_date, window_days)
        if getdate(nowdate()) > deadline:
            # Log a failed qualification so we can see why it was skipped
            create_qualification_log(
                plan=plan,
                distributor=distributor,
                bonus_amount=0,
                status="Failed",
                remarks=f"Outside {window_days}-day window (joined {member.join_date})",
                period=nowdate()[:7],
                evaluation_data={
                    "join_date": str(member.join_date),
                    "window_days": window_days,
                    "deadline": str(deadline),
                    "today": nowdate(),
                },
                scheme=context.name,
            )
            continue

        # ---- Generic qualification (rank / PV) ----
        if not distributor_qualifies_for_plan(distributor, plan, scheme=context.name):
            continue

        # ---- Direct sponsor count ----
        active_directs = get_active_direct_count(distributor, scheme=context.name)
        if active_directs < min_sponsors:
            continue

        # ---- Award bonus ----
        unique_key = f"fast-start:{distributor}"
        create_bonus_ledger(
            plan=plan,
            earning_distributor=distributor,
            source_distributor=distributor,
            remarks=(
                f"Fast Start Bonus for {active_directs} direct active sponsors "
                f"within {window_days} days | {unique_key}"
            ),
            unique_key=unique_key,
            scheme=context.name,
        )


def sweep_fast_start_bonuses(scheme=None):
    """Daily sweep: check all distributors who joined within the last 90 days
    and may now qualify for a Fast Start bonus (e.g. a new signup just pushed
    them over the threshold).
    """
    context = get_bonus_context(scheme=scheme)
    recent = get_active_distributors(scheme=context.name, pluck="name")
    for distributor in recent:
        join_date = frappe.db.get_value(context.distributor_doctype, distributor, "join_date")
        if not join_date or getdate(join_date) < getdate(add_days(nowdate(), -90)):
            continue

        process_fast_start_bonus(distributor, scheme=context.name)
