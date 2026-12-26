/* Access Panel card: people, enrollment and history of an access panel.
 * Plain JavaScript without a build step. Everything shown is set as text, never as markup. */

const TEXT = {
  en: {
    people: "People", history: "History", addPerson: "Add person", editPerson: "Edit person", newPerson: "New person",
    offline: "Panel offline", online: "Ready", visionOffline: "Camera does not respond", loading: "Loading …",
    adminOnly: "Only administrators can see and change who may enter.",
    noPanel: "No access panel is set up. Add the “Access Panel” integration first.",
    noPeople: "Nobody yet. Add the first person who may enter.", noHistory: "Nobody has been at the panel yet.",
    unassigned: "Not assigned", unassignedHint: "Stored on a sensor, but denied until assigned to a person.",
    assign: "Assign", assignTo: "Assign to", assignTitle: "Whose is this?", slot: "Slot", never: "Not used yet", lastUsed: "Last used", justNow: "Just now",
    nothingEnrolled: "Nothing enrolled yet", unknown: "Unknown", name: "Name", haPerson: "Home Assistant person", none: "None",
    allowed: "May enter", from: "Valid from", until: "Valid until", times: "Times", always: "Always", addTime: "Add time window",
    credentials: "Opens with", addVision: "Face / palm", addFinger: "Finger", enrollFirst: "Save the person first, then enroll a face, palm or finger.",
    save: "Save", saveNext: "Save and continue", cancel: "Cancel", close: "Close", done: "Done", remove: "Delete", removePerson: "Delete person",
    sure: "Really delete?", missing: "No longer on the sensor", label: "Label (optional)", labelHint: "e.g. with glasses", which: "Which finger?",
    start: "Start", again: "Try again", another: "Enroll another", more: "Show more", recent: "Recent visits",
    enrollVision: "Enroll face or palm", enrollFinger: "Enroll finger",
    visionIntro: "Stand in front of the panel first. Look into the camera, or hold your palm in front of it.",
    fingerIntro: "Stand in front of the panel first. The sensor breathes cyan when it is ready for the finger.",
    lookAt: "Look at the panel or show your palm", place: "Place the finger on the sensor", lift: "Lift it and place it again", saving: "Saving …", stored: "Stored",
    storedFor: "Can enter from now on:",
    method: { face: "Face", palm: "Palm", finger: "Finger" },
    result: { granted: "Let in", denied: "Denied", rejected: "Not recognized" },
    reason: {
      unassigned: "Not assigned to anybody", disabled: "Access is off", expired: "Access has expired", not_yet_valid: "Not valid yet",
      outside_schedule: "Outside the allowed times", unknown_user: "Unknown", liveness_failed: "Looked like a photo", rejected: "Rejected",
    },
    hint: {
      hold: "Good, hold still …", not_visible: "Nobody visible, look into the camera", too_high: "A little lower", too_low: "A little higher",
      too_left: "A little to the right", too_right: "A little to the left", too_far: "Come closer", too_close: "Step back a little",
      covered: "Something covers the face",
    },
    failed: {
      already_enrolled: "This face or palm is already stored.", timeout: "Time is up, nothing was recognized.", cancelled: "Cancelled.",
      max_users: "The sensor is full.", liveness_failed: "The sensor took this for a photo.", scans_differ: "The two scans did not match.",
      bad_image: "The image was not clear. A clean, dry finger helps.", no_response: "The panel did not answer.", other: "It did not work.",
    },
    fingers: ["Right thumb", "Right index", "Right middle", "Right ring", "Right little", "Left thumb", "Left index", "Left middle", "Left ring", "Left little"],
  },
  de: {
    people: "Personen", history: "Verlauf", addPerson: "Person hinzufügen", editPerson: "Person bearbeiten", newPerson: "Neue Person",
    offline: "Panel offline", online: "Bereit", visionOffline: "Kamera antwortet nicht", loading: "Lädt …",
    adminOnly: "Nur Administratoren sehen und ändern, wer hereindarf.",
    noPanel: "Es ist kein Zutrittspanel eingerichtet. Füge zuerst die Integration „Access Panel“ hinzu.",
    noPeople: "Noch niemand. Füge die erste Person hinzu, die hereindarf.", noHistory: "Am Panel war noch niemand.",
    unassigned: "Nicht zugeordnet", unassignedHint: "Auf einem Sensor gespeichert, wird aber abgewiesen, bis es jemandem gehört.",
    assign: "Zuordnen", assignTo: "Zuordnen zu", assignTitle: "Wem gehört das?", slot: "Platz", never: "Noch nie benutzt", lastUsed: "Zuletzt", justNow: "Gerade eben",
    nothingEnrolled: "Noch nichts angelernt", unknown: "Unbekannt", name: "Name", haPerson: "Person in Home Assistant", none: "Keine",
    allowed: "Darf herein", from: "Gültig ab", until: "Gültig bis", times: "Zeiten", always: "Immer", addTime: "Zeitfenster hinzufügen",
    credentials: "Öffnet mit", addVision: "Gesicht / Hand", addFinger: "Finger", enrollFirst: "Erst speichern, dann Gesicht, Hand oder Finger anlernen.",
    save: "Speichern", saveNext: "Speichern und weiter", cancel: "Abbrechen", close: "Schließen", done: "Fertig", remove: "Löschen", removePerson: "Person löschen",
    sure: "Wirklich löschen?", missing: "Nicht mehr auf dem Sensor", label: "Bezeichnung (optional)", labelHint: "z. B. mit Brille", which: "Welcher Finger?",
    start: "Los geht’s", again: "Nochmal versuchen", another: "Noch etwas anlernen", more: "Mehr anzeigen", recent: "Letzte Besuche",
    enrollVision: "Gesicht oder Hand anlernen", enrollFinger: "Finger anlernen",
    visionIntro: "Stell dich zuerst vor das Panel. Schau in die Kamera oder halte die Handfläche davor.",
    fingerIntro: "Stell dich zuerst vor das Panel. Der Sensor atmet türkis, sobald er auf den Finger wartet.",
    lookAt: "Schau zum Panel oder zeig die Handfläche", place: "Finger auf den Sensor legen", lift: "Abheben und noch einmal auflegen", saving: "Wird gespeichert …", stored: "Gespeichert",
    storedFor: "Darf ab jetzt damit herein:",
    method: { face: "Gesicht", palm: "Hand", finger: "Finger" },
    result: { granted: "Hereingelassen", denied: "Abgewiesen", rejected: "Nicht erkannt" },
    reason: {
      unassigned: "Niemandem zugeordnet", disabled: "Zutritt ist aus", expired: "Zutritt abgelaufen", not_yet_valid: "Noch nicht gültig",
      outside_schedule: "Außerhalb der Zeiten", unknown_user: "Unbekannt", liveness_failed: "Sah nach einem Foto aus", rejected: "Abgelehnt",
    },
    hint: {
      hold: "Gut so, stillhalten …", not_visible: "Niemand zu sehen, schau in die Kamera", too_high: "Etwas tiefer", too_low: "Etwas höher",
      too_left: "Etwas nach rechts", too_right: "Etwas nach links", too_far: "Komm näher", too_close: "Etwas zurück",
      covered: "Etwas verdeckt das Gesicht",
    },
    failed: {
      already_enrolled: "Dieses Gesicht oder diese Hand ist schon gespeichert.", timeout: "Die Zeit ist um, es wurde nichts erkannt.", cancelled: "Abgebrochen.",
      max_users: "Der Sensor ist voll.", liveness_failed: "Der Sensor hielt das für ein Foto.", scans_differ: "Die beiden Abdrücke passten nicht zusammen.",
      bad_image: "Der Abdruck war nicht klar genug. Ein sauberer, trockener Finger hilft.", no_response: "Das Panel hat nicht geantwortet.", other: "Das hat nicht geklappt.",
    },
    fingers: ["Rechter Daumen", "Rechter Zeigefinger", "Rechter Mittelfinger", "Rechter Ringfinger", "Rechter kleiner Finger", "Linker Daumen", "Linker Zeigefinger", "Linker Mittelfinger", "Linker Ringfinger", "Linker kleiner Finger"],
  },
};

const ICON = { face: "mdi:face-recognition", palm: "mdi:hand-back-right-outline", finger: "mdi:fingerprint", qr: "mdi:qrcode" };
const RESULT_ICON = { granted: "mdi:door-open", denied: "mdi:account-cancel", rejected: "mdi:account-question" };

const STYLE = `
:host { display: block; }
* { box-sizing: border-box; }
ha-card { padding: 16px; }
header { display: flex; align-items: center; gap: 12px; }
header h2 { margin: 0; font-size: 20px; font-weight: 500; line-height: 1.3; flex: 1; min-width: 0; overflow-wrap: anywhere; }
.status { display: inline-flex; align-items: center; gap: 6px; font-size: 13px; color: var(--secondary-text-color); }
.status::before { content: ""; width: 8px; height: 8px; border-radius: 50%; background: var(--success-color, #43a047); }
.status.bad::before { background: var(--error-color, #db4437); }
.tabs { display: flex; gap: 4px; margin: 14px 0 6px; padding: 4px; border-radius: 12px; background: var(--secondary-background-color); }
.tabs button { flex: 1; min-height: 36px; border-radius: 9px; background: none; color: var(--secondary-text-color); }
.tabs button[aria-selected=true] { background: var(--card-background-color); color: var(--primary-text-color); box-shadow: 0 1px 3px rgba(0,0,0,.18); }
button { font: inherit; font-size: 14px; font-weight: 500; border: 0; cursor: pointer; color: inherit; -webkit-tap-highlight-color: transparent; }
button:disabled { opacity: .45; cursor: default; }
:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }
.btn { min-height: 40px; padding: 0 16px; border-radius: 20px; background: var(--secondary-background-color); display: inline-flex; align-items: center; justify-content: center; gap: 8px; }
.btn.main { background: var(--primary-color); color: var(--text-primary-color, #fff); }
.btn.danger { color: var(--error-color, #db4437); background: none; padding: 0 8px; }
.btn.danger.armed { background: var(--error-color, #db4437); color: #fff; padding: 0 16px; }
.btn.wide { width: 100%; margin-top: 10px; }
.icon { width: 40px; height: 40px; border-radius: 50%; background: none; color: var(--secondary-text-color); display: grid; place-items: center; flex: none; }
.row { display: flex; align-items: center; gap: 12px; width: 100%; min-height: 56px; padding: 8px 4px; text-align: start; background: none; border-radius: 10px; }
button.row:hover { background: var(--secondary-background-color); }
.row > .text { flex: 1; min-width: 0; }
.row .title { font-size: 15px; font-weight: 500; overflow-wrap: anywhere; }
.row .sub { font-size: 13px; font-weight: 400; color: var(--secondary-text-color); }
.warn { color: var(--warning-color, #f4a100) !important; }
.badge { width: 40px; height: 40px; border-radius: 50%; display: grid; place-items: center; flex: none; font-weight: 600; font-size: 15px; background: var(--secondary-background-color) center / cover; color: #fff; }
.badge.off { filter: grayscale(1); opacity: .55; }
.badge.granted { background: color-mix(in srgb, var(--success-color, #43a047) 18%, transparent); color: var(--success-color, #43a047); }
.badge.denied { background: color-mix(in srgb, var(--warning-color, #f4a100) 20%, transparent); color: var(--warning-color, #f4a100); }
.badge.rejected { background: color-mix(in srgb, var(--error-color, #db4437) 16%, transparent); color: var(--error-color, #db4437); }
.badge.plain { color: var(--secondary-text-color); }
.kinds { display: flex; gap: 6px; color: var(--secondary-text-color); --mdc-icon-size: 20px; }
h3 { margin: 18px 4px 2px; font-size: 14px; font-weight: 500; color: var(--secondary-text-color); }
.note { margin: 2px 4px 6px; font-size: 13px; color: var(--secondary-text-color); }
.empty { padding: 28px 8px; text-align: center; color: var(--secondary-text-color); }
time { font-size: 13px; color: var(--secondary-text-color); font-variant-numeric: tabular-nums; flex: none; }
dialog { width: min(480px, 100vw); max-width: 100vw; max-height: min(92vh, 820px); padding: 0; border: 0; border-radius: 24px; background: var(--card-background-color, #fff); color: var(--primary-text-color); box-shadow: 0 12px 48px rgba(0,0,0,.4); overflow: hidden; }
dialog::backdrop { background: rgba(0,0,0,.5); }
.sheet { display: flex; flex-direction: column; max-height: inherit; }
.bar { display: flex; align-items: center; gap: 4px; padding: 10px 12px 4px; }
.bar h2 { flex: 1; margin: 0; font-size: 20px; font-weight: 500; }
.body { padding: 8px 20px 16px; overflow-y: auto; }
.body h3, .body .note { margin-inline: 0; }
.body .row { padding-inline: 0; }
.foot { display: flex; gap: 8px; justify-content: flex-end; padding: 12px 20px 18px; border-top: 1px solid var(--divider-color); }
.foot .danger { margin-inline-end: auto; }
@media (max-width: 520px) { dialog { margin: auto 0 0; border-radius: 24px 24px 0 0; } }
label.field { display: block; margin-top: 14px; font-size: 13px; color: var(--secondary-text-color); }
input[type=text], input[type=date], input[type=time], select { display: block; width: 100%; min-height: 44px; margin-top: 4px; padding: 0 12px; font: inherit; font-size: 16px; color: var(--primary-text-color); background: var(--secondary-background-color); border: 1px solid transparent; border-radius: 10px; color-scheme: var(--scheme, light); }
input:focus, select:focus { border-color: var(--primary-color); outline: none; }
.two { display: grid; grid-template-columns: minmax(0,1fr) minmax(0,1fr); gap: 12px; }
.switch { display: flex; align-items: center; min-height: 48px; margin-top: 12px; font-size: 15px; cursor: pointer; }
.switch span { flex: 1; }
.switch input { appearance: none; width: 44px; height: 26px; margin: 0; border-radius: 13px; background: var(--disabled-color, #9e9e9e); position: relative; transition: background .15s; cursor: pointer; }
.switch input::after { content: ""; position: absolute; top: 3px; left: 3px; width: 20px; height: 20px; border-radius: 50%; background: #fff; transition: transform .15s; }
.switch input:checked { background: var(--primary-color); }
.switch input:checked::after { transform: translateX(18px); }
.window { margin-top: 8px; padding: 10px; border-radius: 14px; border: 1px solid var(--divider-color); }
.days { display: grid; grid-template-columns: repeat(7, minmax(0,1fr)); gap: 4px; }
.days button { min-height: 36px; border-radius: 18px; background: var(--secondary-background-color); color: var(--secondary-text-color); padding: 0; }
.days button[aria-pressed=true] { background: var(--primary-color); color: var(--text-primary-color, #fff); }
.clock { display: flex; align-items: center; gap: 8px; margin-top: 8px; }
.clock input { margin: 0; min-width: 0; }
.error { margin-top: 12px; padding: 10px 14px; border-radius: 10px; font-size: 14px; background: color-mix(in srgb, var(--error-color, #db4437) 14%, transparent); }
.stage { padding: 12px 0 8px; text-align: center; }
.stage p { margin: 6px auto 0; max-width: 34ch; }
.stage .big { font-size: 20px; font-weight: 500; line-height: 1.3; min-height: 2.6em; display: grid; place-items: center; }
.lens { position: relative; width: 132px; height: 132px; margin: 8px auto 14px; border-radius: 50%; display: grid; place-items: center; --mdc-icon-size: 64px; color: var(--primary-color); background: color-mix(in srgb, var(--primary-color) 12%, transparent); }
.lens.run::after { content: ""; position: absolute; inset: 0; border-radius: 50%; border: 3px solid var(--primary-color); animation: pulse 1.8s ease-out infinite; }
.lens.done { color: var(--success-color, #43a047); background: color-mix(in srgb, var(--success-color, #43a047) 16%, transparent); }
.lens.failed { color: var(--error-color, #db4437); background: color-mix(in srgb, var(--error-color, #db4437) 14%, transparent); }
@keyframes pulse { from { transform: scale(1); opacity: .8; } to { transform: scale(1.25); opacity: 0; } }
@media (prefers-reduced-motion: reduce) { .lens.run::after { animation: none; } }
.steps { display: flex; justify-content: center; gap: 8px; margin-top: 10px; }
.steps i { width: 28px; height: 6px; border-radius: 3px; background: var(--divider-color); }
.steps i.on { background: var(--primary-color); }
`;

/** Build an element. Strings become text nodes, so names from outside cannot inject markup. */
function h(tag, props, ...children) {
  const element = document.createElement(tag);
  for (const [key, value] of Object.entries(props || {})) {
    if (value === undefined || value === null || value === false) continue;
    if (key.startsWith("on")) element.addEventListener(key.slice(2), value);
    else if (key === "value" || key === "checked" || key === "disabled") element[key] = value;
    else if (key === "style") Object.assign(element.style, value);
    else element.setAttribute(key, value === true ? "" : value);
  }
  element.append(...children.flat().filter((child) => child !== null && child !== undefined && child !== false));
  return element;
}
const icon = (name) => h("ha-icon", { icon: name });

class AccessPanelCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._tab = "people";
    this._older = [];
    this._card = h("ha-card");
    this._dialog = h("dialog", { oncancel: (event) => { event.preventDefault(); this._close(); } });
    // A click on the backdrop hits the dialog itself
    this._dialog.addEventListener("click", (event) => { if (event.target === this._dialog && !this._draft) this._close(); });
    this.shadowRoot.append(h("style", null, STYLE), this._card, this._dialog);
  }

  static getConfigForm() {
    return {
      schema: [
        { name: "entry_id", selector: { config_entry: { integration: "access_panel" } } },
        { name: "title", selector: { text: {} } },
      ],
    };
  }
  static getStubConfig() { return {}; }
  getCardSize() { return 6; }
  getGridOptions() { return { columns: 12, min_columns: 6 }; }

  setConfig(config) {
    const changed = this._config && this._config.entry_id !== config.entry_id;
    this._config = config;
    if (changed) this._resubscribe(0);
    this._render();
  }

  set hass(hass) {
    const first = !this._hass;
    const language = this._hass?.language;
    this._hass = hass;
    this._dialog.style.setProperty("--scheme", hass.themes?.darkMode ? "dark" : "light");
    if (first && this.isConnected) this._subscribe();
    if (first || language !== hass.language) this._render();
  }

  connectedCallback() {
    if (this._hass) this._subscribe();
    this._clock = setInterval(() => this._render(), 60000);
  }
  disconnectedCallback() {
    clearInterval(this._clock);
    clearTimeout(this._retry);
    this._unsubscribe();
  }

  get t() { return TEXT[(this._hass?.language || "en").startsWith("de") ? "de" : "en"]; }

  // ----- Data -----

  _send(command, data = {}) {
    return this._hass.connection.sendMessagePromise({ type: `access_panel/${command}`, entry_id: this._entry, ...data });
  }

  async _subscribe() {
    if (this._subscription || !this._hass.user?.is_admin) return;
    const token = (this._subscription = { cancel: null });
    try {
      this._entry = this._config?.entry_id;
      if (!this._entry) {
        const panels = await this._hass.connection.sendMessagePromise({ type: "access_panel/panels" });
        this._entry = panels[0]?.entry_id;
        if (!this._entry) throw new Error("no panel");
      }
      const cancel = await this._hass.connection.subscribeMessage(
        (snapshot) => (snapshot ? this._update(snapshot) : this._resubscribe(2000)),
        { type: "access_panel/subscribe", entry_id: this._entry },
      );
      if (this._subscription === token) token.cancel = cancel;
      else cancel();
    } catch (error) {
      if (this._subscription !== token) return;
      this._subscription = null;
      this._data = null;
      this._failed = true;
      this._render();
      this._resubscribe(10000);
    }
  }
  _unsubscribe() {
    this._subscription?.cancel?.()?.catch?.(() => {});
    this._subscription = null;
  }
  _resubscribe(delay) {
    this._unsubscribe();
    clearTimeout(this._retry);
    this._retry = setTimeout(() => this.isConnected && this._hass && this._subscribe(), delay);
  }

  _update(data) {
    this._failed = false;
    this._data = data;
    this._render();
    this._updateDialog?.();
  }

  // ----- Formatting -----

  _format(iso, options) {
    const { locale, config, language } = this._hass;
    const timeZone = locale?.time_zone === "server" ? config.time_zone : undefined;
    const hour12 = { 12: true, 24: false }[locale?.time_format];
    const hours = options.hour ? { hour12 } : {};
    return new Intl.DateTimeFormat(language, { timeZone, ...hours, ...options }).format(new Date(iso));
  }
  _day(iso) { return this._format(iso, { weekday: "long", day: "numeric", month: "long" }); }
  _time(iso) { return this._format(iso, { hour: "2-digit", minute: "2-digit" }); }
  _lastUsed(iso) {
    const seconds = (Date.parse(iso) - Date.now()) / 1000;
    const format = new Intl.RelativeTimeFormat(this._hass.language, { numeric: "auto" });
    for (const [unit, size] of [["day", 86400], ["hour", 3600], ["minute", 60]]) {
      if (-seconds >= size) return `${this.t.lastUsed} ${format.format(Math.round(seconds / size), unit)}`;
    }
    return this.t.justNow;
  }
  _weekdays() {
    // 2024-01-01 was a Monday
    return [...Array(7).keys()].map((day) =>
      new Intl.DateTimeFormat(this._hass.language, { weekday: "short", timeZone: "UTC" }).format(Date.UTC(2024, 0, 1 + day)).replace(".", ""));
  }
  _credentialName({ method, label }) { return label || this.t.method[method] || method; }

  _avatar(person) {
    const picture = person.ha_person && this._hass.states[person.ha_person]?.attributes.entity_picture;
    const off = person.denied ? " off" : "";
    if (picture) {
      const badge = h("span", { class: "badge" + off });
      badge.style.backgroundImage = `url(${JSON.stringify(picture)})`;
      return badge;
    }
    const hue = [...person.name].reduce((sum, letter) => (sum * 31 + letter.codePointAt(0)) % 360, 7);
    const initials = person.name.split(/\s+/).slice(0, 2).map((word) => [...word][0] || "").join("").toUpperCase();
    return h("span", { class: "badge" + off, style: { backgroundColor: `hsl(${hue} 45% 42%)` } }, initials);
  }

  // ----- Card -----

  _render() {
    if (!this._hass || !this._config) return;
    const { t, _data: data } = this;
    if (!this._hass.user?.is_admin) return this._card.replaceChildren(h("div", { class: "empty" }, t.adminOnly));
    if (!data) return this._card.replaceChildren(h("div", { class: "empty" }, this._failed ? t.noPanel : t.loading));

    const problem = !data.available ? t.offline : data.methods.includes("vision") && !data.vision_online ? t.visionOffline : null;
    const tab = (id) => h("button", {
      role: "tab", "aria-selected": String(this._tab === id),
      onclick: () => { this._tab = id; this._render(); },
    }, t[id]);
    this._card.replaceChildren(
      h("header", null,
        h("h2", null, this._config.title || data.name),
        h("span", { class: "status" + (problem ? " bad" : "") }, problem || t.online)),
      h("div", { class: "tabs", role: "tablist" }, tab("people"), tab("history")),
      ...(this._tab === "people" ? this._renderPeople() : this._renderHistory()),
    );
  }

  _renderPeople() {
    const { t, _data: data } = this;
    return [
      data.people.length ? null : h("div", { class: "empty" }, t.noPeople),
      ...data.people.map((person) => {
        const last = person.credentials.map((credential) => credential.last_used).filter(Boolean).sort().at(-1);
        const kinds = [...new Set(person.credentials.map((credential) => credential.method))];
        const sub = person.denied ? t.reason[person.denied] : !kinds.length ? t.nothingEnrolled : last ? this._lastUsed(last) : t.never;
        return h("button", { class: "row", onclick: () => this._openPerson(person) },
          this._avatar(person),
          h("span", { class: "text" },
            h("div", { class: "title" }, person.name),
            h("div", { class: "sub" + (person.denied || !kinds.length ? " warn" : "") }, sub)),
          h("span", { class: "kinds" }, kinds.map((kind) => icon(ICON[kind]))));
      }),
      ...(data.unassigned.length ? [
        h("h3", null, t.unassigned),
        h("p", { class: "note" }, t.unassignedHint),
        ...data.unassigned.map((item) => h("button", { class: "row", onclick: () => this._openUnassigned(item) },
          h("span", { class: "badge plain" }, icon(ICON[item.method])),
          h("span", { class: "text" }, h("div", { class: "title" }, this._unassignedName(item))),
          h("span", { class: "sub" }, t.assign))),
      ] : []),
      h("button", { class: "btn main wide", onclick: () => this._openPerson() }, icon("mdi:account-plus"), t.addPerson),
    ].filter(Boolean);
  }
  _unassignedName({ method, ref, name }) {
    return name ? `${name} (${this.t.method[method]})` : `${this.t.method[method]}, ${this.t.slot} ${ref}`;
  }

  _visit(entry, withName = true) {
    const { t } = this;
    const how = this._credentialName(entry);
    const what = entry.result === "granted" ? how : `${how}: ${t.reason[entry.reason] || t.result[entry.result]}`;
    return h("div", { class: "row" },
      h("span", { class: `badge ${entry.result}` }, icon(RESULT_ICON[entry.result])),
      h("span", { class: "text" },
        h("div", { class: "title" }, withName ? entry.name || (entry.result === "rejected" ? t.result.rejected : t.unknown) : t.result[entry.result]),
        h("div", { class: "sub" }, what + (entry.count > 1 ? ` · ${entry.count}×` : ""))),
      h("time", { datetime: entry.time }, withName ? this._time(entry.time) : this._format(entry.time, { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" })));
  }

  _renderHistory() {
    const { t, _data: data } = this;
    const newest = data.history;
    if (!newest.length) return [h("div", { class: "empty" }, t.noHistory)];
    // New visits push others off the end of the live part; what was loaded before stays in between
    const oldestLive = newest.at(-1).time;
    const entries = [...newest, ...this._older.filter((entry) => entry.time < oldestLive)];
    const rows = [];
    let day;
    for (const entry of entries) {
      const current = this._day(entry.time);
      if (current !== day) rows.push(h("h3", null, (day = current)));
      rows.push(this._visit(entry));
    }
    if (newest.length >= 30 && !this._atEnd) {
      rows.push(h("button", {
        class: "btn wide",
        onclick: async () => {
          const more = await this._send("history", { before: entries.at(-1).time, limit: 50 });
          // Keep the live part as well, so that nothing goes missing when it moves on
          this._older = [...entries, ...more];
          this._atEnd = more.length < 50;
          this._render();
        },
      }, t.more));
    }
    return rows;
  }

  // ----- Dialogs -----

  _show(title, body, foot, update) {
    this._updateDialog = update;
    this._dialog.replaceChildren(h("div", { class: "sheet" },
      h("div", { class: "bar" }, h("button", { class: "icon", "aria-label": this.t.close, onclick: () => this._close() }, icon("mdi:close")), h("h2", null, title)),
      h("div", { class: "body" }, body),
      h("div", { class: "foot" }, foot)));
    if (!this._dialog.open) this._dialog.showModal();
  }
  _close() {
    if (this._enrolling) {
      this._enrolling = false;
      this._send("enroll/cancel").catch(() => {});
    }
    this._draft = this._updateDialog = null;
    this._dialog.close();
    this._dialog.replaceChildren();
  }

  /** Run a command from a button and show what went wrong next to it. */
  async _try(command, data, button) {
    if (button) button.disabled = true;
    try {
      return { value: await this._send(command, data) };
    } catch (error) {
      const body = this._dialog.querySelector(".body");
      body.querySelector(".error")?.remove();
      const box = h("div", { class: "error", role: "alert" }, error.message || String(error));
      body.append(box);
      box.scrollIntoView({ block: "nearest" });
      return null;
    } finally {
      if (button) button.disabled = false;
    }
  }

  /** A delete button that wants to be pressed twice. */
  _deleteButton(label, action) {
    let armed;
    return h("button", {
      class: "btn danger",
      onclick: (event) => {
        const button = event.currentTarget;
        if (armed) return action(button);
        armed = setTimeout(() => { armed = null; button.classList.remove("armed"); button.textContent = label; }, 4000);
        button.classList.add("armed");
        button.textContent = this.t.sure;
      },
    }, label);
  }

  _openPerson(person) {
    const { t } = this;
    const draft = (this._draft = person
      ? { id: person.id, name: person.name, ha_person: person.ha_person, enabled: person.enabled, valid_from: person.valid_from, valid_until: person.valid_until, schedule: structuredClone(person.schedule) }
      : { name: "", ha_person: null, enabled: true, valid_from: null, valid_until: null, schedule: [] });

    const persons = Object.values(this._hass.states).filter((state) => state.entity_id.startsWith("person."));
    const name = h("input", { type: "text", id: "name", maxlength: 60, autocomplete: "off", value: draft.name, oninput: (event) => { draft.name = event.target.value; } });
    const haPerson = h("select", {
      id: "ha-person",
      onchange: (event) => {
        draft.ha_person = event.target.value || null;
        if (!draft.name.trim() && draft.ha_person) {
          draft.name = name.value = this._hass.states[draft.ha_person].attributes.friendly_name || "";
        }
      },
    }, h("option", { value: "" }, t.none), persons.map((state) => h("option", { value: state.entity_id }, state.attributes.friendly_name || state.entity_id)));
    haPerson.value = draft.ha_person || "";
    const date = (key) => h("label", { class: "field" }, t[key === "valid_from" ? "from" : "until"],
      h("input", { type: "date", id: key, value: draft[key] || "", onchange: (event) => { draft[key] = event.target.value || null; } }));

    const schedule = h("div");
    const credentials = h("div");
    this._renderSchedule(schedule, draft);

    const save = async (event) => {
      if (!draft.name.trim()) return name.focus();
      const reply = await this._try("person/save", { person: draft }, event.currentTarget);
      if (!reply) return;
      if (person) return this._close();
      // Go on with enrolling. The snapshot with the new person came before the reply.
      this._openPerson(this._data.people.find((other) => other.id === reply.value));
    };
    const remove = async (button) => {
      if (await this._try("person/delete", { person_id: person.id }, button)) this._close();
    };

    const refresh = () => {
      const current = this._data.people.find((other) => other.id === draft.id);
      if (person && !current) return this._close();
      credentials.replaceChildren(...this._renderCredentials(current));
    };
    this._show(person ? t.editPerson : t.newPerson, [
      h("label", { class: "field" }, t.name, name),
      persons.length ? h("label", { class: "field" }, t.haPerson, haPerson) : null,
      credentials,
      h("label", { class: "switch" }, h("span", null, t.allowed),
        h("input", { type: "checkbox", id: "enabled", role: "switch", checked: draft.enabled, onchange: (event) => { draft.enabled = event.target.checked; } })),
      h("div", { class: "two" }, date("valid_from"), date("valid_until")),
      schedule,
      person ? this._recentVisits(person) : null,
    ], [
      person ? this._deleteButton(t.removePerson, remove) : null,
      h("button", { class: "btn", onclick: () => this._close() }, t.cancel),
      h("button", { class: "btn main", onclick: save }, person ? t.save : t.saveNext),
    ].filter(Boolean), refresh);
    refresh();
    if (!person) name.focus();
  }

  _renderCredentials(person) {
    const { t, _data: data } = this;
    if (!person) return [h("p", { class: "note" }, t.enrollFirst)];
    return [
      h("h3", null, t.credentials),
      ...person.credentials.map((credential) => h("div", { class: "row" },
        h("span", { class: "badge plain" }, icon(ICON[credential.method])),
        h("span", { class: "text" },
          h("div", { class: "title" }, this._credentialName(credential)),
          h("div", { class: "sub" + (credential.missing ? " warn" : "") }, credential.missing ? t.missing : credential.last_used ? this._lastUsed(credential.last_used) : t.never)),
        this._deleteButton(t.remove, (button) => this._try("credential/delete", { method: credential.method, ref: credential.ref }, button)))),
      person.credentials.length ? null : h("p", { class: "note" }, t.nothingEnrolled),
      h("div", { class: "two" }, data.methods.map((method) => h("button", {
        class: "btn", disabled: !data.available, onclick: () => this._openEnroll(person, method),
      }, icon("mdi:plus"), method === "vision" ? t.addVision : t.addFinger))),
    ].filter(Boolean);
  }

  _renderSchedule(container, draft) {
    const { t } = this;
    const redraw = () => this._renderSchedule(container, draft);
    const names = this._weekdays();
    container.replaceChildren(
      h("h3", null, draft.schedule.length ? t.times : `${t.times}: ${t.always}`),
      ...draft.schedule.map((window) => h("div", { class: "window" },
        h("div", { class: "days" }, names.map((label, day) => h("button", {
          type: "button", "aria-pressed": String(window.days.includes(day)),
          onclick: () => {
            const days = window.days.includes(day) ? window.days.filter((other) => other !== day) : [...window.days, day].sort();
            if (days.length) window.days = days;
            redraw();
          },
        }, label))),
        h("div", { class: "clock" },
          h("input", { type: "time", required: true, "aria-label": t.from, value: window.start, onchange: (event) => { window.start = event.target.value || window.start; } }),
          "–",
          h("input", { type: "time", required: true, "aria-label": t.until, value: window.end, onchange: (event) => { window.end = event.target.value || window.end; } }),
          h("button", { class: "icon", "aria-label": t.remove, onclick: () => { draft.schedule.splice(draft.schedule.indexOf(window), 1); redraw(); } }, icon("mdi:delete-outline"))))),
      h("button", { class: "btn wide", onclick: () => { draft.schedule.push({ days: [0, 1, 2, 3, 4], start: "08:00", end: "17:00" }); redraw(); } }, icon("mdi:plus"), t.addTime));
  }

  _recentVisits(person) {
    const box = h("div");
    this._send("history", { person_id: person.id, limit: 5 }).then((entries) => {
      if (entries.length) box.append(h("h3", null, this.t.recent), ...entries.map((entry) => this._visit(entry, false)));
    }).catch(() => {});
    return box;
  }

  _openUnassigned(item) {
    const { t, _data: data } = this;
    const people = h("select", { id: "owner" }, data.people.map((person) => h("option", { value: person.id }, person.name)));
    const label = item.method === "finger" ? this._fingerSelect() : h("input", { type: "text", id: "label", maxlength: 40, placeholder: t.labelHint });
    const key = { method: item.method, ref: item.ref };
    this._show(t.assignTitle, [
      h("div", { class: "row" }, h("span", { class: "badge plain" }, icon(ICON[item.method])), h("span", { class: "text title" }, this._unassignedName(item))),
      data.people.length ? h("label", { class: "field" }, t.assignTo, people) : h("p", { class: "note" }, t.noPeople),
      h("label", { class: "field" }, item.method === "finger" ? t.which : t.label, label),
    ], [
      this._deleteButton(t.remove, async (button) => { if (await this._try("credential/delete", key, button)) this._close(); }),
      h("button", { class: "btn", onclick: () => this._close() }, t.cancel),
      h("button", {
        class: "btn main", disabled: !data.people.length,
        onclick: async (event) => { if (await this._try("credential/assign", { ...key, person_id: people.value, label: label.value }, event.currentTarget)) this._close(); },
      }, t.assign),
    ]);
  }
  _fingerSelect() {
    return h("select", { id: "finger" }, h("option", { value: "" }, "–"), this.t.fingers.map((finger) => h("option", { value: finger }, finger)));
  }

  // ----- Enrollment -----

  _openEnroll(person, method) {
    const { t } = this;
    const vision = method === "vision";
    const label = vision ? h("input", { type: "text", id: "label", maxlength: 40, placeholder: t.labelHint }) : this._fingerSelect();
    this._draft = null;
    const start = async (event) => {
      if (!(await this._try("enroll/start", { person_id: person.id, method, label: label.value }, event?.currentTarget))) return;
      this._enrolling = true;
      this._runEnroll(person, method, label.value);
    };
    this._show(vision ? t.enrollVision : t.enrollFinger, [
      h("div", { class: "stage" }, h("div", { class: "lens" }, icon(vision ? ICON.face : ICON.finger)), h("p", null, vision ? t.visionIntro : t.fingerIntro)),
      h("label", { class: "field" }, vision ? t.label : t.which, label),
    ], [
      h("button", { class: "btn", onclick: () => this._backTo(person) }, t.cancel),
      h("button", { class: "btn main", onclick: start }, t.start),
    ]);
  }
  _backTo(person) {
    const current = this._data?.people.find((other) => other.id === person.id);
    if (current) this._openPerson(current);
    else this._close();
  }

  _runEnroll(person, method, label) {
    const { t } = this;
    const vision = method === "vision";
    const finish = async () => {
      this._enrolling = false;
      await this._send("enroll/cancel").catch(() => {});
    };
    const update = () => {
      const enrollment = this._data?.enrollment;
      if (!enrollment || !this._enrolling) return;
      const { state, hint, step, steps, reason } = enrollment;
      let text, below, foot;
      if (state === "running") {
        text = vision ? t.hint[hint] || t.lookAt : step >= steps ? t.saving : step ? t.lift : t.place;
        below = vision ? null : h("div", { class: "steps" }, [...Array(steps).keys()].map((index) => h("i", { class: index < step ? "on" : "" })));
        foot = [h("button", { class: "btn", onclick: async () => { await finish(); this._backTo(person); } }, t.cancel)];
      } else if (state === "done") {
        text = t.stored;
        below = h("p", null, `${t.storedFor} ${person.name}`);
        foot = [
          h("button", { class: "btn", onclick: async () => { await finish(); this._backTo(person); } }, t.another),
          h("button", { class: "btn main", onclick: async () => { await finish(); this._close(); } }, t.done),
        ];
      } else {
        text = t.failed[reason] || t.failed.other;
        foot = [
          h("button", { class: "btn", onclick: async () => { await finish(); this._backTo(person); } }, t.cancel),
          h("button", {
            class: "btn main",
            onclick: async (event) => {
              const button = event.currentTarget;
              await finish();
              if (!(await this._try("enroll/start", { person_id: person.id, method, label }, button))) return;
              this._enrolling = true;
              update();
            },
          }, t.again),
        ];
      }
      const symbol = state === "done" ? "mdi:check-bold" : state === "failed" ? "mdi:close-thick" : vision ? ICON.face : ICON.finger;
      this._show(vision ? t.enrollVision : t.enrollFinger, [
        h("div", { class: "stage", "aria-live": "polite" },
          h("div", { class: `lens ${state === "running" ? "run" : state}` }, icon(symbol)),
          h("div", { class: "big" }, text), below),
      ], foot, update);
    };
    this._updateDialog = update;
    update();
  }
}

// The frontend replaces window.customElements while it starts. This file is loaded before that, and an
// element defined too early would be lost.
customElements.whenDefined("home-assistant").then(() => {
  if (window.customElements.get("access-panel-card")) return;
  window.customElements.define("access-panel-card", AccessPanelCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "access-panel-card",
    name: "Access Panel",
    description: "People, enrollment and history of an access panel",
    documentationURL: "https://github.com/BobMcGlobus/esphome-dfrobot-ai10",
  });
});
