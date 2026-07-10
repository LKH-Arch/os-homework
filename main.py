# main.py
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import shutil  # 修复复制文件缺失导入
from fs_core import FatFS, BLOCK_COUNT, DATA_START_BLOCK
from datetime import datetime

class FSGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("FAT模拟文件系统 | 空闲块：0 占用块：0 | 操作系统课设")
        self.fs = FatFS()
        self.log_list = []
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

        # 布局
        left_frame = tk.Frame(root, width=300)
        left_frame.pack(side="left", fill="y", padx=5, pady=5)
        right_frame = tk.Frame(root)
        right_frame.pack(side="right", fill="both", expand=True, padx=5, pady=5)

        # 命令输入区域
        op_frame = tk.LabelFrame(left_frame, text="操作命令输入")
        op_frame.pack(fill="x", pady=3)
        tip_text = """可用短命令：
f 格式化磁盘
n 文件名 新建文件
d 目录名 新建文件夹
c 源 目标 复制文件
r 名称 删除
rn 旧名 新名 重命名
mv 文件 目录 移动文件
w 文件 文本 写入
read 文件 读取文本
clear 文件 清空文件内容"""
        tk.Label(op_frame, text=tip_text, fg="#0044cc", justify="left", wraplength=280).pack(anchor="w", padx=3, pady=3)

        cmd_row = tk.Frame(op_frame)
        cmd_row.pack(fill="x", padx=2, pady=2)
        self.cmd_entry = tk.Entry(cmd_row, width=22)
        self.cmd_entry.pack(side="left")
        tk.Button(cmd_row, text="执行", command=self.run_cmd).pack(side="left", padx=2)
        tk.Button(cmd_row, text="清空输入", command=self.clear_input).pack(side="left")

        # 第一行快捷按钮
        btn1 = tk.Frame(op_frame)
        btn1.pack(fill="x", pady=2)
        tk.Button(btn1, text="一键全盘格式化", bg="#ffaaaa", command=self.quick_format).pack(side="left", expand=True, fill="x")
        tk.Button(btn1, text="清空所有文件", bg="#ffddaa", command=self.clear_all_files).pack(side="left", expand=True, fill="x")

        # 第二行快捷按钮
        btn2 = tk.Frame(op_frame)
        btn2.pack(fill="x", pady=2)
        tk.Button(btn2, text="查看FAT分配表", command=self.show_fat_table).pack(side="left", expand=True, fill="x")
        tk.Button(btn2, text="清空操作日志", command=self.clear_log).pack(side="left", expand=True, fill="x")

        # 第三行镜像按钮
        btn3 = tk.Frame(op_frame)
        btn3.pack(fill="x", pady=2)
        self.export_btn = tk.Button(btn3, text="导出磁盘镜像", command=self.export_disk)
        self.export_btn.pack(side="left", expand=True, fill="x")
        self.load_btn = tk.Button(btn3, text="加载磁盘镜像", command=self.load_disk)
        self.load_btn.pack(side="left", expand=True, fill="x")

        # 磁盘统计
        stat_frame = tk.LabelFrame(left_frame, text="磁盘空间统计")
        stat_frame.pack(fill="x", pady=3)
        self.stat_text = tk.Text(stat_frame, height=4, width=35)
        self.stat_text.pack()
        self.progress = ttk.Progressbar(stat_frame, length=280, maximum=100)
        self.progress.pack(pady=3)

        # 根目录列表
        dir_frame = tk.LabelFrame(left_frame, text="根目录文件列表")
        dir_frame.pack(fill="both", expand=True, pady=3)
        self.dir_list = tk.Listbox(dir_frame)
        self.dir_list.pack(fill="both", expand=True)
        self.dir_list.bind("<<ListboxSelect>>", self.select_item)

        # 文件详情
        info_frame = tk.LabelFrame(left_frame, text="文件详情")
        info_frame.pack(fill="x", pady=3)
        self.info_text = tk.Text(info_frame, height=8, width=35)
        self.info_text.pack()

        # 操作日志
        log_frame = tk.LabelFrame(left_frame, text="全部操作日志")
        log_frame.pack(fill="x", pady=3)
        self.log_text = tk.Text(log_frame, height=6, width=35)
        self.log_text.pack()

        # 右侧磁盘网格
        disk_frame = tk.LabelFrame(right_frame, text="磁盘块可视化（绿=空闲 红=占用 灰=系统预留）双击块定位文件")
        disk_frame.pack(fill="both", expand=True)
        self.block_btns = []
        self.draw_disk_grid(disk_frame)

        self.refresh_all()
        self.update_title()

    def draw_disk_grid(self, parent):
        max_col = 16
        for bid in range(BLOCK_COUNT):
            r = bid // max_col
            c = bid % max_col
            btn = tk.Button(parent, width=3, height=1, text=str(bid))
            btn.grid(row=r, column=c, padx=1, pady=1)
            btn.bind("<Enter>", lambda e, b=bid: self.tip_block(b))
            btn.bind("<Double-1>", lambda e, b=bid: self.double_click_block(b))
            self.block_btns.append(btn)

    # 鼠标悬浮提示块
    def tip_block(self, bid):
        val = self.fs.fat[bid]
        if val == 0:
            status = "空闲磁盘块"
        elif val == 254:
            status = "系统预留块"
        else:
            status = "已被文件占用"
        messagebox.showinfo("磁盘块提示", f"块编号：{bid}\n状态：{status}")

    # 双击块定位文件
    def double_click_block(self, bid):
        val = self.fs.fat[bid]
        if val in (0, 254):
            messagebox.showinfo("提示", "该块无对应文件")
            return
        target_name = ""
        for item in self.fs.root_dir:
            blocks = self.fs.get_file_blocks(item.start_block)
            if bid in blocks:
                target_name = item.name
                break
        if not target_name:
            messagebox.showinfo("提示", "未找到占用文件")
            return
        for idx, line in enumerate(self.dir_list.get(0, tk.END)):
            if target_name in line:
                self.dir_list.selection_clear(0, tk.END)
                self.dir_list.selection_set(idx)
                self.select_item(None)
                break

    def clear_input(self):
        self.cmd_entry.delete(0, tk.END)

    def quick_format(self):
        self.fs.format_disk()
        self.add_log("点击一键全盘格式化磁盘")
        messagebox.showinfo("提示", "磁盘格式化完成！")
        self.refresh_all()

    def clear_all_files(self):
        ok, msg = self.fs.clear_all_files()
        messagebox.showinfo("执行结果", msg)
        self.add_log("点击清空所有文件，保留系统分区")
        self.refresh_all()

    def clear_log(self):
        self.log_text.delete(1.0, tk.END)
        self.log_list.clear()

    # 查看完整FAT表弹窗
    def show_fat_table(self):
        win = tk.Toplevel(self.root)
        win.title("FAT分配表完整数据")
        txt = tk.Text(win, width=45, height=22)
        txt.pack(padx=10, pady=10)
        txt.insert(tk.END, str(self.fs.fat))
        txt.config(state="disabled")

    # 导出磁盘镜像（修复shutil、弹窗参数）
    def export_disk(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".img",
            filetypes=[("磁盘镜像", "*.img")],
            title="导出虚拟磁盘备份"
        )
        if not path:
            return
        shutil.copy("disk.img", path)
        messagebox.showinfo("导出成功", f"镜像已保存至：{path}")
        self.add_log(f"导出磁盘镜像至 {path}")

    # 加载磁盘镜像
    def load_disk(self):
        path = filedialog.askopenfilename(
            filetypes=[("磁盘镜像", "*.img")],
            title="选择镜像文件加载"
        )
        if not path:
            return
        shutil.copy(path, "disk.img")
        self.fs.load_fat()
        self.fs.load_root()
        self.refresh_all()
        messagebox.showinfo("加载成功", "镜像数据已恢复")
        self.add_log(f"加载外部镜像 {path}")

    def add_log(self, text):
        t = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        line = f"[{t}] {text}\n"
        self.log_text.insert(tk.END, line)
        self.log_text.see(tk.END)

    # 刷新界面（修复listbox颜色索引报错）
    def refresh_all(self):
        self.fs.load_fat()
        self.fs.load_root()
        # 刷新磁盘色块
        for bid in range(BLOCK_COUNT):
            v = self.fs.fat[bid]
            if v == 254:
                self.block_btns[bid].config(bg="#888888")
            elif v == 0:
                self.block_btns[bid].config(bg="#77dd77")
            else:
                self.block_btns[bid].config(bg="#ff6666")
        # 刷新文件列表
        self.dir_list.delete(0, tk.END)
        for item in self.fs.root_dir:
            tag = "[目录]" if item.is_dir else "[文件]"
            self.dir_list.insert(tk.END, f"{tag} {item.name}")
        # 循环下标设置颜色
        total_item = self.dir_list.size()
        for i in range(total_item):
            line = self.dir_list.get(i)
            if line.startswith("[目录]"):
                self.dir_list.itemconfig(i, fg="green")
            else:
                self.dir_list.itemconfig(i, fg="blue")
        # 刷新统计
        total, sys, free, used, usage = self.fs.get_disk_stat()
        self.stat_text.delete(1.0, tk.END)
        stat_info = f"总磁盘块：{total}\n系统预留块：{sys}\n空闲数据块：{free}\n已占用数据块：{used}\n磁盘使用率：{usage}%"
        self.stat_text.insert(1.0, stat_info)
        self.progress["value"] = usage
        self.update_title()

    def update_title(self):
        _, _, free, used, _ = self.fs.get_disk_stat()
        self.root.title(f"FAT模拟文件系统 | 空闲块：{free} 占用块：{used} | 操作系统课设")

    # 选中文件展示详情
    def select_item(self, event):
        self.info_text.delete(1.0, tk.END)
        sel = self.dir_list.curselection()
        if not sel:
            return
        idx = sel[0]
        line = self.dir_list.get(idx)
        fname = line.split(" ")[1]
        target = None
        for item in self.fs.root_dir:
            if item.name == fname:
                target = item
                break
        if not target:
            return
        blocks = self.fs.get_file_blocks(target.start_block)
        info = f"名称：{target.name}\n类型：{'目录' if target.is_dir else '文件'}\n大小：{target.size} 字节\n创建时间：{target.create_time}\n占用磁盘块：{blocks}"
        self.info_text.insert(1.0, info)

    # 命令解析
    def run_cmd(self):
        cmd = self.cmd_entry.get().strip()
        if not cmd:
            return
        parts = cmd.split()
        ret = (False, "指令错误，请查看上方提示")
        log_str = ""
        if parts[0] == "f":
            self.fs.format_disk()
            ret = (True, "全盘格式化完成")
            log_str = "执行命令 f 全盘格式化"
        elif parts[0] == "n" and len(parts)>=2:
            ret = self.fs.create_file(parts[1])
            log_str = f"执行 n 新建文件 {parts[1]}"
        elif parts[0] == "d" and len(parts)>=2:
            ret = self.fs.create_dir(parts[1])
            log_str = f"执行 d 新建目录 {parts[1]}"
        elif parts[0] == "c" and len(parts)>=3:
            ret = self.fs.copy_file(parts[1], parts[2])
            log_str = f"执行 c 复制 {parts[1]} → {parts[2]}"
        elif parts[0] == "r" and len(parts)>=2:
            ret = self.fs.delete_item(parts[1])
            log_str = f"执行 r 删除 {parts[1]}"
        elif parts[0] == "rn" and len(parts)>=3:
            ret = self.fs.rename_item(parts[1], parts[2])
            log_str = f"执行 rn 重命名 {parts[1]} → {parts[2]}"
        elif parts[0] == "mv" and len(parts)>=3:
            ret = self.fs.move_file(parts[1], parts[2])
            log_str = f"执行 mv 移动 {parts[1]} 至 {parts[2]}"
        elif parts[0] == "w" and len(parts)>=3:
            fn = parts[1]
            content = " ".join(parts[2:])
            ret = self.fs.write_file_content(fn, content)
            log_str = f"执行 w 写入 {fn}"
        elif parts[0] == "read" and len(parts)>=2:
            ok, text = self.fs.read_file_content(parts[1])
            if ok:
                messagebox.showinfo(f"文件 {parts[1]} 内容", text)
                ret = (True, "读取成功")
            else:
                ret = (False, text)
            log_str = f"执行 read 读取 {parts[1]}"
        elif parts[0] == "clear" and len(parts)>=2:
            ret = self.fs.clear_file(parts[1])
            log_str = f"执行 clear 清空文件 {parts[1]}"
        messagebox.showinfo("执行结果", ret[1])
        if log_str:
            self.add_log(log_str)
        self.cmd_entry.delete(0, tk.END)
        self.refresh_all()

    # 关闭窗口确认保存
    def on_close(self):
        res = messagebox.askyesno("退出确认", "是否保存磁盘数据并退出？")
        if res:
            self.fs.save_fat()
            self.fs.save_root()
            self.root.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    app = FSGUI(root)
    root.mainloop()# main.py
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import shutil  # 修复复制文件缺失导入
from fs_core import FatFS, BLOCK_COUNT, DATA_START_BLOCK
from datetime import datetime

class FSGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("FAT模拟文件系统 | 空闲块：0 占用块：0 | 操作系统课设")
        self.fs = FatFS()
        self.log_list = []
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

        # 布局
        left_frame = tk.Frame(root, width=300)
        left_frame.pack(side="left", fill="y", padx=5, pady=5)
        right_frame = tk.Frame(root)
        right_frame.pack(side="right", fill="both", expand=True, padx=5, pady=5)

        # 命令输入区域
        op_frame = tk.LabelFrame(left_frame, text="操作命令输入")
        op_frame.pack(fill="x", pady=3)
        tip_text = """可用短命令：
f 格式化磁盘
n 文件名 新建文件
d 目录名 新建文件夹
c 源 目标 复制文件
r 名称 删除
rn 旧名 新名 重命名
mv 文件 目录 移动文件
w 文件 文本 写入
read 文件 读取文本
clear 文件 清空文件内容"""
        tk.Label(op_frame, text=tip_text, fg="#0044cc", justify="left", wraplength=280).pack(anchor="w", padx=3, pady=3)

        cmd_row = tk.Frame(op_frame)
        cmd_row.pack(fill="x", padx=2, pady=2)
        self.cmd_entry = tk.Entry(cmd_row, width=22)
        self.cmd_entry.pack(side="left")
        tk.Button(cmd_row, text="执行", command=self.run_cmd).pack(side="left", padx=2)
        tk.Button(cmd_row, text="清空输入", command=self.clear_input).pack(side="left")

        # 第一行快捷按钮
        btn1 = tk.Frame(op_frame)
        btn1.pack(fill="x", pady=2)
        tk.Button(btn1, text="一键全盘格式化", bg="#ffaaaa", command=self.quick_format).pack(side="left", expand=True, fill="x")
        tk.Button(btn1, text="清空所有文件", bg="#ffddaa", command=self.clear_all_files).pack(side="left", expand=True, fill="x")

        # 第二行快捷按钮
        btn2 = tk.Frame(op_frame)
        btn2.pack(fill="x", pady=2)
        tk.Button(btn2, text="查看FAT分配表", command=self.show_fat_table).pack(side="left", expand=True, fill="x")
        tk.Button(btn2, text="清空操作日志", command=self.clear_log).pack(side="left", expand=True, fill="x")

        # 第三行镜像按钮
        btn3 = tk.Frame(op_frame)
        btn3.pack(fill="x", pady=2)
        self.export_btn = tk.Button(btn3, text="导出磁盘镜像", command=self.export_disk)
        self.export_btn.pack(side="left", expand=True, fill="x")
        self.load_btn = tk.Button(btn3, text="加载磁盘镜像", command=self.load_disk)
        self.load_btn.pack(side="left", expand=True, fill="x")

        # 磁盘统计
        stat_frame = tk.LabelFrame(left_frame, text="磁盘空间统计")
        stat_frame.pack(fill="x", pady=3)
        self.stat_text = tk.Text(stat_frame, height=4, width=35)
        self.stat_text.pack()
        self.progress = ttk.Progressbar(stat_frame, length=280, maximum=100)
        self.progress.pack(pady=3)

        # 根目录列表
        dir_frame = tk.LabelFrame(left_frame, text="根目录文件列表")
        dir_frame.pack(fill="both", expand=True, pady=3)
        self.dir_list = tk.Listbox(dir_frame)
        self.dir_list.pack(fill="both", expand=True)
        self.dir_list.bind("<<ListboxSelect>>", self.select_item)

        # 文件详情
        info_frame = tk.LabelFrame(left_frame, text="文件详情")
        info_frame.pack(fill="x", pady=3)
        self.info_text = tk.Text(info_frame, height=8, width=35)
        self.info_text.pack()

        # 操作日志
        log_frame = tk.LabelFrame(left_frame, text="全部操作日志")
        log_frame.pack(fill="x", pady=3)
        self.log_text = tk.Text(log_frame, height=6, width=35)
        self.log_text.pack()

        # 右侧磁盘网格
        disk_frame = tk.LabelFrame(right_frame, text="磁盘块可视化（绿=空闲 红=占用 灰=系统预留）双击块定位文件")
        disk_frame.pack(fill="both", expand=True)
        self.block_btns = []
        self.draw_disk_grid(disk_frame)

        self.refresh_all()
        self.update_title()

    def draw_disk_grid(self, parent):
        max_col = 16
        for bid in range(BLOCK_COUNT):
            r = bid // max_col
            c = bid % max_col
            btn = tk.Button(parent, width=3, height=1, text=str(bid))
            btn.grid(row=r, column=c, padx=1, pady=1)
            btn.bind("<Enter>", lambda e, b=bid: self.tip_block(b))
            btn.bind("<Double-1>", lambda e, b=bid: self.double_click_block(b))
            self.block_btns.append(btn)

    # 鼠标悬浮提示块
    def tip_block(self, bid):
        val = self.fs.fat[bid]
        if val == 0:
            status = "空闲磁盘块"
        elif val == 254:
            status = "系统预留块"
        else:
            status = "已被文件占用"
        messagebox.showinfo("磁盘块提示", f"块编号：{bid}\n状态：{status}")

    # 双击块定位文件
    def double_click_block(self, bid):
        val = self.fs.fat[bid]
        if val in (0, 254):
            messagebox.showinfo("提示", "该块无对应文件")
            return
        target_name = ""
        for item in self.fs.root_dir:
            blocks = self.fs.get_file_blocks(item.start_block)
            if bid in blocks:
                target_name = item.name
                break
        if not target_name:
            messagebox.showinfo("提示", "未找到占用文件")
            return
        for idx, line in enumerate(self.dir_list.get(0, tk.END)):
            if target_name in line:
                self.dir_list.selection_clear(0, tk.END)
                self.dir_list.selection_set(idx)
                self.select_item(None)
                break

    def clear_input(self):
        self.cmd_entry.delete(0, tk.END)

    def quick_format(self):
        self.fs.format_disk()
        self.add_log("点击一键全盘格式化磁盘")
        messagebox.showinfo("提示", "磁盘格式化完成！")
        self.refresh_all()

    def clear_all_files(self):
        ok, msg = self.fs.clear_all_files()
        messagebox.showinfo("执行结果", msg)
        self.add_log("点击清空所有文件，保留系统分区")
        self.refresh_all()

    def clear_log(self):
        self.log_text.delete(1.0, tk.END)
        self.log_list.clear()

    # 查看完整FAT表弹窗
    def show_fat_table(self):
        win = tk.Toplevel(self.root)
        win.title("FAT分配表完整数据")
        txt = tk.Text(win, width=45, height=22)
        txt.pack(padx=10, pady=10)
        txt.insert(tk.END, str(self.fs.fat))
        txt.config(state="disabled")

    # 导出磁盘镜像（修复shutil、弹窗参数）
    def export_disk(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".img",
            filetypes=[("磁盘镜像", "*.img")],
            title="导出虚拟磁盘备份"
        )
        if not path:
            return
        shutil.copy("disk.img", path)
        messagebox.showinfo("导出成功", f"镜像已保存至：{path}")
        self.add_log(f"导出磁盘镜像至 {path}")

    # 加载磁盘镜像
    def load_disk(self):
        path = filedialog.askopenfilename(
            filetypes=[("磁盘镜像", "*.img")],
            title="选择镜像文件加载"
        )
        if not path:
            return
        shutil.copy(path, "disk.img")
        self.fs.load_fat()
        self.fs.load_root()
        self.refresh_all()
        messagebox.showinfo("加载成功", "镜像数据已恢复")
        self.add_log(f"加载外部镜像 {path}")

    def add_log(self, text):
        t = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        line = f"[{t}] {text}\n"
        self.log_text.insert(tk.END, line)
        self.log_text.see(tk.END)

    # 刷新界面（修复listbox颜色索引报错）
    def refresh_all(self):
        self.fs.load_fat()
        self.fs.load_root()
        # 刷新磁盘色块
        for bid in range(BLOCK_COUNT):
            v = self.fs.fat[bid]
            if v == 254:
                self.block_btns[bid].config(bg="#888888")
            elif v == 0:
                self.block_btns[bid].config(bg="#77dd77")
            else:
                self.block_btns[bid].config(bg="#ff6666")
        # 刷新文件列表
        self.dir_list.delete(0, tk.END)
        for item in self.fs.root_dir:
            tag = "[目录]" if item.is_dir else "[文件]"
            self.dir_list.insert(tk.END, f"{tag} {item.name}")
        # 循环下标设置颜色
        total_item = self.dir_list.size()
        for i in range(total_item):
            line = self.dir_list.get(i)
            if line.startswith("[目录]"):
                self.dir_list.itemconfig(i, fg="green")
            else:
                self.dir_list.itemconfig(i, fg="blue")
        # 刷新统计
        total, sys, free, used, usage = self.fs.get_disk_stat()
        self.stat_text.delete(1.0, tk.END)
        stat_info = f"总磁盘块：{total}\n系统预留块：{sys}\n空闲数据块：{free}\n已占用数据块：{used}\n磁盘使用率：{usage}%"
        self.stat_text.insert(1.0, stat_info)
        self.progress["value"] = usage
        self.update_title()

    def update_title(self):
        _, _, free, used, _ = self.fs.get_disk_stat()
        self.root.title(f"FAT模拟文件系统 | 空闲块：{free} 占用块：{used} | 操作系统课设")

    # 选中文件展示详情
    def select_item(self, event):
        self.info_text.delete(1.0, tk.END)
        sel = self.dir_list.curselection()
        if not sel:
            return
        idx = sel[0]
        line = self.dir_list.get(idx)
        fname = line.split(" ")[1]
        target = None
        for item in self.fs.root_dir:
            if item.name == fname:
                target = item
                break
        if not target:
            return
        blocks = self.fs.get_file_blocks(target.start_block)
        info = f"名称：{target.name}\n类型：{'目录' if target.is_dir else '文件'}\n大小：{target.size} 字节\n创建时间：{target.create_time}\n占用磁盘块：{blocks}"
        self.info_text.insert(1.0, info)

    # 命令解析
    def run_cmd(self):
        cmd = self.cmd_entry.get().strip()
        if not cmd:
            return
        parts = cmd.split()
        ret = (False, "指令错误，请查看上方提示")
        log_str = ""
        if parts[0] == "f":
            self.fs.format_disk()
            ret = (True, "全盘格式化完成")
            log_str = "执行命令 f 全盘格式化"
        elif parts[0] == "n" and len(parts)>=2:
            ret = self.fs.create_file(parts[1])
            log_str = f"执行 n 新建文件 {parts[1]}"
        elif parts[0] == "d" and len(parts)>=2:
            ret = self.fs.create_dir(parts[1])
            log_str = f"执行 d 新建目录 {parts[1]}"
        elif parts[0] == "c" and len(parts)>=3:
            ret = self.fs.copy_file(parts[1], parts[2])
            log_str = f"执行 c 复制 {parts[1]} → {parts[2]}"
        elif parts[0] == "r" and len(parts)>=2:
            ret = self.fs.delete_item(parts[1])
            log_str = f"执行 r 删除 {parts[1]}"
        elif parts[0] == "rn" and len(parts)>=3:
            ret = self.fs.rename_item(parts[1], parts[2])
            log_str = f"执行 rn 重命名 {parts[1]} → {parts[2]}"
        elif parts[0] == "mv" and len(parts)>=3:
            ret = self.fs.move_file(parts[1], parts[2])
            log_str = f"执行 mv 移动 {parts[1]} 至 {parts[2]}"
        elif parts[0] == "w" and len(parts)>=3:
            fn = parts[1]
            content = " ".join(parts[2:])
            ret = self.fs.write_file_content(fn, content)
            log_str = f"执行 w 写入 {fn}"
        elif parts[0] == "read" and len(parts)>=2:
            ok, text = self.fs.read_file_content(parts[1])
            if ok:
                messagebox.showinfo(f"文件 {parts[1]} 内容", text)
                ret = (True, "读取成功")
            else:
                ret = (False, text)
            log_str = f"执行 read 读取 {parts[1]}"
        elif parts[0] == "clear" and len(parts)>=2:
            ret = self.fs.clear_file(parts[1])
            log_str = f"执行 clear 清空文件 {parts[1]}"
        messagebox.showinfo("执行结果", ret[1])
        if log_str:
            self.add_log(log_str)
        self.cmd_entry.delete(0, tk.END)
        self.refresh_all()

    # 关闭窗口确认保存
    def on_close(self):
        res = messagebox.askyesno("退出确认", "是否保存磁盘数据并退出？")
        if res:
            self.fs.save_fat()
            self.fs.save_root()
            self.root.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    app = FSGUI(root)
    root.mainloop()