import frappe
from frappe.utils import cint

from mlm_multilevel.bonus.context import get_bonus_context, get_sponsor
from mlm_multilevel.bonus.engine import (
    create_bonus_ledger,
    distributor_qualifies_for_plan,
    get_active_bonus_plans,
    get_distributor_plan_type,
    is_active_distributor,
)


def process_matching_bonus(commission_ledger, scheme=None):
    """Matching Bonus — percentage of commissions earned by the sponsored
    downline, paid to one or more sponsor levels up.

    Called from ``ULCommissionLedger.on_submit()``.

    - ``matching_max_levels`` on the plan controls how many sponsor levels
      up the bonus cascades (default 1 = direct sponsor only).
    - At each level, the plan's ``bonus_percent`` is applied on the
      commission_ledger's ``commission_amount``.
    """
    context = get_bonus_context(scheme=scheme)
    source_earner = commission_ledger.earning_distributor
    if context.name == "binary":
        source_earner = commission_ledger.distributor

    # Walk up the sponsor chain
    current = source_earner
    level = 0

    while current:
        sponsor = get_sponsor(current, scheme=context.name)
        if not sponsor:
            break

        level += 1

        if not is_active_distributor(sponsor, scheme=context.name):
            current = sponsor
            continue

        plan_type = get_distributor_plan_type(sponsor, scheme=context.name)
        for plan in get_active_bonus_plans("Matching", plan_type=plan_type):
            max_levels = cint(plan.get("matching_max_levels")) or 1
            if level > max_levels:
                continue

            if not distributor_qualifies_for_plan(sponsor, plan, scheme=context.name):
                continue

            unique_key = f"matching:{commission_ledger.name}:L{level}"
            create_bonus_ledger(
                plan=plan,
                earning_distributor=sponsor,
                source_distributor=source_earner,
                source_transaction=commission_ledger.source_transaction,
                base_amount=commission_ledger.commission_amount,
                remarks=(
                    f"Matching Bonus (level {level}) on commission "
                    f"{commission_ledger.name} from {source_earner} | {unique_key}"
                ),
                unique_key=unique_key,
                scheme=context.name,
            )

        current = sponsor
