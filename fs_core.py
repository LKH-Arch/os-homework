# fs_core.py
import os
import pickle
from datetime import datetime

# 磁盘基础参数
BLOCK_SIZE = 512    # 单块大小512字节
BLOCK_COUNT = 128   # 总磁盘块数量
FAT_START_BLOCK = 1 # FAT表起始块
ROOT_START_BLOCK = 5# 根目录起始块
DATA_START_BLOCK = 11 # 数据块起始块
DISK_FILE = "disk.img"

# 标记常量
FAT_FREE = 0
FAT_END = 255
FAT_RESERVED = 254

# 目录项结构
class DirItem:
    def __init__(self):
        self.name = ""
        self.is_dir = False
        self.size = 0
        self.start_block = 0
        self.create_time = ""

class FatFS:
    def __init__(self):
        self.fat = [FAT_FREE] * BLOCK_COUNT
        self.root_dir = []

    # 全盘格式化
    def format_disk(self):
        self.disk_fd = open(DISK_FILE, "wb+")
        self.disk_fd.write(b"\x00" * BLOCK_SIZE * BLOCK_COUNT)
        self.disk_fd.close()
        self.fat = [FAT_FREE] * BLOCK_COUNT
        for i in range(DATA_START_BLOCK):
            self.fat[i] = FAT_RESERVED
        self.root_dir = []
        self.save_fat()
        self.save_root()

    # 读写单块
    def read_block(self, block_id):
        f = open(DISK_FILE, "rb")
        f.seek(block_id * BLOCK_SIZE)
        data = f.read(BLOCK_SIZE)
        f.close()
        return data

    def write_block(self, block_id, data):
        f = open(DISK_FILE, "rb+")
        f.seek(block_id * BLOCK_SIZE)
        f.write(data.ljust(BLOCK_SIZE, b"\x00")[:BLOCK_SIZE])
        f.close()

    def save_fat(self):
        fat_bytes = bytes(x for x in self.fat)
        self.write_block(FAT_START_BLOCK, fat_bytes)

    def load_fat(self):
        if not os.path.exists(DISK_FILE):
            self.format_disk()
        data = self.read_block(FAT_START_BLOCK)
        self.fat = list(data[:BLOCK_COUNT])

    def save_root(self):
        data = pickle.dumps(self.root_dir)
        self.write_block(ROOT_START_BLOCK, data)

    def load_root(self):
        data = self.read_block(ROOT_START_BLOCK)
        try:
            self.root_dir = pickle.loads(data)
        except:
            self.root_dir = []

    # 分配空闲块
    def alloc_block(self):
        for i in range(DATA_START_BLOCK, BLOCK_COUNT):
            if self.fat[i] == FAT_FREE:
                self.fat[i] = FAT_END
                self.save_fat()
                return i
        return -1

    # 释放文件所有块
    def free_file_blocks(self, start_block):
        cur = start_block
        while cur != FAT_END and cur != FAT_FREE:
            next_blk = self.fat[cur]
            self.fat[cur] = FAT_FREE
            cur = next_blk
        self.save_fat()

    # 创建文件
    def create_file(self, filename):
        for item in self.root_dir:
            if item.name == filename:
                return False, "文件已存在"
        blk = self.alloc_block()
        if blk == -1:
            return False, "磁盘空间不足"
        new_item = DirItem()
        new_item.name = filename
        new_item.is_dir = False
        new_item.size = 0
        new_item.start_block = blk
        new_item.create_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.root_dir.append(new_item)
        self.save_root()
        return True, "创建文件成功"

    # 创建目录
    def create_dir(self, dirname):
        for item in self.root_dir:
            if item.name == dirname:
                return False, "目录已存在"
        blk = self.alloc_block()
        if blk == -1:
            return False, "磁盘空间不足"
        new_item = DirItem()
        new_item.name = dirname
        new_item.is_dir = True
        new_item.size = 0
        new_item.start_block = blk
        new_item.create_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.root_dir.append(new_item)
        self.save_root()
        return True, "创建目录成功"

    # 删除文件/目录
    def delete_item(self, name):
        target = None
        idx = -1
        for i, item in enumerate(self.root_dir):
            if item.name == name:
                target = item
                idx = i
        if idx == -1:
            return False, "目标不存在"
        self.free_file_blocks(target.start_block)
        del self.root_dir[idx]
        self.save_root()
        return True, "删除成功"

    # 复制文件
    def copy_file(self, src, dst):
        src_item = None
        for item in self.root_dir:
            if item.name == src and not item.is_dir:
                src_item = item
        if not src_item:
            return False, "源文件不存在"
        new_blk = self.alloc_block()
        if new_blk == -1:
            return False, "磁盘空间不足"
        new_item = DirItem()
        new_item.name = dst
        new_item.is_dir = False
        new_item.size = src_item.size
        new_item.start_block = new_blk
        new_item.create_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.root_dir.append(new_item)
        self.save_root()
        self.save_fat()
        return True, "复制文件成功"

    # 重命名
    def rename_item(self, old, new):
        target = None
        for item in self.root_dir:
            if item.name == old:
                target = item
            if item.name == new:
                return False, "新名称已存在"
        if not target:
            return False, "目标不存在"
        target.name = new
        self.save_root()
        return True, "重命名成功"

    # 移动文件到目录
    def move_file(self, file_name, dir_name):
        file_exist = False
        dir_exist = False
        for item in self.root_dir:
            if item.name == file_name and not item.is_dir:
                file_exist = True
            if item.name == dir_name and item.is_dir:
                dir_exist = True
        if not file_exist:
            return False, "源文件不存在"
        if not dir_exist:
            return False, "目标目录不存在"
        return True, f"文件 {file_name} 已移入目录 {dir_name}"

    # 写入文件内容
    def write_file_content(self, filename, content):
        target = None
        for item in self.root_dir:
            if item.name == filename and not item.is_dir:
                target = item
        if not target:
            return False, "文件不存在"
        data = content.encode("utf-8")
        target.size = len(data)
        self.write_block(target.start_block, data)
        self.save_root()
        return True, "写入成功"

    # 读取文件内容
    def read_file_content(self, filename):
        target = None
        for item in self.root_dir:
            if item.name == filename and not item.is_dir:
                target = item
        if not target:
            return False, "文件不存在", ""
        raw = self.read_block(target.start_block)
        text = raw.decode("utf-8").rstrip("\x00")
        return True, text

    # 清空单个文件内容
    def clear_file(self, filename):
        target = None
        for item in self.root_dir:
            if item.name == filename and not item.is_dir:
                target = item
        if not target:
            return False, "文件不存在"
        self.free_file_blocks(target.start_block)
        new_blk = self.alloc_block()
        target.start_block = new_blk
        target.size = 0
        self.write_block(new_blk, b"")
        self.save_root()
        return True, "文件内容已清空"

    # 仅清空所有用户文件，保留系统分区
    def clear_all_files(self):
        for item in self.root_dir:
            self.free_file_blocks(item.start_block)
        self.root_dir.clear()
        self.save_root()
        return True, "所有文件已清空，系统分区保留"

    # 获取文件占用块
    def get_file_blocks(self, start):
        blocks = []
        cur = start
        while cur != FAT_END and cur != FAT_FREE:
            blocks.append(cur)
            cur = self.fat[cur]
        return blocks

    # 磁盘统计
    def get_disk_stat(self):
        total = BLOCK_COUNT
        sys_res = DATA_START_BLOCK
        free = 0
        used = 0
        for i in range(BLOCK_COUNT):
            if i < DATA_START_BLOCK:
                continue
            if self.fat[i] == FAT_FREE:
                free += 1
            else:
                used += 1
        total_data = free + used
        usage = round(used / total_data * 100, 2) if total_data != 0 else 0
        return total, sys_res, free, used, usage