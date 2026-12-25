"""Per-session, append-only review history. Never modify the recorder's metadata."""
import fcntl
import json
import os
import tempfile
import uuid
from datetime import datetime
from pathlib import Path

NOTES = "experiment_notes.json"
DECISIONS = ("需要", "不需要")


def last_decision(entries):
    return next((e["decision"] for e in reversed(entries) if e.get("decision") in DECISIONS), None)


def append_decision(folder, meta, choice):
    if choice not in DECISIONS:
        raise ValueError("无效的人工判断")
    return _append(folder, meta, "人工判断", choice, decision=choice)



def metadata(folder):
    data = json.loads((Path(folder)/"metadata.json").read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("experiment"), dict) or not data.get("start_ns"):
        raise ValueError("目录中缺少有效实验信息")
    return data


def read_notes(folder, meta):
    path = Path(folder)/NOTES
    if path.is_symlink():
        raise ValueError("说明文件不能是符号链接")
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    if (not isinstance(data, dict) or data.get("version") != 1
            or data.get("start_ns") != meta["start_ns"]
            or data.get("started") != meta.get("started")):
        raise ValueError("说明文件与当前实验不匹配，未覆盖原文件")
    entries = data.get("entries")
    if not isinstance(entries, list) or any(
            not isinstance(e, dict) or not all(isinstance(e.get(k), str) for k in ("created_at","author","text"))
            or ("decision" in e and e["decision"] not in DECISIONS)
            or (e.get("position_ms") is not None and
                (type(e["position_ms"]) is not int or not isinstance(e.get("video"), str)))
            for e in entries):
        raise ValueError("实验说明格式异常，未覆盖原文件")
    return entries


def append_note(folder, meta, author, text, video=None, position_ms=None):
    return _append(folder,meta,author,text,video,position_ms)


def _append(folder, meta, author, text, video=None, position_ms=None, decision=None):
    folder = Path(folder)
    author, text = author.strip(), text.strip()
    if not author or not text:
        raise ValueError("请填写记录人和说明")
    if video is not None:
        if (Path(video).name != video or not (folder/video).is_file()
                or type(position_ms) is not int or position_ms < 0):
            raise ValueError("请重新选择视频和标记时间")
    elif position_ms is not None:
        raise ValueError("缺少标记对应的视频")
    # Lock the directory, not the replaced file. Two open players cannot lose updates.
    fd = os.open(folder,os.O_DIRECTORY | os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        current = metadata(folder)
        if (current["start_ns"],current.get("started")) != (meta["start_ns"],meta.get("started")):
            raise ValueError("实验目录已更换，请核对后重新打开")
        entries = read_notes(folder,current)
        if decision is not None:
            if not (current.get("end_ns") or current.get("status") == "complete"):
                raise ValueError("请等待记录结束后再判断")
            if last_decision(entries) == decision:
                return entries
        entries.append(dict(id=uuid.uuid4().hex, created_at=datetime.now().astimezone().isoformat(timespec="milliseconds"),
                            author=author,text=text,video=video,position_ms=position_ms))
        if decision is not None:
            entries[-1]["decision"] = decision
        data = dict(version=1,session=folder.name,start_ns=current["start_ns"],
                    started=current.get("started"),experiment=current["experiment"].get("name"),
                    sample=current["experiment"].get("sample"),entries=entries)
        temp = None
        try:
            with tempfile.NamedTemporaryFile("w",dir=folder,encoding="utf-8",delete=False) as f:
                temp = Path(f.name)
                json.dump(data,f,ensure_ascii=False,indent=2,allow_nan=False)
                f.flush()
                os.fsync(f.fileno())
            os.replace(temp,folder/NOTES)
        finally:
            if temp is not None:
                temp.unlink(missing_ok=True)
        return entries
    finally:
        os.close(fd)
