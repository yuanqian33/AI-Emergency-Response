"""
修复 CSV 文件的编码问题
将现有的 UTF-8 编码的 CSV 文件转换为 UTF-8-sig（带 BOM）编码
这样 Excel 等软件就能正确显示中文
"""
import csv
from pathlib import Path
from loguru import logger

from ai_yinji.utils.config import Config


def fix_csv_encoding(input_file: str, output_file: str = None):
    """
    修复 CSV 文件的编码问题
    
    Args:
        input_file: 输入的 CSV 文件路径
        output_file: 输出的 CSV 文件路径（如果为 None，则覆盖原文件）
    """
    input_path = Path(input_file)
    
    if not input_path.exists():
        logger.error(f"文件不存在: {input_path}")
        return False
    
    # 如果没有指定输出文件，则覆盖原文件
    if output_file is None:
        output_path = input_path
        # 先写入临时文件
        temp_path = input_path.with_suffix('.tmp')
    else:
        output_path = Path(output_file)
        temp_path = output_path
    
    logger.info(f"正在修复文件编码: {input_path}")
    
    try:
        # 尝试使用不同的编码读取文件
        encodings = ['utf-8-sig', 'utf-8', 'gbk', 'gb2312']
        rows = []
        
        for encoding in encodings:
            try:
                with open(input_path, 'r', encoding=encoding) as f:
                    reader = csv.reader(f)
                    rows = list(reader)
                logger.info(f"成功使用 {encoding} 编码读取文件，共 {len(rows)} 行")
                break
            except UnicodeDecodeError:
                continue
        
        if not rows:
            logger.error("无法读取文件，尝试了多种编码方式")
            return False
        
        # 使用 utf-8-sig 编码写入文件（带 BOM，Excel 能正确识别）
        if output_file is None:
            # 写入临时文件
            temp_file = input_path.with_suffix('.tmp')
            with open(temp_file, 'w', encoding='utf-8-sig', newline='') as f:
                writer = csv.writer(f)
                writer.writerows(rows)
            
            # 替换原文件
            temp_file.replace(input_path)
            logger.info(f"已修复文件编码: {input_path}")
        else:
            # 写入新文件
            with open(output_path, 'w', encoding='utf-8-sig', newline='') as f:
                writer = csv.writer(f)
                writer.writerows(rows)
            logger.info(f"已保存修复后的文件: {output_path}")
        
        return True
        
    except Exception as e:
        logger.error(f"修复文件编码失败: {e}")
        # 清理临时文件
        if output_file is None and temp_path.exists():
            temp_path.unlink()
        return False


def fix_all_result_files():
    """修复所有输出目录中的 CSV 文件"""
    output_dir = Config.OUTPUT_DIR
    output_dir.mkdir(parents=True, exist_ok=True)
    
    logger.info(f"正在扫描输出目录: {output_dir}")
    
    csv_files = list(output_dir.glob("*.csv"))
    
    if not csv_files:
        logger.warning(f"未找到 CSV 文件: {output_dir}")
        return
    
    logger.info(f"找到 {len(csv_files)} 个 CSV 文件")
    
    success_count = 0
    for csv_file in csv_files:
        logger.info(f"正在修复: {csv_file.name}")
        if fix_csv_encoding(str(csv_file)):
            success_count += 1
    
    logger.info(f"完成！成功修复 {success_count}/{len(csv_files)} 个文件")


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1:
        # 修复指定的文件
        input_file = sys.argv[1]
        output_file = sys.argv[2] if len(sys.argv) > 2 else None
        fix_csv_encoding(input_file, output_file)
    else:
        # 修复所有输出目录中的文件
        fix_all_result_files()

