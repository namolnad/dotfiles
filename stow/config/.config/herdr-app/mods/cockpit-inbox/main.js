// Dan's inbox: the PRs waiting on his review, by repo, and the open questions
// agents have for him, by project. bin/inbox writes the data on the chief's
// machine every two minutes; this panel reads it every thirty seconds.
// Clicking a PR opens it in the browser.

import { View, div } from "gpui-kit";
import { h_flex, v_flex, ScrollHandle } from "gpui-base";
import { exec, home, readTextFile, theme } from "herdr";

const FILE = "/Library/Application Support/control/inbox.json";

function groupBy(list, key) {
  const groups = new Map();
  for (const item of list) {
    const k = item[key] || "other";
    if (!groups.has(k)) groups.set(k, []);
    groups.get(k).push(item);
  }
  return [...groups.entries()].sort(([a], [b]) => a.localeCompare(b));
}

function ago(iso) {
  const mins = Math.round((Date.now() - Date.parse(iso)) / 60000);
  if (!Number.isFinite(mins)) return "";
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins} min ago`;
  return `${Math.round(mins / 60)} h ago`;
}

export default class CockpitInbox extends View {
  init(_props, cx) {
    this.data = null;
    this.error = null;
    this.open = new Set(); // questions expanded to show their lines
    this.scroll = ScrollHandle.new();
    this.load(cx);
    cx.timer.every(30000, (cx) => this.load(cx));
  }

  async load(cx) {
    try {
      const text = await readTextFile(home() + FILE);
      this.data = text ? JSON.parse(text) : null;
      this.error = text ? null : "No inbox yet: bin/inbox writes it.";
    } catch (e) {
      this.error = `Can't read the inbox: ${e}`;
    }
    cx.notify();
  }

  heading(t, text, count) {
    return h_flex().gap(6).px(10).pt(10).pb(4).items_center()
      .child(div().text_size(12).text_color(t.foreground).child(text))
      .child(div().text_size(11).text_color(t.muted).child(String(count)));
  }

  group(t, name) {
    return div().px(10).pt(6).pb(2).text_size(11).text_color(t.muted).child(name);
  }

  prRow(t, pr) {
    return h_flex().id(`pr-${pr.repo}-${pr.number}`).gap(6).px(14).py(2).items_center().rounded(4)
      .cursor_pointer().hover((s) => s.bg(t.hover))
      .on_click(() => { exec("open", [pr.url]); })
      .child(div().text_size(12).text_color(pr.changes_requested ? t.blocked : t.accent ?? t.foreground).child(`#${pr.number}`))
      .child(div().flex_1().text_size(12).text_color(t.foreground).truncate().child(pr.title));
  }

  questionRow(t, q, i, cx) {
    const key = `${q.project}|${q.topic}`;
    const expanded = this.open.has(key);
    const col = v_flex().px(14).py(2);
    col.child(h_flex().id(`q-${i}`).gap(6).items_center().rounded(4).cursor_pointer()
      .hover((s) => s.bg(t.hover))
      .on_click((_e, cx) => {
        expanded ? this.open.delete(key) : this.open.add(key);
        cx.notify();
      })
      .child(div().text_size(11).text_color(t.muted).child(expanded ? "▾" : "▸"))
      .child(div().flex_1().text_size(12).text_color(t.foreground).truncate().child(q.topic)));
    if (expanded) {
      for (const line of q.lines) {
        col.child(div().pl(14).text_size(11.5).text_color(t.muted).child(line));
      }
    }
    return col;
  }

  render(cx) {
    const t = theme();
    const body = v_flex().w_full().pb(10);
    if (this.error || !this.data) {
      body.child(div().p(10).text_size(12).text_color(t.muted).child(this.error ?? "Loading…"));
    } else {
      const { prs = [], questions = [], updated } = this.data;
      body.child(this.heading(t, "To review", prs.length));
      if (!prs.length) body.child(div().px(14).text_size(12).text_color(t.muted).child("Nothing waiting on you."));
      for (const [repo, list] of groupBy(prs, "repo")) {
        body.child(this.group(t, repo));
        for (const pr of list) body.child(this.prRow(t, pr));
      }
      body.child(this.heading(t, "Questions", questions.length));
      if (!questions.length) body.child(div().px(14).text_size(12).text_color(t.muted).child("No open questions."));
      let i = 0;
      for (const [project, list] of groupBy(questions, "project")) {
        body.child(this.group(t, project));
        for (const q of list) body.child(this.questionRow(t, q, i++, cx));
      }
      body.child(div().px(10).pt(10).text_size(10.5).text_color(t.muted).child(`updated ${ago(updated)}`));
    }
    return div().id("inbox").size_full().bg(t.surface).overflow_y_scrollbar().track_scroll(this.scroll).child(body);
  }
}
