// SPDX-License-Identifier: GPL-3.0-or-later
// No tokens, local storage, shared state entities or external dependencies.
(() => {
  "use strict";
  const DOMAIN = "ha_family_medication";
  const TAG = "ha-family-medication-card";
  const PERIODS = ["morning", "afternoon", "evening"];
  const STATUS = {
    uninitialized: "Not initialized", scheduled: "Scheduled", due: "Due",
    snoozed: "Snoozed", waiting_for_location: "Waiting for arrival",
    taken: "Acknowledged", missed: "Missed", skipped: "Skipped",
  };
  const REFRESH_MS = 30000;
  const element = (tag, value) => {
    const node = document.createElement(tag);
    if (value !== undefined) node.textContent = String(value);
    return node;
  };
  const validId = id => typeof id === "string" && /^[a-z][a-z0-9_]{0,23}$/.test(id);
  const validSelection = s => s && PERIODS.includes(s.period) &&
    ["acknowledge", "undo"].includes(s.action) && typeof s.due === "string" &&
    Number.isFinite(Date.parse(s.due)) && Number.isSafeInteger(s.generation) && s.generation >= 0;
  const fresh = (view, id) => {
    const issued = Date.parse(view?.published_at), expiry = Date.parse(view?.expires_at);
    return view?.profile === id && view.healthy === true && view.schema_version === 1 &&
      Number.isInteger(view.revision) && view.revision > 0 &&
      Number.isFinite(issued) && expiry - issued === 90000 &&
      issued <= Date.now() && Date.now() < expiry;
  };
  const time = (hass, value) => {
    if (!Number.isFinite(Date.parse(value))) return "";
    try {
      return new Intl.DateTimeFormat(undefined, {
        timeZone: hass.config.time_zone, dateStyle: "short", timeStyle: "short",
      }).format(new Date(value));
    } catch (_) { return ""; }
  };

  class FamilyMedicationCard extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({mode: "open"});
      const style = element("style", `
        ha-card { padding: 16px; }
        h2 { font-size: 1.25rem; margin: 0 0 8px; }
        h3 { font-size: 1.05rem; margin: 16px 0 8px; }
        p { margin: 6px 0; }
        section + section { border-top: 1px solid var(--divider-color); margin-top: 12px; }
        button { font: inherit; padding: 8px 12px; min-height: 40px; margin: 4px 8px 4px 0;
          color: var(--primary-text-color); background: var(--secondary-background-color);
          border: 1px solid var(--divider-color); border-radius: 8px; cursor: pointer; }
        .muted { color: var(--secondary-text-color); font-size: .9rem; }
      `);
      this._card = element("ha-card");
      this.shadowRoot.append(style, this._card);
      this._epoch = 0;
      this._busy = false;
      this._visibility = () => {
        this._invalidate();
        if (!document.hidden) this._refresh();
      };
      this._message("Waiting for Home Assistant");
    }

    setConfig(_config) {}
    getCardSize() { return 5; }

    connectedCallback() {
      document.addEventListener("visibilitychange", this._visibility);
      this._timer = setInterval(() => this._refresh(), REFRESH_MS);
      this._refresh();
    }

    disconnectedCallback() {
      clearInterval(this._timer);
      document.removeEventListener("visibilitychange", this._visibility);
      this._invalidate();
    }

    set hass(hass) {
      const changed = this._hass?.user?.id !== hass?.user?.id ||
        this._hass?.connection !== hass?.connection ||
        this._connected !== hass?.connection?.connected;
      this._hass = hass;
      this._connected = hass?.connection?.connected;
      if (changed) {
        this._invalidate();
        this._refresh();
      }
    }

    _invalidate() {
      this._epoch++;
      this._busy = false;
      this._message("Status unavailable");
    }

    _ready() {
      return this.isConnected && !document.hidden && !!this._hass?.user?.id &&
        !!this._hass.connection && this._hass.connection.connected !== false;
    }

    _current(epoch, hass) {
      return epoch === this._epoch && this._ready() &&
        hass.user.id === this._hass.user.id && hass.connection === this._hass.connection;
    }

    _message(message) {
      const warning = element("p", "Fictional-data preview only");
      warning.className = "muted";
      this._card.replaceChildren(element("h2", "Family medication"), warning, element("p", message));
    }

    async _refresh() {
      if (!this._ready()) { this._invalidate(); return; }
      if (this._busy) return;
      const hass = this._hass, epoch = ++this._epoch;
      this._busy = true;
      // Remove old status and action controls before each authorization refresh.
      this._message("Checking authorized profiles…");
      try {
        const discovery = await hass.callWS({type: DOMAIN + "/dashboard_profiles"});
        if (!this._current(epoch, hass)) return;
        if (!Array.isArray(discovery.profiles) || discovery.profiles.length > 5 ||
            !discovery.profiles.every(validId) ||
            new Set(discovery.profiles).size !== discovery.profiles.length) throw Error("Invalid profile list");
        const results = await Promise.all(discovery.profiles.map(async id => {
          try {
            const result = await hass.callWS({type: DOMAIN + "/dashboard_status", profile_id: id});
            return {id, result};
          } catch (_) { return {id, result: null}; }
        }));
        if (!this._current(epoch, hass)) return;
        this._message(results.length ? "Current authorized profiles" : "No profiles assigned to this account");
        for (const {id, result} of results) {
          const section = element("section");
          section.append(element("h3", id));
          if (!fresh(result?.view, id)) {
            section.append(element("p", "Status unavailable"));
          } else {
            const view = result.view;
            section.append(element("p", "Local date: " + view.local_date));
            for (const period of PERIODS) {
              const item = view.periods?.[period];
              if (!item) continue;
              section.append(element("p", period + ": " + (STATUS[item.status] || "Unavailable") +
                (item.due ? " · " + time(hass, item.due) : "")));
            }
            for (const item of Array.isArray(view.previous_active) ? view.previous_active : []) {
              section.append(element("p", "Earlier " + item.period + ": " +
                (STATUS[item.status] || "Unavailable") + " · " + time(hass, item.due)));
            }
            for (const period of PERIODS) {
              const choices = result.dashboard_actions?.[period];
              for (const choice of Array.isArray(choices) ? choices : []) {
                if (!validSelection(choice) || choice.period !== period) continue;
                const selection = {period: choice.period, action: choice.action,
                  due: choice.due, generation: choice.generation};
                const button = element("button", (choice.action === "undo" ? "Undo " : "Acknowledge ") +
                  period + " · " + time(hass, choice.due));
                button.type = "button";
                button.addEventListener("click", () => this._command(hass, epoch, id, view, selection));
                section.append(button);
              }
            }
            const history = result.history;
            section.append(element("h4", "Recent history"));
            if (!history?.available || !Array.isArray(history.rows)) {
              section.append(element("p", "History unavailable"));
            } else if (!history.rows.length) {
              section.append(element("p", "No recorded events"));
            } else {
              const list = element("ul");
              for (const row of history.rows.slice(0, 10)) {
                list.append(element("li", time(hass, row.recorded_at) + " · " + row.period +
                  " · " + (STATUS[row.action] || row.action) + " · " + row.source));
              }
              section.append(list);
            }
          }
          this._card.append(section);
        }
      } catch (_) {
        if (this._current(epoch, hass)) this._message("Status unavailable");
      } finally {
        if (epoch === this._epoch) this._busy = false;
      }
    }

    async _command(hass, epoch, id, view, selection) {
      if (!this._current(epoch, hass) || this._busy || !fresh(view, id)) {
        if (!this._busy) this._refresh();
        return;
      }
      const commandEpoch = ++this._epoch;
      this._busy = true;
      this._message("Submitting recorded action…");
      let rejected = false;
      try {
        await hass.callWS({type: "call_service", domain: DOMAIN, service: "preview_dashboard_command",
          service_data: {profile_id: id, ...selection}});
      } catch (_) { rejected = true; }
      if (!this._current(commandEpoch, hass)) return;
      this._busy = false;
      if (rejected) {
        this._message("Action could not be confirmed. Check refreshed status before retrying.");
        return;
      }
      await this._refresh();
    }
  }

  if (!customElements.get(TAG)) customElements.define(TAG, FamilyMedicationCard);
})();
