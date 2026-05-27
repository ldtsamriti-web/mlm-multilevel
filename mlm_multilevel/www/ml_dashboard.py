import json

import frappe
from frappe.utils import flt


def as_json(value):
	return json.dumps(value, default=str)


def _build_index():
	members = frappe.get_all(
		"ML Distributor",
		fields=[
			"name",
			"distributor_name",
			"placement_parent",
			"sponsor",
			"status",
			"join_date",
			"current_rank",
			"wallet_balance",
		],
	)

	by_id = {m.name: m for m in members}
	children = {}
	for m in members:
		parent = m.placement_parent
		if not parent:
			continue
		children.setdefault(parent, []).append(m.name)

	return members, by_id, children


def _get_root(selected_id, by_id):
	current = selected_id
	visited = set()
	while current and current in by_id and current not in visited:
		visited.add(current)
		parent = by_id[current].placement_parent
		if not parent or parent not in by_id:
			break
		current = parent
	return current


def _downline_stats(root_id, children, max_nodes=10000):
	queue = [(root_id, 0)]
	visited = set([root_id])
	total = 0
	max_depth = 0

	while queue:
		node, depth = queue.pop(0)
		max_depth = max(max_depth, depth)
		for child in children.get(node, []):
			if child in visited:
				continue
			visited.add(child)
			total += 1
			if total >= max_nodes:
				return total, max_depth, True
			queue.append((child, depth + 1))

	return total, max_depth, False


def get_context(context):
	context.no_cache = 1

	selected_id = frappe.form_dict.get("distributor")
	if not selected_id:
		context.error = "Distributor not specified."
		return

	if not frappe.db.exists("ML Distributor", selected_id):
		context.error = "Distributor not found."
		return

	_members, by_id, children = _build_index()
	root_id = _get_root(selected_id, by_id)

	selected = by_id.get(selected_id)
	root = by_id.get(root_id)

	direct_children = children.get(selected_id, [])
	total_downline, max_depth, truncated = _downline_stats(selected_id, children)

	context.distributor = selected_id
	context.distributor_name = selected.distributor_name or selected_id
	context.status = selected.status or "-"
	context.join_date = selected.join_date
	context.current_rank = selected.current_rank or "STR"
	context.wallet_balance = flt(selected.wallet_balance)
	context.sponsor = selected.sponsor or "-"
	context.placement_parent = selected.placement_parent or "-"

	context.root_distributor = root_id
	context.root_name = (root.distributor_name if root else None) or root_id

	context.direct_downline_count = len(direct_children)
	context.total_downline_count = total_downline
	context.max_depth = max_depth
	context.truncated = truncated

	context.direct_downline = [
		{
			"id": child_id,
			"name": (by_id.get(child_id).distributor_name if by_id.get(child_id) else None) or child_id,
			"status": (by_id.get(child_id).status if by_id.get(child_id) else None) or "-",
			"join_date": (by_id.get(child_id).join_date if by_id.get(child_id) else None),
		}
		for child_id in direct_children[:30]
	]

	context.direct_downline_json = as_json(context.direct_downline)

