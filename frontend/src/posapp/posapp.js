import { createVuetify } from "vuetify";
import { createApp } from "vue";
import Dexie from "dexie/dist/dexie.mjs";
import VueDatePicker from "@vuepic/vue-datepicker";
import "@vuepic/vue-datepicker/dist/main.css";
import "../../../posawesome/public/css/rtl.css";
import "../style.css";
import "./styles/theme.css";
import eventBus from "./bus";
import themePlugin from "./plugins/theme.js";
import { pinia } from "./stores/index.js";
import "../sw-updater.js"; // Initialize service worker auto-updater
import * as components from "vuetify/components";
import * as directives from "vuetify/directives";
import Home from "./Home.vue";
import { initPromise, clearOpeningStorage, getOpeningStorage, setOpeningDialogStorage, clearCustomerStorage } from "../offline/index.js";
import { attachProfilerHelpers, initLongTaskObserver, isPerfEnabled } from "./utils/perf.js";

attachProfilerHelpers();

// Expose Dexie globally for libraries that expect a global Dexie instance
if (typeof window !== "undefined" && !window.Dexie) {
	window.Dexie = Dexie;
}

// Ensure frappe is available
if (typeof frappe === "undefined") {
	console.error("Frappe is not defined");
} else {
	frappe.provide("frappe.PosApp");
}

frappe.PosApp.posapp = class {
	constructor({ parent }) {
		this.$parent = $(document);
		this.page = parent?.page || parent;
		this.start();
	}
	async start() {
		// First POS visit after a login: drop the previous user's saved tills and send the user to Home.
		const loginId = (document.cookie.match(/(?:^|; )posa_login_id=([^;]*)/) || [])[1];
		if (loginId && localStorage.getItem("posa_seen_login_id") !== loginId) {
			try {
				await initPromise;
				clearOpeningStorage();
				setOpeningDialogStorage(null);
				await clearCustomerStorage();
				// Saved app files from before an update can leave half the screen blank.
				if (window.caches) {
					for (const k of await caches.keys()) {
						if (k.startsWith("posawesome-cache-") || k === "api-cache" || k === "assets-cache") await caches.delete(k);
					}
				}
			} catch (e) {
				console.error("Failed to refresh POS cache after login", e);
			}
			localStorage.setItem("posa_seen_login_id", loginId);
			window.location.replace("/app");
			return;
		}
		this.make_body();
		this.watch_shift();
	}
	watch_shift() {
		// A shift closed elsewhere (another tab, device or the ERPNext form) must not leave this till open for sales.
		const check = () => {
			if (document.hidden || !navigator.onLine || frappe.get_route()[0] !== "posapp") return;
			const open = getOpeningStorage()?.pos_opening_shift?.name;
			if (!open) return;
			// One field from one row: light enough for every open till.
			frappe.db
				.get_value("POS Opening Shift", open, "status")
				.then((r) => {
					if (r.message?.status === "Open") return;
					clearOpeningStorage();
					frappe.show_alert({ message: __("This shift has been closed. Open a new shift to sell."), indicator: "orange" });
					setTimeout(() => window.location.replace("/app/pos-awesome"), 2500);
				})
				.catch(() => {});
		};
		document.addEventListener("visibilitychange", check);
		setInterval(check, 120000);
	}
	make_body() {
		this.$el = this.$parent.find(".main-section");
		const vuetify = createVuetify({
			components,
			directives,
			locale: {
				rtl: frappe.utils.is_rtl(),
			},
			theme: {
				defaultTheme: "light",
				themes: {
					light: {
						colors: {
							background: "#FFFFFF",
							primary: "#0097A7",
							secondary: "#00BCD4",
							accent: "#FF6B35",
							success: "#66BB6A",
							info: "#2196F3",
							warning: "#FF9800",
							error: "#E86674",
							orange: "#E65100",
							golden: "#A68C59",
							badge: "#F5528C",
							customPrimary: "#085294",
						},
					},
					dark: {
						dark: true,
						colors: {
							background: "#121212",
							surface: "#1E1E1E",
							primary: "#00D4FF",
							primaryVariant: "#00A0CC",
							secondary: "#03DAC6",
							accent: "#FF6B35",
							success: "#66BB6A",
							info: "#2196F3",
							warning: "#FF9800",
							error: "#CF6679",
							orange: "#FF6F00",
							golden: "#A68C59",
							badge: "#F5528C",
							customPrimary: "#4FC3F7",
							onBackground: "#FFFFFF",
							onSurface: "#FFFFFF",
							divider: "#373737",
						},
					},
				},
			},
		});
		const app = createApp(Home);
		app.component("VueDatePicker", VueDatePicker);
		app.use(pinia);
		app.use(eventBus);
		app.use(vuetify);
		app.use(themePlugin, { vuetify });
		app.mount(this.$el[0]);

		// Global listener for background submission errors
		frappe.realtime.on("pos_invoice_submit_error", (data) => {
			if (data.user === frappe.session.user) {
				const message = data.error || __("Unknown error during background submission");
				const invoice = data.invoice || "";
				frappe.msgprint({
					title: __("Invoice Submission Failed"),
					message: __("Background processing failed for Invoice {0}: {1}", [invoice, message]),
					indicator: "red",
				});
				// Also emit to local event bus if needed for UI updates
				eventBus.emit("show_message", {
					title: __("Background Submission Failed"),
					text: message,
					color: "error",
					timeout: 8000,
				});
			}
		});

		if (isPerfEnabled()) {
			initLongTaskObserver("posapp");
		}

		if (!document.querySelector('link[rel="manifest"]')) {
			const link = document.createElement("link");
			link.rel = "manifest";
			link.href = "/manifest.json";
			document.head.appendChild(link);
		}

		if (
			("serviceWorker" in navigator && window.location.protocol === "https:") ||
			window.location.hostname === "localhost" ||
			window.location.hostname === "127.0.0.1"
		) {
			navigator.serviceWorker
				.register("/sw.js")
				.then((registration) => {
					console.log("SW registered successfully", registration);
				})
				.catch((err) => console.error("SW registration failed", err));
		}
	}
	setup_header() {}
};
