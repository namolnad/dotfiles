// The cockpit's switch between its two views: Overview (the chief and every
// lead) and Work (the shown tab, for diving into one agent). ctrl-shift-o and
// ctrl-shift-w in keys.json can run the same layout.select commands.

import { View, div } from "gpui-kit";
import { h_flex } from "gpui-base";
import { agents, layout, run, theme } from "herdr";

const VIEWS = [["overview", "Overview"], ["work", "Work"]];

export default class CockpitViews extends View {
  // The stack's shown child, as the app has it (clicks and layout.select
  // included); a stack without one shows its first child.
  shown() {
    const find = (n) => n?.id === "views" ? n : (n?.children ?? []).map(find).find(Boolean);
    return find(layout())?.active ?? "overview";
  }

  render() {
    const t = theme();
    const waiting = agents().filter((a) => a.status === "blocked").length;
    const bar = h_flex().size_full().gap(4).px(8).items_center().text_size(12).bg(t.chrome);
    for (const [id, label] of VIEWS) {
      const on = this.shown() === id;
      bar.child(div().id(id).px(10).py(3).rounded(5).cursor_pointer()
        .bg(on ? t.selected : t.chrome).text_color(on ? t.foreground : t.muted)
        .hover((s) => s.bg(t.hover).text_color(t.foreground))
        .on_click(() => {
          run("layout.select", { stack: "views", child: id });
        })
        .child(label));
    }
    bar.child(div().flex_1());
    if (waiting) bar.child(div().text_color(t.blocked).child(`${waiting} waiting on you`));
    return bar;
  }
}
