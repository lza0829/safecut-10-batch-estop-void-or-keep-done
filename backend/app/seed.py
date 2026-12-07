from __future__ import annotations
from app.db import db, one, log


def seed_if_empty() -> None:
    with db() as con:
        if one(con, "SELECT id FROM axes LIMIT 1"):
            return
        axes = [
            ("J1", "肩转", 0.0, -170.0, 170.0, 40.0, "idle"),
            ("J2", "肘折", 20.0, -10.0, 140.0, 35.0, "idle"),
            ("J3", "腕滚", 0.0, -180.0, 180.0, 50.0, "idle"),
        ]
        con.executemany(
            "INSERT INTO axes(id, name, pos, soft_min, soft_max, vel_limit, state) VALUES (?,?,?,?,?,?,?)",
            axes,
        )
        con.execute(
            "INSERT INTO policy(id, soft_limit, speed_cap, estop_clears_queue, require_interlock) VALUES (1, 'clamp', 'cap', 1, 1)"
        )
        con.execute("INSERT INTO estop(id, engaged, reason) VALUES (1, 0, '')")
        con.execute("INSERT INTO batch_policy(id, mode) VALUES (1, 'void_all')")
        con.executemany(
            "INSERT INTO interlocks(id, name, closed) VALUES (?,?,?)",
            [
                ("IL-DOOR", "护罩门", 1),
                ("IL-LIGHT", "光幕", 1),
                ("IL-MODE", "示教钥匙", 1),
            ],
        )
        log(con, "seed", "种子轴、限幅、互锁与急停柱已落")
