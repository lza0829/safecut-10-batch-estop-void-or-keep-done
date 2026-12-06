import React, { useEffect, useState } from "react";
import { api } from "../api";
import { formatResult } from "../format";

export default function Segments() {
  const [list, setList] = useState([]);
  const [axes, setAxes] = useState([]);
  const [name, setName] = useState("段-甲");
  const [axisId, setAxisId] = useState("J1");
  const [wp, setWp] = useState("10,40,80");
  const [msg, setMsg] = useState("");
  const load = () => api.segments().then(setList);
  useEffect(() => { api.axes().then((a) => { setAxes(a); if (a[0]) setAxisId(a[0].id); }); load(); }, []);
  return (
    <div className="page">
      <h2>轨迹段</h2>
      <p className="sub">多路点串成一段。跑段时末点仍受软限约束。</p>
      <div className="panel">
        <div className="row">
          <label>名</label><input value={name} onChange={(e) => setName(e.target.value)} />
          <label>轴</label>
          <select value={axisId} onChange={(e) => setAxisId(e.target.value)}>
            {axes.map((a) => <option key={a.id} value={a.id}>{a.id}</option>)}
          </select>
          <label>路点</label><input value={wp} onChange={(e) => setWp(e.target.value)} style={{minWidth:220}} />
          <button type="button" onClick={async () => { setMsg(formatResult(await api.addSeg({ name, axis_id: axisId, waypoints: wp }))); load(); }}>登记</button>
        </div>
        <table>
          <thead><tr><th>号</th><th>名</th><th>轴</th><th>路点</th><th>状态</th><th></th></tr></thead>
          <tbody>
            {list.map((s) => (
              <tr key={s.id}>
                <td>{s.id}</td><td>{s.name}</td><td>{s.axis_id}</td><td>{s.waypoints}</td><td>{s.status}</td>
                <td><button type="button" className="ghost" onClick={async () => { setMsg(formatResult(await api.runSeg(s.id))); load(); }}>跑</button></td>
              </tr>
            ))}
          </tbody>
        </table>
        {msg && <div className="flash">{msg}</div>}
      </div>
    </div>
  );
}
