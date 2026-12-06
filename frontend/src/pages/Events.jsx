import React, { useEffect, useState } from "react";
import { api } from "../api";

export default function Events() {
  const [list, setList] = useState([]);
  useEffect(() => { api.events().then(setList); }, []);
  return (
    <div className="page">
      <h2>事记卷</h2>
      <p className="sub">点动、急停、互锁、半截与合缝相关事件，按时间倒序。</p>
      <div className="panel">
        <table>
          <thead><tr><th>时间</th><th>类</th><th>详情</th></tr></thead>
          <tbody>
            {list.map((e) => (
              <tr key={e.id}><td>{e.at}</td><td>{e.kind}</td><td>{e.detail}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
