// Copyright (c) 2026, samriti and contributors
// For license information, please see license.txt

frappe.ui.form.on("ML Distributor", {
	refresh(frm) {
		if (frm.is_new()) return;

		frm.add_custom_button("Share Registration Link", () => {
			const referral_link = `${window.location.origin}/welcome/new?ref=${frm.doc.name}`;
			navigator.clipboard.writeText(referral_link);
			frappe.show_alert({
				message: "Joining link copied",
				indicator: "green",
			});
		});

		$(".mlm-dashboard-links").remove();

		frm.dashboard.add_section(`
			<div class="mlm-dashboard-links" style="padding:10px;">

				<!-- Stats Row -->
				<div style="display:flex; gap:20px; flex-wrap:wrap; margin-bottom:12px;">
					<div>
						<div style="font-size:11px;color:#888;">💰 Wallet</div>
						<div style="font-size:16px;font-weight:700;color:#2e7d32;">
							₹${frm.doc.wallet_balance || 0}
						</div>
					</div>
					<div>
						<div style="font-size:11px;color:#888;">🏆 Rank</div>
						<div style="font-size:16px;font-weight:700;color:#1565c0;">
							${frm.doc.current_rank || "STR"}
						</div>
					</div>
					<div>
						<div style="font-size:11px;color:#888;">👤 Sponsor</div>
						<div style="font-size:16px;font-weight:700;">
							${frm.doc.sponsor || "-"}
						</div>
					</div>
				</div>

				<!-- Quick Links Row -->
				<div style="display:flex; gap:20px; flex-wrap:wrap; border-top:1px solid #eee; padding-top:10px;">
					<a href="/ml_genealogy?distributor=${frm.doc.name}" target="_blank">
						🌳 Network Tree
					</a>
				</div>

			</div>
		`);
	},
});
