# Copyright (c) 2026, samriti and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document


class KYCVerification(Document):

    def on_update(self):

        if self.verification_status == "Approved":
            self.approve_kyc()

        elif self.verification_status == "Rejected":
            self.reject_kyc()

    def approve_kyc(self):

        distributor = frappe.get_doc(
            "UL Distributor",
            self.distributor
        )

        for row in distributor.distributor_kyc:

            if row.name == self.kyc_row_name:

                row.verified = 1
                row.verification_status = "Approved"
                row.verified_by = frappe.session.user
                row.verified_on = frappe.utils.now()

        distributor.save(ignore_permissions=True)

    def reject_kyc(self):

        distributor = frappe.get_doc(
            "UL Distributor",
            self.distributor
        )

        for row in distributor.distributor_kyc:

            if row.name == self.kyc_row_name:

                row.verified = 0
                row.verification_status = "Rejected"
                row.rejection_reason = self.rejection_reason

        distributor.save(ignore_permissions=True)