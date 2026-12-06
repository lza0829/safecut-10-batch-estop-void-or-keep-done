import React, { useState } from "react";
import { api } from "../api";
import { formatResult } from "../format";

export default function Recover() {
  const [msg, setMsg] = useState("");
  const [bad, setBad] = useState(false);
  return (
    <div className="page">
      <h2>恢复钥</h2>
      <p className="sub">松开急停柱。互锁环未全部闭合时，恢复会被拒绝。</p>
      <div className="panel">
        <button type="button" onClick={async () => {
          const r = await api.recover();
          setMsg(formatResult(r));
          setBad(String(r.结果 || "").includes("拒"));
        }}>转动恢复钥</button>
        {msg && <div className={"flash" + (bad ? " bad" : "")}>{msg}</div>}
      </div>
    </div>
  );
}
