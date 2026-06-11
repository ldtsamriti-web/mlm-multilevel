import frappe
from frappe.utils import cint, flt, nowdate

from mlm_multilevel.bonus.context import get_active_distributors, get_bonus_context
from mlm_multilevel.bonus.engine import (
    create_bonus_ledger,
    create_qualification_log,
    distributor_qualifies_for_plan,
    get_active_bonus_plans,
    get_consecutive_rank_months,
    get_distributor_plan_type,
)


def process_monthly_lifestyle_bonus(period=None, scheme=None):
    """Lifestyle Bonus — recurring monthly bonus for qualifying rank holders.

    Identical flow to Car Bonus but uses the 'Lifestyle Bonus' type.
    A distributor must:
      1. Be active and meet the plan's minimum rank / PV criteria.
      2. Have maintained the qualifying rank for at least
         ``minimum_consecutive_months`` (defaults to 1).

    The payout is either ``recurring_monthly_amount`` (if set on the plan)
    or the plan's standard ``bonus_amount`` / ``bonus_percent``.
    """
    period = period or nowdate()[:7]
    context = get_bonus_context(scheme=scheme)
    distributors = get_active_distributors(scheme=context.name, pluck="name")

    for distributor in distributors:
        plan_type = get_distributor_plan_type(distributor, scheme=context.name)
        for plan in get_active_bonus_plans("Lifestyle Bonus", plan_type=plan_type):
            if not distributor_qualifies_for_plan(distributor, plan, scheme=context.name):
                continue

            # ---- Consecutive-month check ----
            min_months = cint(plan.get("minimum_consecutive_months")) or 1
            if plan.get("minimum_rank"):
                consecutive = get_consecutive_rank_months(
                    distributor, plan.minimum_rank, scheme=context.name
                )
                if consecutive < min_months:
                    create_qualification_log(
                        plan=plan,
                        distributor=distributor,
                        bonus_amount=0,
                        status="Failed",
                        remarks=(
                            f"Only {consecutive} consecutive months at rank "
                            f"{plan.minimum_rank} (need {min_months})"
                        ),
                        period=period,
                        evaluation_data={
                            "consecutive_months": consecutive,
                            "required_months": min_months,
                            "minimum_rank": plan.minimum_rank,
                        },
                        scheme=context.name,
                    )
                    continue

            # ---- Determine payout ----
            recurring = flt(plan.get("recurring_monthly_amount"))
            if recurring > 0:
                plan_copy = dict(plan)
                plan_copy["bonus_amount"] = recurring
                plan_copy["bonus_percent"] = 0
                effective_plan = frappe._dict(plan_copy)
            else:
                effective_plan = plan

            unique_key = f"lifestyle:{period}"
            create_bonus_ledger(
                plan=effective_plan,
                earning_distributor=distributor,
                source_distributor=distributor,
                remarks=f"Monthly Lifestyle Bonus for {period} | {unique_key}",
                unique_key=unique_key,
                period=period,
                scheme=context.name,
            )
