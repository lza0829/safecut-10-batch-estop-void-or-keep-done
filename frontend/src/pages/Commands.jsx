import React, { useEffect, useState } from "react";
import { api } from "../api";
import { cmdLabel } from "../format";

export default function Commands() {
  const [list, setList] = useState([]);
  const load = () => api.commands().then(setList);
  useEffect(() => { load(); }, []);
  return (
    <div className="page">
      <h2>指令槽</h2>
      <p className="sub">已下发的点动、到位、半截与轨迹令。看状态，不看原始报文。</p>
      <div className="panel">
        <div className="row"><button type="button" className="ghost" onClick={load}>刷新</button></div>
        <table>
          <thead><tr><th>号</th><th>轴</th><th>类型</th><th>目标</th><th>速度</th><th>状态</th><th>备注</th></tr></thead>
          <tbody>
            {list.map((c) => (
              <tr key={c.id}>
                <td>{c.id}</td><td>{c.axis_id}</td><td>{c.kind}</td>
                <td>{c.target ?? "-"}</td><td>{c.speed ?? "-"}</td><td>{c.status}</td><td>{c.note}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="sub" style={{marginTop:12}}>{list.slice(0,5).map(cmdLabel).join(" ｜ ")}</p>
      </div>
    </div>
  );
}
