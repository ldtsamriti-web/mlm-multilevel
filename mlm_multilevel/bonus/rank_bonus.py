import frappe

from mlm_multilevel.bonus.context import get_bonus_context
from mlm_multilevel.bonus.engine import (
    create_bonus_ledger,
    create_qualification_log,
    distributor_qualifies_for_plan,
    get_active_bonus_plans,
    get_distributor_plan_type,
)


def process_rank_advancement_bonus(distributor, new_rank, rank_log=None, scheme=None):
    """One-time bonus paid when a distributor achieves a new rank (promotion).

    Called from ``create_ul_rank_log`` when ``change_type == 'Promotion'``.
    Each (distributor, rank, plan) combination is paid at most once because
    ``create_bonus_ledger`` is idempotent via ``unique_key``.
    """
    context = get_bonus_context(scheme=scheme)
    plan_type = get_distributor_plan_type(distributor, scheme=context.name)

    for plan in get_active_bonus_plans("Rank Advancement", plan_type=plan_type):
        # If the plan targets a specific rank, only pay for that exact rank
        if plan.minimum_rank and plan.minimum_rank != new_rank:
            continue

        if not distributor_qualifies_for_plan(distributor, plan, scheme=context.name):
            continue

        unique_key = f"rank:{new_rank}"
        create_bonus_ledger(
            plan=plan,
            earning_distributor=distributor,
            source_distributor=distributor,
            remarks=f"Rank Advancement Bonus for {new_rank} | {unique_key}",
            unique_key=unique_key,
            scheme=context.name,
        )

        # Also log the rank log reference for full audit trail
        if rank_log:
            create_qualification_log(
                plan=plan,
                distributor=distributor,
                bonus_amount=0,  # real amount is on the ledger
                status="Paid",
                remarks=f"Triggered by Rank Log {rank_log.name if hasattr(rank_log, 'name') else rank_log}",
                scheme=context.name,
                evaluation_data={
                    "new_rank": new_rank,
                    "rank_log": (
                        rank_log.name if hasattr(rank_log, "name") else str(rank_log)
                    ),
                },
            )
