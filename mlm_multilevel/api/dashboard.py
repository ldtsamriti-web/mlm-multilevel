import frappe


def _build_index():
	members = frappe.get_all("ML Distributor", fields=["name", "placement_parent"])
	by_id = {m.name: m for m in members}
	children = {}
	for m in members:
		if m.placement_parent:
			children.setdefault(m.placement_parent, []).append(m.name)
	return by_id, children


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
	queue = [root_id]
	visited = set([root_id])
	total = 0

	while queue:
		node = queue.pop(0)
		for child in children.get(node, []):
			if child in visited:
				continue
			visited.add(child)
			total += 1
			if total >= max_nodes:
				return total, True
			queue.append(child)

	return total, False


@frappe.whitelist()
def get_summary(distributor):
	if not distributor:
		frappe.throw("Distributor is required.")

	if not frappe.db.exists("ML Distributor", distributor):
		frappe.throw("Distributor not found.")

	by_id, children = _build_index()
	root_id = _get_root(distributor, by_id)

	direct = len(children.get(distributor, []))
	total, truncated = _downline_stats(distributor, children)

	return {
		"root_distributor": root_id,
		"direct_downline_count": direct,
		"total_downline_count": total,
		"truncated": truncated,
	}

