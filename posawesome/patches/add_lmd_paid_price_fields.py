"""posa-0049 -- fields an LMD till receipt uses to keep the price the customer paid."""

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields


FIELDS = {
    "POS Invoice": [
        {"fieldname": "lmd_price_territory", "label": "LMD Priced At (Territory)", "fieldtype": "Data",
         "insert_after": "po_no", "read_only": 1, "no_copy": 1,
         "description": "Plant territory whose LPG Outlet Price Tier the LMD customer paid."},
        {"fieldname": "lmd_priced_from", "label": "LMD Priced From", "fieldtype": "Datetime",
         "insert_after": "lmd_price_territory", "read_only": 1, "no_copy": 1},
        {"fieldname": "lmd_priced_to", "label": "LMD Paid At", "fieldtype": "Datetime",
         "insert_after": "lmd_priced_from", "read_only": 1, "no_copy": 1},
    ],
    "POS Invoice Item": [
        {"fieldname": "lmd_paid_rate", "label": "LMD Paid Rate", "fieldtype": "Currency",
         "insert_after": "rate", "read_only": 1, "no_copy": 1,
         "description": "Line rate the LMD customer paid (ERP tier price at the time of payment)."},
    ],
}


def execute():
    create_custom_fields(FIELDS, update=True)
    frappe.clear_cache(doctype="POS Invoice")
