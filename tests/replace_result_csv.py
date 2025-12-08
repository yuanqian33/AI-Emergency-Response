"""
替换修复后的 result.csv 文件
"""
import time
from pathlib import Path
import shutil

def replace_result_csv():
    """替换修复后的文件"""
    temp_file = Path("data/output_answer/result.tmp")
    result_file = Path("data/output_answer/result.csv")
    
    if not temp_file.exists():
        print(f"错误: 临时文件不存在: {temp_file}")
        return False
    
    print(f"正在尝试替换文件...")
    print(f"源文件: {temp_file}")
    print(f"目标文件: {result_file}")
    
    # 尝试多次，每次间隔1秒
    max_attempts = 5
    for attempt in range(1, max_attempts + 1):
        try:
            # 先删除原文件
            if result_file.exists():
                result_file.unlink()
            # 重命名临时文件
            temp_file.rename(result_file)
            print(f"✓ 成功替换文件！")
            return True
        except PermissionError:
            if attempt < max_attempts:
                print(f"文件被占用，等待 1 秒后重试 ({attempt}/{max_attempts})...")
                time.sleep(1)
            else:
                print(f"错误: 文件一直被占用，无法替换。")
                print(f"请手动操作:")
                print(f"  1. 关闭所有可能打开 {result_file} 的程序（如 Excel、编辑器等）")
                print(f"  2. 删除原文件: {result_file}")
                print(f"  3. 将 {temp_file} 重命名为 {result_file}")
                return False
        except Exception as e:
            print(f"错误: {e}")
            return False
    
    return False

if __name__ == "__main__":
    replace_result_csv()

