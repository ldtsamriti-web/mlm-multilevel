// Copyright (c) 2026, samriti and contributors
// For license information, please see license.txt

frappe.ui.form.on("UL Payout Request", {
	refresh(frm) {
		if (frm.is_new()) {
			frm.set_value("request_date", frappe.datetime.now_datetime());
		}

		frm.set_query("wallet", () => {
			return { filters: { distributor: frm.doc.distributor } };
		});

		if (frm.doc.wallet) {
			frm.trigger("show_wallet_balance");
		}

		frm.trigger("payout_method");
	},

	distributor(frm) {
		if (!frm.doc.distributor) {
			frm.set_value("wallet", "");
			frm.set_df_property("request_amount", "description", "");
			return;
		}

		frm.set_query("wallet", () => {
			return { filters: { distributor: frm.doc.distributor } };
		});

		frappe.db.get_value(
			"UL Wallet",
			{ distributor: frm.doc.distributor },
			["name", "current_balance"],
			(r) => {
				if (r && r.name) {
					frm.set_value("wallet", r.name);
					frm.__wallet_balance = flt(r.current_balance);
					frm.trigger("show_wallet_balance");
				} else {
					frappe.msgprint("No UL wallet found for this distributor.");
				}
			}
		);
	},

	wallet(frm) {
		frm.trigger("show_wallet_balance");
	},

	show_wallet_balance(frm) {
		if (!frm.doc.wallet) return;

		frappe.db.get_value("UL Wallet", frm.doc.wallet, "current_balance", (r) => {
			if (!r) return;

			frm.__wallet_balance = flt(r.current_balance);
			frm.set_df_property(
				"request_amount",
				"description",
				`<span style="color:green; font-weight:bold;">
					Available Balance: INR ${frappe.utils.fmt_money(r.current_balance)}
				</span>`
			);
		});
	},

	request_amount(frm) {
		frm.trigger("calculate_net_amount");
		frm.trigger("validate_balance");
	},

	charges(frm) {
		frm.trigger("calculate_net_amount");
	},

	calculate_net_amount(frm) {
		const request = flt(frm.doc.request_amount) || 0;
		const charges = flt(frm.doc.charges) || 0;
		frm.set_value("net_amount", request - charges);
	},

	validate_balance(frm) {
		if (!frm.doc.wallet || !frm.doc.request_amount) return;

		const available = frm.__wallet_balance || 0;
		const requested = flt(frm.doc.request_amount);

		if (requested > available) {
			frm.set_df_property(
				"request_amount",
				"description",
				`<span style="color:red; font-weight:bold;">
					Insufficient Balance. Available: INR ${frappe.utils.fmt_money(available)}.
				</span>`
			);
			frappe.msgprint({
				title: __("Insufficient Balance"),
				message: __(
					`Available balance is <b>INR ${frappe.utils.fmt_money(available)}</b>. Please reduce the withdrawal amount.`
				),
				indicator: "red",
			});
			frm.set_value("request_amount", 0);
		} else {
			frm.trigger("show_wallet_balance");
		}
	},

	payout_method(frm) {
		frm.toggle_reqd("upi_id", frm.doc.payout_method === "UPI");
		frm.toggle_reqd("bank_account", frm.doc.payout_method === "Bank");
		frm.toggle_display("upi_id", frm.doc.payout_method === "UPI");
		frm.toggle_display("bank_account", frm.doc.payout_method === "Bank");
	},
});
