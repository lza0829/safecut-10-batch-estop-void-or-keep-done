import React, { useEffect, useState } from "react";
import { api } from "../api";
import { stateZh } from "../format";

export default function AxisState() {
  const [list, setList] = useState([]);
  const [estop, setEstop] = useState(null);
  const load = () => { api.axes().then(setList); api.estop().then(setEstop); };
  useEffect(() => { load(); const t = setInterval(load, 2000); return () => clearInterval(t); }, []);
  return (
    <div className="page">
      <h2>轴态灯</h2>
      <p className="sub">空闲 / 运动中 / 冻结 / 急停切断。急停柱状态旁读。</p>
      <div className="panel">
        <p className="sub">{estop ? (estop.engaged ? `急停柱：按下 · ${estop.reason}` : "急停柱：松开") : ""}</p>
        <div className="row">
          {list.map((a) => (
            <div key={a.id} className="panel" style={{minWidth:160, borderLeftColor: a.state === "estop" ? "var(--danger)" : "var(--steel)"}}>
              <strong>{a.id}</strong>
              <div>{a.name}</div>
              <div>{Number(a.pos).toFixed(1)}°</div>
              <div className="tag">{stateZh(a.state)}</div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
