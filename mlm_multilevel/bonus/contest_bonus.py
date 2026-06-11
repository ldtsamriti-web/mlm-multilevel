import frappe
from frappe.utils import flt, getdate, nowdate

from mlm_multilevel.bonus.context import (
    get_active_direct_count,
    get_active_distributors,
    get_bonus_context,
    get_personal_pv,
    get_sponsor_downline,
    get_team_pv,
)
from mlm_multilevel.bonus.engine import (
    create_bonus_ledger,
    create_qualification_log,
    distributor_qualifies_for_plan,
    get_active_bonus_plans,
    get_distributor_plan_type,
)


def process_contest_bonus(period=None, scheme=None):
    """Contest & Incentive Bonuses — time-boxed, admin-configured bonus
    programs.

    Each Contest Bonus plan defines:
      - ``contest_start_date`` / ``contest_end_date`` — the active window.
      - ``contest_goal_type`` — what metric is evaluated:
            Personal PV | Team PV | Direct Sponsors | Team Size
      - ``contest_goal_value`` — the target threshold.

    Only distributors who meet the goal *and* generic qualification
    (rank, PV) during the active window receive the bonus.
    """
    period = period or nowdate()[:7]
    today = getdate(nowdate())
    context = get_bonus_context(scheme=scheme)

    distributors = get_active_distributors(scheme=context.name, pluck="name")

    for distributor in distributors:
        plan_type = get_distributor_plan_type(distributor, scheme=context.name)
        for plan in get_active_bonus_plans("Contest Bonus", plan_type=plan_type):
            # ---- Date-window check ----
            start_date = plan.get("contest_start_date")
            end_date = plan.get("contest_end_date")

            if start_date and today < getdate(start_date):
                continue  # Contest hasn't started yet

            if end_date and today > getdate(end_date):
                continue  # Contest already ended

            # ---- Generic qualification ----
            if not distributor_qualifies_for_plan(distributor, plan, scheme=context.name):
                continue

            # ---- Goal evaluation ----
            goal_type = plan.get("contest_goal_type")
            goal_value = flt(plan.get("contest_goal_value"))
            actual_value = 0

            if goal_type and goal_value > 0:
                actual_value = _evaluate_goal(distributor, goal_type, scheme=context.name)
                if actual_value < goal_value:
                    create_qualification_log(
                        plan=plan,
                        distributor=distributor,
                        bonus_amount=0,
                        status="Failed",
                        remarks=(
                            f"Contest goal not met: {goal_type} = {actual_value} "
                            f"(need {goal_value})"
                        ),
                        period=period,
                        evaluation_data={
                            "goal_type": goal_type,
                            "goal_value": goal_value,
                            "actual_value": actual_value,
                        },
                        scheme=context.name,
                    )
                    continue

            # ---- Award bonus ----
            unique_key = f"contest:{plan.name}:{period}"
            create_bonus_ledger(
                plan=plan,
                earning_distributor=distributor,
                source_distributor=distributor,
                remarks=(
                    f"Contest/Incentive Bonus ({plan.get('bonus_name') or plan.name}) "
                    f"for {period} | {unique_key}"
                ),
                unique_key=unique_key,
                period=period,
                scheme=context.name,
            )


def _evaluate_goal(distributor, goal_type, scheme=None):
    """Return the current metric value for *distributor*."""
    if goal_type == "Personal PV":
        return flt(get_personal_pv(distributor, scheme=scheme))

    if goal_type == "Team PV":
        return flt(get_team_pv(distributor, scheme=scheme))

    if goal_type == "Direct Sponsors":
        return get_active_direct_count(distributor, scheme=scheme)

    if goal_type == "Team Size":
        return len(get_sponsor_downline(distributor, scheme=scheme))

    return 0
