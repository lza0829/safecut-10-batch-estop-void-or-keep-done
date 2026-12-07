from __future__ import annotations
from app.db import db, rows, one, log

# 批遇急停口的两档：整批作废 / 保留已完成。同拍只许一种。
BATCH_MODE_LABELS = {"void_all": "整批作废", "keep_done": "保留已完成"}


def _policy(con):
    return one(con, "SELECT * FROM policy WHERE id=1")


def _estop(con):
    return one(con, "SELECT * FROM estop WHERE id=1")


def _batch_mode(con) -> str:
    r = one(con, "SELECT mode FROM batch_policy WHERE id=1")
    if not r:
        con.execute("INSERT INTO batch_policy(id, mode) VALUES (1, 'void_all')")
        return "void_all"
    return r["mode"]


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
                "UPDATE commands SET status='cut', note='急停切断' WHERE status IN ('queued','running') AND batch_id IS NULL"
            )
            cut = cur.rowcount
        else:
            con.execute(
                "UPDATE commands SET status='held', note='急停冻结' WHERE status IN ('queued','running') AND batch_id IS NULL"
            )
        log(con, "estop", f"急停按下 · {reason} · 影响指令 {cut if p and p['estop_clears_queue'] else '冻结在途'}")
        # 批遇急停：只听批令入口新开的批遇急停口；单轴清队/冻结口、半截晾置口都不顶替。
        # 口档在急停这一拍钉死到批上，恢复结算时不许改口。
        mode = _batch_mode(con)
        for b in rows(con, "SELECT * FROM batches WHERE status IN ('open','confirmed')"):
            mems = rows(con, "SELECT * FROM batch_members WHERE batch_id=?", (b["id"],))
            pend = [x for x in mems if x["status"] == "pending"]
            for x in pend:
                con.execute("UPDATE batch_members SET status='cut' WHERE id=?", (x["id"],))
                con.execute(
                    "UPDATE commands SET status='cut', note=? WHERE id=?",
                    (f"批遇急停切断·{b['name']}", x["command_id"]),
                )
            con.execute("UPDATE batches SET status='estopped', mode_at_estop=? WHERE id=?", (mode, b["id"]))
            log(
                con,
                "batch_estop",
                f"批遇急停 · {b['name']} #{b['id']} · 本拍口档钉为「{BATCH_MODE_LABELS[mode]}」 · "
                f"未完轴 {'、'.join(x['axis_id'] for x in pend) or '无'} 切断，待恢复结算",
            )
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
        settled = _settle_batches(con)
        return {"结果": "已恢复", "说明": "急停柱松开，轴态灯回空闲" + (f" · {settled}" if settled else "")}


def _settle_batches(con) -> str:
    """恢复时按急停那一拍钉下的口档结算批账。作废怎么回角、切断怎么标都落在这里。"""
    notes = []
    for b in rows(con, "SELECT * FROM batches WHERE status='estopped'"):
        mems = rows(con, "SELECT * FROM batch_members WHERE batch_id=? ORDER BY id", (b["id"],))
        mode = b["mode_at_estop"] or _batch_mode(con)
        if mode == "void_all":
            # 整批作废：两轴都回批前抄录，已完成轴的成功角一并作废，未完轴切断不得收口。
            backs = []
            for x in mems:
                con.execute("UPDATE axes SET pos=? WHERE id=?", (x["pre_pos"], x["axis_id"]))
                backs.append(f"{x['axis_id']}={x['pre_pos']:.1f}")
                if x["status"] == "done":
                    con.execute("UPDATE batch_members SET status='rolled_back' WHERE id=?", (x["id"],))
                    con.execute(
                        "UPDATE commands SET status='voided', note=? WHERE id=?",
                        (f"整批作废·{b['name']}·已回批前角", x["command_id"]),
                    )
                else:
                    con.execute(
                        "UPDATE commands SET note=? WHERE id=?",
                        (f"整批作废·{b['name']}·切断不收口", x["command_id"]),
                    )
            con.execute("UPDATE batches SET status='voided' WHERE id=?", (b["id"],))
            log(
                con,
                "batch_void",
                f"整批作废 · {b['name']} #{b['id']} · 两轴回批前角 {' '.join(backs)} · 未完轴原批令切断不得收口",
            )
            notes.append(f"批{b['name']}整批作废")
        else:
            # 保留已完成：已完成轴角保持批中成功位置，禁止打回批前；未完轴呈切断。
            keeps, cuts = [], []
            for x in mems:
                if x["status"] == "done":
                    keeps.append(f"{x['axis_id']}={x['target']:.1f}")
                    con.execute(
                        "UPDATE commands SET note=? WHERE id=?",
                        (f"保留已完成·{b['name']}·批中成功角保留", x["command_id"]),
                    )
                else:
                    cuts.append(x["axis_id"])
                    con.execute(
                        "UPDATE commands SET note=? WHERE id=?",
                        (f"保留已完成·{b['name']}·切断不收口", x["command_id"]),
                    )
            con.execute("UPDATE batches SET status='kept' WHERE id=?", (b["id"],))
            log(
                con,
                "batch_keep",
                f"保留已完成 · {b['name']} #{b['id']} · 已完成轴保持批中成功角 {' '.join(keeps)} · "
                f"未完轴 {'、'.join(cuts)} 切断不收口",
            )
            notes.append(f"批{b['name']}保留已完成")
    return "；".join(notes)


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


def get_batch_mode():
    with db() as con:
        mode = _batch_mode(con)
        return {"mode": mode, "档": BATCH_MODE_LABELS[mode]}


def set_batch_mode(mode: str):
    if mode not in BATCH_MODE_LABELS:
        return {"结果": "失败", "说明": f"批遇急停口只有 整批作废/保留已完成 两档，收到 {mode!r}"}
    with db() as con:
        _batch_mode(con)
        con.execute("UPDATE batch_policy SET mode=? WHERE id=1", (mode,))
        log(con, "batch_mode", f"批遇急停口拨到「{BATCH_MODE_LABELS[mode]}」")
        return {
            "结果": "已拨档",
            "档": BATCH_MODE_LABELS[mode],
            "说明": f"批遇急停口现为「{BATCH_MODE_LABELS[mode]}」，落库持久，整页重进与冷加载后仍在",
        }


def issue_batch(name: str, members):
    name = (name or "").strip() or "batch-estop-jia"
    if not isinstance(members, list) or len(members) < 2:
        return {"结果": "失败", "说明": "批令至少两轴成员"}
    with db() as con:
        e = _estop(con)
        if e and e["engaged"]:
            return {"结果": "拒动", "说明": "急停柱按下，批令不发"}
        if not _interlocks_ok(con):
            return {"结果": "拒动", "说明": "互锁环未合，批令不发"}
        open_b = one(con, "SELECT id, name FROM batches WHERE status IN ('open','confirmed','estopped') LIMIT 1")
        if open_b:
            return {"结果": "失败", "说明": f"批 #{open_b['id']} {open_b['name']} 未结，同拍只许一批"}
        axes = {}
        for mem in members:
            aid = str(mem.get("axis_id", ""))
            ax = one(con, "SELECT * FROM axes WHERE id=?", (aid,))
            if not ax:
                return {"结果": "失败", "说明": f"轴册缺 {aid}，批令先停"}
            axes[aid] = ax
        for mem in members:
            aid = str(mem["axis_id"])
            t = float(mem["target"])
            ax = axes[aid]
            if t < ax["soft_min"] or t > ax["soft_max"]:
                return {"结果": "失败", "说明": f"{aid} 目标 {t} 越软限 [{ax['soft_min']},{ax['soft_max']}]，批令先停"}
        cur = con.execute("INSERT INTO batches(name, status) VALUES (?, 'open')", (name,))
        bid = cur.lastrowid
        pre_notes = []
        for i, mem in enumerate(members):
            aid = str(mem["axis_id"])
            t = float(mem["target"])
            ax = axes[aid]
            pre = ax["pos"]
            pre_notes.append(f"{aid}={pre:.1f}")
            if i == 0:
                c = con.execute(
                    "INSERT INTO commands(axis_id, kind, target, speed, status, note, batch_id) VALUES (?,?,?,?, 'done', ?, ?)",
                    (aid, "batch", t, ax["vel_limit"], f"批{name}·先行到位", bid),
                )
                con.execute("UPDATE axes SET pos=?, state='idle' WHERE id=?", (t, aid))
                con.execute(
                    "INSERT INTO batch_members(batch_id, axis_id, pre_pos, target, mid_pos, status, command_id) VALUES (?,?,?,?,?,?,?)",
                    (bid, aid, pre, t, t, "done", c.lastrowid),
                )
            else:
                mid = (pre + t) / 2.0
                c = con.execute(
                    "INSERT INTO commands(axis_id, kind, target, speed, status, note, batch_id) VALUES (?,?,?,?, 'running', ?, ?)",
                    (aid, "batch", t, ax["vel_limit"], f"批{name}·在途", bid),
                )
                con.execute("UPDATE axes SET pos=?, state='moving' WHERE id=?", (mid, aid))
                con.execute(
                    "INSERT INTO batch_members(batch_id, axis_id, pre_pos, target, mid_pos, status, command_id) VALUES (?,?,?,?,?,?,?)",
                    (bid, aid, pre, t, mid, "pending", c.lastrowid),
                )
        log(con, "batch", f"批令 {name} #{bid} 落槽：首轴先行到位、其余在途挂中点 · 批前角 {' '.join(pre_notes)}")
        return {
            "结果": "批已落槽",
            "说明": f"批 #{bid} {name}：首轴到位、其余在途 · 批前角 {'；'.join(pre_notes)}",
            "批号": bid,
        }


def confirm_batch(bid: int):
    with db() as con:
        b = one(con, "SELECT * FROM batches WHERE id=?", (bid,))
        if not b:
            return {"结果": "失败", "说明": "无此批"}
        if b["status"] != "open":
            return {"结果": "失败", "说明": f"批 #{bid} 现态 {b['status']}，不在待确认"}
        mems = rows(con, "SELECT * FROM batch_members WHERE batch_id=? ORDER BY id", (bid,))
        done = [x["axis_id"] for x in mems if x["status"] == "done"]
        pend = [x["axis_id"] for x in mems if x["status"] == "pending"]
        if not done or not pend:
            log(con, "batch", f"批令 {b['name']} #{bid} 半批未确认，退出")
            return {"结果": "半批未确认", "说明": "核不到一轴已完成、另一轴仍未完，退出"}
        con.execute(
            "UPDATE batches SET status='confirmed', done_axes=?, pending_axes=? WHERE id=?",
            (",".join(done), ",".join(pend), bid),
        )
        log(con, "batch", f"批令 {b['name']} #{bid} 确认分工：已完成 {'、'.join(done)} · 未完 {'、'.join(pend)}")
        return {"结果": "分工已确认", "说明": f"已完成 {'、'.join(done)} · 未完 {'、'.join(pend)}", "批号": bid}


def list_batches():
    with db() as con:
        bs = rows(con, "SELECT * FROM batches ORDER BY id DESC LIMIT 20")
        for b in bs:
            b["members"] = rows(con, "SELECT * FROM batch_members WHERE batch_id=? ORDER BY id", (b["id"],))
        return bs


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
        # 批遇急停账：恢复后两轴角集合必须与钉下的口档一致，两种档不许混。
        # 已结批的角账只核到该轴下一条新令为止——后续合法运动会把旧账翻篇，不算撕裂。
        axmap = {a["id"]: a for a in axes}

        def fresh(x) -> bool:
            return one(con, "SELECT id FROM commands WHERE axis_id=? AND id>? LIMIT 1", (x["axis_id"], x["command_id"])) is None

        account = []
        for b in rows(con, "SELECT * FROM batches ORDER BY id DESC LIMIT 20"):
            mems = rows(con, "SELECT * FROM batch_members WHERE batch_id=?", (b["id"],))
            if b["status"] == "estopped" and not (e and e["engaged"]):
                bad.append(f"批{b['name']}急停后未结算")
            if b["status"] == "voided":
                for x in mems:
                    if not fresh(x):
                        continue
                    ax = axmap.get(x["axis_id"])
                    if ax and abs(ax["pos"] - x["pre_pos"]) > 1e-6:
                        bad.append(
                            f"批{b['name']}整批作废账错：{x['axis_id']}应回批前{x['pre_pos']:.1f}却停在{ax['pos']:.1f}"
                        )
                    c = one(con, "SELECT status FROM commands WHERE id=?", (x["command_id"],))
                    if c and c["status"] == "done":
                        bad.append(f"批{b['name']}整批作废账错：{x['axis_id']}原批令仍挂成功")
            if b["status"] == "kept":
                for x in mems:
                    if not fresh(x):
                        continue
                    ax = axmap.get(x["axis_id"])
                    if x["status"] == "done" and ax:
                        if abs(ax["pos"] - x["target"]) > 1e-6:
                            bad.append(
                                f"批{b['name']}保留已完成账错：{x['axis_id']}未保持批中成功角{x['target']:.1f}（现{ax['pos']:.1f}）"
                            )
                        if abs(x["target"] - x["pre_pos"]) > 1e-6 and abs(ax["pos"] - x["pre_pos"]) <= 1e-6:
                            bad.append(f"批{b['name']}保留已完成却把已完成轴{x['axis_id']}打回批前")
                    if x["status"] == "cut":
                        c = one(con, "SELECT status FROM commands WHERE id=?", (x["command_id"],))
                        if c and c["status"] == "done":
                            bad.append(f"批{b['name']}未完轴{x['axis_id']}竟靠原批令收口成功")
            account.append(
                f"批#{b['id']}{b['name']}·{b['status']}" + (f"·急停档{b['mode_at_estop']}" if b["mode_at_estop"] else "")
            )
        ok = len(bad) == 0
        return {
            "结果": "合缝" if ok else "撕裂",
            "说明": "指令册、轴态与批遇急停账一致" if ok else "；".join(bad),
            "对齐": ok,
            "轴数": len(axes),
            "未完指令": len(open_cmds),
            "急停": bool(e and e["engaged"]),
            "批账": account,
        }
