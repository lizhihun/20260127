#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据集记录程序
功能：记录数据集的元数据（名称、描述、标签、路径、状态等），支持增删改查。
数据文件：datasets.json
"""

import json
import os
from datetime import datetime

DATA_FILE = "datasets.json"

def load_data():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}

def save_data(data):
    with open(DATA_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def get_timestamp():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def add_dataset(data):
    print("\n--- 添加数据集 ---")
    name = input("数据集名称（必填）: ").strip()
    if not name:
        print("名称不能为空。")
        return
    if name in data:
        print(f"数据集 '{name}' 已存在，请使用更新功能。")
        return
    description = input("描述: ").strip()
    tags = input("标签（多个用英文逗号分隔）: ").strip()
    tags_list = [t.strip() for t in tags.split(',') if t.strip()]
    file_path = input("文件路径: ").strip()
    status = input("状态（如：原始、已处理、已验证等）: ").strip()
    notes = input("备注: ").strip()
    data[name] = {
        "description": description,
        "tags": tags_list,
        "file_path": file_path,
        "status": status,
        "notes": notes,
        "created_at": get_timestamp(),
        "updated_at": get_timestamp()
    }
    save_data(data)
    print(f"✅ 数据集 '{name}' 添加成功！")

def list_datasets(data):
    if not data:
        print("📭 当前没有任何数据集记录。")
        return
    print("\n--- 所有数据集 ---")
    for idx, (name, info) in enumerate(data.items(), 1):
        tags_str = ', '.join(info.get('tags', [])) if info.get('tags') else '无'
        print(f"{idx}. {name} [标签: {tags_str}] [状态: {info.get('status', '未知')}] 创建: {info.get('created_at', '未知')}")

def search_datasets(data):
    if not data:
        print("📭 当前没有任何数据集记录。")
        return
    keyword = input("请输入搜索关键词（匹配名称或标签）: ").strip()
    if not keyword:
        print("关键词不能为空。")
        return
    results = []
    for name, info in data.items():
        if keyword.lower() in name.lower():
            results.append((name, info))
            continue
        for tag in info.get('tags', []):
            if keyword.lower() in tag.lower():
                results.append((name, info))
                break
    if not results:
        print(f"未找到与 '{keyword}' 相关的数据集。")
        return
    print(f"\n--- 搜索结果（{len(results)} 个） ---")
    for idx, (name, info) in enumerate(results, 1):
        tags_str = ', '.join(info.get('tags', [])) if info.get('tags') else '无'
        print(f"{idx}. {name} [标签: {tags_str}] [状态: {info.get('status', '未知')}]")

def view_dataset(data):
    if not data:
        print("📭 当前没有任何数据集记录。")
        return
    name = input("请输入要查看的数据集名称: ").strip()
    if name not in data:
        print(f"数据集 '{name}' 不存在。")
        return
    info = data[name]
    print(f"\n--- 数据集详情：{name} ---")
    print(f"  描述: {info.get('description', '')}")
    print(f"  标签: {', '.join(info.get('tags', [])) if info.get('tags') else '无'}")
    print(f"  文件路径: {info.get('file_path', '')}")
    print(f"  状态: {info.get('status', '')}")
    print(f"  备注: {info.get('notes', '')}")
    print(f"  创建时间: {info.get('created_at', '')}")
    print(f"  更新时间: {info.get('updated_at', '')}")

def update_dataset(data):
    if not data:
        print("📭 当前没有任何数据集记录。")
        return
    name = input("请输入要更新的数据集名称: ").strip()
    if name not in data:
        print(f"数据集 '{name}' 不存在。")
        return
    info = data[name]
    print(f"当前值（直接回车保持不变）:")
    new_desc = input(f"  描述 [{info.get('description', '')}]: ").strip()
    if new_desc:
        info['description'] = new_desc
    new_tags = input(f"  标签 [{', '.join(info.get('tags', [])) if info.get('tags') else '无'}]: ").strip()
    if new_tags:
        info['tags'] = [t.strip() for t in new_tags.split(',') if t.strip()]
    new_path = input(f"  文件路径 [{info.get('file_path', '')}]: ").strip()
    if new_path:
        info['file_path'] = new_path
    new_status = input(f"  状态 [{info.get('status', '')}]: ").strip()
    if new_status:
        info['status'] = new_status
    new_notes = input(f"  备注 [{info.get('notes', '')}]: ").strip()
    if new_notes:
        info['notes'] = new_notes
    info['updated_at'] = get_timestamp()
    save_data(data)
    print(f"✅ 数据集 '{name}' 更新成功！")

def delete_dataset(data):
    if not data:
        print("📭 当前没有任何数据集记录。")
        return
    name = input("请输入要删除的数据集名称: ").strip()
    if name not in data:
        print(f"数据集 '{name}' 不存在。")
        return
    confirm = input(f"确定要删除数据集 '{name}' 吗？(y/n): ").strip().lower()
    if confirm == 'y':
        del data[name]
        save_data(data)
        print(f"✅ 数据集 '{name}' 已删除。")
    else:
        print("取消删除。")

def main():
    data = load_data()
    while True:
        print("\n" + "="*60)
        print("       数据集记录程序")
        print("="*60)
        print(f"当前共 {len(data)} 个数据集")
        print("1. 添加数据集")
        print("2. 列出所有数据集")
        print("3. 搜索数据集")
        print("4. 查看数据集详情")
        print("5. 更新数据集")
        print("6. 删除数据集")
        print("7. 退出")
        choice = input("请选择操作 (1-7): ").strip()
        if choice == '1':
            add_dataset(data)
        elif choice == '2':
            list_datasets(data)
            input("按回车返回...")
        elif choice == '3':
            search_datasets(data)
            input("按回车返回...")
        elif choice == '4':
            view_dataset(data)
            input("按回车返回...")
        elif choice == '5':
            update_dataset(data)
            input("按回车返回...")
        elif choice == '6':
            delete_dataset(data)
            input("按回车返回...")
        elif choice == '7':
            print("再见！")
            break
        else:
            print("无效选择。")

if __name__ == "__main__":
    main()
