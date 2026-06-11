// Copyright (c) 2026, samriti and contributors
// For license information, please see license.txt

frappe.ui.form.on("Bonus Plan", {
    refresh(frm) {
        frm.trigger("toggle_bonus_type_sections");
    },

    bonus_type(frm) {
        frm.trigger("toggle_bonus_type_sections");
    },

    toggle_bonus_type_sections(frm) {
        const bt = frm.doc.bonus_type || "";

        // Fast Start section
        frm.toggle_display("section_break_fast_start", bt === "Fast Start");
        frm.toggle_display("fast_start_window_days", bt === "Fast Start");
        frm.toggle_display("fast_start_min_direct_sponsors", bt === "Fast Start");

        // Matching section
        frm.toggle_display("section_break_matching", bt === "Matching");
        frm.toggle_display("matching_max_levels", bt === "Matching");

        // Generation section
        frm.toggle_display("section_break_generation", bt === "Generation");
        frm.toggle_display("generation_boundary_rank", bt === "Generation");

        // Recurring (Car / Lifestyle) section
        const isRecurring = ["Car Bonus", "Lifestyle Bonus"].includes(bt);
        frm.toggle_display("section_break_recurring", isRecurring);
        frm.toggle_display("minimum_consecutive_months", isRecurring);
        frm.toggle_display("recurring_monthly_amount", isRecurring);

        // Contest section
        frm.toggle_display("section_break_contest", bt === "Contest Bonus");
        frm.toggle_display("contest_start_date", bt === "Contest Bonus");
        frm.toggle_display("contest_end_date", bt === "Contest Bonus");
        frm.toggle_display("column_break_contest", bt === "Contest Bonus");
        frm.toggle_display("contest_goal_type", bt === "Contest Bonus");
        frm.toggle_display("contest_goal_value", bt === "Contest Bonus");
        frm.toggle_display("contest_description", bt === "Contest Bonus");
    },
});
