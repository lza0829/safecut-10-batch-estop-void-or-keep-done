import React from "react";
import { NavLink, Route, Routes } from "react-router-dom";
import Axes from "./pages/Axes";
import Commands from "./pages/Commands";
import Policy from "./pages/Policy";
import Jog from "./pages/Jog";
import Segments from "./pages/Segments";
import Estop from "./pages/Estop";
import Interlocks from "./pages/Interlocks";
import Half from "./pages/Half";
import Batch from "./pages/Batch";
import Recover from "./pages/Recover";
import AxisState from "./pages/AxisState";
import Events from "./pages/Events";
import Verify from "./pages/Verify";

const links = [
  ["/", "轴册"],
  ["/commands", "指令槽"],
  ["/policy", "限幅钉"],
  ["/jog", "点动手"],
  ["/segments", "轨迹段"],
  ["/estop", "急停柱"],
  ["/interlocks", "互锁环"],
  ["/half", "半截令"],
  ["/batch", "批令入口"],
  ["/recover", "恢复钥"],
  ["/state", "轴态灯"],
  ["/events", "事记卷"],
  ["/verify", "安切合缝"],
];

export default function App() {
  return (
    <div>
      <header className="top">
        <div>
          <div className="brand-mark">SAFE · CUT</div>
          <h1 className="brand-title">安<span>切</span></h1>
          <p className="brand-lead">运动令先过软限与限速，互锁不合不能动。急停柱切断在途令，轴态灯要跟指令槽对得上。</p>
        </div>
        <nav className="nav">
          {links.map(([to, label]) => (
            <NavLink key={to} to={to} end={to === "/"} className={({ isActive }) => (isActive ? "on" : "")}>
              {label}
            </NavLink>
          ))}
        </nav>
      </header>
      <main className="main">
        <Routes>
          <Route path="/" element={<Axes />} />
          <Route path="/commands" element={<Commands />} />
          <Route path="/policy" element={<Policy />} />
          <Route path="/jog" element={<Jog />} />
          <Route path="/segments" element={<Segments />} />
          <Route path="/estop" element={<Estop />} />
          <Route path="/interlocks" element={<Interlocks />} />
          <Route path="/half" element={<Half />} />
          <Route path="/batch" element={<Batch />} />
          <Route path="/recover" element={<Recover />} />
          <Route path="/state" element={<AxisState />} />
          <Route path="/events" element={<Events />} />
          <Route path="/verify" element={<Verify />} />
        </Routes>
      </main>
    </div>
  );
}
