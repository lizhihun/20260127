#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
文件任务勾选工具
功能：扫描指定文件夹下的 .py 文件，标记今日已完成的文件，跟踪工作进度。
支持切换目录、重置状态、查询已勾选文件。
数据文件：work_status.json
"""

import os
import json
from datetime import datetime
from pathlib import Path

DATA_FILE = "work_status.json"
DEFAULT_DIR = "."   # 默认扫描当前目录

def load_data():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}

def save_data(data):
    with open(DATA_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def get_today_str():
    return datetime.now().strftime("%Y-%m-%d")

def scan_py_files(directory):
    root = Path(directory).resolve()
    if not root.exists():
        print(f"⚠️ 目录 '{directory}' 不存在，将使用默认目录 '{DEFAULT_DIR}'")
        root = Path(DEFAULT_DIR).resolve()
    files = set()
    for p in root.rglob("*.py"):
        rel = str(p.relative_to(root))
        files.add(rel)
    return sorted(files)

def get_valid_directory(prompt):
    user_input = input(prompt).strip()
    if not user_input:
        return DEFAULT_DIR
    if os.path.isdir(user_input):
        return user_input
    else:
        print(f"⚠️ 目录 '{user_input}' 不存在，使用默认目录 '{DEFAULT_DIR}'")
        return DEFAULT_DIR

def main():
    data = load_data()
    today = get_today_str()
    
    print("=" * 60)
    print("📁 欢迎使用文件任务勾选工具")
    print("=" * 60)
    scan_dir = get_valid_directory(f"请输入要扫描的文件夹路径（直接回车使用默认目录 '{DEFAULT_DIR}'）：")
    print(f"扫描目录：{os.path.abspath(scan_dir)}")
    print("-" * 60)
    
    today_status = data.get(today, {})
    py_files = scan_py_files(scan_dir)
    if not py_files:
        print(f"⚠️ 目录 '{scan_dir}' 下没有找到 .py 文件。")
    else:
        print(f"找到 {len(py_files)} 个 .py 文件。")

    for f in py_files:
        if f not in today_status:
            today_status[f] = False

    while True:
        os.system('cls' if os.name == 'nt' else 'clear')
        print("=" * 60)
        print(f"📅 今日工作追踪：{today}")
        print(f"📂 扫描目录：{os.path.abspath(scan_dir)}")
        print("=" * 60)
        if not py_files:
            print("⚠️ 当前目录下没有 .py 文件，请使用 'dir' 命令切换目录。")
        else:
            print(f"共 {len(py_files)} 个 .py 文件，已完成：{sum(today_status.values())} 个")
            print("-" * 60)
            for idx, f in enumerate(py_files, 1):
                status = "✓" if today_status.get(f, False) else " "
                print(f"[{status}] {idx:3d}. {f}")
            print("-" * 60)
            completed = sum(today_status.values())
            total = len(py_files)
            percent = completed / total * 100 if total > 0 else 0
            print(f"进度：{completed}/{total} ({percent:.1f}%)")
        print("=" * 60)
        print("操作说明：")
        print("  输入序号或文件名（含扩展名）切换完成状态（再次输入则取消勾选）")
        print("  输入 'done' 查询今日已勾选的文件列表")
        print("  输入 'dir' 切换扫描目录")
        print("  输入 'reset' 重置今日所有状态为未完成（包括未完成项）")
        print("  输入 'q' 退出并保存")
        print("  直接回车刷新列表")
        print("-" * 60)
        
        cmd = input("请输入操作：").strip()
        if cmd.lower() == 'q':
            break
        elif cmd.lower() == 'reset':
            for f in py_files:
                today_status[f] = False
            print("今日状态已全部重置为未完成。")
            input("按 Enter 继续...")
            continue
        elif cmd.lower() == 'dir':
            new_dir = get_valid_directory("请输入新的扫描文件夹路径：")
            if new_dir != scan_dir:
                scan_dir = new_dir
                py_files = scan_py_files(scan_dir)
                new_status = {}
                for f in py_files:
                    new_status[f] = today_status.get(f, False)
                today_status = new_status
                print(f"已切换到目录：{os.path.abspath(scan_dir)}，找到 {len(py_files)} 个 .py 文件。")
            else:
                print("目录未变。")
            input("按 Enter 继续...")
            continue
        elif cmd.lower() == 'done':
            done_list = [f for f in py_files if today_status.get(f, False)]
            if not done_list:
                print("📭 今日尚未勾选任何文件。")
            else:
                print("📋 今日已勾选的文件列表：")
                for idx, f in enumerate(done_list, 1):
                    print(f"  {idx}. {f}")
                print(f"共 {len(done_list)} 个文件。")
            input("按 Enter 继续...")
            continue
        elif cmd == '':
            continue
        else:
            try:
                idx = int(cmd) - 1
                if 0 <= idx < len(py_files):
                    f = py_files[idx]
                    today_status[f] = not today_status.get(f, False)
                    status = "已勾选" if today_status[f] else "已取消勾选"
                    print(f"文件 '{f}' {status}")
                    input("按 Enter 继续...")
                    continue
                else:
                    print("序号超出范围。")
                    input("按 Enter 继续...")
                    continue
            except ValueError:
                if cmd in today_status:
                    today_status[cmd] = not today_status.get(cmd, False)
                    status = "已勾选" if today_status[cmd] else "已取消勾选"
                    print(f"文件 '{cmd}' {status}")
                    input("按 Enter 继续...")
                    continue
                else:
                    print("未找到该文件名。")
                    input("按 Enter 继续...")
                    continue

    data[today] = today_status
    save_data(data)
    print(f"状态已保存至 {DATA_FILE}")

if __name__ == "__main__":
    main()
