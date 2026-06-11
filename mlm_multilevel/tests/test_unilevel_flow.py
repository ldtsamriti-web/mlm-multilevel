"""
Test Data Script: Full Unilevel Business Transaction Flow
==========================================================
Run this in bench console:
    exec(open("apps/mlm_multilevel/mlm_multilevel/tests/test_unilevel_flow.py").read())

What it creates:
    1. Rank "STR" (if not exists)
    2. Commission Plan "UL Standard Plan" with 5-level payouts (if not exists)
    3. 5 UL Distributors in a sponsor chain: ROOT → D1 → D2 → D3 → D4
       All set to Active + KYC verified
    4. 1 UL Business Transaction for D4 (amount=10000, PV=10000)
       → Submits it → triggers commission processing

What gets auto-created on submit:
    - UL Volume Ledger (Credit PV for D4)
    - UL Commission Ledger entries for D3 (L1), D2 (L2), D1 (L3), ROOT (L4)
    - UL Wallet Transactions (credits to each upline)
    - Rank updates for upline distributors
"""

import frappe
from frappe.utils import today


# ── Helper ────────────────────────────────────────────────────────────────
def make_if_not_exists(doctype, filters, doc_data):
    if frappe.db.exists(doctype, filters):
        name = frappe.db.get_value(doctype, filters, "name")
        print(f"  ✓ {doctype} '{name}' already exists, skipping")
        return frappe.get_doc(doctype, name)

    doc = frappe.get_doc(doc_data)
    doc.insert(ignore_permissions=True)
    print(f"  ✓ Created {doctype} '{doc.name}'")
    return doc


# ── Step 1: Rank ──────────────────────────────────────────────────────────
print("\n" + "=" * 60)
print("STEP 1: Creating Rank (STR - Starter)")
print("=" * 60)

rank_str = make_if_not_exists(
    "Rank",
    {"rank_code": "STR"},
    {
        "doctype": "Rank",
        "rank_name": "Starter",
        "rank_code": "STR",
        "priority": 1,
        "is_active": 1,
        "min_pv": 0,
        "min_team_pv": 0,
    },
)


# ── Step 2: Commission Plan ──────────────────────────────────────────────
print("\n" + "=" * 60)
print("STEP 2: Creating Unilevel Commission Plan")
print("=" * 60)

plan = make_if_not_exists(
    "Commission Plan",
    {"plan_name": "UL Standard Plan"},
    {
        "doctype": "Commission Plan",
        "plan_name": "UL Standard Plan",
        "plan_type": "Unilevel",
        "status": "Active",
        "default_product_commission_rate": 40,
        "max_payout_depth": 5,
        "max_compression_depth": 10,
        "commission_plan_level": [
            {"level_no": 1, "commission_percent": 10},
            {"level_no": 2, "commission_percent": 7},
            {"level_no": 3, "commission_percent": 5},
            {"level_no": 4, "commission_percent": 3},
            {"level_no": 5, "commission_percent": 2},
        ],
    },
)


# ── Step 3: Create Distributors ───────────────────────────────────────────
print("\n" + "=" * 60)
print("STEP 3: Creating Distributor Chain (ROOT → D1 → D2 → D3 → D4)")
print("=" * 60)

distributor_data = [
    {
        "name_key": "test-root",
        "distributor_name": "Test Root",
        "email": "testroot@testmlm.com",
        "mobile_number": "9000000001",
        "sponsor": None,
    },
    {
        "name_key": "test-d1",
        "distributor_name": "Test D1",
        "email": "testd1@testmlm.com",
        "mobile_number": "9000000002",
        "sponsor": None,  # will be set to ROOT
    },
    {
        "name_key": "test-d2",
        "distributor_name": "Test D2",
        "email": "testd2@testmlm.com",
        "mobile_number": "9000000003",
        "sponsor": None,  # will be set to D1
    },
    {
        "name_key": "test-d3",
        "distributor_name": "Test D3",
        "email": "testd3@testmlm.com",
        "mobile_number": "9000000004",
        "sponsor": None,  # will be set to D2
    },
    {
        "name_key": "test-d4",
        "distributor_name": "Test D4",
        "email": "testd4@testmlm.com",
        "mobile_number": "9000000005",
        "sponsor": None,  # will be set to D3
    },
]

created_distributors = []

for i, d in enumerate(distributor_data):
    # Set sponsor to previous distributor
    sponsor = created_distributors[i - 1].name if i > 0 else None

    existing = frappe.db.get_value(
        "UL Distributor",
        {"email": d["email"]},
        "name",
    )

    if existing:
        dist = frappe.get_doc("UL Distributor", existing)
        print(f"  ✓ UL Distributor '{dist.name}' ({d['distributor_name']}) already exists")
        # Make sure it's active
        if dist.status != "Active" or not dist.is_active:
            dist.status = "Active"
            dist.is_active = 1
            dist.save(ignore_permissions=True)
            print(f"    → Updated to Active")
        created_distributors.append(dist)
        continue

    doc_data = {
        "doctype": "UL Distributor",
        "distributor_name": d["distributor_name"],
        "email": d["email"],
        "mobile_number": d["mobile_number"],
        "country": "India",
        "plan_type": "UL Standard Plan",
        "status": "Active",
        "is_active": 1,
        "current_rank": "STR",
        "join_date": today(),
    }
    if sponsor:
        doc_data["sponsor"] = sponsor

    dist = frappe.get_doc(doc_data)
    dist.insert(ignore_permissions=True)
    print(f"  ✓ Created UL Distributor '{dist.name}' ({d['distributor_name']})")

    # Force active status (in case KYC logic overrides it)
    if dist.status != "Active" or not dist.is_active:
        frappe.db.set_value(
            "UL Distributor", dist.name,
            {"status": "Active", "is_active": 1},
            update_modified=False,
        )
        dist.reload()
        print(f"    → Force-set to Active")

    created_distributors.append(dist)

frappe.db.commit()

# Print the chain
print("\n  Sponsor Chain:")
for i, dist in enumerate(created_distributors):
    indent = "  " * (i + 1)
    sponsor = dist.sponsor or "(no sponsor - ROOT)"
    print(f"  {indent}└── {dist.name} ({dist.distributor_name}) [sponsor: {sponsor}]")


# ── Step 4: Create Business Transaction ──────────────────────────────────
print("\n" + "=" * 60)
print("STEP 4: Creating UL Business Transaction for D4")
print("=" * 60)

last_dist = created_distributors[-1]  # D4

# Check if already exists
existing_txn = frappe.db.get_value(
    "UL Business Transaction",
    {
        "distributor": last_dist.name,
        "transaction_type": "Product Kit",
        "docstatus": ["!=", 2],
    },
    "name",
)

if existing_txn:
    txn = frappe.get_doc("UL Business Transaction", existing_txn)
    print(f"  ✓ Transaction '{txn.name}' already exists (status: {txn.status})")
else:
    txn = frappe.get_doc(
        {
            "doctype": "UL Business Transaction",
            "distributor": last_dist.name,
            "transaction_type": "Product Kit",
            "commission_plan": "UL Standard Plan",
            "plan_type": "Unilevel",
            "amount": 10000,
            "pv": 10000,
            "posting_date": today(),
            "status": "Draft",
            "sponsor_name": last_dist.sponsor,
        }
    )
    txn.insert(ignore_permissions=True)
    print(f"  ✓ Created Transaction '{txn.name}'")
    print(f"    Distributor: {txn.distributor}")
    print(f"    Amount: ₹{txn.amount}")
    print(f"    PV: {txn.pv}")
    print(f"    Commission Rate: {txn.product_commission_rate}%")
    print(f"    Commissionable PV: {txn.commissionable_pv}")

frappe.db.commit()

# ── Step 5: Submit Transaction ────────────────────────────────────────────
print("\n" + "=" * 60)
print("STEP 5: Submitting Transaction (triggers commission engine)")
print("=" * 60)

if txn.docstatus == 0:
    txn.flags.ignore_permissions = True
    txn.submit()
    frappe.db.commit()
    print(f"  ✓ Transaction '{txn.name}' submitted!")
else:
    print(f"  ✓ Transaction '{txn.name}' already submitted (docstatus={txn.docstatus})")


# ── Step 6: Verify Results ────────────────────────────────────────────────
print("\n" + "=" * 60)
print("STEP 6: Verification — What was created")
print("=" * 60)

# Volume Ledger
print("\n📦 Volume Ledger:")
vl = frappe.get_all(
    "UL Volume Ledger",
    filters={"source_transaction": txn.name, "docstatus": 1},
    fields=["name", "distributor", "pv", "volume_type"],
)
for v in vl:
    print(f"  {v.name} | {v.distributor} | PV={v.pv} | {v.volume_type}")
if not vl:
    print("  ⚠ No Volume Ledger entries found!")

# Commission Ledger
print("\n💰 Commission Ledger:")
cl = frappe.get_all(
    "UL Commission Ledger",
    filters={"source_transaction": txn.name, "docstatus": 1},
    fields=[
        "name", "earning_distributor", "source_distributor",
        "commission_type", "level", "level_commission_percent",
        "commission_amount", "status", "wallet_posted",
    ],
    order_by="level asc",
)
for c in cl:
    print(
        f"  {c.name} | L{c.level} | {c.earning_distributor} "
        f"| {c.level_commission_percent}% | ₹{c.commission_amount} "
        f"| {c.status} | wallet={c.wallet_posted}"
    )
if not cl:
    print("  ⚠ No Commission Ledger entries found!")

# Wallet Balances
print("\n👛 Distributor Wallet Balances:")
for dist in created_distributors:
    dist.reload()
    balance = dist.wallet_balance or 0
    print(f"  {dist.name} ({dist.distributor_name}): ₹{balance}")

# Bonus Ledger (if any)
print("\n🎁 Bonus Ledger:")
bl = frappe.get_all(
    "Bonus Ledger",
    filters={"source_transaction": txn.name, "docstatus": 1},
    fields=["name", "earning_distributor", "bonus_category", "bonus_amount", "status"],
)
for b in bl:
    print(f"  {b.name} | {b.earning_distributor} | {b.bonus_category} | ₹{b.bonus_amount}")
if not bl:
    print("  (none — this is normal for a basic transaction)")

print("\n" + "=" * 60)
print("✅ TEST DATA CREATION COMPLETE!")
print("=" * 60)
print(f"\nTransaction: {txn.name}")
print(f"Distributor Chain: {' → '.join(d.name for d in created_distributors)}")
print(f"Commission entries: {len(cl)}")
print(f"Volume entries: {len(vl)}")
print()
