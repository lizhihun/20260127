#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
时间块 · 递推执行系统（增强版 + 日志）

功能：
- 合并块时事件作为待选任务，随机选任务高亮，数据持久化，错误处理增强。
- f. 可将当前块选中事件设为下一块执行项（自动转移并启动下一块）。
- 新增独立日志功能，记录关键操作到 logs/activity_log.txt。
"""

import json
import os
import uuid
import random
from datetime import datetime, timedelta
from typing import List, Dict, Optional

# 获取当前脚本所在的目录
script_dir = os.path.dirname(os.path.abspath(__file__))

# 将相对路径改为基于脚本目录的绝对路径
DATA_FILE = os.path.join(script_dir, "time_block_state.json")
ARCHIVE_DIR = os.path.join(script_dir, "archives")
LOG_DIR = os.path.join(script_dir, "logs")
LOG_FILE = os.path.join(LOG_DIR, "activity_log.txt")
FORCE_PASSWORD = "force2026"

SCALE_TO_MINUTES = {
    "分钟": 1,
    "小时": 60,
    "天": 1440,
    "周": 10080,
    "月": 43800,
    "年": 525600,
    "十年": 5256000,
    "百年": 52560000,
    "千年": 525600000,
    "万年": 1440,
    "百万年": 1440,
    "千万年": 1440,
    "亿年": 1440,
    "十亿年": 1440,
    "纳秒 (10⁻⁹ s)": 1,
    "微秒 (10⁻⁶ s)": 1,
    "毫秒 (10⁻³ s)": 1,
    "秒": 1,
}


def write_log(action: str, detail: str = "") -> None:
    """写入操作日志（追加模式）"""
    try:
        if not os.path.exists(LOG_DIR):
            os.makedirs(LOG_DIR)
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        line = f"[{timestamp}] {action}"
        if detail:
            line += f" | {detail}"
        line += "\n"
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line)
    except Exception as e:
        print(f"⚠️ 日志写入失败: {e}")


class TimeBlock:
    def __init__(self, index: int, start: datetime, end: datetime, block_size: int):
        self.index = index
        self.start = start
        self.end = end
        self.block_size = block_size
        self.code = uuid.uuid4().hex[:8]
        self.task = ""
        self.hidden_tasks: List[str] = []
        self.pending_tasks: List[str] = []
        self.regular_tasks: List[str] = []
        self.task_status: Dict[str, bool] = {}
        self.time_limit = None
        self.next_task = ""
        self.source_block_index = None
        self.status = "idle"
        self.completed = False
        self.mode = ""
        self.is_paused = False
        self.hidden_task_reported = False
        self.note = ""
        self.archived = False
        self.report = ""
        self.last_selected_task = None

    def to_dict(self):
        return {
            "index": self.index,
            "start": self.start.isoformat(),
            "end": self.end.isoformat(),
            "block_size": self.block_size,
            "code": self.code,
            "task": self.task,
            "hidden_tasks": self.hidden_tasks,
            "pending_tasks": self.pending_tasks,
            "regular_tasks": self.regular_tasks,
            "task_status": self.task_status,
            "time_limit": self.time_limit,
            "next_task": self.next_task,
            "source_block_index": self.source_block_index,
            "status": self.status,
            "completed": self.completed,
            "mode": self.mode,
            "is_paused": self.is_paused,
            "hidden_task_reported": self.hidden_task_reported,
            "note": self.note,
            "archived": self.archived,
            "report": self.report,
            "last_selected_task": self.last_selected_task
        }

    @classmethod
    def from_dict(cls, d):
        start_str = d.get("start")
        end_str = d.get("end")
        if not start_str:
            start_str = datetime.now().isoformat()
        if not end_str:
            end_str = (datetime.now() + timedelta(minutes=30)).isoformat()
        block = cls(
            d["index"],
            datetime.fromisoformat(start_str).replace(tzinfo=None),
            datetime.fromisoformat(end_str).replace(tzinfo=None),
            d["block_size"]
        )
        block.code = d.get("code", uuid.uuid4().hex[:8])
        block.task = d.get("task", "")
        block.hidden_tasks = d.get("hidden_tasks", [])
        block.pending_tasks = d.get("pending_tasks", [])
        block.regular_tasks = d.get("regular_tasks", [])
        block.task_status = d.get("task_status", {})
        block.time_limit = d.get("time_limit")
        block.next_task = d.get("next_task", "")
        block.source_block_index = d.get("source_block_index")
        block.status = d.get("status", "idle")
        block.completed = d.get("completed", False)
        block.mode = d.get("mode", "")
        block.is_paused = d.get("is_paused", False)
        block.hidden_task_reported = d.get("hidden_task_reported", False)
        block.note = d.get("note", "")
        block.archived = d.get("archived", False)
        block.report = d.get("report", "")
        block.last_selected_task = d.get("last_selected_task")
        return block

    def get_display_time(self):
        if self.block_size < 1440:
            return f"{self.start.strftime('%H:%M')} ~ {self.end.strftime('%H:%M')}"
        else:
            return f"{self.start.strftime('%m-%d %H:%M')} ~ {self.end.strftime('%m-%d %H:%M')}"

    def get_display_unit(self):
        if self.block_size < 60:
            return "分钟"
        elif self.block_size < 1440:
            return "小时"
        elif self.block_size < 10080:
            return "天"
        elif self.block_size < 43800:
            return "周"
        elif self.block_size < 525600:
            return "月"
        else:
            return "年"

    def get_visible_tasks(self) -> List[str]:
        tasks = []
        if self.task:
            tasks.append(self.task)
        tasks.extend(self.pending_tasks)
        return [t for t in tasks if t]

    def get_all_tasks(self) -> List[str]:
        tasks = self.get_visible_tasks()
        tasks.extend(self.hidden_tasks)
        return [t for t in tasks if t]

    def get_uncompleted_visible_tasks(self) -> List[str]:
        return [t for t in self.get_visible_tasks() if not self.task_status.get(t, False)]

    def all_visible_tasks_completed(self) -> bool:
        visible = self.get_visible_tasks()
        if not visible:
            return False
        for t in visible:
            if not self.task_status.get(t, False):
                return False
        return True


class TimeBlockManager:
    def __init__(self):
        self.blocks: List[TimeBlock] = []
        self.block_size = 0
        self.start_time = None
        self.end_time = None
        self.is_locked = False
        self.next_start_time = None
        self.pending_tasks: List[str] = []

    # ---------- 生成块 ----------
    def generate_blocks_from_events(self, events: List[Dict], start_time: datetime):
        if not events:
            print("❌ 事件列表为空")
            return
        durations = []
        tasks = []
        for ev in events:
            scale = ev.get("scale", "天")
            task = ev.get("task") or ev.get("name") or ev.get("description") or "未命名任务"
            minutes = SCALE_TO_MINUTES.get(scale, 1440)
            durations.append(minutes)
            tasks.append(task)
        self._generate_blocks_with_durations(durations, tasks, start_time)

    def _generate_blocks_with_durations(self, durations: List[int], tasks: List[str], start: datetime):
        if len(durations) != len(tasks):
            print("❌ 时长和任务数量不一致")
            return
        self.blocks = []
        self.start_time = start
        self.block_size = 0
        current = start
        for i, (dur, task) in enumerate(zip(durations, tasks)):
            try:
                block_end = current + timedelta(minutes=dur)
            except OverflowError:
                print(f"❌ 块 #{i} 的时长 ({dur} 分钟) 导致日期溢出，请检查尺度映射或减少事件数量")
                self.blocks = []
                return
            block = TimeBlock(i, current, block_end, dur)
            block.task = task
            block.task_status[task] = False
            block.status = "idle"
            self.blocks.append(block)
            current = block_end
        self.end_time = current
        self.is_locked = True
        self.next_start_time = None
        if self.pending_tasks and self.blocks:
            for pt in self.pending_tasks:
                self.blocks[0].pending_tasks.append(pt)
                self.blocks[0].task_status[pt] = False
            self.pending_tasks = []
        self._save_state()
        print(f"✅ 已生成 {len(self.blocks)} 个时间块（各块时长不同）")
        print(f"   📅 时间范围: {start.strftime('%Y-%m-%d %H:%M')} ~ {self.end_time.strftime('%Y-%m-%d %H:%M')}")
        for i, b in enumerate(self.blocks):
            print(f"     块 #{i}: 主任务: {b.task} ({b.block_size}分钟) | 码: {b.code}")
        write_log("生成时间块", f"共 {len(self.blocks)} 块，开始时间: {start.strftime('%Y-%m-%d %H:%M')}")

    # ---------- 块操作 ----------
    def get_block_at(self, dt: datetime) -> Optional[TimeBlock]:
        if not self.blocks:
            return None
        if dt.tzinfo is not None:
            dt = dt.replace(tzinfo=None)
        if dt < self.blocks[0].start or dt > self.blocks[-1].end:
            return None
        for block in self.blocks:
            if block.start <= dt < block.end:
                return block
        return None

    def get_current_block(self) -> Optional[TimeBlock]:
        now = datetime.now().replace(tzinfo=None)
        return self.get_block_at(now)

    def get_prev_block(self, block: TimeBlock) -> Optional[TimeBlock]:
        if block.index > 0:
            return self.blocks[block.index - 1]
        return None

    def get_next_block(self, block: TimeBlock) -> Optional[TimeBlock]:
        if block.index < len(self.blocks) - 1:
            return self.blocks[block.index + 1]
        return None

    def get_block_group(self, block: TimeBlock) -> Dict:
        if len(self.blocks) == 0:
            return {"group_index": 0, "start": block.start, "end": block.end, "unit": "无", "blocks_in_group": []}
        if self.blocks[0].block_size < 1440:
            group_start = block.start.replace(minute=0, second=0, microsecond=0)
            group_end = group_start + timedelta(hours=1)
            group_index = int((block.start - self.blocks[0].start).total_seconds() / 3600)
            unit = "小时"
        else:
            group_start = block.start.replace(hour=0, minute=0, second=0, microsecond=0)
            group_end = group_start + timedelta(days=1)
            group_index = int((block.start - self.blocks[0].start).total_seconds() / 86400)
            unit = "天"
        return {
            "group_index": group_index,
            "start": group_start,
            "end": group_end,
            "unit": unit,
            "blocks_in_group": [b for b in self.blocks if group_start <= b.start < group_end]
        }

    # ---------- 全局运行块管理 ----------
    def get_running_block(self) -> Optional[TimeBlock]:
        for b in self.blocks:
            if b.status == "executing" and not b.is_paused:
                return b
        return None

    def has_running_block(self) -> bool:
        return self.get_running_block() is not None

    def start_block(self, index: int) -> bool:
        if index < 0 or index >= len(self.blocks):
            print("❌ 无效索引")
            return False
        block = self.blocks[index]
        if block.archived:
            print("❌ 该块已归档，无法启动")
            return False
        running = self.get_running_block()
        if running and running.index != index:
            print(f"⚠️ 当前有块 #{running.index} 正在运行，自动暂停")
            self.pause_block(running.index)
        block.status = "executing"
        block.is_paused = False
        self._save_state()
        print(f"✅ 块 #{index} ({block.code}) 已启动")
        write_log("启动块", f"块#{index} 码: {block.code}")
        return True

    def pause_block(self, index: int) -> bool:
        if 0 <= index < len(self.blocks):
            block = self.blocks[index]
            if block.status == "executing" and not block.is_paused:
                block.is_paused = True
                self._save_state()
                print(f"⏸️ 块 #{index} ({block.code}) 已暂停")
                write_log("暂停块", f"块#{index} 码: {block.code}")
                return True
            else:
                print(f"⚠️ 块 #{index} 未在执行或已暂停")
                return False
        print("❌ 无效索引")
        return False

    def resume_block(self, index: int) -> bool:
        if 0 <= index < len(self.blocks):
            block = self.blocks[index]
            if block.status == "executing" and block.is_paused:
                running = self.get_running_block()
                if running and running.index != index:
                    print(f"⚠️ 当前有块 #{running.index} 正在运行，自动暂停")
                    self.pause_block(running.index)
                block.is_paused = False
                self._save_state()
                print(f"▶️ 块 #{index} ({block.code}) 已恢复")
                write_log("恢复块", f"块#{index} 码: {block.code}")
                return True
            else:
                print(f"⚠️ 块 #{index} 未暂停或未执行")
                return False
        print("❌ 无效索引")
        return False

    def finish_block(self, index: int) -> bool:
        if 0 <= index < len(self.blocks):
            block = self.blocks[index]
            if block.status != "executing":
                print("⚠️ 当前块未处于执行状态")
                return False
            if block.is_paused:
                print("⚠️ 当前块处于暂停状态，请先恢复")
                return False
            visible_tasks = block.get_visible_tasks()
            if not visible_tasks:
                print("⚠️ 该块没有可见任务，无法结束")
                return False
            for t in visible_tasks:
                if not block.task_status.get(t, False):
                    print("⚠️ 还有未完成的可见任务，请先完成所有任务")
                    return False

            if block.hidden_tasks and not block.hidden_task_reported:
                print("📌 存在隐藏任务尚未报告，是否现在生成报告？(y/n/跳过)")
                choice = input("请输入 (y=报告, n=跳过, 直接结束): ").strip().lower()
                if choice == 'y':
                    report_lines = [f"隐藏任务报告 (块 #{index}):"]
                    for ht in block.hidden_tasks:
                        report_lines.append(f"  - {ht}")
                    report = "\n".join(report_lines)
                    print("\n📋 隐藏任务报告:")
                    print(report)
                    block.hidden_task_reported = True
                    block.report = (block.report or "") + "\n" + report
                    self._save_state()
                    print("✅ 隐藏任务已报告")
                elif choice == 'n':
                    print("ℹ️ 跳过隐藏任务报告，直接结束")
                else:
                    print("ℹ️ 跳过隐藏任务报告，直接结束")

            block.completed = True
            block.status = "idle"
            block.is_paused = False
            self._save_state()

            note = input("请输入归档备注（可选，直接回车跳过）: ").strip()
            if note:
                block.note = note

            self._archive_block(index)

            print("\n📋 块已结束并归档。")
            choice = input("是否开始下一块？(y/n): ").strip().lower()
            if choice == 'y':
                if index < len(self.blocks) - 1:
                    next_block = self.blocks[index + 1]
                    if block.next_task:
                        next_block.pending_tasks.append(block.next_task)
                        next_block.task_status[block.next_task] = False
                    print(f"✅ 开始下一块 (#{next_block.index})")
                else:
                    if self.next_start_time:
                        print(f"ℹ️ 所有块已完成，下一次开始时间设定为 {self.next_start_time.strftime('%Y-%m-%d %H:%M')}")
                    else:
                        print("ℹ️ 所有块已完成，没有更多块。")
            else:
                print("ℹ️ 暂不开始下一块。")
            self._save_state()
            return True
        print("❌ 无效索引")
        return False

    def force_finish_block(self, index: int, password: str) -> bool:
        if password != FORCE_PASSWORD:
            print("❌ 密码错误")
            return False
        block = self.blocks[index]
        uncompleted = [t for t in block.get_all_tasks() if not block.task_status.get(t, False)]
        regular = block.regular_tasks[:]
        next_block = self.get_next_block(block) if block.index < len(self.blocks) - 1 else None
        if next_block:
            for t in uncompleted:
                next_block.pending_tasks.append(t)
                next_block.task_status[t] = False
            for rt in regular:
                next_block.pending_tasks.append(f"[建议] {rt}")
                next_block.task_status[f"[建议] {rt}"] = False
            print(f"🔄 已将 {len(uncompleted)} 个未完成任务和 {len(regular)} 条建议转移到下一块")
        else:
            self.pending_tasks.extend(uncompleted)
            self.pending_tasks.extend([f"[建议] {rt}" for rt in regular])
            print(f"📋 已将 {len(uncompleted)} 个未完成任务和 {len(regular)} 条建议存入全局待办")
        self._archive_block(index)
        print(f"✅ 块 #{index} 已强行结束并归档")
        write_log("强制结束块", f"块#{index} 码: {block.code}")
        return True

    # ---------- 任务管理 ----------
    def add_hidden_task(self, block_idx: int, task: str):
        if 0 <= block_idx < len(self.blocks):
            block = self.blocks[block_idx]
            if task not in block.hidden_tasks:
                block.hidden_tasks.append(task)
                self._save_state()
                print(f"✅ 块 #{block_idx} ({block.code}) 添加隐藏任务: {task}")
                write_log("添加隐藏任务", f"块#{block_idx} 任务: {task}")
            else:
                print("⚠️ 该任务已存在")
        else:
            print("❌ 无效索引")

    def add_pending_task(self, block_idx: int, task: str):
        if 0 <= block_idx < len(self.blocks):
            block = self.blocks[block_idx]
            if task not in block.pending_tasks:
                block.pending_tasks.append(task)
                block.task_status[task] = False
                self._save_state()
                print(f"✅ 块 #{block_idx} ({block.code}) 添加待选任务: {task}")
                write_log("添加待选任务", f"块#{block_idx} 任务: {task}")
            else:
                print("⚠️ 该任务已存在")
        else:
            print("❌ 无效索引")

    def mark_task_completed(self, block_idx: int, task: str):
        if 0 <= block_idx < len(self.blocks):
            block = self.blocks[block_idx]
            if task not in block.get_visible_tasks():
                print(f"❌ 任务 '{task}' 不存在或为隐藏任务，请使用隐藏任务报告功能")
                return
            block.task_status[task] = True
            if block.last_selected_task == task:
                block.last_selected_task = None
            self._save_state()
            print(f"✅ 块 #{block_idx} 任务 '{task}' 标记为完成")
            write_log("任务完成", f"块#{block_idx} 任务: {task}")
        else:
            print("❌ 无效索引")

    def reset_block_tasks(self, block_idx: int):
        if 0 <= block_idx < len(self.blocks):
            block = self.blocks[block_idx]
            for t in block.get_visible_tasks():
                block.task_status[t] = False
            block.completed = False
            block.last_selected_task = None
            self._save_state()
            print(f"✅ 块 #{block_idx} ({block.code}) 所有可见任务已重置")
            write_log("重置块任务", f"块#{block_idx} 码: {block.code}")
        else:
            print("❌ 无效索引")

    def random_select_task(self, block_idx: int) -> Optional[str]:
        if 0 <= block_idx < len(self.blocks):
            block = self.blocks[block_idx]
            pending = block.pending_tasks
            uncompleted_pending = [t for t in pending if not block.task_status.get(t, False)]
            if not uncompleted_pending:
                print("🎉 所有待选任务已完成！")
                block.last_selected_task = None
                self._save_state()
                return None
            selected = random.choice(uncompleted_pending)
            block.last_selected_task = selected
            self._save_state()
            print(f"🎲 随机选中任务: {selected}")
            return selected
        print("❌ 无效索引")
        return None

    # ---------- 块流程控制 ----------
    def extend_block_time(self, block_idx: int, extra_minutes: int):
        if 0 <= block_idx < len(self.blocks):
            block = self.blocks[block_idx]
            block.end += timedelta(minutes=extra_minutes)
            block.block_size += extra_minutes
            for i in range(block_idx + 1, len(self.blocks)):
                self.blocks[i].start += timedelta(minutes=extra_minutes)
                self.blocks[i].end += timedelta(minutes=extra_minutes)
            self.end_time = self.blocks[-1].end
            self._save_state()
            print(f"✅ 块 #{block_idx} ({block.code}) 时间延长 {extra_minutes} 分钟")
        else:
            print("❌ 无效索引")

    def report_and_ask_next(self, block_idx: int):
        self.finish_block(block_idx)

    def _archive_block(self, block_idx: int):
        block = self.blocks[block_idx]
        if block.archived:
            print(f"⚠️ 块 #{block_idx} 已归档")
            return
        if not block.note:
            note = input("请输入归档备注（可选）: ").strip()
            if note:
                block.note = note

        archive_data = {
            "index": block.index,
            "code": block.code,
            "start": block.start.isoformat(),
            "end": block.end.isoformat(),
            "task": block.task,
            "hidden_tasks": block.hidden_tasks,
            "pending_tasks": block.pending_tasks,
            "regular_tasks": block.regular_tasks,
            "task_status": block.task_status,
            "report": block.report,
            "note": block.note,
            "mode": block.mode,
            "last_selected_task": block.last_selected_task,
            "archived_at": datetime.now().isoformat()
        }

        if not os.path.exists(ARCHIVE_DIR):
            os.makedirs(ARCHIVE_DIR)

        archive_file = os.path.join(ARCHIVE_DIR, f"archive_{block.code}.json")
        with open(archive_file, "w", encoding="utf-8") as f:
            json.dump(archive_data, f, ensure_ascii=False, indent=2)

        block.archived = True
        block.task = ""
        block.hidden_tasks = []
        block.pending_tasks = []
        block.regular_tasks = []
        block.task_status = {}
        block.status = "idle"
        block.is_paused = False
        block.completed = False
        block.report = ""
        block.last_selected_task = None
        self._save_state()
        print(f"✅ 块 #{block_idx} ({block.code}) 已归档，备注: {block.note if block.note else '无'}")
        write_log("归档块", f"块#{block_idx} 码: {block.code} 备注: {block.note or '无'}")

    # ---------- 状态、安排、待选 ----------
    def mark_block_status(self, index: int, status: str, completed: bool = None):
        if 0 <= index < len(self.blocks):
            if status not in ("idle", "executing", "scheduled", "paused"):
                print("❌ 状态必须是 idle / executing / scheduled / paused")
                return
            block = self.blocks[index]
            block.status = status
            if status == "paused":
                block.is_paused = True
            elif status == "executing":
                block.is_paused = False
            if completed is not None:
                block.completed = completed
            self._save_state()
            print(f"✅ 块 #{index} ({block.code}) 状态已标记为 {status}" + (f"，完成状态={completed}" if completed is not None else ""))
        else:
            print("❌ 无效索引")

    def set_block_mode(self, index: int, mode: str):
        if 0 <= index < len(self.blocks):
            self.blocks[index].mode = mode
            self._save_state()
            print(f"✅ 块 #{index} ({self.blocks[index].code}) 模式已设为: {mode}")
        else:
            print("❌ 无效索引")

    def set_next_start_time(self, dt_str: str):
        try:
            if " " in dt_str:
                dt = datetime.strptime(dt_str, "%Y-%m-%d %H:%M")
            else:
                today = datetime.now().date()
                dt = datetime.combine(today, datetime.strptime(dt_str, "%H:%M").time())
            self.next_start_time = dt
            self._save_state()
            print(f"✅ 下一次开始时间设定为 {dt.strftime('%Y-%m-%d %H:%M')}")
        except Exception as e:
            print(f"❌ 时间格式错误: {e}")

    # ---------- 核心修改：f. 将当前块事件设为下一块执行项 ----------
    def transfer_tasks_to_next(self):
        """将当前块中选中的事件转移到下一块，并自动启动下一块"""
        if not self.blocks:
            print("⚠️ 请先生成时间块")
            return

        # 1. 确定当前块
        current = self.get_current_block()
        if not current:
            try:
                idx = int(input("当前时间不在块范围内，请输入块索引: ").strip())
                if idx < 0 or idx >= len(self.blocks):
                    print("❌ 无效索引")
                    return
                current = self.blocks[idx]
            except:
                print("❌ 无效输入")
                return

        # 2. 获取当前块所有可见任务
        tasks = current.get_visible_tasks()
        if not tasks:
            print("⚠️ 当前块没有可见任务")
            return

        print(f"\n📋 当前块 #{current.index} ({current.code}) 的任务：")
        for i, t in enumerate(tasks):
            status = "✅ 已完成" if current.task_status.get(t, False) else "⬜ 未完成"
            print(f"   {i+1}. {t} [{status}]")

        print("\n选择要设为下一块执行的事件（多选，支持逗号或范围，如 1,3,5 或 1-3）")
        inp = input("请输入: ").strip()
        if not inp:
            print("❌ 未选择")
            return

        # 解析索引
        indices = []
        parts = inp.split(',')
        for p in parts:
            p = p.strip()
            if '-' in p:
                try:
                    start, end = p.split('-')
                    start = int(start.strip())
                    end = int(end.strip())
                    if start <= end:
                        indices.extend(range(start, end+1))
                    else:
                        print(f"❌ 无效范围: {p}")
                        return
                except:
                    print(f"❌ 无法解析范围: {p}")
                    return
            else:
                try:
                    indices.append(int(p))
                except:
                    print(f"❌ 无效数字: {p}")
                    return

        if not indices:
            print("❌ 没有有效选择")
            return

        indices = sorted(set(indices))
        selected_tasks = []
        for idx in indices:
            if 1 <= idx <= len(tasks):
                selected_tasks.append(tasks[idx-1])
            else:
                print(f"⚠️ 序号 {idx} 超出范围，跳过")

        if not selected_tasks:
            print("❌ 没有选中任何任务")
            return

        # 3. 确定目标（下一块或待办）
        if current.index < len(self.blocks) - 1:
            target = self.blocks[current.index + 1]

            # 从当前块移除选中的任务
            for t in selected_tasks:
                if t in current.pending_tasks:
                    current.pending_tasks.remove(t)
                if t in current.task_status:
                    del current.task_status[t]
                if t == current.task:
                    current.task = ""

            # 添加到目标块（如果目标块主任务为空，则第一个选中的设为主任务）
            first = True
            for t in selected_tasks:
                if first and not target.task:
                    target.task = t
                    target.task_status[t] = False
                    first = False
                else:
                    target.pending_tasks.append(t)
                    target.task_status[t] = False

            # 启动目标块（自动暂停其他运行中的块）
            self.start_block(target.index)
            print(f"✅ 已将 {len(selected_tasks)} 个事件转移到下一块 #{target.index}，并已启动")
        else:
            # 最后一块，存入全局待办
            for t in selected_tasks:
                self.pending_tasks.append(t)
            # 从当前块移除
            for t in selected_tasks:
                if t in current.pending_tasks:
                    current.pending_tasks.remove(t)
                if t in current.task_status:
                    del current.task_status[t]
                if t == current.task:
                    current.task = ""
            print(f"📋 已将 {len(selected_tasks)} 个事件存入全局待办列表（供下次生成块使用）")

        self._save_state()

    # ---------- 查询、显示、重置、保存 ----------
    def query(self, dt: datetime = None):
        if dt is None:
            dt = datetime.now().replace(tzinfo=None)
        if not self.blocks:
            print("⚠️ 尚未生成时间块，请先设定")
            return
        current = self.get_block_at(dt)
        if not current:
            print(f"⏰ {dt.strftime('%Y-%m-%d %H:%M')} 不在时间范围内")
            return
        prev = self.get_prev_block(current)
        next_block = self.get_next_block(current)
        group = self.get_block_group(current)
        unit = current.get_display_unit()
        print("\n" + "=" * 60)
        print(f"  📍 当前时间: {dt.strftime('%Y-%m-%d %H:%M')}")
        print("=" * 60)
        print(f"\n🔹 当前块 #{current.index} ({current.code})")
        print(f"   时间范围: {current.get_display_time()}  ({unit})")
        print(f"   大块: 第 {group['group_index']+1} {group['unit']}")
        print(f"   状态: {current.status}" + (" (暂停)" if current.is_paused else ""))
        print(f"   完成: {'是' if current.completed else '否'}")
        print(f"   模式: {current.mode or '未设置'}")
        print(f"   主任务: {current.task or '(无)'}")
        print(f"   隐藏任务: {len(current.hidden_tasks)} 项" + (" (已报告)" if current.hidden_task_reported else " (待报告)"))
        print(f"   待选任务: {', '.join(current.pending_tasks) if current.pending_tasks else '无'}")
        print(f"   寻常任务: {', '.join(current.regular_tasks) if current.regular_tasks else '无'}")
        if current.task_status:
            visible_tasks = current.get_visible_tasks()
            if visible_tasks:
                print("   任务完成状态:")
                for t in visible_tasks:
                    done = current.task_status.get(t, False)
                    print(f"      - {t}: {'✅ 已完成' if done else '⬜ 未完成'}")
        if current.last_selected_task:
            print(f"   📌 当前建议: {current.last_selected_task}")
        if current.source_block_index is not None:
            print(f"   来源: 块 #{current.source_block_index}")
        if current.note:
            print(f"   备注: {current.note}")
        if current.archived:
            print("   ⚠️ 已归档")
        if prev:
            print(f"\n⬆️ 上一块 #{prev.index} ({prev.code})")
            print(f"   状态: {prev.status}")
            print(f"   完成: {'是' if prev.completed else '否'}")
            print(f"   主任务: {prev.task or '(无)'}")
            if prev.next_task:
                print(f"   排出任务: {prev.next_task}")
        if next_block:
            print(f"\n⬇️ 下一块 #{next_block.index} ({next_block.code})")
            print(f"   状态: {next_block.status}")
            print(f"   完成: {'是' if next_block.completed else '否'}")
            print(f"   主任务: {next_block.task or '(未安排)'}")
        print(f"\n📊 大块信息: 第 {group['group_index']+1} {group['unit']}")
        print(f"   包含块: {', '.join([f'#{b.index}' for b in group['blocks_in_group']])}")
        if group['blocks_in_group']:
            print(f"   当前块在大块中的位置: 第 {current.index - group['blocks_in_group'][0].index + 1} / {len(group['blocks_in_group'])} 块")
        print("\n" + "=" * 60)

    def display_all_blocks(self):
        if not self.blocks:
            print("⚠️ 尚未生成时间块")
            return
        print("\n" + "=" * 60)
        print("  📋 全部时间块")
        print("=" * 60)
        for block in self.blocks:
            group = self.get_block_group(block)
            unit = block.get_display_unit()
            archived_mark = " [已归档]" if block.archived else ""
            complete_mark = " ✅" if block.completed else " ❌"
            pause_mark = " ⏸️" if block.is_paused else ""
            hidden_mark = f" (隐藏{len(block.hidden_tasks)}项)"
            print(f"\n🔹 #{block.index} ({block.code}) | {block.get_display_time()}  ({unit}){archived_mark}{complete_mark}{pause_mark}{hidden_mark}")
            print(f"   🏷️ 大块: 第 {group['group_index']+1} {group['unit']}")
            print(f"   📌 状态: {block.status}")
            print(f"   🎯 模式: {block.mode or '未设置'}")
            print(f"   📝 主任务: {block.task or '(无)'}")
            print(f"   📝 待选任务: {', '.join(block.pending_tasks) if block.pending_tasks else '无'}")
            print(f"   📝 寻常任务: {', '.join(block.regular_tasks) if block.regular_tasks else '无'}")
            if block.next_task:
                print(f"   📤 排出: {block.next_task}")
            if block.source_block_index is not None:
                print(f"   📥 来源: 块 #{block.source_block_index}")
            if block.note:
                print(f"   📝 备注: {block.note}")

    def reset(self):
        if not self.blocks:
            print("⚠️ 没有块可重置")
            return
        for block in self.blocks:
            block.task = ""
            block.hidden_tasks = []
            block.pending_tasks = []
            block.regular_tasks = []
            block.task_status = {}
            block.next_task = ""
            block.source_block_index = None
            block.status = "idle"
            block.is_paused = False
            block.completed = False
            block.mode = ""
            block.hidden_task_reported = False
            block.note = ""
            block.archived = False
            block.report = ""
            block.last_selected_task = None
        self.pending_tasks = []
        self._save_state()
        print("✅ 已重置所有块状态及待办列表")
        write_log("重置全部", "所有块状态和待办列表已清空")

    def view_archives(self):
        if not os.path.exists(ARCHIVE_DIR):
            print("ℹ️ 没有归档文件")
            return
        files = [f for f in os.listdir(ARCHIVE_DIR) if f.endswith(".json")]
        if not files:
            print("ℹ️ 没有归档文件")
            return
        print("\n📂 归档文件列表:")
        for f in sorted(files):
            filepath = os.path.join(ARCHIVE_DIR, f)
            with open(filepath, "r", encoding="utf-8") as fp:
                data = json.load(fp)
            print(f"   {f}  (块 #{data.get('index')}, 模式: {data.get('mode','无')}, 备注: {data.get('note','无')})")

    def _save_state(self):
        state = {
            "block_size": self.block_size,
            "start_time": self.start_time.isoformat() if self.start_time else None,
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "is_locked": self.is_locked,
            "next_start_time": self.next_start_time.isoformat() if self.next_start_time else None,
            "pending_tasks": self.pending_tasks,
            "blocks": [b.to_dict() for b in self.blocks]
        }
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=2)

    def load_state(self):
        if not os.path.exists(DATA_FILE):
            return False
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                state = json.load(f)
            self.block_size = state.get("block_size", 0)
            self.start_time = None
            self.end_time = None
            if state.get("start_time"):
                self.start_time = datetime.fromisoformat(state["start_time"]).replace(tzinfo=None)
            if state.get("end_time"):
                self.end_time = datetime.fromisoformat(state["end_time"]).replace(tzinfo=None)
            self.is_locked = state.get("is_locked", False)
            if state.get("next_start_time"):
                self.next_start_time = datetime.fromisoformat(state["next_start_time"]).replace(tzinfo=None)
            else:
                self.next_start_time = None
            self.pending_tasks = state.get("pending_tasks", [])
            self.blocks = [TimeBlock.from_dict(b) for b in state.get("blocks", [])]
            return True
        except Exception as e:
            print(f"⚠️ 加载状态失败: {e}")
            return False


def load_events_from_file(filepath: str) -> List[Dict]:
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception as e:
        print(f"❌ 读取文件失败: {e}")
        return []
    if "blocks" in data:
        events = []
        for b in data["blocks"]:
            if "scale" not in b:
                task = b.get("task", "")
                if task.startswith("[") and "]" in task:
                    scale_part = task[1:task.index("]")]
                    b["scale"] = scale_part
                else:
                    b["scale"] = "天"
            events.append(b)
        return events
    if "events" in data:
        events = []
        for ev in data["events"]:
            if "scale" not in ev:
                ev["scale"] = ev.get("scale", "天")
            if "task" not in ev:
                ev["task"] = ev.get("description") or ev.get("name") or "未命名事件"
            events.append(ev)
        return events
    if isinstance(data, list):
        return data
    print("⚠️ 文件格式不支持，请提供包含 'blocks' 或 'events' 的 JSON")
    return []


def main():
    manager = TimeBlockManager()
    if manager.load_state():
        print("✅ 已加载状态文件")
    else:
        print("⚠️ 未找到或无法加载状态文件，将使用默认空状态")

    print("\n" + "=" * 60)
    print("  ⏰ 时间块 · 递推执行系统（增强版）")
    print("=" * 60)
    print("  核心规则：所有可见任务完成 → 处理隐藏任务 → 归档")
    print("=" * 60)

    while True:
        print("\n【主菜单】")
        if manager.blocks:
            print(f"  当前块数: {len(manager.blocks)}")
            if manager.next_start_time:
                print(f"  下一次开始时间: {manager.next_start_time.strftime('%Y-%m-%d %H:%M')}")
            if manager.pending_tasks:
                print(f"  待办任务数: {len(manager.pending_tasks)}")
            running = manager.get_running_block()
            if running:
                print(f"  ▶️ 运行中块: #{running.index} ({running.code})")
        else:
            print("  当前块数: 未设定")

        print("  1. 设定时间块（导入事件、添加任务、标记完成等）")
        print("  2. 查询当前时间块")
        print("  3. 查询指定时间")
        print("  4. 执行/管理当前块（任务操作）")
        print("  5. 查看全部块")
        print("  6. 重置所有任务")
        print("  7. 保存状态")
        print("  8. 查看归档文件")
        print("  0. 退出")

        choice = input("\n请选择: ").strip()

        if choice == "0":
            manager._save_state()
            write_log("程序退出", "用户正常退出")
            print("\n再见！")
            break

        elif choice == "1":
            while True:
                print("\n【设定时间块 - 子菜单】")
                print("  a. 导入事件数据文件生成块（自动确定时长）")
                print("  b. 添加隐藏任务到指定块")
                print("  c. 添加待选任务到指定块")
                print("  d. 块内执行管理器（查看任务、随机选任务、标记完成、暂停/恢复）")
                print("  e. 设定下一次开始时间")
                print("  f. 将当前块事件设为下一块执行项（转移并启动下一块）")
                print("  g. 切换安排状态（设为安排/取消安排）")
                print("  h. 延长当前块时间（超时未完成时）")
                print("  i. 重置指定块的任务状态")
                print("  j. 设置块模式（自定义标签）")
                print("  k. 查看当前安排块")
                print("  m. 管理块的寻常任务（为下个块建议事件）")
                print("  l. 返回主菜单")
                sub = input("请选择: ").strip().lower()

                if sub == "l":
                    break

                elif sub == "a":
                    filepath = input("请输入事件数据文件路径（如 time_block_state.json）：").strip()
                    if not os.path.exists(filepath):
                        print("❌ 文件不存在，请检查路径是否正确（需在运行目录下或输入完整路径）")
                        continue
                    events = load_events_from_file(filepath)
                    if not events:
                        continue

                    print("\n📋 加载到的事件列表：")
                    for i, ev in enumerate(events):
                        scale = ev.get("scale", "未知")
                        task = ev.get("task") or ev.get("name") or ev.get("description") or "未命名"
                        print(f"   {i+1}. [{scale}] {task}")

                    print("\n请输入要作为块的事件序号（多选，支持逗号或范围，如 1,3,5 或 1-3）")
                    inp = input("请输入: ").strip()
                    if not inp:
                        print("❌ 未选择")
                        continue

                    indices = []
                    parts = inp.split(',')
                    for p in parts:
                        p = p.strip()
                        if '-' in p:
                            try:
                                start, end = p.split('-')
                                start = int(start.strip())
                                end = int(end.strip())
                                if start <= end:
                                    indices.extend(range(start, end+1))
                                else:
                                    print(f"❌ 无效范围: {p}")
                                    continue
                            except:
                                print(f"❌ 无法解析范围: {p}")
                                continue
                        else:
                            try:
                                indices.append(int(p))
                            except:
                                print(f"❌ 无效数字: {p}")
                                continue

                    if not indices:
                        print("❌ 没有有效选择")
                        continue

                    indices = sorted(set(indices))
                    selected_events = []
                    for idx in indices:
                        if 1 <= idx <= len(events):
                            selected_events.append(events[idx-1])
                        else:
                            print(f"⚠️ 序号 {idx} 超出范围，跳过")

                    if not selected_events:
                        print("❌ 没有选中任何事件")
                        continue

                    print(f"✅ 已选中 {len(selected_events)} 个事件")

                    print("\n请选择生成方式：")
                    print("  1. 将所有选中事件合并为一个块（每个事件作为待选任务）")
                    print("  2. 每个事件独立成为一个块（原有方式）")
                    mode = input("请选择 (1/2): ").strip()
                    if mode not in ('1', '2'):
                        print("❌ 无效选择，默认使用方式 2")
                        mode = '2'

                    while True:
                        start_str = input("开始时间（如 08:00 或 2026-08-10 08:00）：").strip()
                        if not start_str:
                            print("❌ 开始时间不能为空，请重新输入")
                            continue
                        try:
                            if " " in start_str:
                                start = datetime.strptime(start_str, "%Y-%m-%d %H:%M")
                            else:
                                today = datetime.now().date()
                                start = datetime.combine(today, datetime.strptime(start_str, "%H:%M").time())
                            break
                        except Exception as e:
                            print(f"❌ 时间解析失败，请使用格式如 08:00 或 2026-08-10 08:00")
                            continue

                    if mode == '2':
                        manager.generate_blocks_from_events(selected_events, start)
                    else:
                        combined_task = "合并事件块（包含 {} 个事件）".format(len(selected_events))
                        manager.blocks = []
                        manager.start_time = start
                        manager.block_size = 0
                        max_minutes = 0
                        for ev in selected_events:
                            scale = ev.get("scale", "天")
                            minutes = SCALE_TO_MINUTES.get(scale, 1440)
                            if minutes > max_minutes:
                                max_minutes = minutes
                        block_end = start + timedelta(minutes=max_minutes)
                        block = TimeBlock(0, start, block_end, max_minutes)
                        block.task = combined_task
                        pending_tasks = []
                        for ev in selected_events:
                            task_name = ev.get("task") or ev.get("name") or ev.get("description") or "未命名"
                            pending_tasks.append(task_name)
                        block.pending_tasks = pending_tasks
                        for t in pending_tasks:
                            block.task_status[t] = False
                        block.status = "idle"
                        manager.blocks.append(block)
                        manager.end_time = block_end
                        manager.is_locked = True
                        manager.next_start_time = None
                        manager._save_state()
                        print(f"✅ 已生成 1 个时间块，包含 {len(selected_events)} 个事件作为待选任务")
                        print(f"   📅 时间范围: {start.strftime('%Y-%m-%d %H:%M')} ~ {block_end.strftime('%Y-%m-%d %H:%M')}")
                        print(f"     块 #0: 主任务: {combined_task} ({max_minutes}分钟)")

                elif sub == "b":
                    if not manager.blocks:
                        print("⚠️ 请先生成时间块")
                        continue
                    try:
                        idx = int(input("输入块索引: ").strip())
                        task = input("输入隐藏任务内容: ").strip()
                        if not task:
                            print("❌ 任务不能为空")
                            continue
                        manager.add_hidden_task(idx, task)
                    except Exception as e:
                        print(f"❌ 输入无效: {e}")

                elif sub == "c":
                    if not manager.blocks:
                        print("⚠️ 请先生成时间块")
                        continue
                    try:
                        idx = int(input("输入块索引: ").strip())
                        task = input("输入待选任务内容: ").strip()
                        if not task:
                            print("❌ 任务不能为空")
                            continue
                        manager.add_pending_task(idx, task)
                    except Exception as e:
                        print(f"❌ 输入无效: {e}")

                elif sub == "d":
                    if not manager.blocks:
                        print("⚠️ 请先生成时间块")
                        continue
                    try:
                        idx = int(input("输入块索引: ").strip())
                        if idx < 0 or idx >= len(manager.blocks):
                            print("❌ 无效索引")
                            continue
                        block = manager.blocks[idx]
                        if block.archived:
                            print("⚠️ 该块已归档，无法操作")
                            continue

                        while True:
                            visible_tasks = block.get_visible_tasks()
                            print(f"\n📋 块 #{idx} ({block.code}) 的任务列表：")
                            print(f"   模式: {block.mode or '未设置'}")
                            print(f"   状态: {block.status}" + (" (暂停)" if block.is_paused else ""))
                            print(f"   完成: {'是' if block.completed else '否'}")
                            if visible_tasks:
                                print("   【主任务/待选任务】")
                                for i, t in enumerate(visible_tasks):
                                    status = "✅ 已完成" if block.task_status.get(t, False) else "⬜ 未完成"
                                    mark = ""
                                    if block.last_selected_task and t == block.last_selected_task:
                                        mark = " [👉 当前建议]"
                                    print(f"   {i+1}. {t} [{status}]{mark}")
                            else:
                                print("   【主任务/待选任务】无")
                            if block.regular_tasks:
                                print(f"   📝 寻常任务: {len(block.regular_tasks)} 条")
                                for i, rt in enumerate(block.regular_tasks, 1):
                                    print(f"   R{i}. {rt}")

                            print("\n【执行操作】")
                            print("  1. 标记任务完成")
                            print("  2. 标记任务未完成（重置）")
                            print("  3. 随机选一件未完成任务（仅待选任务）")
                            print("  4. 启动此块（设为执行中）")
                            print("  5. 暂停此块")
                            print("  6. 恢复此块")
                            print("  7. 结束此块（全部完成时）")
                            print("  8. 返回上级菜单")
                            act = input("请选择: ").strip()

                            if act == '1':
                                if not visible_tasks:
                                    print("⚠️ 没有可见任务可标记")
                                    continue
                                print("可标记的任务：")
                                for i, t in enumerate(visible_tasks):
                                    status = "✅ 已完成" if block.task_status.get(t, False) else "⬜ 未完成"
                                    print(f"   {i+1}. {t} [{status}]")
                                try:
                                    task_idx = int(input("输入任务序号: ").strip()) - 1
                                    if 0 <= task_idx < len(visible_tasks):
                                        manager.mark_task_completed(idx, visible_tasks[task_idx])
                                    else:
                                        print("❌ 无效序号")
                                except:
                                    print("❌ 无效输入")
                            elif act == '2':
                                if not visible_tasks:
                                    print("⚠️ 没有可见任务可重置")
                                    continue
                                print("可重置的任务：")
                                for i, t in enumerate(visible_tasks):
                                    status = "✅ 已完成" if block.task_status.get(t, False) else "⬜ 未完成"
                                    print(f"   {i+1}. {t} [{status}]")
                                try:
                                    task_idx = int(input("输入任务序号: ").strip()) - 1
                                    if 0 <= task_idx < len(visible_tasks):
                                        block.task_status[visible_tasks[task_idx]] = False
                                        block.completed = False
                                        manager._save_state()
                                        print(f"✅ 任务 '{visible_tasks[task_idx]}' 已重置为未完成")
                                    else:
                                        print("❌ 无效序号")
                                except:
                                    print("❌ 无效输入")
                            elif act == '3':
                                manager.random_select_task(idx)
                            elif act == '4':
                                if block.archived:
                                    print("❌ 该块已归档，无法启动")
                                elif block.status == "executing" and not block.is_paused:
                                    print("ℹ️ 该块已在执行中")
                                else:
                                    running = manager.get_running_block()
                                    if running and running.index != idx:
                                        print(f"⚠️ 当前有块 #{running.index} 正在运行，自动暂停")
                                        manager.pause_block(running.index)
                                    block.status = "executing"
                                    block.is_paused = False
                                    manager._save_state()
                                    print(f"✅ 块 #{idx} ({block.code}) 已启动")
                            elif act == '5':
                                manager.pause_block(idx)
                            elif act == '6':
                                manager.resume_block(idx)
                            elif act == '7':
                                manager.finish_block(idx)
                            elif act == '8':
                                break
                            else:
                                print("❌ 无效选择")
                    except Exception as e:
                        print(f"❌ 输入无效: {e}")

                elif sub == "e":
                    time_str = input("输入下一次开始时间（如 08:00 或 2026-08-10 08:00）：").strip()
                    manager.set_next_start_time(time_str)

                elif sub == "f":
                    # 全新功能：将当前块事件设为下一块执行项
                    manager.transfer_tasks_to_next()

                elif sub == "g":
                    if not manager.blocks:
                        print("⚠️ 请先生成时间块")
                        continue
                    print("\n📋 当前所有块（含状态）：")
                    for b in manager.blocks:
                        print(f"   #{b.index} ({b.code}): {b.get_display_time()} | 主任务: {b.task or '(空)'} | 状态: {b.status}")
                    print("\n输入要切换安排状态的块索引，支持逗号分隔（如 0,2,5）或范围（如 0-3）")
                    inp = input("请输入: ").strip()
                    if not inp:
                        print("❌ 未输入")
                        continue
                    indices = []
                    parts = inp.split(',')
                    for p in parts:
                        p = p.strip()
                        if '-' in p:
                            try:
                                start, end = p.split('-')
                                start = int(start.strip())
                                end = int(end.strip())
                                if start <= end:
                                    indices.extend(range(start, end+1))
                                else:
                                    print(f"❌ 无效范围: {p}")
                                    continue
                            except:
                                print(f"❌ 无法解析范围: {p}")
                                continue
                        else:
                            try:
                                indices.append(int(p))
                            except:
                                print(f"❌ 无效数字: {p}")
                                continue
                    if not indices:
                        print("❌ 没有有效索引")
                        continue
                    indices = sorted(set(indices))
                    toggled = 0
                    for idx in indices:
                        if 0 <= idx < len(manager.blocks):
                            block = manager.blocks[idx]
                            if block.status == "scheduled":
                                block.status = "idle"
                                print(f"   #{idx}: 已取消安排")
                            else:
                                block.status = "scheduled"
                                print(f"   #{idx}: 已设为安排")
                            toggled += 1
                        else:
                            print(f"⚠️ 索引 {idx} 超出范围，跳过")
                    if toggled:
                        manager._save_state()
                        print(f"✅ 已切换 {toggled} 个块的安排状态")
                    else:
                        print("❌ 没有块被切换")

                elif sub == "h":
                    if not manager.blocks:
                        print("⚠️ 请先生成时间块")
                        continue
                    try:
                        idx = int(input("输入块索引: ").strip())
                        minutes = int(input("输入延长的分钟数: ").strip())
                        if minutes <= 0:
                            print("❌ 延长分钟数必须为正")
                            continue
                        manager.extend_block_time(idx, minutes)
                    except Exception as e:
                        print(f"❌ 输入无效: {e}")

                elif sub == "i":
                    if not manager.blocks:
                        print("⚠️ 请先生成时间块")
                        continue
                    try:
                        idx = int(input("输入块索引: ").strip())
                        manager.reset_block_tasks(idx)
                    except Exception as e:
                        print(f"❌ 输入无效: {e}")

                elif sub == "j":
                    if not manager.blocks:
                        print("⚠️ 请先生成时间块")
                        continue
                    try:
                        idx = int(input("输入块索引: ").strip())
                        mode = input("输入模式名称（如'专注''休闲''学习'等）: ").strip()
                        if not mode:
                            print("❌ 模式不能为空")
                            continue
                        manager.set_block_mode(idx, mode)
                    except Exception as e:
                        print(f"❌ 输入无效: {e}")

                elif sub == "k":
                    if not manager.blocks:
                        print("⚠️ 请先生成时间块")
                        continue
                    scheduled_blocks = [b for b in manager.blocks if b.status == "scheduled"]
                    if scheduled_blocks:
                        print("\n📋 当前被安排的块：")
                        for b in scheduled_blocks:
                            print(f"   #{b.index} ({b.code}): {b.get_display_time()} | 主任务: {b.task or '(空)'}")
                    else:
                        print("ℹ️ 当前没有安排块")

                elif sub == "m":
                    if not manager.blocks:
                        print("⚠️ 请先生成时间块")
                        continue
                    try:
                        idx = int(input("输入块索引: ").strip())
                        if idx < 0 or idx >= len(manager.blocks):
                            print("❌ 无效索引")
                            continue
                        block = manager.blocks[idx]
                        print(f"\n📋 块 #{idx} ({block.code}) 的寻常任务列表：")
                        if block.regular_tasks:
                            for i, t in enumerate(block.regular_tasks):
                                print(f"   {i+1}. {t}")
                        else:
                            print("   (无寻常任务)")
                        print("\n操作：")
                        print("  1. 添加寻常任务")
                        print("  2. 删除寻常任务")
                        print("  3. 返回")
                        act = input("请选择: ").strip()
                        if act == '1':
                            task = input("输入寻常任务（为下个块建议的事件）: ").strip()
                            if task:
                                block.regular_tasks.append(task)
                                manager._save_state()
                                print(f"✅ 已添加寻常任务: {task}")
                            else:
                                print("❌ 任务不能为空")
                        elif act == '2':
                            if not block.regular_tasks:
                                print("⚠️ 没有寻常任务可删除")
                            else:
                                for i, t in enumerate(block.regular_tasks):
                                    print(f"   {i+1}. {t}")
                                try:
                                    idx_del = int(input("输入要删除的序号: ").strip()) - 1
                                    if 0 <= idx_del < len(block.regular_tasks):
                                        removed = block.regular_tasks.pop(idx_del)
                                        manager._save_state()
                                        print(f"✅ 已删除寻常任务: {removed}")
                                    else:
                                        print("❌ 无效序号")
                                except:
                                    print("❌ 无效输入")
                        else:
                            print("ℹ️ 返回")
                    except Exception as e:
                        print(f"❌ 输入无效: {e}")

                else:
                    print("❌ 无效选择")
                input("\n按回车继续...")

        elif choice == "2":
            if not manager.blocks:
                print("⚠️ 请先生成时间块")
                continue
            manager.query()

        elif choice == "3":
            if not manager.blocks:
                print("⚠️ 请先生成时间块")
                continue
            try:
                time_str = input("输入时间（如 09:30 或 2026-08-10 09:30）：").strip()
                if " " in time_str:
                    dt = datetime.strptime(time_str, "%Y-%m-%d %H:%M")
                else:
                    today = datetime.now().date()
                    dt = datetime.combine(today, datetime.strptime(time_str, "%H:%M").time())
                manager.query(dt)
            except Exception as e:
                print(f"❌ 无效时间: {e}")

        elif choice == "4":
            if not manager.blocks:
                print("⚠️ 请先生成时间块")
                continue

            current = manager.get_current_block()
            if not current:
                print("⚠️ 当前时间不在块范围内")
                continue

            print(f"\n🔹 当前块 #{current.index} ({current.code})")
            print(f"   时间: {current.get_display_time()}")
            print(f"   主任务: {current.task or '(无)'}")
            print(f"   待选任务: {', '.join(current.pending_tasks) if current.pending_tasks else '无'}")
            print(f"   寻常任务: {', '.join(current.regular_tasks) if current.regular_tasks else '无'}")
            print(f"   完成状态: {'是' if current.completed else '否'}")
            print("\n【任务管理】")
            print("  1. 标记某个任务为完成")
            print("  2. 添加隐藏任务")
            print("  3. 添加待选任务")
            print("  4. 重置所有任务（未完成）")
            print("  5. 延长当前块时间")
            print("  6. 执行报备并询问下一块")
            print("  0. 返回")

            act = input("请选择操作: ").strip()
            if act == "1":
                tasks = current.get_visible_tasks()
                if not tasks:
                    print("❌ 当前块没有可见任务")
                    continue
                print("可用的任务:")
                for i, t in enumerate(tasks):
                    status = "已完成" if current.task_status.get(t, False) else "未完成"
                    print(f"  {i+1}. {t} [{status}]")
                try:
                    choice_idx = int(input("选择任务序号: ").strip()) - 1
                    if 0 <= choice_idx < len(tasks):
                        manager.mark_task_completed(current.index, tasks[choice_idx])
                    else:
                        print("❌ 无效序号")
                except:
                    print("❌ 无效输入")
            elif act == "2":
                task = input("输入隐藏任务内容: ").strip()
                if task:
                    manager.add_hidden_task(current.index, task)
                else:
                    print("❌ 任务不能为空")
            elif act == "3":
                task = input("输入待选任务内容: ").strip()
                if task:
                    manager.add_pending_task(current.index, task)
                else:
                    print("❌ 任务不能为空")
            elif act == "4":
                manager.reset_block_tasks(current.index)
            elif act == "5":
                minutes = int(input("输入延长的分钟数: ").strip())
                if minutes > 0:
                    manager.extend_block_time(current.index, minutes)
                else:
                    print("❌ 必须为正数")
            elif act == "6":
                manager.finish_block(current.index)
            else:
                print("ℹ️ 返回")

        elif choice == "5":
            manager.display_all_blocks()

        elif choice == "6":
            manager.reset()

        elif choice == "7":
            manager._save_state()
            print("✅ 状态已保存")

        elif choice == "8":
            manager.view_archives()

        else:
            print("❌ 无效选择")

        input("\n按回车继续...")


if __name__ == "__main__":
    main()
