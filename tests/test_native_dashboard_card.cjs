// SPDX-License-Identifier: GPL-3.0-or-later
const test = require("node:test");
const assert = require("node:assert/strict");
class Element {
  constructor(tag) { this.tag = tag; this.children = []; this.isConnected = true; this.textContent = ""; }
  attachShadow() { return this.shadowRoot = new Element("shadow"); }
  append(...children) { this.children.push(...children); }
  replaceChildren(...children) { this.children = children; }
  addEventListener(name, cb) { this[name] = cb; }
}
global.HTMLElement = Element;
global.document = {hidden: false, createElement: tag => new Element(tag),
  addEventListener() {}, removeEventListener() {}};
const definitions = new Map();
global.customElements = {get: tag => definitions.get(tag), define: (tag, cls) => definitions.set(tag, cls)};
require("../custom_components/ha_family_medication/family-medication-card.js");
const Card = definitions.get("ha-family-medication-card");
const flush = () => new Promise(resolve => setImmediate(resolve));
const nodes = root => [root, ...root.children.flatMap(nodes)];
const text = card => nodes(card.shadowRoot).map(n => n.textContent).join(" ");
function fixture(id = "p1") {
  const now = Date.now();
  return {view: {profile: id, healthy: true, schema_version: 1, revision: 1,
    published_at: new Date(now - 1000).toISOString(), expires_at: new Date(now + 89000).toISOString(),
    local_date: "2026-12-15", periods: {morning: {status: "due", due: new Date(now).toISOString()}}},
    dashboard_actions: {morning: [{period: "morning", action: "acknowledge",
      due: new Date(now).toISOString(), generation: 1}]},
    history: {available: true, rows: [{period: "morning", action: "taken",
      source: "dashboard", recorded_at: new Date(now).toISOString()}]}};
}
function session(callWS, id = "test") {
  return {user: {id}, connection: {connected: true}, config: {time_zone: "UTC"}, callWS};
}
test("renders only discovered profiles and submits exact authorized selection", async () => {
  const card = new Card(), calls = [], data = fixture();
  card.hass = session(async msg => {
    calls.push(msg);
    if (msg.type.endsWith("/dashboard_profiles")) return {profiles: ["p1"]};
    if (msg.type.endsWith("/dashboard_status")) return data;
    return {};
  });
  await flush();
  assert.match(text(card), /p1.*Due/);
  const button = nodes(card.shadowRoot).find(n => n.tag === "button");
  assert.ok(button);
  await button.click();
  assert.deepEqual(calls.find(c => c.type === "call_service").service_data,
    {profile_id: "p1", ...data.dashboard_actions.morning[0]});
  assert.equal(calls.filter(c => c.type.endsWith("/dashboard_profiles")).length, 2);
  card.disconnectedCallback();
  assert.doesNotMatch(text(card), /p1/);
});
test("discard pending result after identity changes", async () => {
  const card = new Card();
  let resolveOld;
  card.hass = session(msg => msg.type.endsWith("/dashboard_profiles")
    ? Promise.resolve({profiles: ["p1"]}) : new Promise(resolve => {resolveOld = resolve;}));
  await flush();
  card.hass = session(async () => ({profiles: []}), "new-user");
  await flush();
  resolveOld(fixture());
  await flush();
  assert.match(text(card), /No profiles assigned/);
  assert.doesNotMatch(text(card), /p1/);
});
test("expired view has no action controls; failed profile read is unavailable", async () => {
  const card = new Card(), data = fixture();
  data.view.published_at = new Date(Date.now() - 100000).toISOString();
  data.view.expires_at = new Date(Date.now() - 10000).toISOString();
  card.hass = session(async msg => {
    if (msg.type.endsWith("/dashboard_profiles")) return {profiles: ["p1", "p2"]};
    if (msg.profile_id === "p2") throw Error("denied");
    return data;
  });
  await flush();
  assert.match(text(card), /Status unavailable/);
  assert.equal(nodes(card.shadowRoot).filter(n => n.tag === "button").length, 0);
});
test("disconnect clears status and blocks captured action", async () => {
  const card = new Card(), calls = [];
  const hass = session(async msg => {
    calls.push(msg);
    return msg.type.endsWith("/dashboard_profiles") ? {profiles: ["p1"]} : fixture();
  });
  card.hass = hass;
  await flush();
  const button = nodes(card.shadowRoot).find(n => n.tag === "button");
  hass.connection.connected = false;
  card.hass = hass;
  await button.click();
  assert.doesNotMatch(text(card), /p1/);
  assert.equal(calls.filter(c => c.type === "call_service").length, 0);
});
