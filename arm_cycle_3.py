#!/usr/bin/env python3
"""Execute three free-space cycles: move down, dwell for 1 s, then return to the start pose.

Default ur_rtde mode uploads a control script. Verify TCP and payload on the
pendant before starting. Pass robot_ip or set ROBOT_IP. Use --check for a
port test only. RUN authorizes motion after the script is connected.
"""

import argparse
import math
import os
import socket
import time


DOWN_M = 0.075
BOTTOM_HOLD_S = 1.0
DEFAULT_SPEED_M_S = 0.010
DEFAULT_ACCEL_M_S2 = 0.100
POSE_TOL_M_RAD = 0.0005
RTDE_PORT = 30004


def require(condition, message):
    if not condition:
        raise ValueError(message)


def vector(value, length):
    return (
        isinstance(value, list)
        and len(value) == length
        and all(type(x) in (int, float) and math.isfinite(x) for x in value)
    )


def close(actual, expected, tolerance):
    return vector(actual, len(expected)) and all(
        abs(a - e) <= tolerance for a, e in zip(actual, expected)
    )


def tcp_is_stationary(speed):
    """按 TCP 三轴线速度（m/s）和三轴角速度（rad/s）分别判断静止。"""
    return close(speed, [0.0] * 6, 0.0005)


class ArmCycle:
    def __init__(self, control, receive, speed, acceleration):
        self.control = control
        self.receive = receive
        self.speed = speed
        self.acceleration = acceleration
        self.start = self._read_start_pose()
        self.end = self.start.copy()
        self.end[2] -= DOWN_M

    def _read_start_pose(self):
        pose = self.receive.getActualTCPPose()
        require(vector(pose, 6), "机器人返回的 TCP 位姿无效")
        return pose

    def check(self, expected, cancel=None):
        timestamp = self.receive.getTimestamp()
        if cancel is None:
            time.sleep(0.1)
        else:
            require(not cancel.wait(0.1), "人工 STOP")
        require(
            self.receive.isConnected()
            and self.receive.getTimestamp() > timestamp
            and self.control.isProgramRunning(),
            "连接或 RTDE 控制脚本异常",
        )
        require(self.receive.getRobotMode() == 7, "机器人未处于运行模式")
        require(self.receive.getSafetyMode() in (1, 2), "机器人安全模式异常")
        # 原判定保留供改写时对照，当前使用 tcp_is_stationary。
        # require(
        #     close(self.receive.getActualTCPSpeed(), [0.0] * 6, 0.0005),
        #     "机器人尚未静止",
        # )
        require(tcp_is_stationary(self.receive.getActualTCPSpeed()), "机器人尚未静止")
        require(close(self.receive.getActualTCPPose(), expected, POSE_TOL_M_RAD), "位姿偏差过大")

    def hold_bottom(self, cancel=None):
        """Dwell after verified arrival, without issuing another movement."""
        deadline = time.monotonic() + BOTTOM_HOLD_S
        while True:
            self.check(self.end, cancel)
            if time.monotonic() >= deadline:
                return

    def move(self, target):
        require(self.control.isPoseWithinSafetyLimits(target), "目标超出控制器限制")
        require(
            self.control.moveL(target, self.speed, self.acceleration, False),
            "直线运动失败",
        )
        self.check(target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "robot_ip",
        nargs="?",
        default=os.environ.get("ROBOT_IP"),
        help="机器人 IP，也可通过 ROBOT_IP 环境变量提供",
    )
    parser.add_argument("--speed-mm-s", type=float, default=DEFAULT_SPEED_M_S * 1000.0)
    parser.add_argument("--acc-mm-s2", type=float, default=100.0)
    parser.add_argument("--check", action="store_true", help="只测试机器人 RTDE 端口后退出")
    args = parser.parse_args()
    require(args.robot_ip != "192.168.3.54", "192.168.3.54 是电脑地址，请填写机器人控制柜 IP")
    require(args.robot_ip, "请提供 robot_ip，或设置 ROBOT_IP 环境变量")
    require(0 < args.speed_mm_s <= 100, "speed-mm-s 必须在 0 到 100 之间")
    require(0 < args.acc_mm_s2 <= 500, "acc-mm-s2 必须在 0 到 500 之间")

    from rtde_control import RTDEControlInterface as Control
    from rtde_receive import RTDEReceiveInterface as Receive

    print(f"正在检查 {args.robot_ip}:{RTDE_PORT} ...", flush=True)
    try:
        with socket.create_connection((args.robot_ip, RTDE_PORT), timeout=3):
            pass
    except OSError as exc:
        raise SystemExit(
            f"无法连接 {args.robot_ip}:{RTDE_PORT}，请确认机器人已开机、IP 正确且网络可达: {exc}"
        )

    if args.check:
        print("机器人 RTDE 端口可达，未启动控制服务")
        return
    print("网络可达，正在建立 RTDE 接收连接...", flush=True)
    receive = Receive(args.robot_ip)
    control = None
    try:
        require(receive.getRuntimeState() == 1, "请先停止其他机器人程序")
        print("默认 RTDE 模式将上传控制脚本，请保持示教器程序停止", flush=True)
        control = Control(args.robot_ip)
        require(control.isProgramRunning(), "RTDE 控制脚本未启动，请检查远程控制设置")

        cycle = ArmCycle(
            control,
            receive,
            args.speed_mm_s / 1000.0,
            args.acc_mm_s2 / 1000.0,
        )
        print("已读取当前 TCP 位姿，未核验工具偏移、负载和重心")
        print(f"起始位姿: {cycle.start}")
        print(f"目标位姿: {cycle.end}")
        cycle.check(cycle.start)
        # 执行前确认运动路径及独立停止保护
        require(
            input(f"确认全程悬空、无人进入且独立停止保护有效（每次下移 {DOWN_M * 1000:g} mm，最低点停留 {BOTTOM_HOLD_S:g} 秒），输入 RUN 执行：") == "RUN",
            "已取消",
        )
        # 重复执行三次，始终使用同一组起始和目标位姿
        for i in range(3):
            print(f"开始第 {i + 1}/3 次循环")
            cycle.check(cycle.start)
            cycle.move(cycle.end)    # 下移
            print(f"已到达最低点，停留 {BOTTOM_HOLD_S:g} 秒", flush=True)
            cycle.hold_bottom()
            cycle.move(cycle.start)  # 返回原位
            print(f"第 {i + 1}/3 次循环完成")
        print("全部 3 次循环执行完成")
    finally:
        try:
            if control is not None:
                try:
                    control.stopScript()
                finally:
                    control.disconnect()
        finally:
            receive.disconnect()


if __name__ == "__main__":
    try:
        main()
    except (ValueError, RuntimeError, KeyError, EOFError) as exc:
        raise SystemExit(str(exc))
