async function req(path, opts = {}) {
  const r = await fetch(`/api${path}`, {
    headers: { "Content-Type": "application/json", ...(opts.headers || {}) },
    ...opts,
  });
  const text = await r.text();
  let data;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = { 结果: "读失败", 说明: text.slice(0, 200) };
  }
  if (!r.ok) throw new Error((data && (data.说明 || data.结果)) || r.statusText);
  return data;
}

export const api = {
  axes: () => req("/轴册"),
  commands: () => req("/指令槽"),
  segments: () => req("/轨迹段"),
  policy: () => req("/限幅钉"),
  setPolicy: (body) => req("/限幅钉", { method: "POST", body: JSON.stringify(body) }),
  interlocks: () => req("/互锁环"),
  setInterlock: (id, closed) => req(`/互锁环/${id}`, { method: "POST", body: JSON.stringify({ closed }) }),
  estop: () => req("/急停柱"),
  estopOn: (reason) => req("/急停柱/按下", { method: "POST", body: JSON.stringify({ reason }) }),
  recover: () => req("/恢复钥", { method: "POST", body: "{}" }),
  jog: (body) => req("/点动手", { method: "POST", body: JSON.stringify(body) }),
  goto: (body) => req("/到位令", { method: "POST", body: JSON.stringify(body) }),
  halfStart: (body) => req("/半截令/起", { method: "POST", body: JSON.stringify(body) }),
  halfFinish: (commit) => req("/半截令/收", { method: "POST", body: JSON.stringify({ commit }) }),
  halfList: () => req("/半截令"),
  batchMode: () => req("/批遇急停口"),
  setBatchMode: (mode) => req("/批遇急停口", { method: "POST", body: JSON.stringify({ mode }) }),
  issueBatch: (body) => req("/批令", { method: "POST", body: JSON.stringify(body) }),
  batches: () => req("/批令"),
  confirmBatch: (id) => req(`/批令/${id}/确认`, { method: "POST", body: "{}" }),
  addSeg: (body) => req("/轨迹段", { method: "POST", body: JSON.stringify(body) }),
  runSeg: (id) => req(`/轨迹段/${id}/跑`, { method: "POST", body: "{}" }),
  events: () => req("/事记卷"),
  verify: () => req("/安切合缝"),
  health: () => req("/健康"),
};
