import React, { useEffect, useState } from "react";
import { api } from "../api";
import { formatResult } from "../format";

export default function Interlocks() {
  const [list, setList] = useState([]);
  const [msg, setMsg] = useState("");
  const load = () => api.interlocks().then(setList);
  useEffect(() => { load(); }, []);
  return (
    <div className="page">
      <h2>互锁环</h2>
      <p className="sub">护罩门、光幕、示教钥匙。限幅钉要求互锁时，任一断开则拒动。</p>
      <div className="panel">
        <table>
          <thead><tr><th>编号</th><th>名称</th><th>状态</th><th></th></tr></thead>
          <tbody>
            {list.map((il) => (
              <tr key={il.id}>
                <td>{il.id}</td><td>{il.name}</td><td>{il.closed ? "闭合" : "断开"}</td>
                <td>
                  <button type="button" className="ghost" onClick={async () => { setMsg(formatResult(await api.setInterlock(il.id, !il.closed))); load(); }}>
                    {il.closed ? "断开" : "闭合"}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {msg && <div className="flash">{msg}</div>}
      </div>
    </div>
  );
}
