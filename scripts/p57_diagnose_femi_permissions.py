"""
p57_diagnose_femi_permissions.py
=================================

Diagnostic for: "Femi gets a permission error when accessing POS Closing Shift"

What this script does (READ-ONLY):
  1. Lists ALL roles that look like Sungas/LPG/HOD custom roles -- highlights
     potential duplicates (truncated vs canonical names).
  2. Shows the role assignments for femi.lee@sungas.org.
  3. Shows ALL DocPerm rows (core + Custom DocPerm) on `POS Closing Shift`,
     so we can see exactly which roles get read access at permlevel 0.
  4. Computes whether Femi's CURRENT role set actually grants `read` on
     POS Closing Shift at permlevel 0 -- this is the most likely root cause.
  5. Lists all POS Profile User Permissions on Femi (for outlet scoping).

Run on Frappe Cloud bench:
    bench --site <SITE> execute "exec(open('apps/posawesome/scripts/p57_diagnose_femi_permissions.py').read())"

NOTE: This script does NOT make any changes. Review the output, then we ship
the remediation patch in a separate script.
"""
from __future__ import annotations

import frappe  # type: ignore

TARGET_USER = "femi.lee@sungas.org"
TARGET_DOCTYPE = "POS Closing Shift"


def _hdr(title: str) -> None:
    bar = "=" * 78
    print(f"\n{bar}\n  {title}\n{bar}")


def _list_sungas_roles() -> None:
    _hdr("1. SUNGAS / LPG / HEAD-OF CUSTOM ROLES (potential duplicates)")
    rows = frappe.get_all(
        "Role",
        filters=[
            ["name", "like", "%LPG%"],
        ],
        fields=["name", "role_name", "desk_access", "is_custom", "disabled"],
        order_by="name asc",
    ) + frappe.get_all(
        "Role",
        filters=[
            ["name", "like", "%Head of%"],
        ],
        fields=["name", "role_name", "desk_access", "is_custom", "disabled"],
        order_by="name asc",
    )
    seen = set()
    unique = []
    for r in rows:
        if r["name"] in seen:
            continue
        seen.add(r["name"])
        unique.append(r)

    print(f"{'Role Name':<45} {'desk':<5} {'custom':<7} {'disabled':<9} #users")
    print("-" * 78)
    for r in unique:
        n_users = frappe.db.count("Has Role", {"role": r["name"], "parenttype": "User"})
        print(
            f"{r['name'][:44]:<45} {r['desk_access']!s:<5} "
            f"{r['is_custom']!s:<7} {r['disabled']!s:<9} {n_users}"
        )

    # Hint potential dup pairs
    print("\nLooking for truncated/duplicate-looking pairs (Levenshtein-ish):")
    names = [r["name"] for r in unique]
    for i, a in enumerate(names):
        for b in names[i + 1 :]:
            # crude: one is prefix of the other
            if a != b and (a.startswith(b) or b.startswith(a)):
                print(f"  - POSSIBLE DUP: '{a}'  <-->  '{b}'")


def _user_roles() -> set[str]:
    _hdr(f"2. ROLES ASSIGNED TO {TARGET_USER}")
    if not frappe.db.exists("User", TARGET_USER):
        print(f"  !! User {TARGET_USER} does NOT exist.")
        return set()
    user_doc = frappe.get_doc("User", TARGET_USER)
    print(f"  enabled = {user_doc.enabled}")
    print(f"  user_type = {user_doc.user_type}")
    roles = [r.role for r in (user_doc.roles or [])]
    print("  Roles:")
    for r in sorted(roles):
        print(f"    - {r}")
    return set(roles)


def _doctype_permissions() -> dict[int, dict[str, list[str]]]:
    """Return permissions matrix: {permlevel: {permission: [roles]}}"""
    _hdr(f"3. PERMISSIONS DEFINED ON {TARGET_DOCTYPE} (core DocPerm + Custom DocPerm)")
    matrix: dict[int, dict[str, list[str]]] = {}

    def _ingest(rows, source):
        for row in rows:
            level = row.get("permlevel") or 0
            level_map = matrix.setdefault(level, {})
            for perm in ("read", "write", "create", "submit", "cancel", "delete"):
                if row.get(perm):
                    level_map.setdefault(perm, []).append(f"{row['role']} [{source}]")

    core_rows = frappe.get_all(
        "DocPerm",
        filters={"parent": TARGET_DOCTYPE},
        fields=["role", "permlevel", "read", "write", "create", "submit", "cancel", "delete"],
    )
    custom_rows = frappe.get_all(
        "Custom DocPerm",
        filters={"parent": TARGET_DOCTYPE},
        fields=["role", "permlevel", "read", "write", "create", "submit", "cancel", "delete"],
    )
    _ingest(core_rows, "core")
    _ingest(custom_rows, "custom")

    for level in sorted(matrix.keys()):
        print(f"\n  -- permlevel {level} --")
        for perm in ("read", "write", "create", "submit", "cancel", "delete"):
            roles = matrix[level].get(perm, [])
            if roles:
                print(f"    {perm:<7}: {', '.join(sorted(set(roles)))}")
    return matrix


def _diagnose_access(user_roles: set[str], matrix: dict) -> None:
    _hdr("4. DIAGNOSIS: Can Femi READ a POS Closing Shift document?")
    level0 = matrix.get(0, {})
    read_roles = set(r.split(" [")[0] for r in level0.get("read", []))
    intersection = user_roles & read_roles
    if intersection:
        print(f"  OK   Femi holds these read-granting roles at permlevel 0: {sorted(intersection)}")
    else:
        print("  FAIL Femi does NOT hold any role granting READ on POS Closing Shift at permlevel 0.")
        print(f"       Roles that DO grant read: {sorted(read_roles)}")
        print("       --> ROOT CAUSE of the permission error.")
        # Suggest minimum-impact fix
        candidates = ["Accounts User", "Sales User", "Accounts Manager"]
        for c in candidates:
            if c in read_roles:
                print(f"       FIX: Assign role '{c}' to {TARGET_USER} (level-0 read).")
                break


def _user_permissions() -> None:
    _hdr(f"5. USER PERMISSIONS FOR {TARGET_USER} (outlet scoping)")
    rows = frappe.get_all(
        "User Permission",
        filters={"user": TARGET_USER},
        fields=["allow", "for_value", "applicable_for"],
        order_by="allow, for_value",
    )
    if not rows:
        print("  (none)")
        print("  NOTE: LPG Head of Operations is in EXEMPT_ROLES, so no outlet scoping applies.")
        return
    for r in rows:
        suffix = f"  applicable_for={r.applicable_for}" if r.get("applicable_for") else ""
        print(f"  - {r['allow']}: {r['for_value']}{suffix}")


def main():
    _list_sungas_roles()
    user_roles = _user_roles()
    matrix = _doctype_permissions()
    _diagnose_access(user_roles, matrix)
    _user_permissions()
    print("\n" + "=" * 78)
    print("  DIAGNOSTIC COMPLETE -- review output above. No changes made.")
    print("=" * 78 + "\n")


main()
