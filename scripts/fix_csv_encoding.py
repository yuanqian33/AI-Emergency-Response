"""
修复CSV文件编码问题
"""
import sys
import csv
from pathlib import Path

def fix_csv_encoding(input_file, output_file=None):
    """
    修复CSV文件编码
    
    Args:
        input_file: 输入文件路径
        output_file: 输出文件路径，如果为None则覆盖原文件
    """
    input_path = Path(input_file)
    if not input_path.exists():
        print(f"文件不存在: {input_file}")
        return False
    
    # 尝试不同的编码方式读取
    encodings_to_try = ['utf-8-sig', 'utf-8', 'gbk', 'gb2312', 'gb18030', 'latin1']
    
    rows = None
    source_encoding = None
    
    # 尝试不同的编码读取CSV文件
    for encoding in encodings_to_try:
        try:
            with open(input_path, 'r', encoding=encoding, newline='') as f:
                reader = csv.reader(f)
                rows = list(reader)
            # 检查是否包含正常的中文字符（至少读取到一些行）
            if rows:
                has_chinese = any(
                    any('\u4e00' <= char <= '\u9fff' for char in str(cell))
                    for row in rows[:10]  # 只检查前10行
                    for cell in row
                )
                if has_chinese or encoding == 'utf-8':
                    source_encoding = encoding
                    print(f"成功使用编码 {encoding} 读取文件，共 {len(rows)} 行")
                    break
        except (UnicodeDecodeError, UnicodeError):
            continue
        except Exception as e:
            print(f"尝试编码 {encoding} 时出错: {e}")
            continue
    
    if rows is None:
        print("无法确定正确的编码，尝试了多种编码方式")
        return False
    
    # 过滤掉空行（空列表或所有单元格都为空的行）
    filtered_rows = [
        row for row in rows 
        if row and any(cell and str(cell).strip() for cell in row)
    ]
    
    if len(filtered_rows) < len(rows):
        print(f"过滤掉 {len(rows) - len(filtered_rows)} 个空行")
    
    # 如果文件已经是UTF-8-sig，检查是否需要转换
    if source_encoding in ['utf-8-sig']:
        # 如果有空行需要过滤，或者需要保存到新文件，则重新写入
        if len(filtered_rows) < len(rows) or (output_file and output_file != input_file):
            output_path = Path(output_file) if output_file else input_path
            if output_file is None:
                temp_path = input_path.with_suffix('.tmp')
                with open(temp_path, 'w', encoding='utf-8-sig', newline='') as f:
                    writer = csv.writer(f)
                    writer.writerows(filtered_rows)
                temp_path.replace(input_path)
                print(f"已去除空行并保存: {output_path}，共 {len(filtered_rows)} 行")
            else:
                with open(output_path, 'w', encoding='utf-8-sig', newline='') as f:
                    writer = csv.writer(f)
                    writer.writerows(filtered_rows)
                print(f"已保存到: {output_file}，共 {len(filtered_rows)} 行")
        else:
            print("文件已经是UTF-8-sig编码且无空行")
        return True
    
    # 保存文件（使用CSV模块写入，避免空行问题）
    output_path = Path(output_file) if output_file else input_path
    try:
        # 如果覆盖原文件，先写入临时文件
        if output_file is None:
            temp_path = input_path.with_suffix('.tmp')
            with open(temp_path, 'w', encoding='utf-8-sig', newline='') as f:
                writer = csv.writer(f)
                writer.writerows(filtered_rows)
            # 替换原文件
            temp_path.replace(input_path)
            print(f"文件已保存为UTF-8-sig编码: {output_path}，共 {len(filtered_rows)} 行")
        else:
            with open(output_path, 'w', encoding='utf-8-sig', newline='') as f:
                writer = csv.writer(f)
                writer.writerows(filtered_rows)
            print(f"文件已保存为UTF-8-sig编码: {output_path}，共 {len(filtered_rows)} 行")
        return True
    except Exception as e:
        print(f"保存文件失败: {e}")
        return False

if __name__ == "__main__":
    # 默认处理指定的文件
    input_file = r"data\output_answer\result1031提交 - 副本.csv"
    
    if len(sys.argv) > 1:
        input_file = sys.argv[1]
    
    output_file = None
    if len(sys.argv) > 2:
        output_file = sys.argv[2]
    
    print(f"处理文件: {input_file}")
    success = fix_csv_encoding(input_file, output_file)
    
    if success:
        print("✓ 文件编码修复完成")
    else:
        print("✗ 文件编码修复失败")
        sys.exit(1)

