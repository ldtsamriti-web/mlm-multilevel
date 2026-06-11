// Copyright (c) 2026, samriti and contributors
// For license information, please see license.txt

frappe.ui.form.on("UL Distributor", {
	refresh(frm) {
		if (frm.is_new()) return;

		frm.add_custom_button("Share Registration Link", () => {
			const referral_link = `${window.location.origin}/ul_register?ref=${frm.doc.name}`;
			navigator.clipboard.writeText(referral_link);
			frappe.show_alert({
				message: "Joining link copied",
				indicator: "green",
			});
		});

		$(".mlm-dashboard-links").remove();

		frm.dashboard.add_section(`
			<div class="mlm-dashboard-links" style="padding:10px;">

				<!-- Stats Row - 4 expanded cards -->
				<div style="display:grid; grid-template-columns:repeat(4,1fr); gap:12px; margin-bottom:16px;">
					<div style="background:#f8f9fa; border-radius:8px; padding:18px 20px;">
						<div style="font-size:14px; color:#333; margin-bottom:8px;">💰 Wallet</div>
						<div style="font-size:28px; font-weight:700; color:#2e7d32;">
							₹${frm.doc.wallet_balance || 0}
						</div>
					</div>
					<div style="background:#f8f9fa; border-radius:8px; padding:18px 20px;">
						<div style="font-size:14px; color:#333; margin-bottom:8px;">🏆 Rank</div>
						<div style="font-size:28px; font-weight:700; color:#1565c0;">
							${frm.doc.current_rank || "STR"}
						</div>
					</div>
					<div style="background:#f8f9fa; border-radius:8px; padding:18px 20px;">
						<div style="font-size:14px; color:#333; margin-bottom:8px;">👥 Direct</div>
						<div style="font-size:28px; font-weight:700;">
							<span class="mlm-direct-count">-</span>
						</div>
					</div>
					<div style="background:#f8f9fa; border-radius:8px; padding:18px 20px;">
						<div style="font-size:14px; color:#333; margin-bottom:8px;">👨‍👩‍👧‍👦 Total</div>
						<div style="font-size:28px; font-weight:700;">
							<span class="mlm-total-count">-</span>
						</div>
					</div>
				</div>

				<!-- Quick Links Row - 6 icons full width -->
				<div style="
					display:grid;
					grid-template-columns:repeat(6,1fr);
					gap:8px;
					border-top:1px solid #eee;
					padding-top:14px;
					padding-bottom:10px;
				">
					<a href="/ml_dashboard?distributor=${frm.doc.name}" target="_blank"
						style="display:flex; flex-direction:column; align-items:center; gap:8px; padding:16px 8px; border-radius:8px; background:#f8f9fa; text-decoration:none; color:#333; text-align:center;">
						<span style="font-size:24px;">🏠</span>
						<span style="font-size:15px; font-weight:600;">Dashboard</span>
					</a>
					<a href="/ml_genealogy?distributor=${frm.doc.name}" target="_blank"
						style="display:flex; flex-direction:column; align-items:center; gap:8px; padding:16px 8px; border-radius:8px; background:#f8f9fa; text-decoration:none; color:#333; text-align:center;">
						<span style="font-size:24px;">🌳</span>
						<span style="font-size:15px; font-weight:600;">Network Tree</span>
					</a>
					<a href="/ml_wallet?distributor=${frm.doc.name}" target="_blank"
						style="display:flex; flex-direction:column; align-items:center; gap:8px; padding:16px 8px; border-radius:8px; background:#f8f9fa; text-decoration:none; color:#333; text-align:center;">
						<span style="font-size:24px;">💰</span>
						<span style="font-size:15px; font-weight:600;">Wallet</span>
					</a>
					<a href="/ml_commissions?distributor=${frm.doc.name}" target="_blank"
						style="display:flex; flex-direction:column; align-items:center; gap:8px; padding:16px 8px; border-radius:8px; background:#f8f9fa; text-decoration:none; color:#333; text-align:center;">
						<span style="font-size:24px;">🧾</span>
						<span style="font-size:15px; font-weight:600;">Commissions</span>
					</a>
					<a href="/ml_payouts?distributor=${frm.doc.name}" target="_blank"
						style="display:flex; flex-direction:column; align-items:center; gap:8px; padding:16px 8px; border-radius:8px; background:#f8f9fa; text-decoration:none; color:#333; text-align:center;">
						<span style="font-size:24px;">💸</span>
						<span style="font-size:15px; font-weight:600;">Payouts</span>
					</a>
					<a href="/ml_rank_history?distributor=${frm.doc.name}" target="_blank"
						style="display:flex; flex-direction:column; align-items:center; gap:8px; padding:16px 8px; border-radius:8px; background:#f8f9fa; text-decoration:none; color:#333; text-align:center;">
						<span style="font-size:24px;">🏆</span>
						<span style="font-size:15px; font-weight:600;">Rank History</span>
					</a>
				</div>

			</div>
		`);

		frappe.call({
			method: "mlm_multilevel.api.dashboard.get_summary",
			args: { distributor: frm.doc.name },
			callback: (r) => {
				const data = r?.message || {};
				$(".mlm-direct-count").text(data.direct_downline_count ?? 0);
				$(".mlm-total-count").text(data.total_downline_count ?? 0);
			},
		});
	},
});