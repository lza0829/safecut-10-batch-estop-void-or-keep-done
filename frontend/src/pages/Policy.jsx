import React, { useEffect, useState } from "react";
import { api } from "../api";
import { formatResult } from "../format";

export default function Policy() {
  const [p, setP] = useState(null);
  const [msg, setMsg] = useState("");
  const load = () => api.policy().then(setP);
  useEffect(() => { load(); }, []);
  if (!p) return <div className="page"><h2>限幅钉</h2></div>;
  const save = async () => {
    const r = await api.setPolicy({
      soft_limit: p.soft_limit,
      speed_cap: p.speed_cap,
      estop_clears_queue: !!p.estop_clears_queue,
      require_interlock: !!p.require_interlock,
    });
    setMsg(formatResult(r));
    load();
  };
  return (
    <div className="page">
      <h2>限幅钉</h2>
      <p className="sub">软限越界怎么处置、速度超帽听谁、急停是否清队、动前是否强制互锁合上。急停清队只管单轴在途令；批遇急停听批令入口专口，此处不顶替。</p>
      <div className="panel">
        <div className="row">
          <label>软限</label>
          <select value={p.soft_limit} onChange={(e) => setP({ ...p, soft_limit: e.target.value })}>
            <option value="clamp">夹到边界</option>
            <option value="reject">越界拒发</option>
          </select>
          <label>限速</label>
          <select value={p.speed_cap} onChange={(e) => setP({ ...p, speed_cap: e.target.value })}>
            <option value="cap">超速封顶</option>
            <option value="reject">超速拒发</option>
          </select>
        </div>
        <div className="row">
          <label><input type="checkbox" checked={!!p.estop_clears_queue} onChange={(e) => setP({ ...p, estop_clears_queue: e.target.checked ? 1 : 0 })} /> 急停清队</label>
          <label><input type="checkbox" checked={!!p.require_interlock} onChange={(e) => setP({ ...p, require_interlock: e.target.checked ? 1 : 0 })} /> 动前要互锁合</label>
          <button type="button" onClick={save}>保存限幅钉</button>
        </div>
        {msg && <div className="flash">{msg}</div>}
      </div>
    </div>
  );
}
