import { test } from "node:test";
import assert from "node:assert/strict";
import { timeline } from "./releaseGroups.ts";

function product(id, code, day, type = "补充包") {
  return { g: { id }, code, day, type };
}

test("同月同编号合并，不跨品类或月份，保留日期待定的版本", () => {
  const [[march, groups], [april, next]] = timeline([
    product("dgm_sc", "BT-28", "2027-03"),
    product("dgm_default", "BT28", "2027-03-06"),
    product("op_sc", "BT-28", "2027-03"),
    product("dgm_sc", "BT-28", "2027-04-01"),
  ]);
  assert.equal(march, "2027-03");
  assert.equal(april, "2027-04");
  assert.deepEqual(groups.map(g => g.length), [2, 1]);
  assert.deepEqual(groups[0].map(p => p.day), ["2027-03-06", "2027-03"]);
  assert.equal(next.length, 1);
});

test("无编号的商品独立展示", () => {
  const blank = product("gundam_jp", "", "2027-01", "构筑");
  assert.equal(timeline([blank, { ...blank, g: {id: "gundam_sc"} }])[0][1].length, 2);
});
