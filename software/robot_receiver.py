"""Read-only RTDE acquisition. No control channel in this module."""
import math
import time


FIELDS = "host_time_ns controller_s Fx Fy Fz Mx My Mz x y z rx ry rz vx vy vz wx wy wz robot_mode safety_mode controller_end_s".split()


def snapshot(r):
    for attempt in range(3):
        t = r.getTimestamp()
        start = time.perf_counter_ns()
        values = (*r.getActualTCPForce(), *r.getActualTCPPose(), *r.getActualTCPSpeed(),
                  r.getRobotMode(), r.getSafetyMode())
        end = time.perf_counter_ns()
        last = r.getTimestamp()
        if t == last:
            break
    if len(values) != 20 or not all(map(math.isfinite, (*values, t, last))):
        raise ValueError("UR 数据无效")
    return ((start + end) // 2, t, *values, last)


def mock_stroke(t):
    """Five-second simulated cycles, with a one-second plateau at minimum Z."""
    u = max(0., t-4) % 5
    ramp = .75
    distance = min(u-2, 4.5-u)
    if distance <= 0:
        return 0., 0.
    if distance >= ramp:
        return 1., 0.
    angle = math.pi*distance/ramp
    d = math.sin(angle/2)**2
    vz = .003*math.pi/(2*ramp)*math.sin(angle)
    return d, -vz if u < 2+ramp else vz


def robot(cfg, stop, emit, info):
    mock = cfg["mock"]
    r = None
    if not mock:
        import rtde_receive
        r = rtde_receive.RTDEReceiveInterface(cfg["robot_ip"])
    try:
        period = round(1e9 / cfg["robot_hz"])
        origin = due = time.perf_counter_ns()
        previous = None
        changed = origin
        while not stop.is_set():
            delay = due - time.perf_counter_ns()
            if delay > 0:
                time.sleep(delay / 1e9)
            now = time.perf_counter_ns()
            if mock:
                t = (now-origin) / 1e9
                d, vz = mock_stroke(t)
                row = (now, t, math.sin(t), math.cos(t), 5*d, 0., .1*d, 0.,
                       .2, .1, .4-.003*d, 0., 3., 0., 0., 0., vz,
                       0., 0., 0., 7, 1, t)
            else:
                if not r.isConnected():
                    raise ConnectionError("UR 已断开")
                row = snapshot(r)
            if previous != row[1]:
                changed = now
            if now - changed > cfg["stale_ms"] * 1e6:
                raise TimeoutError("控制器时间停滞")
            previous = row[1]
            emit("robot", row)
            due += period
            if due <= now:
                due += ((now-due)//period+1)*period
    finally:
        if r is not None:
            r.disconnect()


def _serve(cfg, quit_event, tx):
    try:
        robot(cfg, quit_event, lambda key, row: tx.send(row), {})
    except Exception as exc:
        if not quit_event.is_set():
            tx.send(str(exc))
    finally:
        tx.close()


def receive(cfg, stop, emit, info):
    # A dedicated interpreter keeps GUI repaint work off the sampling clock.
    if cfg["mock"]:
        return robot(cfg, stop, emit, info)
    import multiprocessing as mp
    ctx = mp.get_context("spawn")
    rx, tx = ctx.Pipe(duplex=False)
    quit_event = ctx.Event()
    p = ctx.Process(target=_serve, args=(cfg,quit_event,tx),daemon=True)
    p.start()
    tx.close()
    try:
        while not stop.is_set():
            if rx.poll(.1):
                row = rx.recv()
                if isinstance(row,str):
                    raise ConnectionError(row)
                emit("robot",row)
            elif not p.is_alive():
                raise ConnectionError("UR 采集进程退出")
    finally:
        quit_event.set()
        p.join(1)
        rx.close()
        if p.is_alive():
            p.terminate()
            p.join()
