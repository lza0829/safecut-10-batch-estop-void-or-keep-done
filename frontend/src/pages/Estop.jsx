import React, { useEffect, useState } from "react";
import { api } from "../api";
import { formatResult } from "../format";

export default function Estop() {
  const [e, setE] = useState(null);
  const [msg, setMsg] = useState("");
  const load = () => api.estop().then(setE);
  useEffect(() => { load(); }, []);
  return (
    <div className="page">
      <h2>急停柱</h2>
      <p className="sub">按下后轴进切断态。清队还是冻结在途令，听限幅钉；批令遇急停怎么结算，只听批令入口的批遇急停口。</p>
      <div className="panel">
        <p>{e ? (e.engaged ? `当前：急停中 · ${e.reason || ""}` : "当前：松开") : "…"}</p>
        <div className="row">
          <button type="button" className="danger" onClick={async () => { setMsg(formatResult(await api.estopOn("控制台急停"))); load(); }}>按下急停</button>
        </div>
        {msg && <div className="flash bad">{msg}</div>}
      </div>
    </div>
  );
}
