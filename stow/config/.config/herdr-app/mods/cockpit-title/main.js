// The strip above each cockpit tile: the agent's status, its name, how many
// helpers it has working, and ↗ to dive in (the Work view, focused on it).
// Props: { text, terminal }.

import { View, div } from "gpui-kit";
import { h_flex } from "gpui-base";
import { agents, terminals, run, theme, props } from "herdr";

const WORDS = { working: "working", blocked: "needs you", done: "finished", idle: "idle" };

export default class CockpitTitle extends View {
  render() {
    const t = theme();
    const { text, terminal } = props() ?? {};
    const all = terminals();
    const status = agents().find((a) => a.address === terminal)?.status ?? null;
    const helpers = all.filter((k) => k.parent === terminal && k.state === "live");
    const busy = helpers.filter((k) => agents().find((a) => a.address === k.address)?.status === "working").length;
    const color = (status && t[status]) || t.muted;
    const glyph = status === "working" ? "◐" : status === "idle" ? "○" : status ? "●" : "·";
    const row = h_flex().size_full().gap(8).items_center().text_size(12).bg(t.surface)
      .child(div().text_color(color).child(glyph))
      .child(div().text_color(t.foreground).child(text ?? terminal ?? ""))
      .child(div().text_color(t.muted).child(status ? WORDS[status] ?? status : ""));
    if (helpers.length) row.child(div().text_color(t.muted).child(`· ${busy}/${helpers.length} workers busy`));
    if (!terminal) return row;
    return row
      .child(div().flex_1())
      .child(div().id("open").px(6).rounded(4).text_color(t.muted).cursor_pointer()
        .hover((s) => s.bg(t.hover).text_color(t.foreground))
        .on_click(() => {
          run("layout.select", { stack: "views", child: "work" });
          run("agent.focus", { terminal });
        })
        .child("↗"));
  }
}
