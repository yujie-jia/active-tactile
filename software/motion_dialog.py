"""Parameter editor and validated SI-unit plans for three free-space cycles."""
import re
from experiment_ui import ItemField, notes_field
from PySide6 import QtCore as C, QtWidgets as W
from arm_cycle_3 import (BOTTOM_HOLD_S, DOWN_M, DEFAULT_SPEED_M_S, DEFAULT_ACCEL_M_S2,
                         require, vector)

DEFAULTS = (DOWN_M*1000, DEFAULT_SPEED_M_S*1000, DEFAULT_ACCEL_M_S2*1000)
LIMITS = (100., 100., 500.)
NAMES = ("下移距离", "速度", "加速度")
UNITS = ("mm", "mm/s", "mm/s²")


def make_plan(start, values):
    require(vector(start,6), "TCP 位姿无效")
    require(len(values)==3, "需要三轮运动参数")
    rounds = []
    for n,row in enumerate(values,1):
        require(len(row)==3,"缺少运动参数")
        for value,limit,name,unit in zip(row,LIMITS,NAMES,UNITS):
            require(type(value) in (int,float) and .1<=value<=limit,
                    f"第 {n} 轮{name}需在 0.1–{limit:g} {unit} 范围内")
        depth,speed,acceleration = (v/1000 for v in row)
        end = start.copy()
        end[2] -= depth
        rounds.append(dict(depth=depth,speed=speed,acceleration=acceleration,end=end))
    plan = dict(kind="free_space",cycles=3,start=start.copy(),rounds=rounds,bottom_hold_s=BOTTOM_HOLD_S)
    # Preserve the original top-level fields only for a uniform motion plan.
    if rounds[0]==rounds[1]==rounds[2]:
        plan.update(rounds[0])
    return plan


def validate_plan(plan):
    require(plan["kind"]=="free_space" and plan["cycles"]==3,"运动类型或轮次无效")
    require(plan.get("bottom_hold_s")==BOTTOM_HOLD_S,"最低点停留时间与程序不符")
    require(vector(plan["start"],6) and len(plan["rounds"])==3,"起始位姿或轮次无效")
    for r in plan["rounds"]:
        for key,limit in zip(("depth","speed","acceleration"),LIMITS):
            value = r[key]
            require(type(value) in (int,float) and .0001<=value<=limit/1000,
                    "控制进程拒绝越界参数")
        expected = plan["start"].copy()
        expected[2] -= r["depth"]
        require(vector(r["end"],6) and r["end"]==expected,"目标位姿与确认参数不一致")


def describe(n,r):
    return (f"第 {n}/3 轮 · 下移 {r['depth']*1000:g} mm，速度 {r['speed']*1000:g} mm/s，"
            f"加速度 {r['acceleration']*1000:g} mm/s²，目标 Z {r['end'][2]*1000:.3f} mm，停留 {BOTTOM_HOLD_S:g} 秒")


class MotionDialog(W.QDialog):
    def __init__(self,parent,ip,start,values=None,details=None):
        super().__init__(parent)
        self.start = start.copy()
        self.setWindowTitle("再次运行三循环 · 参数与确认" if values else "悬空三循环 · 参数与确认")
        self.setMinimumWidth(580)
        layout = W.QVBoxLayout(self)
        layout.setContentsMargins(20,16,20,18)
        layout.setSpacing(12)
        header = W.QHBoxLayout()
        layout.addLayout(header)
        title = W.QLabel("悬空三循环")
        title.setStyleSheet("font-size:15pt;font-weight:600;color:#123950")
        header.addWidget(title)
        header.addStretch()
        header.addWidget(W.QLabel(f"控制柜  {ip}"))
        pos = "      ".join(f"{a}  {v*1000:.3f}" for a,v in zip("XYZ",start[:3]))
        label = W.QLabel(f"基座系起点（mm）    {pos}")
        label.setObjectName("status")
        layout.addWidget(label)
        dwell = W.QLabel(f"每轮到达最低点后，停留 {BOTTOM_HOLD_S:g} 秒再返回起点。")
        dwell.setStyleSheet("font-weight:600;color:#006f74")
        layout.addWidget(dwell)
        if values:
            layout.addWidget(W.QLabel("已沿用上次成功的三轮参数。起点已更新，本组数据将单独保存。"))
        else:
            values = [DEFAULTS]*3
        bar = W.QHBoxLayout()
        layout.addLayout(bar)
        self.shared = W.QCheckBox("三轮共用参数")
        self.shared.setChecked(values[0]==values[1]==values[2])
        bar.addWidget(self.shared)
        bar.addStretch()
        reset = W.QPushButton("恢复默认值")
        reset.setAutoDefault(False)
        bar.addWidget(reset)
        grid = W.QGridLayout()
        layout.addLayout(grid)
        for col,text in enumerate(["轮次","下移距离 (mm)","速度 (mm/s)","加速度 (mm/s²)","目标 Z (mm)"]):
            grid.addWidget(W.QLabel(text),0,col)
        self.fields,self.targets = [],[]
        for i in range(3):
            grid.addWidget(W.QLabel(f"第 {i+1} 轮"),i+1,0)
            line = []
            for j,value in enumerate(values[i]):
                edit = W.QLineEdit(f"{value:g}")
                edit.setAccessibleName(f"第 {i+1} 轮{NAMES[j]}")
                edit.setToolTip(f"0.1–{LIMITS[j]:g} {UNITS[j]}，最多两位小数")
                edit.setAlignment(C.Qt.AlignRight)
                edit.setFixedWidth(110)
                edit.textChanged.connect(self.refresh)
                grid.addWidget(edit,i+1,j+1)
                line.append(edit)
            self.fields.append(line)
            target = W.QLabel()
            target.setAlignment(C.Qt.AlignRight|C.Qt.AlignVCenter)
            target.setStyleSheet("font-weight:600;color:#006f74")
            grid.addWidget(target,i+1,4)
            self.targets.append(target)
        self.hint = W.QLabel()
        layout.addWidget(self.hint)
        warning = W.QLabel("仅限悬空，无接触力截止。下移距离是 TCP 行程，禁止用于样品按压。\n"
                           "请核对 TCP、负载、重心和各轮净空，确认区域无人且独立停止保护有效。")
        warning.setStyleSheet("background:#fff0de;color:#843810;padding:9px;border-radius:5px")
        layout.addWidget(warning)
        self.sample = self.notes = None
        if details is not None:
            self.sample = ItemField()
            self.notes = notes_field()
            self.sample.setText(details[0])
            self.notes.setPlainText(details[1])
            form = W.QFormLayout()
            form.setVerticalSpacing(6)
            form.addRow("实验物品 *",self.sample)
            form.addRow("实验说明 *",self.notes)
            layout.addLayout(form)
        bottom = W.QHBoxLayout()
        layout.addLayout(bottom)
        self.code = W.QLineEdit()
        self.code.setPlaceholderText("核对参数后输入大写 RUN")
        bottom.addWidget(self.code,1)
        cancel = W.QPushButton("取消")
        cancel.setAutoDefault(False)
        cancel.clicked.connect(self.reject)
        bottom.addWidget(cancel)
        self.submit = W.QPushButton("确认并自动记录")
        self.submit.setObjectName("main")
        self.submit.setDefault(True)
        self.submit.clicked.connect(self.accept)
        bottom.addWidget(self.submit)
        self.shared.toggled.connect(self.refresh)
        reset.clicked.connect(self.restore)
        self.code.textChanged.connect(self.update_button)
        if self.sample is not None:
            self.sample.textChanged.connect(self.details_changed)
            self.notes.textChanged.connect(self.details_changed)
        self.refresh()
        if self.sample is not None and not self.sample.text().strip():
            self.sample.setFocus()
        elif self.notes is not None and not self.notes.toPlainText().strip():
            self.notes.setFocus()
        else:
            self.code.setFocus()

    def details_changed(self):
        self.code.clear()
        self.update_button()

    def details_ready(self):
        return self.sample is not None and bool(self.sample.text().strip() and self.notes.toPlainText().strip())

    def restore(self):
        self.shared.setChecked(True)
        for field,value in zip(self.fields[0],DEFAULTS):
            field.setText(f"{value:g}")
        self.refresh()

    def refresh(self):
        self.code.clear()
        self.plan = None
        values = []
        error = ""
        for i,line in enumerate(self.fields):
            row = []
            for j,edit in enumerate(line):
                linked = i>0 and self.shared.isChecked()
                edit.setEnabled(not linked)
                if linked:
                    with C.QSignalBlocker(edit):
                        edit.setText(self.fields[0][j].text())
                text = edit.text().strip()
                value = float(text) if re.fullmatch(r"[0-9]{1,3}(?:[.][0-9]{1,2})?",text) else -1.
                ok = .1<=value<=LIMITS[j]
                edit.setStyleSheet("" if ok else "border:1px solid #b93434;background:#fff2ec")
                if not ok and not error:
                    error = f"第 {i+1} 轮{NAMES[j]}请输入 0.1–{LIMITS[j]:g} {UNITS[j]}，最多两位小数"
                row.append(value)
            values.append(row)
            self.targets[i].setText(f"{self.start[2]*1000-row[0]:.3f}" if .1<=row[0]<=LIMITS[0] else "—")
        if not error:
            self.plan = make_plan(self.start,values)
        self.hint.setStyleSheet("color:#ab3121" if error else "color:#435970")
        self.hint.setText(error or ("每轮返回同一起点，往返共用该轮速度和加速度。修改参数后需重新输入 RUN。"
                                    if self.sample is not None else "仅模拟预览，可修改三轮参数查看目标 Z。"))
        self.update_button()

    def update_button(self):
        ready = self.details_ready()
        if self.sample is not None:
            self.code.setEnabled(ready)
            self.code.setPlaceholderText("核对参数后输入大写 RUN" if ready else "请先填写实验物品和实验说明")
        self.submit.setEnabled(ready and self.plan is not None and self.code.text()=="RUN")

    def textValue(self):
        return self.code.text()

    def setTextValue(self,text):
        self.code.setText(text)
