import React, { useEffect, useState } from "react";
import { api } from "../api";
import { formatResult } from "../format";

export default function Jog() {
  const [axes, setAxes] = useState([]);
  const [axisId, setAxisId] = useState("J1");
  const [delta, setDelta] = useState(10);
  const [target, setTarget] = useState(40);
  const [speed, setSpeed] = useState("");
  const [msg, setMsg] = useState("");
  const [bad, setBad] = useState(false);
  useEffect(() => { api.axes().then((a) => { setAxes(a); if (a[0]) setAxisId(a[0].id); }); }, []);
  const run = async (fn) => {
    try {
      const r = await fn();
      setMsg(formatResult(r));
      setBad(String(r.结果 || "").includes("拒") || String(r.结果 || "").includes("失败"));
    } catch (e) {
      setMsg(String(e.message || e));
      setBad(true);
    }
  };
  return (
    <div className="page">
      <h2>点动手</h2>
      <p className="sub">相对点动或绝对到位。越软限、超限速、急停或互锁开，都会用人话回绝。</p>
      <div className="panel">
        <div className="row">
          <label>轴</label>
          <select value={axisId} onChange={(e) => setAxisId(e.target.value)}>
            {axes.map((a) => <option key={a.id} value={a.id}>{a.id} {a.name}</option>)}
          </select>
          <label>点动增量</label>
          <input value={delta} onChange={(e) => setDelta(e.target.value)} />
          <label>到位角</label>
          <input value={target} onChange={(e) => setTarget(e.target.value)} />
          <label>速度(可空)</label>
          <input value={speed} onChange={(e) => setSpeed(e.target.value)} placeholder="默认轴限" />
        </div>
        <div className="row">
          <button type="button" onClick={() => run(() => api.jog({ axis_id: axisId, delta: Number(delta), speed: speed === "" ? null : Number(speed) }))}>点动</button>
          <button type="button" className="ghost" onClick={() => run(() => api.goto({ axis_id: axisId, target: Number(target), speed: speed === "" ? null : Number(speed) }))}>到位</button>
        </div>
        {msg && <div className={"flash" + (bad ? " bad" : "")}>{msg}</div>}
      </div>
    </div>
  );
}
