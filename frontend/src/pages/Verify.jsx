import React, { useState } from "react";
import { api } from "../api";
import { formatResult } from "../format";

export default function Verify() {
  const [msg, setMsg] = useState("");
  const [bad, setBad] = useState(false);
  return (
    <div className="page">
      <h2>安切合缝</h2>
      <p className="sub">对照急停柱、轴态灯与指令槽未完令。撕裂用人话列出，不扔 JSON。</p>
      <div className="panel">
        <button type="button" onClick={async () => {
          const r = await api.verify();
          setMsg(formatResult(r));
          setBad(!r.对齐);
        }}>对一次</button>
        {msg && <div className={"flash" + (bad ? " bad" : "")}>{msg}</div>}
      </div>
    </div>
  );
}
