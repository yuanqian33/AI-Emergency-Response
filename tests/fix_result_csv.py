"""
修复 result.csv 文件的编码问题
"""
import csv
from pathlib import Path

def fix_result_csv():
    """修复 result.csv 文件的编码"""
    input_file = Path("data/output_answer/result.csv")
    
    if not input_file.exists():
        print(f"文件不存在: {input_file}")
        return False
    
    print(f"正在修复文件: {input_file}")
    
    # 尝试不同的编码读取文件
    encodings = ['utf-8', 'utf-8-sig', 'gbk', 'gb2312']
    rows = None
    used_encoding = None
    
    for encoding in encodings:
        try:
            with open(input_file, 'r', encoding=encoding) as f:
                reader = csv.reader(f)
                rows = list(reader)
            # 检查是否能正确读取（至少表头应该包含ID和answer）
            if rows and len(rows) > 0 and len(rows[0]) >= 2 and rows[0][0] == 'ID':
                used_encoding = encoding
                print(f"成功使用 {encoding} 编码读取文件，共 {len(rows)} 行")
                # 显示前几行样本
                if len(rows) > 1:
                    print(f"  第2行示例: {rows[1][1][:80] if len(rows[1]) > 1 else 'N/A'}...")
                break
        except UnicodeDecodeError as e:
            print(f"  使用 {encoding} 编码解码失败: {e}")
            continue
        except Exception as e:
            print(f"  使用 {encoding} 编码读取失败: {e}")
            continue
    
    if not rows or used_encoding is None:
        print("错误: 无法读取文件，尝试了多种编码方式")
        return False
    
    # 如果文件本身就是正确编码，只需要确认一下
    if used_encoding == 'utf-8-sig' or used_encoding == 'utf-8':
        print("文件已经是 UTF-8 编码，但内容可能有问题")
        # 检查是否有乱码
        has_garbled = False
        for i, row in enumerate(rows[1:6], 1):  # 检查前5行数据
            if len(row) > 1 and ('' in row[1] or '' in row[1]):
                has_garbled = True
                print(f"  第 {i+1} 行检测到乱码")
        
        if not has_garbled:
            print("文件内容正常，无需修复")
            return True
    
    # 如果已经是正确编码且内容正常，则不需要修复
    if used_encoding in ['utf-8', 'utf-8-sig']:
        print(f"文件已是 {used_encoding} 编码，检查内容...")
        # 简单检查是否有明显的乱码
        sample_text = rows[1][1] if len(rows) > 1 and len(rows[1]) > 1 else ""
        if sample_text and not any(ord(c) > 0x10FFFF for c in sample_text[:100]):
            print("文件内容和编码正常，无需修复")
            return True
    
    # 使用 UTF-8-sig 编码重新保存文件
    temp_file = input_file.with_suffix('.tmp')
    try:
        print(f"正在将文件从 {used_encoding} 编码转换为 UTF-8-sig...")
        with open(temp_file, 'w', encoding='utf-8-sig', newline='') as f:
            writer = csv.writer(f)
            writer.writerows(rows)
        
        # 备份原文件
        backup_file = input_file.with_suffix('.csv.bak')
        try:
            if backup_file.exists():
                backup_file.unlink()
            # 先复制原文件为备份
            import shutil
            shutil.copy2(input_file, backup_file)
            print(f"已备份原文件为: {backup_file}")
        except Exception as e:
            print(f"警告: 无法创建备份文件: {e}")
        
        # 替换为新文件
        try:
            temp_file.replace(input_file)
            print(f"✓ 已成功修复文件编码为 UTF-8-sig")
            return True
        except PermissionError:
            print(f"错误: 文件被占用，无法替换。请关闭正在使用该文件的程序后重试。")
            print(f"修复后的文件已保存在: {temp_file}")
            print(f"您可以手动将 {temp_file} 重命名为 {input_file} 来替换原文件")
            return False
        
    except Exception as e:
        print(f"错误: 修复失败: {e}")
        if temp_file.exists():
            temp_file.unlink()
        return False

if __name__ == "__main__":
    fix_result_csv()

