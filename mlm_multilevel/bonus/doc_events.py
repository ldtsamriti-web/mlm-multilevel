"""Document event handlers for the Bonus module.

Registered in hooks.py under ``doc_events``.
"""
import frappe

from mlm_multilevel.bonus.fast_start_bonus import process_fast_start_bonus


def on_distributor_after_insert(doc, method):
    """When a new UL Distributor is created, check if their sponsor now
    qualifies for a Fast Start bonus (the sponsor may have just gained
    their Nth direct enrolment).
    """
    if doc.sponsor:
        try:
            process_fast_start_bonus(doc.sponsor)
        except Exception:
            frappe.log_error(
                frappe.get_traceback(),
                f"Fast Start Bonus error for sponsor {doc.sponsor}",
            )


def on_distributor_update(doc, method):
    """When a distributor is updated (e.g. activated), re-evaluate
    fast start eligibility for their sponsor.
    """
    if doc.sponsor and doc.status == "Active" and doc.is_active:
        try:
            process_fast_start_bonus(doc.sponsor)
        except Exception:
            frappe.log_error(
                frappe.get_traceback(),
                f"Fast Start Bonus error for sponsor {doc.sponsor}",
            )
