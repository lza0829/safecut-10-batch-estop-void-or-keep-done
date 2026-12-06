import React, { useEffect, useState } from "react";
import { api } from "../api";
import { axisLabel, stateZh } from "../format";

export default function Axes() {
  const [list, setList] = useState([]);
  useEffect(() => { api.axes().then(setList); }, []);
  return (
    <div className="page">
      <h2>轴册</h2>
      <p className="sub">关节当前位置、软限与限速帽。点动手和轨迹段都认这里的数。</p>
      <div className="panel">
        <table>
          <thead><tr><th>轴</th><th>名称</th><th>角</th><th>软限</th><th>限速</th><th>态</th></tr></thead>
          <tbody>
            {list.map((a) => (
              <tr key={a.id}>
                <td>{a.id}</td><td>{a.name}</td><td>{Number(a.pos).toFixed(1)}</td>
                <td>[{a.soft_min}, {a.soft_max}]</td><td>{a.vel_limit}</td><td><span className="tag">{stateZh(a.state)}</span></td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="sub" style={{marginTop:12}}>{list.map(axisLabel).join(" ｜ ")}</p>
      </div>
    </div>
  );
}
