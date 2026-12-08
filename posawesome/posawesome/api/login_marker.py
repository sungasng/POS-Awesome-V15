import frappe


def on_session_creation(login_manager=None):
    # New id at every login; POS Awesome compares it with the one this browser last saw.
    if getattr(frappe.local, "cookie_manager", None):
        frappe.local.cookie_manager.set_cookie("posa_login_id", frappe.generate_hash(length=12))
