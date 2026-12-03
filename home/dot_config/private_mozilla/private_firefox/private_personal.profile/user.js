// Startup & UI
user_pref("browser.startup.page", 3);
user_pref("browser.startup.homepage", "http://127.0.0.1:24080");
user_pref("browser.newtabpage.enabled", false);
user_pref("browser.download.alwaysOpenPanel", false);
user_pref("accessibility.typeaheadfind.flashBar", 0);
user_pref("browser.urlbar.suggest.engines", false);
user_pref("browser.urlbar.suggest.topsites", false);
user_pref("browser.newtabpage.activity-stream.asrouter.userprefs.cfr.addons", false);
user_pref("browser.newtabpage.activity-stream.asrouter.userprefs.cfr.features", false);
user_pref("browser.ai.control.default", "blocked");

// DevTools
user_pref("devtools.cache.disabled", true);

// Autofill & permissions
user_pref("signon.rememberSignons", false);
user_pref("extensions.formautofill.addresses.enabled", false);
user_pref("extensions.formautofill.creditCards.enabled", false);
user_pref("permissions.default.geo", 2);

// Telemetry, studies & experiments
user_pref("datareporting.policy.dataSubmissionEnabled", false);
user_pref("datareporting.healthreport.uploadEnabled", false);
user_pref("datareporting.usage.uploadEnabled", false);
user_pref("toolkit.telemetry.unified", false);
user_pref("toolkit.telemetry.server", "data:,");
user_pref("toolkit.telemetry.archive.enabled", false);
user_pref("toolkit.telemetry.newProfilePing.enabled", false);
user_pref("toolkit.telemetry.shutdownPingSender.enabled", false);
user_pref("toolkit.telemetry.updatePing.enabled", false);
user_pref("toolkit.telemetry.firstShutdownPing.enabled", false);
user_pref("app.shield.optoutstudies.enabled", false);
user_pref("app.normandy.enabled", false);
user_pref("app.normandy.api_url", "");

// Linux / Wayland integration
user_pref("widget.use-xdg-desktop-portal.file-picker", 1);
user_pref("media.webrtc.camera.allow-pipewire", true);
