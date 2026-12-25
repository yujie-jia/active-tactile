"""Opt-in free-space workflow. Only a confirmed GUI request creates a worker."""
import multiprocessing as mp
import time
from contextlib import ExitStack
from PySide6 import QtCore as C, QtWidgets as W

from arm_cycle_3 import ArmCycle, close, require, tcp_is_stationary, POSE_TOL_M_RAD, BOTTOM_HOLD_S
from motion_dialog import DEFAULTS, MotionDialog, describe, make_plan, validate_plan


def interruptible_move(cycle,target,cancel):
    """Use the control interface only in the worker owning it."""
    ctl = cycle.control
    require(ctl.isPoseWithinSafetyLimits(target),"目标超出控制器限制")
    before = ctl.getAsyncOperationProgressEx()
    require(not before.isAsyncOperationRunning(),"已有异步动作正在运行")
    previous = before.operationId()
    require(not cancel.is_set(),"人工 STOP")
    try:
        require(ctl.moveL(target,cycle.speed,cycle.acceleration,True),"直线运动失败")
        start_deadline = time.monotonic()+2
        while True:
            require(not cancel.is_set(),"人工 STOP")
            require(ctl.isProgramRunning() and cycle.receive.isConnected(),"控制程序停止或失联")
            status = ctl.getAsyncOperationProgressEx()
            if status.operationId()==previous:
                require(time.monotonic()<start_deadline,"未收到异步运动启动反馈")
            elif not status.isAsyncOperationRunning():
                break
            cancel.wait(.01)
    except Exception:
        if ctl.isProgramRunning():
            ctl.stopL()
        raise
    require(not cancel.is_set(),"人工 STOP")
    cycle.check(target)


def execute(pipe, ip, plan, receive_factory, control_factory, cancel):
    """Runs in a separate interpreter. Never queue more than one move."""
    def permit(n, phase):
        require(not cancel.is_set(),"人工 STOP")
        stamp = time.perf_counter_ns()
        pipe.send(("permit",n,phase,stamp))
        require(pipe.poll(2) and pipe.recv()==("ok",n,phase) and
                time.perf_counter_ns()-stamp < 2e9, "采集未确认，取消后续运动")

    require(ip and ip!="192.168.3.54", "控制柜地址无效")
    validate_plan(plan)
    require(not cancel.is_set(),"人工 STOP")
    with ExitStack() as stack:
        r = receive_factory(ip)
        stack.callback(r.disconnect)
        require(r.getRuntimeState()==1, "请先停止其他机器人程序")
        require(close(r.getActualTCPPose(),plan["start"],POSE_TOL_M_RAD),"确认后位姿改变")
        permit(0,"准备控制")
        require(r.getRuntimeState()==1, '机器人程序状态已变化')
        require(not cancel.is_set(),"人工 STOP")
        ctl = control_factory(ip)
        stack.callback(ctl.disconnect)
        stack.callback(lambda: ctl.stopScript() if ctl.isProgramRunning() else None)
        require(not cancel.is_set(),"人工 STOP")
        first = plan["rounds"][0]
        cycle = ArmCycle(ctl,r,first["speed"],first["acceleration"])
        require(close(cycle.start,plan["start"],POSE_TOL_M_RAD),"起点与确认位置不符")
        cycle.start = plan["start"].copy()
        require(ctl.isPoseWithinSafetyLimits(cycle.start),"起点超出控制器限制")
        for n,params in enumerate(plan["rounds"],1):
            require(ctl.isPoseWithinSafetyLimits(params["end"]),f"第 {n} 轮目标超出控制器限制")
        for n,params in enumerate(plan["rounds"],1):
            cycle.end = params["end"].copy()
            cycle.speed = params["speed"]
            cycle.acceleration = params["acceleration"]
            for phase,origin,target,arrived in (
                    ("下移",cycle.start,cycle.end,"到达下端"),
                    ("返回",cycle.end,cycle.start,"复位")):
                if phase == "返回":
                    # The last dwell check also verifies the return origin.
                    cycle.hold_bottom(cancel)
                    require(not cancel.is_set(),"人工 STOP")
                    pipe.send(("event",n,"停留结束",time.perf_counter_ns()))
                else:
                    cycle.check(origin)
                permit(n,phase)
                cycle.check(origin)
                interruptible_move(cycle,target,cancel)
                require(not cancel.is_set(),"人工 STOP")
                pipe.send(("event",n,arrived,time.perf_counter_ns()))
            pipe.send(('event',n,'结束',time.perf_counter_ns()))


def worker(pipe,ip,plan,cancel):
    try:
        from rtde_receive import RTDEReceiveInterface
        from rtde_control import RTDEControlInterface
        execute(pipe,ip,plan,RTDEReceiveInterface,RTDEControlInterface,cancel)
        pipe.send(('done',3,'完成',time.perf_counter_ns()))
    except Exception as exc:
        pipe.send(("error",0,str(exc) or type(exc).__name__,time.perf_counter_ns()))
    finally:
        pipe.close()


class Sequence(C.QObject):
    def __init__(self,w):
        super().__init__(w)
        self.w = w
        self.cancel = None
        w.operator.sequence = self
        self.phase = "idle"
        self.timer = C.QTimer(self)
        self.timer.setInterval(40)
        self.timer.timeout.connect(self.poll)
        self.dialog = None
        self.proc = self.pipe = self.session = None
        self.acq = None
        self.last_values = None
        w.start_btn.setObjectName("manualRecord")
        w.start_btn.style().unpolish(w.start_btn)
        w.start_btn.style().polish(w.start_btn)
        w.cycles_btn.clicked.connect(self.request)
        w.state()

    @property
    def previous_values(self):
        # Never carry an old pose, RUN approval or settings across connections.
        return self.last_values if self.acq is self.w.acq else None

    def operator_stop(self):
        if self.phase in ("ready","prompt"):
            self.reset("人工 STOP · 已撤销待执行的联动请求。",True)
            return
        if self.phase in ("idle","saving"):
            return
        self.problem = "人工 STOP · 本轮中断"
        if self.session and not self.session.closing.is_set():
            self.acq.mark(self.number,"STOP","取消剩余动作")
            # Flush even if a control library call stalls during cancellation.
            self.acq.finish(self.problem)
        if self.proc and self.proc.is_alive():
            self.phase = "aborting"
        else:
            self.save()

    def request(self):
        w = self.w
        if w.operator.blocked:
            w.notice("STOP 尚未核实，请先检查现场和停止反馈。",True)
            return
        if self.phase!="idle":
            if self.dialog:
                self.dialog.raise_()
            return
        if w.history or w.job or not w.acq or w.cfg["mock"]:
            w.notice("请先结束已有记录、退出回放并连接真实设备，再打开联动入口。",True)
            return
        w.operator.banner.hide()
        self.cancel = None
        self.last_values = self.previous_values
        self.acq = w.acq
        self.problem = ""
        self.number = 0
        self.phase = "ready"
        self.deadline = time.monotonic()+20
        w.automating = True
        w.mode.setText("悬空三循环 · 等待确认")
        w.state()
        w.notice("正在确认两路采集与静止状态，未授权运动。")
        self.timer.start()

    def verify(self):
        a = self.acq
        require(self.w.acq is a and not a.stop.is_set(),a.error or "采集已断开")
        error = a.health()
        require(not error,error)
        s = self.session
        if s:
            require(s is a.session and s.thread.is_alive() and not s.closing.is_set(),
                    s.failure or s.reason or "记录已中断")
            require(not any(s.drops.values()),"写入队列丢样")
            if self.phase in ("moving","tail"):
                require(time.perf_counter_ns()-min(s.written.values()) < 1e9,"数据写入停滞")

    def pose_ok(self):
        row = self.acq.rows[-1]
        require(row[20]==7 and row[21] in (1,2),"机器人运行或安全模式异常")
        # require(close(list(row[14:20]),[0.]*6,.0005),"机械臂未静止")
        require(tcp_is_stationary(list(row[14:20])), "机械臂未静止")
        require(close(list(row[8:14]),self.plan["start"],POSE_TOL_M_RAD),"起点已变化，请重新确认")

    def prompt(self):
        values = self.previous_values
        self.plan = make_plan(list(self.acq.rows[-1][8:14]),values or [DEFAULTS]*3)
        self.pose_ok()
        def xyz(p):
            return "  ".join(f"{v*1000:.2f}" for v in p[:3])
        log = self.w.log
        for pose,name in ((self.plan["start"],"起始"),(self.plan["rounds"][0]["end"],"第 1 轮目标")):
            rotation = "  ".join(f"{v:.5f}" for v in pose[3:])
            log.add("机械臂",f"{name}位姿 · XYZ (mm)  {xyz(pose)}   |   Rx Ry Rz (rad)  {rotation}")
        source = "上次成功的三轮参数" if values else "默认参数"
        log.add("运动",f"已根据当前起点和{source}重新计算目标。请核对三轮设置后输入 RUN。")
        log.add("安全","未核验工具偏移、负载和重心。无接触力截止，请确认全程悬空、无人进入且独立停止保护有效。","警告")
        self.w.notice(f'等待输入 RUN · 取消或超时不会启动运动和记录。',source='运动')
        d = self.dialog = MotionDialog(self.w,self.acq.cfg["robot_ip"],self.plan["start"],values,
                                       details=(self.w.sample.text(),self.w.notes.toPlainText()))
        d.finished.connect(self.confirm)
        self.phase = "prompt"
        self.deadline = time.monotonic()+120
        d.show()
        d.adjustSize()

    def confirm(self,result):
        d,self.dialog = self.dialog,None
        text = d.textValue()
        self.w.sample.setText(d.sample.text())
        self.w.notes.setPlainText(d.notes.toPlainText())
        d.deleteLater()
        if self.phase!="prompt":
            return
        if result!=W.QDialog.Accepted or text!="RUN":
            self.reset("已取消，未启动运动或记录。")
            return
        try:
            require(d.details_ready(),"请填写本组的实验物品和实验说明")
            require(time.monotonic()<self.deadline,"确认超时")
            self.verify()
            require(d.plan is not None,"请检查运动参数")
            validate_plan(d.plan)
            require(d.plan["start"]==self.plan["start"],"起点与预览不符")
            self.plan = d.plan
            self.pose_ok()
            for n,params in enumerate(self.plan["rounds"],1):
                self.w.log.add("确认参数",describe(n,params))
            self.w.log.add('运动',f'已收到 RUN，重新检查静止参考并启动记录')
            self.acq.reference = None
            self.w.zero()
            require(self.acq.reference is not None,"静止参考无效")
            self.w.grid_source = "静止参考"
            self.w.record(self.plan)
            self.session = self.w.job
            require(self.session is not None,self.w.status.text())
            self.phase = "baseline"
            self.w.mode.setText('自动记录 · 悬空三循环')
            self.w.notice(f"已确认 RUN · 正在写入 {self.acq.cfg['baseline_s']} 秒运动前基线",source='记录')
            self.log_event(0,"基线开始")
        except Exception as exc:
            self.fail(str(exc))

    def log_event(self,n,label,stamp=None):
        if self.session:
            self.session.push("events",(stamp or time.perf_counter_ns(),n,label,"auto","悬空"))

    def launch(self):
        ctx = mp.get_context("spawn")
        self.pipe,other = ctx.Pipe()
        self.cancel = ctx.Event()
        proc = ctx.Process(target=worker,args=(other,self.acq.cfg["robot_ip"],self.plan,self.cancel))
        proc.start()
        other.close()
        self.proc = proc
        self.phase = "moving"
        self.w.notice('两路基线已写入，正在建立 RTDE 接收连接',source='机械臂')

    def poll(self):
        try:
            self.step()
        except Exception as exc:
            self.fail(str(exc) or ('运动进程连接意外关闭' if isinstance(exc,EOFError) else type(exc).__name__))

    def step(self):
        w = self.w
        if self.phase=="saving":
            if w.job is None:
                err = self.problem or self.session.failure or self.session.reason
                if not err:
                    self.last_values = tuple(
                        tuple(round(r[k]*1000,2) for k in ("depth","speed","acceleration"))
                        for r in self.plan["rounds"])
                self.reset(err or "三循环已保存。点击下方「再次运行三循环」可核对参数并新建下一组实验。",bool(err))
            return
        if self.phase=="aborting":
            if not self.proc.is_alive():
                self.save()
            return
        self.verify()
        now = time.perf_counter_ns()
        if self.phase in ("ready","prompt"):
            require(time.monotonic()<self.deadline,"等待设备、静止参考或 RUN 超时")
            if self.phase=="ready" and self.acq.frames and self.acq.reference:
                self.prompt()
        elif self.phase=="baseline":
            s = self.session
            elapsed = (now-s.meta["start_ns"])/1e9
            require(elapsed<self.acq.cfg["baseline_s"]+5,"等待写入超时")
            if elapsed>=self.acq.cfg["baseline_s"] and min(s.written.values())>now-500_000_000:
                self.pose_ok()
                self.launch()
        elif self.phase=="moving":
            if self.pipe.poll():
                kind,n,label,stamp = self.pipe.recv()
                if kind=="error":
                    raise RuntimeError(label)
                if kind=="done":
                    self.phase = "tail"
                    self.tail_until = now+1_000_000_000
                    w.notice('全部 3 次循环执行完成 · 已复位，继续记录 1 秒',source='运动',level='完成')
                elif kind=="permit":
                    self.verify()
                    require(time.perf_counter_ns()-stamp<1e9,"运动请求过期")
                    self.number = n
                    if n:
                        w.cycle.setCurrentIndex(n-1)
                        if label=="下移":
                            self.log_event(n,"开始")
                    self.log_event(n,label)
                    if not n:
                        w.notice("默认 RTDE 模式将上传控制脚本，请保持示教器程序停止",source="机械臂")
                    else:
                        if n==1 and label=="下移":
                            w.log.add("机械臂","控制脚本已连接，起点及目标位姿检查通过","完成")
                        w.notice(f"开始第 {n}/3 次循环 · 准备下移 {self.plan['rounds'][n-1]['depth']*1000:g} mm" if label=="下移" else f"第 {n}/3 次循环 · 准备返回原位",source="运动")
                    self.pipe.send(("ok",n,label))
                elif kind=="event":
                    self.log_event(n,label,stamp)
                    if label == '到达下端':
                        w.notice(f'第 {n}/3 次循环已到达下端 · 最低点停留 {BOTTOM_HOLD_S:g} 秒',source='运动')
                    else:
                        detail = {'结束':'完成','复位':'已返回原位','停留结束':'最低点停留结束'}[label]
                        w.log.add('运动',f'第 {n}/3 次循环{detail}','完成' if label=='结束' else '信息')
                else:
                    raise RuntimeError("控制进程消息异常")
            elif not self.proc.is_alive():
                raise RuntimeError("运动进程异常退出")
        elif self.phase=="tail" and now>=self.tail_until:
            self.log_event(0,"记录结束")
            self.save()

    def fail(self,msg):
        if self.cancel is not None:
            self.cancel.set()
        self.problem = msg or "已中断"
        stage = f"第 {self.number}/3 次循环" if self.number else "准备阶段"
        self.w.log.add("联动",f"{stage}中断 · {self.problem}","错误")
        if "remote control" in self.problem.lower():
            self.w.log.add("机械臂","请在示教器上检查远程控制是否已启用，并切换至远程模式。","警告")
        if self.session:
            self.log_event(self.number,'失败')
        if self.proc and self.proc.is_alive():
            self.phase = "aborting"
            self.w.notice(f"{msg} · 不再授权后续动作，当前动作可能仍在执行。请核对现场状态。",True)
            return
        self.save()

    def save(self):
        if self.pipe:
            self.pipe.close()
            self.pipe = None
        if self.proc:
            self.proc.join(.2)
            self.proc = None
        if not self.session:
            self.reset(self.problem,True)
            return
        self.phase = "saving"
        self.w.log.add('记录','正在结束记录、写入文件并计算采集质量')
        self.acq.finish(self.problem)
        self.w.state()

    def reset(self,msg,error=False):
        self.timer.stop()
        self.phase = "idle"
        if self.dialog:
            self.dialog.reject()
        self.session = None
        self.w.automating = False
        self.w.mode.setText("模拟数据" if self.w.cfg["mock"] else "实时监视")
        self.w.state()
        self.w.notice(msg,error,'联动','错误' if error else ('完成' if '已保存' in msg else '信息'))
