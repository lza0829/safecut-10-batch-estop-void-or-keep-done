/** 接口结果收人话，禁止页面直接吐原始 JSON。 */
export function formatResult(x) {
  if (x == null) return "";
  if (typeof x === "string") return x;
  if (typeof x !== "object") return String(x);
  if (Array.isArray(x)) return `共 ${x.length} 条`;
  const parts = [];
  if (x.结果) parts.push(String(x.结果));
  if (x.说明) parts.push(String(x.说明));
  if (x.指令号 != null) parts.push(`指令 ${x.指令号}`);
  if (x.批号 != null) parts.push(`批 #${x.批号}`);
  if (x.档 != null) parts.push(`档 ${x.档}`);
  if (x.中点 != null) parts.push(`中点 ${x.中点}`);
  if (x.对齐 != null) parts.push(x.对齐 ? "合缝" : "撕裂");
  if (x.轴数 != null) parts.push(`轴 ${x.轴数}`);
  if (x.未完指令 != null) parts.push(`未完令 ${x.未完指令}`);
  if (x.急停 != null) parts.push(x.急停 ? "急停中" : "急停松开");
  if (Array.isArray(x.批账) && x.批账.length) parts.push(`批账 ${x.批账.join(" ｜ ")}`);
  if (x.soft_limit) parts.push(`软限 ${x.soft_limit}`);
  if (x.speed_cap) parts.push(`限速 ${x.speed_cap}`);
  if (x.engaged != null) parts.push(x.engaged ? `急停·${x.reason || ""}` : "急停松开");
  if (parts.length) return parts.join(" · ");
  return Object.keys(x)
    .map((k) => `${k} ${x[k]}`)
    .join(" · ");
}

export function axisLabel(a) {
  if (!a) return "";
  return `${a.id} ${a.name} · 角 ${Number(a.pos).toFixed(1)} · 软限[${a.soft_min},${a.soft_max}] · 限速 ${a.vel_limit} · ${stateZh(a.state)}`;
}

export function stateZh(s) {
  return ({ idle: "空闲", moving: "运动中", held: "冻结", estop: "急停切断" }[s] || s);
}

export function cmdLabel(c) {
  if (!c) return "";
  return `#${c.id} ${c.axis_id} ${c.kind} → ${c.target ?? "-"} @${c.speed ?? "-"} · ${c.status}${c.note ? " · " + c.note : ""}`;
}

export function batchModeZh(m) {
  return ({ void_all: "整批作废", keep_done: "保留已完成" }[m] || m || "—");
}

export function batchStatusZh(s) {
  return ({
    open: "批中·待确认",
    confirmed: "已确认分工",
    estopped: "遇急停·待结算",
    voided: "已整批作废",
    kept: "已保留已完成",
  }[s] || s);
}

export function memberStatusZh(s) {
  return ({ done: "已完成", pending: "在途", cut: "切断", rolled_back: "已回批前" }[s] || s);
}
