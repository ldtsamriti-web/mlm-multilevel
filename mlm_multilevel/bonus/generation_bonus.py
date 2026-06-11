import frappe
from frappe.utils import flt, nowdate

from mlm_multilevel.bonus.context import (
    get_active_distributors,
    get_bonus_context,
    get_personal_pv,
    get_sponsor,
    get_sponsor_downline,
)
from mlm_multilevel.bonus.engine import (
    create_bonus_ledger,
    create_qualification_log,
    distributor_qualifies_for_plan,
    get_active_bonus_plans,
    get_distributor_plan_type,
    has_minimum_rank,
)


def process_monthly_generation_bonus(period=None, scheme=None):
    """Generation Bonus — percentage of all PV volume generated below a
    certain rank boundary in the entire downline.

    Runs monthly via scheduler. For each active distributor who holds
    at least the plan's minimum rank, we compute the total "generation
    volume" (volume below the next same-rank distributor in each branch)
    and pay a percentage.

    The boundary rank comes from ``plan.generation_boundary_rank``
    (falling back to ``plan.minimum_rank`` for backward compatibility).
    """
    period = period or nowdate()[:7]
    context = get_bonus_context(scheme=scheme)
    distributors = get_active_distributors(
        scheme=context.name,
        fields=["name", "current_rank"],
    )

    for distributor in distributors:
        plan_type = get_distributor_plan_type(distributor.name, scheme=context.name)
        for plan in get_active_bonus_plans("Generation", plan_type=plan_type):
            boundary_rank = (
                plan.get("generation_boundary_rank") or plan.get("minimum_rank")
            )
            if not boundary_rank:
                continue

            if not distributor_qualifies_for_plan(distributor.name, plan, scheme=context.name):
                continue

            generation_volume = get_generation_volume(
                distributor.name,
                boundary_rank=boundary_rank,
                scheme=context.name,
            )
            if generation_volume <= 0:
                # Log a failed qualification
                create_qualification_log(
                    plan=plan,
                    distributor=distributor.name,
                    bonus_amount=0,
                    status="Failed",
                    remarks=f"Zero generation volume for {period}",
                    period=period,
                    evaluation_data={
                        "boundary_rank": boundary_rank,
                        "generation_volume": generation_volume,
                    },
                    scheme=context.name,
                )
                continue

            unique_key = f"generation:{period}"
            create_bonus_ledger(
                plan=plan,
                earning_distributor=distributor.name,
                source_distributor=distributor.name,
                base_amount=generation_volume,
                remarks=(
                    f"Generation Bonus for {period} on PV {generation_volume} "
                    f"| {unique_key}"
                ),
                unique_key=unique_key,
                period=period,
                scheme=context.name,
            )


def get_generation_volume(distributor, boundary_rank, scheme=None):
    """Sum PV for all downline members below *distributor* until we hit
    another distributor who holds *boundary_rank* (or higher).  Those
    high-rank distributors act as "walls" — their sub-trees are excluded.
    """
    volume = 0
    blocked_roots = set()
    context = get_bonus_context(scheme=scheme)

    for row in get_sponsor_downline(distributor, scheme=context.name):
        member = row.get("distributor")
        if is_below_blocked_root(member, blocked_roots, scheme=context.name):
            continue

        rank = frappe.db.get_value(context.distributor_doctype, member, "current_rank")
        if has_minimum_rank(rank, boundary_rank):
            blocked_roots.add(member)
            continue

        volume += flt(get_member_credit_pv(member, scheme=context.name))

    return volume


def is_below_blocked_root(member, blocked_roots, scheme=None):
    """Walk up the sponsor chain to see if *member* is underneath any
    blocked root.
    """
    context = get_bonus_context(scheme=scheme)
    current = get_sponsor(member, scheme=context.name)
    while current:
        if current in blocked_roots:
            return True

        current = get_sponsor(current, scheme=context.name)

    return False


def get_member_credit_pv(distributor, scheme=None):
    return get_personal_pv(distributor, scheme=scheme)
