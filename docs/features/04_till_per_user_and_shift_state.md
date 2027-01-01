# Till belongs to the user; closed shifts close the till (posa-0050, posa-0051)

## Problem
- A Plant Manager logged in on a computer last used at Ikeja and was offered **POS - Ikeja** — the browser kept the previous user's tills.
- ERPNext did not check that the user was assigned to the till before opening a shift.
- A shift closed elsewhere left the till screen open; the cashier only found out when a sale failed.
- After an update, saved app files could leave part of the till screen blank until the cache was cleared.

## Rule
1. Each login sets a new `posa_login_id` cookie (`on_session_creation`, `api/login_marker.py`).
2. The first POS visit after a login clears, in that browser: saved tills, open-shift data, the customer list and the POS app file caches. Unsent offline sales are **kept**. The user is sent to Home; opening POS Awesome again loads fresh from ERPNext.
3. Saved tills carry the user who saved them and are ignored for anyone else; the till list always follows ERPNext.
4. `create_opening_voucher` refuses a till the user is not in (POS Profile > Applicable for Users). Administrator is exempt.
5. After a close (no variance case) the till goes to `/app/pos-awesome`.
6. An open till checks its shift every 2 minutes and when its tab is shown again; it reads only the shift's status (one field of one record), and only while the till tab is on screen and online. If the shift is no longer Open it clears the till and goes to `/app/pos-awesome`.

## System load
- Shift check: about 30 open tills = 15 tiny reads a minute; nothing runs for hidden tabs or offline tills.
- Login refresh: once per login, the till re-downloads its app files and customer list (the same as a first visit).

## Live check
- 0050 confirmed on the live site, December 2026 (user test: Plant Manager offered only her own till).
