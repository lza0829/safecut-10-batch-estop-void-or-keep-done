import React, { useEffect, useState } from "react";
import { api } from "../api";
import { formatResult, batchModeZh, batchStatusZh, memberStatusZh } from "../format";

export default function Batch() {
  const [mode, setMode] = useState("");
  const [name, setName] = useState("batch-estop-jia");
  const [t1, setT1] = useState(60);
  const [t2, setT2] = useState(90);
  const [batches, setBatches] = useState([]);
  const [axes, setAxes] = useState([]);
  const [events, setEvents] = useState([]);
  const [msg, setMsg] = useState("");
  const [bad, setBad] = useState(false);

  const load = () => {
    api.batchMode().then((r) => setMode(r.mode));
    api.batches().then(setBatches);
    api.axes().then(setAxes);
    api.events().then((es) => setEvents(es.filter((e) => String(e.kind).startsWith("batch")).slice(0, 12)));
  };
  useEffect(() => { load(); }, []);

  const run = async (fn) => {
    try {
      const r = await fn();
      setMsg(formatResult(r));
      setBad(/失败|拒|未确认/.test(String(r.结果 || "")));
    } catch (err) {
      setMsg(String(err.message || err));
      setBad(true);
    }
    load();
  };

  const latest = batches[0] || null;
  const ax = (id) => axes.find((a) => a.id === id);
  const wrist = ax("J3");

  return (
    <div className="page">
      <h2>批令入口</h2>
      <p className="sub">
        双轴到位批 + 批遇急停口。此口是批遇急停唯一权威：限幅钉里的单轴急停清队/冻结口、半截晾置口都不顶替。
      </p>

      <div className="panel">
        <h3>批遇急停口（同拍只许一种，拨档落库）</h3>
        <div className="row">
          <label>
            <input type="radio" checked={mode === "void_all"} onChange={() => run(() => api.setBatchMode("void_all"))} />
            整批作废——恢复后两轴都回批前抄录，未完轴不得再靠原批令收口
          </label>
        </div>
        <div className="row">
          <label>
            <input type="radio" checked={mode === "keep_done"} onChange={() => run(() => api.setBatchMode("keep_done"))} />
            保留已完成——已完成轴保持批中成功角，未完轴呈切断
          </label>
        </div>
        <p className="sub">当前档：{batchModeZh(mode)} · 整页重进、冷加载后再进，口档仍在。</p>
      </div>

      <div className="panel">
        <h3>发批（发批即抄两轴批前角；首轴先行到位，其余在途挂中点）</h3>
        <div className="row">
          <label>批名</label><input value={name} onChange={(e) => setName(e.target.value)} />
          <label>J1 目标</label><input value={t1} onChange={(e) => setT1(e.target.value)} />
          <label>J2 目标</label><input value={t2} onChange={(e) => setT2(e.target.value)} />
          <button type="button" onClick={() => run(() => api.issueBatch({
            name,
            members: [{ axis_id: "J1", target: Number(t1) }, { axis_id: "J2", target: Number(t2) }],
          }))}>发批</button>
          <button type="button" className="ghost" disabled={!latest || latest.status !== "open"}
            onClick={() => run(() => api.confirmBatch(latest.id))}>确认分工</button>
          <button type="button" className="ghost" onClick={load}>刷新</button>
        </div>
        {msg && <div className={"flash" + (bad ? " bad" : "")}>{msg}</div>}
      </div>

      {latest && (
        <div className="panel">
          <h3>批账同窗核对 · 批 #{latest.id} {latest.name} · {batchStatusZh(latest.status)}</h3>
          <table>
            <thead><tr><th>核点</th><th>读数</th></tr></thead>
            <tbody>
              <tr><td>口档</td><td>当前 {batchModeZh(mode)}{latest.mode_at_estop ? ` · 急停那拍钉为 ${batchModeZh(latest.mode_at_estop)}` : " · 本批尚未遇急停"}</td></tr>
              <tr><td>批前角</td><td>{latest.members.map((x) => `${x.axis_id}=${Number(x.pre_pos).toFixed(1)}`).join(" · ")}</td></tr>
              <tr><td>急停时分工</td><td>
                {latest.done_axes || latest.pending_axes
                  ? `已完成 ${latest.done_axes || "—"} · 未完 ${latest.pending_axes || "—"}`
                  : latest.members.map((x) => `${x.axis_id}:${memberStatusZh(x.status)}`).join(" · ")}
              </td></tr>
              <tr><td>恢复后角（现角）</td><td>{latest.members.map((x) => `${x.axis_id}=${ax(x.axis_id) ? Number(ax(x.axis_id).pos).toFixed(1) : "?"}`).join(" · ")}</td></tr>
              <tr><td>腕滚 J3（批急停前后对照）</td><td>{wrist ? `${Number(wrist.pos).toFixed(1)}° · 腕滚不得被批急停误伤` : "—"}</td></tr>
              <tr><td>事记（时间序，两档分开）</td><td>{events.length ? events.map((e) => `[${e.at}] ${e.detail}`).join(" ｜ ") : "—"}</td></tr>
            </tbody>
          </table>
          <table>
            <thead><tr><th>轴</th><th>批前角</th><th>中点</th><th>目标</th><th>成员态</th><th>指令号</th></tr></thead>
            <tbody>
              {latest.members.map((x) => (
                <tr key={x.id}>
                  <td>{x.axis_id}</td><td>{Number(x.pre_pos).toFixed(1)}</td>
                  <td>{x.mid_pos != null ? Number(x.mid_pos).toFixed(1) : "-"}</td>
                  <td>{Number(x.target).toFixed(1)}</td><td>{memberStatusZh(x.status)}</td><td>{x.command_id}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <div className="panel">
        <h3>批册</h3>
        <table>
          <thead><tr><th>号</th><th>名</th><th>状态</th><th>急停时口档</th><th>分工</th></tr></thead>
          <tbody>
            {batches.map((b) => (
              <tr key={b.id}>
                <td>{b.id}</td><td>{b.name}</td><td>{batchStatusZh(b.status)}</td>
                <td>{b.mode_at_estop ? batchModeZh(b.mode_at_estop) : "—"}</td>
                <td>{b.done_axes || b.pending_axes ? `成 ${b.done_axes || "—"} / 未完 ${b.pending_axes || "—"}` : "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
