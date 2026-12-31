/*
MIT License

Copyright (c) 2026 Soobean

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
*/
// Read-only Flowmap panel. Open the standalone HTML paired with each JSON.
import { View, div } from "gpui-kit";
import { v_flex, h_flex } from "gpui-base";
import { exec, readTextFile, watchFolder, theme, checking } from "herdr";

const dir = () => __MAP_DIR__;
const FILE = /^(.+)-v(\d+)\.json$/;
const VIEWS = [["flow", "Flows"], ["diff", "Changes"], ["nodes", "Components"]];
// Edge states that are not in place yet, and node statuses likewise.
const stages = Object.entries(__STAGES__);
function stage(value) {
  const label = (value || 'Unknown').toLowerCase();
  return stages.find(([,words]) => words.some(word => label.includes(word.toLowerCase())))?.[0] || 'recorded';
}
const isPending = s => ['reviewing','building','planned'].includes(stage(s));

const byId = (g) => Object.fromEntries([...g.nodes, ...g.edges].map((x) => [x.id, x]));
const num = (id) => Number(id.slice(1));

// What differs between two versions, by stable id.
function compare(prev, cur) {
  const a = byId(prev), b = byId(cur), rows = [];
  const label = (g, x) => !x ? "" : x.id.startsWith("n") ? x.name
    : `${byId(g)[x.a]?.name ?? x.a} → ${byId(g)[x.b]?.name ?? x.b} · ${x.kind}`;
  for (const id of [...new Set([...Object.keys(a), ...Object.keys(b)])].sort((x, y) => num(x) - num(y))) {
    if (JSON.stringify(a[id]) === JSON.stringify(b[id])) continue;
    const action = !a[id] ? "Added" : !b[id] ? "Removed" : "Changed";
    const fields = action !== "Changed" ? [] : fieldsChanged(a[id], b[id]);
    rows.push({ id, action, text: label(b[id] ? cur : prev, b[id] ?? a[id]), fields });
  }
  return rows;
}
function fieldsChanged(x, y) {
  const flat = (o) => ({ ...o, meta: undefined, ...Object.fromEntries(Object.entries(o.meta ?? {}).map(([k, v]) => [`meta.${k}`, v])) });
  const p = flat(x), q = flat(y);
  return [...new Set([...Object.keys(p), ...Object.keys(q)])].filter((k) => p[k] !== q[k])
    .map((k) => `${k.replace("meta.", "")}: ${p[k] ?? "None"} → ${q[k] ?? "None"}`);
}

export default class FlowmapPanel extends View {
  init(_props, cx) {
    const saved = localStorage.getItem("view");
    this.view = VIEWS.some(([id]) => id === saved) ? saved : "flow";
    this.family = localStorage.getItem("family");
    this.loadId = 0;
    this.families = {};    // prefix -> newest version number
    this.map = undefined;  // undefined: loading, null: nothing to show (this.error says why)
    this.prev = null;      // the version before, when its file is there
    this.error = null;
    this.error2 = null;    // why "Open map" failed, if it did
    if (checking()) return;
    this.load(cx);
    cx.spawn(async (cx) => {
      for (;;) {
        try { await watchFolder(dir()); } catch { return; }
        this.load(cx);
      }
    });
  }

  load(cx) {
    const request = ++this.loadId;
    cx.spawn(async (cx) => {
      try {
        const ls = await exec("ls", [dir()], { timeout: 10000 });
        if (request !== this.loadId) return;
        if (ls.code !== 0) throw new Error(`Directory unavailable: ${dir()}`);
        const families = Object.create(null);
        for (const name of ls.stdout.split("\n")) {
          const m = FILE.exec(name.trim());
          if (m) families[m[1]] = Math.max(families[m[1]] ?? 0, Number(m[2]));
        }
        this.families = families;
        const names = Object.keys(families).sort();
        if (!names.length) throw new Error("No maps yet. Create a map with the Flowmap skill.");
        const family = names.includes(this.family) ? this.family : names[0];
        const v = families[family];
        const read = async (n) => {
          const text = await readTextFile(`${dir()}/${family}-v${n}.json`);
          const g = JSON.parse(text);
          if (g?.rev !== n || g.version !== 2 || !Array.isArray(g.nodes) || !Array.isArray(g.edges)
              || !g.nodes.every(x => x?.id && x.name)
              || !g.edges.every(x => x?.id && x.a && x.b))
            throw new Error(`${family}-v${n}.json has an invalid format or revision.`);
          return g;
        };
        const [map, prev] = await Promise.all([read(v), v > 1 ? read(v - 1).catch(() => null) : null]);
        if (request !== this.loadId) return;
        this.family = family;
        this.map = map; this.prev = prev; this.version = v; this.error = null;
      } catch (e) {
        if (request !== this.loadId) return;
        this.map = null; this.error = e.message;
      }
      cx.notify();
    });
  }

  pill(id, label, on, t, click) {
    return div().id(id).h(24).px(9).flex().items_center().rounded(6).cursor_pointer().text_size(12)
      .bg(on ? t.selected : t.chrome).text_color(on ? t.foreground : t.muted).hover((s) => s.bg(t.hover))
      .on_click(click).child(label);
  }

  badge(text, t) {
    const pending = isPending(text);
    return div().flex_none().px(5).rounded(4).border(1).text_size(11)
      .border_color(pending ? t.accent : t.border).text_color(pending ? t.accent : t.dim).child(text);
  }

  section(title, count, t) {
    return h_flex().w_full().px(14).py(6).gap(6).items_center().bg(t.chrome).border_b(1).border_color(t.border).text_size(12)
      .child(div().text_color(t.foreground).font_semibold().child(title))
      .child(div().text_color(t.dim).child(String(count)));
  }

  // One business flow after another; inside a flow the connections in the order they were recorded.
  flowBody(t) {
    const g = this.map, node = byId(g), groups = new Map();
    for (const e of g.edges) {
      const key = e.meta?.flow ?? "Unassigned";
      groups.set(key, [...(groups.get(key) ?? []), e]);
    }
    return v_flex().w_full().children([...groups].flatMap(([flow, edges]) => [
      this.section(flow, edges.length, t),
      ...edges.map((e) => {
        const m = e.meta ?? {};
        const detail = [m.phase, m.payload, m.control, m.protocol, m.port].filter(Boolean).join(" · ");
        return v_flex().id(`kf-${e.id}`).w_full().px(14).py(8).gap(3).border_b(1).border_color(t.border)
          .child(h_flex().w_full().gap(6).items_start()
            .child(div().flex_1().min_w(0).text_color(t.foreground).child(`${node[e.a]?.name ?? e.a} → ${node[e.b]?.name ?? e.b}`))
            .child(this.badge(e.kind, t))
            .when(Boolean(m.state), (el) => el.child(this.badge(m.state, t))))
          .when(Boolean(detail), (el) => el.child(div().w_full().text_size(12).text_color(t.muted).child(detail)))
          .when(Boolean(m.before || m.after), (el) => el.child(div().w_full().text_size(12).text_color(t.accent).child(`Before ${m.before ?? "Unknown"} → After ${m.after ?? "Unknown"}`)))
          .when(Boolean(m.reason), (el) => el.child(div().w_full().text_size(12).text_color(t.muted).child(`Reason: ${m.reason}`)))
          .when(Boolean(m.check), (el) => el.child(div().w_full().text_size(12).text_color(t.accent).child(`Open questions: ${m.check}`)))
          .when(Boolean(m.source), (el) => el.child(div().w_full().text_size(11).text_color(t.dim).child(`Source: ${m.source}`)));
      }),
    ]));
  }

  // What the newest version changed against the one before, then the version history.
  diffBody(t) {
    const g = this.map;
    const rows = this.prev ? compare(this.prev, g) : [];
    const tone = { Added: t.accent, Removed: t.ansi1, Changed: t.ansi3 };
    return v_flex().w_full()
      .child(this.section(this.prev ? `v${this.version - 1} → v${this.version}` : `v${this.version}`, rows.length, t))
      .when(!this.prev, (el) => el.child(div().p(14).text_color(t.dim)
        .child(this.version > 1 ? `v${this.version - 1} is unavailable for comparison.` : "First revision. Future changes will appear here.")))
      .children(rows.map((r) => v_flex().id(`kf-d-${r.id}`).w_full().px(14).py(8).gap(3).border_b(1).border_color(t.border)
        .child(h_flex().w_full().gap(6).items_start()
          .child(div().flex_none().px(5).rounded(4).border(1).border_color(tone[r.action]).text_color(tone[r.action]).text_size(11).child(r.action))
          .child(div().flex_1().min_w(0).text_color(t.foreground).child(r.text)))
        .children(r.fields.map((f) => div().w_full().text_size(12).text_color(t.muted).child(f)))))
      .child(this.section("History", g.log.length, t))
      .children([...g.log].reverse().map((line) => div().w_full().px(14).py(6).border_b(1).border_color(t.border).text_size(12).text_color(t.muted).child(line)));
  }

  // The parts, grouped by the boundary they were recorded in.
  nodesBody(t) {
    const g = this.map, groups = new Map();
    for (const n of g.nodes) {
      const key = n.meta?.zone ?? n.meta?.vpc ?? "Unknown boundary";
      groups.set(key, [...(groups.get(key) ?? []), n]);
    }
    return v_flex().w_full().children([...groups].flatMap(([zone, nodes]) => [
      this.section(zone, nodes.length, t),
      ...nodes.map((n) => v_flex().id(`kf-${n.id}`).w_full().px(14).py(8).gap(3).border_b(1).border_color(t.border)
        .child(h_flex().w_full().gap(6).items_start()
          .child(div().flex_1().min_w(0).text_color(t.foreground).child(n.name))
          .child(this.badge(n.kind, t))
          .child(this.badge(n.status, t)))
        .when(Boolean(n.meta?.role), (el) => el.child(div().w_full().text_size(12).text_color(t.muted).child(n.meta.role)))
        .when(Boolean(n.note), (el) => el.child(div().w_full().text_size(12).text_color(t.muted).child(n.note)))
        .when(Boolean(n.meta?.source), (el) => el.child(div().w_full().text_size(11).text_color(t.dim).child(`Source: ${n.meta.source}`)))),
    ]));
  }

  render() {
    const t = theme();
    const g = this.map, names = Object.keys(this.families).sort();
    const html = `${dir()}/${this.family}-v${this.version}.html`;
    const pending = g ? g.edges.filter((e) => isPending(e.meta?.state || "Unknown")).length : 0;
    return v_flex().id("flowmap").size_full().min_h(0).bg(t.background).text_color(t.foreground).text_size(13)
      .child(h_flex().h(36).flex_none().px(10).gap(4).items_center().border_b(1).border_color(t.border)
        .children(VIEWS.map(([id, label]) => this.pill(`kf-view-${id}`, label, this.view === id, t,
          (_e, cx) => { this.view = id; localStorage.setItem("view", id); cx.notify(); })))
        .child(div().flex_1())
        .when(Boolean(g), (el) => el.child(div().id("kf-open").h(24).px(9).flex().items_center().rounded(6).cursor_pointer().text_size(12)
          .text_color(t.muted).hover((s) => s.bg(t.hover).text_color(t.foreground))
          .tooltip("Open this revision in your default browser")
          .on_click((_e, cx) => { cx.spawn(async (cx) => {
            const opened = await exec("open", [html], { timeout: 10000 });
            if (html !== `${dir()}/${this.family}-v${this.version}.html`) return;
            this.error2 = opened.code === 0 ? null : "Could not open the matching HTML file.";
            cx.notify();
          }); }).child("Open map"))))
      .when(Boolean(g), (el) => el.child(v_flex().flex_none().w_full().px(14).py(7).gap(2).border_b(1).border_color(t.border)
        .child(div().w_full().text_color(t.foreground).child(`${g.title} · v${this.version}`))
        .child(div().w_full().text_size(11).text_color(t.dim)
          .child(`Components ${g.nodes.length} · Connections ${g.edges.length} · Pending ${pending}`))))
      .when(Boolean(this.error2), (el) => el.child(div().flex_none().w_full().px(14).py(6).text_size(12).text_color(t.ansi1).child(this.error2)))
      .when(names.length > 1, (el) => el.child(h_flex().flex_none().w_full().px(10).py(5).gap(2).flex_wrap().items_center().border_b(1).border_color(t.border)
        .children(names.map((name) => this.pill(`kf-fam-${name}`, name, this.family === name, t,
          (_e, cx) => { this.family = name; this.map = undefined; this.prev = null; this.error2 = null; cx.notify(); localStorage.setItem("family", name); this.load(cx); })))))
      .child(v_flex().id(`kf-body-${this.view}`).flex_1().min_h(0).overflow_y_scrollbar()
        .when(g === undefined, (el) => el.child(div().p(14).text_color(t.dim).child("Loading…")))
        .when(g === null, (el) => el.child(div().p(14).text_color(t.dim).child(this.error ?? "")))
        .when(Boolean(g), (el) => el.child(this.view === "flow" ? this.flowBody(t) : this.view === "diff" ? this.diffBody(t) : this.nodesBody(t))));
  }
}
