from __future__ import annotations
from app.db import db, rows, one, log


def _policy(con):
    return one(con, "SELECT * FROM policy WHERE id=1")


def _estop(con):
    return one(con, "SELECT * FROM estop WHERE id=1")


def _interlocks_ok(con) -> bool:
    p = _policy(con)
    if not p or not p["require_interlock"]:
        return True
    open_ones = rows(con, "SELECT * FROM interlocks WHERE closed=0")
    return len(open_ones) == 0


def list_axes():
    with db() as con:
        return rows(con, "SELECT * FROM axes ORDER BY id")


def list_commands():
    with db() as con:
        return rows(con, "SELECT * FROM commands ORDER BY id DESC LIMIT 80")


def list_segments():
    with db() as con:
        return rows(con, "SELECT * FROM segments ORDER BY id DESC LIMIT 40")


def get_policy():
    with db() as con:
        return _policy(con)


def set_policy(soft_limit: str, speed_cap: str, estop_clears_queue: bool, require_interlock: bool):
    with db() as con:
        con.execute(
            "UPDATE policy SET soft_limit=?, speed_cap=?, estop_clears_queue=?, require_interlock=? WHERE id=1",
            (soft_limit, speed_cap, 1 if estop_clears_queue else 0, 1 if require_interlock else 0),
        )
        log(con, "policy", f"限幅钉 soft={soft_limit} speed={speed_cap} 清队={estop_clears_queue} 互锁={require_interlock}")
        return {"结果": "已保存", "说明": "限幅钉已更新"}


def list_interlocks():
    with db() as con:
        return rows(con, "SELECT * FROM interlocks ORDER BY id")


def set_interlock(iid: str, closed: bool):
    with db() as con:
        con.execute("UPDATE interlocks SET closed=? WHERE id=?", (1 if closed else 0, iid))
        log(con, "interlock", f"{iid} → {'合' if closed else '开'}")
        return {"结果": "互锁已改", "说明": f"{iid} 现为{'闭合' if closed else '断开'}"}


def get_estop():
    with db() as con:
        return _estop(con)


def engage_estop(reason: str = "手动急停"):
    with db() as con:
        p = _policy(con)
        con.execute("UPDATE estop SET engaged=1, reason=? WHERE id=1", (reason,))
        con.execute("UPDATE axes SET state='estop'")
        cut = 0
        if p and p["estop_clears_queue"]:
            cur = con.execute(
                "UPDATE commands SET status='cut', note='急停切断' WHERE status IN ('queued','running')"
            )
            cut = cur.rowcount
        else:
            con.execute(
                "UPDATE commands SET status='held', note='急停冻结' WHERE status IN ('queued','running')"
            )
        log(con, "estop", f"急停按下 · {reason} · 影响指令 {cut if p and p['estop_clears_queue'] else '冻结在途'}")
        return {"结果": "急停已按下", "说明": reason}


def clear_estop():
    with db() as con:
        e = _estop(con)
        if not e or not e["engaged"]:
            return {"结果": "无需恢复", "说明": "急停柱本来就松开"}
        if not _interlocks_ok(con):
            return {"结果": "拒恢复", "说明": "互锁环未全部闭合，恢复钥打不开"}
        con.execute("UPDATE estop SET engaged=0, reason='' WHERE id=1")
        con.execute("UPDATE axes SET state='idle' WHERE state='estop'")
        log(con, "recover", "急停松开，轴回空闲")
        return {"结果": "已恢复", "说明": "急停柱松开，轴态灯回空闲"}


def enqueue_jog(axis_id: str, delta: float, speed: float | None = None):
    with db() as con:
        ax = one(con, "SELECT * FROM axes WHERE id=?", (axis_id,))
        if not ax:
            return {"结果": "失败", "说明": "轴不存在"}
        e = _estop(con)
        if e and e["engaged"]:
            return {"结果": "拒动", "说明": "急停柱按下，点动手失效"}
        if not _interlocks_ok(con):
            return {"结果": "拒动", "说明": "互锁环未合，禁止点动"}
        p = _policy(con)
        target = ax["pos"] + delta
        note = ""
        if p["soft_limit"] == "reject" and (target < ax["soft_min"] or target > ax["soft_max"]):
            log(con, "reject", f"{axis_id} 点动越软限拒发")
            return {"结果": "拒发", "说明": f"目标 {target:.1f} 越出软限 [{ax['soft_min']},{ax['soft_max']}]"}
        if p["soft_limit"] == "clamp":
            clamped = min(max(target, ax["soft_min"]), ax["soft_max"])
            if clamped != target:
                note = f"软限夹到 {clamped:.1f}"
                target = clamped
        spd = speed if speed is not None else ax["vel_limit"]
        if p["speed_cap"] == "cap" and spd > ax["vel_limit"]:
            spd = ax["vel_limit"]
            note = (note + " · " if note else "") + f"限速帽 {spd}"
        if p["speed_cap"] == "reject" and speed is not None and speed > ax["vel_limit"]:
            return {"结果": "拒发", "说明": f"速度 {speed} 超过轴限速 {ax['vel_limit']}"}
        cur = con.execute(
            "INSERT INTO commands(axis_id, kind, target, speed, status, note) VALUES (?,?,?,?, 'running', ?)",
            (axis_id, "jog", target, spd, note),
        )
        cid = cur.lastrowid
        con.execute("UPDATE axes SET pos=?, state='moving' WHERE id=?", (target, axis_id))
        con.execute("UPDATE commands SET status='done' WHERE id=?", (cid,))
        con.execute("UPDATE axes SET state='idle' WHERE id=?", (axis_id,))
        log(con, "jog", f"{axis_id} → {target:.1f} @ {spd}")
        return {"结果": "点动完成", "说明": f"{axis_id} 到 {target:.1f}" + (f"（{note}）" if note else ""), "指令号": cid}


def enqueue_goto(axis_id: str, target: float, speed: float | None = None):
    with db() as con:
        ax = one(con, "SELECT * FROM axes WHERE id=?", (axis_id,))
        if not ax:
            return {"结果": "失败", "说明": "轴不存在"}
        e = _estop(con)
        if e and e["engaged"]:
            return {"结果": "拒动", "说明": "急停柱按下"}
        if not _interlocks_ok(con):
            return {"结果": "拒动", "说明": "互锁环未合"}
        p = _policy(con)
        note = ""
        t = target
        if p["soft_limit"] == "reject" and (t < ax["soft_min"] or t > ax["soft_max"]):
            return {"结果": "拒发", "说明": "到位目标越软限"}
        if p["soft_limit"] == "clamp":
            t = min(max(t, ax["soft_min"]), ax["soft_max"])
            if t != target:
                note = f"软限夹到 {t:.1f}"
        spd = speed if speed is not None else ax["vel_limit"]
        if p["speed_cap"] == "cap" and spd > ax["vel_limit"]:
            spd = ax["vel_limit"]
            note = (note + " · " if note else "") + f"限速帽 {spd}"
        if p["speed_cap"] == "reject" and speed is not None and speed > ax["vel_limit"]:
            return {"结果": "拒发", "说明": "速度超轴限"}
        cur = con.execute(
            "INSERT INTO commands(axis_id, kind, target, speed, status, note) VALUES (?,?,?,?, 'done', ?)",
            (axis_id, "goto", t, spd, note),
        )
        con.execute("UPDATE axes SET pos=?, state='idle' WHERE id=?", (t, axis_id))
        log(con, "goto", f"{axis_id} goto {t:.1f}")
        return {"结果": "到位完成", "说明": f"{axis_id} → {t:.1f}", "指令号": cur.lastrowid}


def start_half(axis_id: str, target: float):
    with db() as con:
        ax = one(con, "SELECT * FROM axes WHERE id=?", (axis_id,))
        if not ax:
            return {"结果": "失败", "说明": "轴不存在"}
        e = _estop(con)
        if e and e["engaged"]:
            return {"结果": "拒动", "说明": "急停中"}
        if not _interlocks_ok(con):
            return {"结果": "拒动", "说明": "互锁未合"}
        mid = (ax["pos"] + target) / 2.0
        cur = con.execute(
            "INSERT INTO commands(axis_id, kind, target, speed, status, note) VALUES (?,?,?,?, 'running', '半截在途')",
            (axis_id, "half", target, ax["vel_limit"]),
        )
        cid = cur.lastrowid
        con.execute("UPDATE axes SET pos=?, state='moving' WHERE id=?", (mid, axis_id))
        con.execute(
            "INSERT INTO half_cut(command_id, phase, note) VALUES (?,?,?)",
            (cid, "mid", f"已到中点 {mid:.1f}，待确认收口或回退"),
        )
        log(con, "half", f"{axis_id} 半截令 #{cid} 停在中点")
        return {"结果": "半截挂起", "说明": f"指令 {cid} 在中点 {mid:.1f}", "指令号": cid, "中点": mid}


def finish_half(commit: bool):
    with db() as con:
        h = one(con, "SELECT * FROM half_cut ORDER BY id DESC LIMIT 1")
        if not h or h["phase"] != "mid":
            return {"结果": "无半截", "说明": "没有待收口的半截令"}
        cmd = one(con, "SELECT * FROM commands WHERE id=?", (h["command_id"],))
        if not cmd:
            return {"结果": "失败", "说明": "指令丢失"}
        ax = one(con, "SELECT * FROM axes WHERE id=?", (cmd["axis_id"],))
        if commit:
            con.execute("UPDATE axes SET pos=?, state='idle' WHERE id=?", (cmd["target"], cmd["axis_id"]))
            con.execute("UPDATE commands SET status='done', note='半截收口到位' WHERE id=?", (cmd["id"],))
            con.execute("UPDATE half_cut SET phase='committed' WHERE id=?", (h["id"],))
            log(con, "half", f"半截 #{cmd['id']} 收口到 {cmd['target']}")
            return {"结果": "半截收口", "说明": f"{cmd['axis_id']} 到 {cmd['target']}"}
        # rollback to pre-mid roughly: stay at mid recorded as abort
        con.execute("UPDATE axes SET state='idle' WHERE id=?", (cmd["axis_id"],))
        con.execute("UPDATE commands SET status='aborted', note='半截回退' WHERE id=?", (cmd["id"],))
        con.execute("UPDATE half_cut SET phase='aborted' WHERE id=?", (h["id"],))
        log(con, "half", f"半截 #{cmd['id']} 回退，轴停在 {ax['pos'] if ax else '?'}")
        return {"结果": "半截回退", "说明": f"指令 {cmd['id']} 已中止，轴保持当前角"}


def add_segment(name: str, axis_id: str, waypoints: str):
    with db() as con:
        con.execute(
            "INSERT INTO segments(name, axis_id, waypoints, status) VALUES (?,?,?, 'draft')",
            (name, axis_id, waypoints),
        )
        log(con, "segment", f"轨迹段 {name} 草稿")
        return {"结果": "已登记", "说明": f"轨迹段 {name}"}


def run_segment(sid: int):
    with db() as con:
        seg = one(con, "SELECT * FROM segments WHERE id=?", (sid,))
        if not seg:
            return {"结果": "失败", "说明": "无此轨迹段"}
        e = _estop(con)
        if e and e["engaged"]:
            return {"结果": "拒跑", "说明": "急停中"}
        if not _interlocks_ok(con):
            return {"结果": "拒跑", "说明": "互锁未合"}
        pts = [float(x.strip()) for x in seg["waypoints"].split(",") if x.strip()]
        if not pts:
            return {"结果": "失败", "说明": "路点空"}
        ax = one(con, "SELECT * FROM axes WHERE id=?", (seg["axis_id"],))
        p = _policy(con)
        last = pts[-1]
        if p["soft_limit"] == "reject" and ax and (last < ax["soft_min"] or last > ax["soft_max"]):
            con.execute("UPDATE segments SET status='rejected' WHERE id=?", (sid,))
            return {"结果": "拒跑", "说明": "末点越软限"}
        if p["soft_limit"] == "clamp" and ax:
            last = min(max(last, ax["soft_min"]), ax["soft_max"])
        con.execute("UPDATE axes SET pos=?, state='idle' WHERE id=?", (last, seg["axis_id"]))
        con.execute("UPDATE segments SET status='done' WHERE id=?", (sid,))
        con.execute(
            "INSERT INTO commands(axis_id, kind, target, speed, status, note) VALUES (?,?,?,?, 'done', ?)",
            (seg["axis_id"], "segment", last, ax["vel_limit"] if ax else 0, seg["name"]),
        )
        log(con, "segment", f"轨迹段 {seg['name']} 跑完 → {last}")
        return {"结果": "轨迹完成", "说明": f"{seg['name']} 末点 {last}"}


def list_events():
    with db() as con:
        return rows(con, "SELECT * FROM events ORDER BY id DESC LIMIT 100")


def list_half():
    with db() as con:
        return rows(con, "SELECT * FROM half_cut ORDER BY id DESC LIMIT 20")


def verify():
    with db() as con:
        axes = rows(con, "SELECT * FROM axes")
        open_cmds = rows(con, "SELECT * FROM commands WHERE status IN ('queued','running','held')")
        e = _estop(con)
        bad = []
        for ax in axes:
            if e and e["engaged"] and ax["state"] != "estop":
                bad.append(f"{ax['id']} 急停中却非 estop 态")
            if (not e or not e["engaged"]) and ax["state"] == "estop":
                bad.append(f"{ax['id']} 急停已松仍为 estop")
        for c in open_cmds:
            if e and e["engaged"] and c["status"] == "running":
                bad.append(f"指令 {c['id']} 急停下仍 running")
        ok = len(bad) == 0
        return {
            "结果": "合缝" if ok else "撕裂",
            "说明": "指令册与轴态一致" if ok else "；".join(bad),
            "对齐": ok,
            "轴数": len(axes),
            "未完指令": len(open_cmds),
            "急停": bool(e and e["engaged"]),
        }
