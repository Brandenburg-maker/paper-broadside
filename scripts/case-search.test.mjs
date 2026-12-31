import assert from "node:assert/strict";
import test from "node:test";
import { searchCases } from "../src/case-search.mjs";
import { swarmItem } from "../src/swarm-data.mjs";

const record = {
  id: "PIR-2026-000001",
  claim: "样本计数差异",
  title: "A Test of Sample Counts",
  journal: "NeurIPS 2023 · ICML 2025",
  paperUrl: "https://arxiv.org/abs/2601.12345v2",
  doi: "10.1234/example",
  published: "2025-07-20",
  created: "2026-01-01",
  category: "评测口径",
  level: "L2",
  assessment: "未评估",
  response: "未登记回应",
  status: "已发表",
  scope: "泛 AI",
  open: [{}],
  evidence: [{ id: "EVID-000001", note: "补充对照组" }],
};
const first = swarmItem(record, "/cases/" + record.id + "/");
const second = swarmItem({
  ...record, id: "PIR-2026-000002", scope: "跨领域", open: [], evidence: [],
  paperUrl: undefined, doi: undefined, journal: "ICML 2023",
}, "/cases/PIR-2026-000002/");
const search = (params, items = [first, second]) => searchCases(items, new URLSearchParams(params));

test("蜂群搜索复用全库标识符、正文和证据定位规则", () => {
  for (const q of [
    "ＳＡＭＰＬＥ  对照组", "10.1234/EXAMPLE", "https://arxiv.org/pdf/2601.12345v1.pdf",
    "PIR-2026-000001", "arXiv:2601.12345", "https://doi.org/10.1234/example",
  ]) assert.deepEqual(search({ q }).selected, [first], q);
  assert.equal(search({ q: "EVID-00000" }).selected.length, 0);
  const hit = search({ q: "evid-000001" }).selected;
  assert.equal(hit.length, 1);
  assert.equal(hit[0].url, first.url + "#EVID-000001");
  assert.equal(search({ q: "计数" }, hit).selected[0].url, hit[0].url);
  assert.equal(search({ q: "计数" }).selected[0].url, first.url);
});

test("原有九个筛选参数仍可叠加，切换分组不会扩大范围", () => {
  const params = {
    f0: "评测口径", f1: "L2", f2: "未评估", f3: "未登记回应", f4: "已发表",
    f5: "2025", f6: "2026", f7: "待调查", f8: "泛 AI",
  };
  assert.deepEqual(search(params).selected, [first]);
  const { selected, counts } = search({ f8: "泛 AI" });
  assert.deepEqual(selected, [first]);
  assert.equal(counts.get("f8").get("跨领域"), 1);
  assert.equal(counts.get("f7").has("无开放任务"), false);
  assert.equal(search({ f8: "跨领域" }, selected).selected.length, 0);
  assert.deepEqual(search({}, selected).selected, selected);
});

test("同一条案件的会议与年份不能跨届拼接，计数允许单独更改一项", () => {
  const { selected, counts } = search({ venue: "ICML", year: "2023" });
  assert.deepEqual(selected, [second]);
  assert.equal(counts.get("venue").get("NeurIPS"), 1);
  assert.equal(counts.get("year").get("2025"), 1);
  assert.equal(search({ venue: "ICML", year: "2023", q: "对照组" }).selected.length, 0);
});

test("学科、子学科和待分类都参与搜索，并按案件去重计数", () => {
  const items = [{ ...first, field: "17", subfield: "1702" }, second];
  for (const field of ["17", "1702"]) {
    const { selected, counts } = search({ field, venue: "ICML" }, items);
    assert.deepEqual(selected, [items[0]]);
    assert.equal(counts.get("field").get("pending"), 1);
    assert.equal(counts.get("field").get("17"), 1);
  }
  assert.deepEqual(search({ field: "pending" }, items).selected, [second]);
});

test("索引只匹配案件内容，不把 JSON 属性名当作原文", () => {
  assert.deepEqual(search({ q: "待调查" }).selected, [first]);
  assert.equal(search({ q: "paperUrl" }).selected.length, 0);
  assert.equal(search({ q: "assessment" }).selected.length, 0);
});

test("全库搜索、分组列表和首页弹层各自保留检索范围", async (t) => {
  const { routes } = await import("../src/swarm-location.ts");
  const previous = { location: globalThis.location, history: globalThis.history };
  t.after(() => {
    for (const [key, value] of Object.entries(previous)) {
      if (value === undefined) delete globalThis[key];
      else globalThis[key] = value;
    }
  });
  const entries = [];
  globalThis.history = {
    state: null,
    pushState(state, title, url) {
      entries.push([this.state, location]);
      this.replaceState(state, title, url);
    },
    replaceState(state, title, url) {
      this.state = state;
      globalThis.location = new URL(url, location);
    },
    back() {
      [this.state, globalThis.location] = entries.pop();
    },
  };

  const query = new URLSearchParams({ q: "论文 & AI", f8: "泛 AI" }).toString();
  const within = new URLSearchParams({ q: "EVID-000001", year: "2025" }).toString();
  for (const library of [true, false]) {
    globalThis.location = new URL("https://example.org/" + (library ? "cases/?" + query : "?other=1"));
    const { readRoute, pushView, replaceView, leaveView } = routes(library);
    if (!library) {
      assert.equal(readRoute(), undefined);
      pushView("fields");
      replaceView("fields", "", 0, undefined, query);
    }
    assert.equal(readRoute().query, query);
    replaceView("cases");
    const atlas = location.href;
    pushView("cases", "评测与结论");
    replaceView("cases", "评测与结论", 3, first.id, undefined, within);
    assert.equal(location.search, library ? "?" + query : "?other=1");
    assert.deepEqual(readRoute(), {
      mode: "cases", key: "评测与结论", step: 3, query, within, recordId: first.id,
    });
    leaveView(false);
    assert.equal(location.href, atlas);
    assert.equal(readRoute().within, "");
  }
});
