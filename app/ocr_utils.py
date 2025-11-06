"""
简单的OCR工具模块 - 使用EasyOCR识别病历图片文字
性能优化版：支持GPU加速、图片压缩、内存传输
"""
import os
import re
from PIL import Image
import io

# OCR引擎（单例模式，模块加载时初始化）
_ocr_engine = None
_ocr_init_lock = False

def init_ocr():
    """
    初始化OCR引擎（懒加载模式）
    注意：在多进程环境下（如Gunicorn），每个worker会单独初始化一次
    建议在生产环境启动时预先调用一次，避免首次请求延迟
    """
    global _ocr_engine, _ocr_init_lock
    
    if _ocr_engine is not None:
        return _ocr_engine
    
    if _ocr_init_lock:
        # 防止并发初始化
        import time
        while _ocr_engine is None and _ocr_init_lock:
            time.sleep(0.1)
        return _ocr_engine
    
    _ocr_init_lock = True
    
    try:
        import easyocr
        import torch
        print("[OCR] 正在初始化EasyOCR...")
        
        # 检查是否有GPU可用
        try:
            use_gpu = torch.cuda.is_available()
            if use_gpu:
                print(f"[OCR] ✅ 检测到GPU，使用GPU加速 (CUDA {torch.version.cuda})")
                quantize = False  # GPU模式下不使用量化，避免额外开销
            else:
                print("[OCR] ⚠️ 未检测到GPU，使用CPU模式")
                quantize = False  # CPU模式下也关闭量化，避免首次编译延迟
        except:
            use_gpu = False
            quantize = False
            print("[OCR] ⚠️ 无法检测GPU状态，使用CPU模式")
        
        # 优化初始化参数（量化设为False，避免首次编译延迟）
        _ocr_engine = easyocr.Reader(
            ['ch_sim', 'en'], 
            gpu=use_gpu,
            verbose=False,  # 关闭详细输出
            quantize=False  # 关闭量化，加快首次运行速度
        )
        print("[OCR] ✅ EasyOCR初始化成功")
        return _ocr_engine
    except ImportError:
        print("[OCR] ❌ 警告: EasyOCR未安装")
        return None
    except Exception as e:
        print(f"[OCR] ❌ 初始化失败: {type(e).__name__}: {e}")
        import traceback
        print(f"[OCR] 错误堆栈:\n{traceback.format_exc()}")
        return None
    finally:
        _ocr_init_lock = False

# 在模块导入时预加载OCR引擎（可选，如果确定要立即加载）
# 在多进程环境下，建议在应用启动时手动调用 init_ocr() 而不是这里自动加载
# 取消注释下面这行可以在模块导入时就加载模型（适合单进程环境）
# _ = init_ocr()

def preprocess_image_to_memory(image_path, max_width=3000, max_height=4000, quality=85):
    """
    预处理图片到内存（BytesIO），避免临时文件I/O开销（完整识别版）
    
    Args:
        image_path: 原图片路径
        max_width: 最大宽度（默认3000px，确保完整识别A4病历照片）
        max_height: 最大高度（默认4000px，支持竖长病历照片）
        quality: JPEG压缩质量（85，平衡速度和画质）
    
    Returns:
        tuple: (BytesIO对象, 是否压缩过, 原始尺寸, 压缩后尺寸)
    """
    try:
        with Image.open(image_path) as img:
            original_size = img.size
            width, height = original_size
            
            # 确保RGB模式（避免PNG的RGBA问题）
            if img.mode != 'RGB':
                img = img.convert('RGB')
            
            # 如果图片大于目标尺寸，使用resize保持宽高比压缩（确保不丢失内容）
            was_compressed = False
            if width > max_width or height > max_height:
                # 计算缩放比例，保持宽高比
                ratio = min(max_width / width, max_height / height)
                new_width = int(width * ratio)
                new_height = int(height * ratio)
                img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
                was_compressed = True
                print(f"[OCR] 图片缩放: {original_size} -> ({new_width}, {new_height})，缩放比例: {ratio:.2f}")
            
            new_size = img.size
            
            # 保存到内存（直接使用BytesIO，无需临时文件）
            buf = io.BytesIO()
            img.save(buf, format='JPEG', quality=quality, optimize=True)
            buf.seek(0)
            
            if was_compressed:
                original_kb = os.path.getsize(image_path) / 1024
                compressed_kb = len(buf.getvalue()) / 1024
                print(f"[OCR] 图片已压缩到内存: {original_size} -> {new_size}，文件大小: {original_kb:.1f}KB -> {compressed_kb:.1f}KB")
            else:
                print(f"[OCR] 图片无需压缩，原始尺寸: {original_size}")
            
            return buf, was_compressed, original_size, new_size
    except Exception as e:
        print(f"[OCR] ⚠️ 图片预处理失败: {e}，将使用原图路径")
        return None, False, None, None

def extract_text_from_image(image_path):
    """
    从图片中提取文字（极速版：内存传输，无临时文件）
    
    Args:
        image_path: 图片文件路径（绝对路径）
    
    Returns:
        tuple: (文字列表, 完整文字文本)
    """
    import time
    ocr = init_ocr()
    if not ocr:
        return [], ""
    
    if not os.path.exists(image_path):
        print(f"[OCR] ❌ 图片文件不存在: {image_path}")
        return [], ""
    
    total_start = time.time()
    
    try:
        # 预处理图片并保存为临时文件（EasyOCR不支持字节数据输入）
        preprocess_start = time.time()
        img_buf, was_compressed, orig_size, comp_size = preprocess_image_to_memory(
            image_path, 
            max_width=3000,  # 增加到3000px，确保完整识别
            max_height=4000,  # 增加到4000px，支持竖长病历照片
            quality=85  # 提高质量，确保文字清晰
        )
        preprocess_time = time.time() - preprocess_start
        
        # 极速版：直接使用内存中的字节数据（避免临时文件I/O开销）
        if img_buf is not None:
            # EasyOCR可能不支持直接传入BytesIO对象，但可以传入字节数据
            # 如果失败，回退到临时文件方式
            input_source = img_buf.getvalue()  # 获取字节数据
            use_memory = True
        else:
            print(f"[OCR] ⚠️ 内存预处理失败，使用原图路径")
            input_source = image_path
            use_memory = False
        
        if preprocess_time > 0.1:
            print(f"[OCR] 图片预处理耗时: {preprocess_time:.3f}秒")
        
        # 调用EasyOCR识别（极速版：尝试使用内存数据）
        ocr_start = time.time()
        print(f"[OCR] 🚀 开始识别图片（{'内存模式' if use_memory else '文件模式'}）...")
        
        import tempfile
        tmp_file_path = None
        
        try:
            # 尝试使用内存数据（如果EasyOCR支持）
            if use_memory:
                try:
                    # EasyOCR可能不支持字节数据，如果失败则回退到临时文件
                    result = ocr.readtext(
                        input_source,
                        detail=1,
                        width_ths=0.7,  # 文本行合并宽度阈值
                        height_ths=0.7,  # 文本行合并高度阈值
                        paragraph=False,  # 不自动分段
                        adjust_contrast=0.5,  # 对比度调整
                        allowlist=None,  # 允许所有字符
                        blocklist=None  # 不屏蔽任何字符
                    )
                except (TypeError, AttributeError) as mem_error:
                    # 如果EasyOCR不支持字节数据，创建临时文件
                    print(f"[OCR] ⚠️ 内存模式失败，回退到临时文件: {mem_error}")
                    with tempfile.NamedTemporaryFile(delete=False, suffix='.jpg', dir='/tmp') as tmp_file:
                        tmp_file.write(input_source)
                        tmp_file_path = tmp_file.name
                    result = ocr.readtext(
                        tmp_file_path,
                        detail=1,
                        width_ths=0.7,
                        height_ths=0.7,
                        paragraph=False,
                        adjust_contrast=0.5
                    )
            else:
                # 直接使用文件路径
                result = ocr.readtext(
                    input_source,
                    detail=1,
                    width_ths=0.7,
                    height_ths=0.7,
                    paragraph=False,
                    adjust_contrast=0.5
                )
        finally:
            # 清理临时文件（如果创建了）
            if tmp_file_path:
                try:
                    os.remove(tmp_file_path)
                except Exception:
                    pass
        
        ocr_time = time.time() - ocr_start
        total_time = time.time() - total_start
        
        # 解析EasyOCR结果
        texts = []
        full_text = ""
        
        if not result:
            print(f"[OCR] ⚠️ 未识别到任何文字（总耗时: {total_time:.3f}秒）")
            return [], ""
        
        # EasyOCR返回格式: [([坐标], 文字, 置信度), ...]
        print(f"[OCR] EasyOCR返回 {len(result)} 个结果项，开始解析...")
        
        low_confidence_filtered = 0
        for item in result:
            try:
                if len(item) >= 2:
                    text = item[1]  # 文字内容
                    confidence = item[2] if len(item) > 2 else 1.0  # 置信度
                    
                    # 降低置信度阈值到0.1，提高识别率（之前0.3太高了）
                    if confidence > 0.1 and text and text.strip():
                        texts.append(text.strip())
                        full_text += text.strip() + "\n"
                    elif confidence <= 0.1:
                        low_confidence_filtered += 1
            except (IndexError, TypeError, AttributeError) as e:
                print(f"[OCR] ⚠️ 解析结果项时出错: {type(e).__name__}: {e}")
                continue  # 跳过格式异常的结果项
        
        if low_confidence_filtered > 0:
            print(f"[OCR] 过滤了 {low_confidence_filtered} 个低置信度结果（<0.1）")
        
        print(f"[OCR] ✅ 识别完成: {len(texts)}行文字，OCR耗时: {ocr_time:.3f}秒，总耗时: {total_time:.3f}秒")
        
        # 如果识别结果为空但EasyOCR返回了结果，打印调试信息
        if len(texts) == 0 and len(result) > 0:
            print(f"[OCR] ⚠️ 警告：识别结果为空，但EasyOCR返回了 {len(result)} 个结果项")
            print(f"[OCR] 调试信息：前5个结果项的置信度: {[item[2] if len(item) > 2 else 'N/A' for item in result[:5]]}")
        
        return texts, full_text.strip()
        
    except Exception as e:
        total_time = time.time() - total_start
        print(f"[OCR] ❌ 识别失败（耗时{total_time:.3f}秒）: {type(e).__name__}: {e}")
        import traceback
        print(f"[OCR] 错误堆栈:\n{traceback.format_exc()}")
        return [], ""

def parse_ocr_to_fields(full_text):
    """
    从OCR识别的文字中解析出病历字段值（极速版：文本清理+归一化）
    
    Args:
        full_text: OCR识别的完整文字文本
    
    Returns:
        dict: 字段名到值的映射字典
    """
    if not full_text:
        return {}
    
    # OCR识别可能将"𬌗"识别为"牙合"，进行预处理替换
    normalized_text = full_text.replace('牙合', '𬌗').replace('牙合关系', '𬌗关系')
    
    result = {}
    text_lower = full_text.lower()  # 保留原始文本用于搜索（大小写不敏感）
    
    # 使用正则表达式提取数值（如 "3mm", "5.5mm", "I°", "II°", "III°"）
    
    # 1. 口腔一般情况
    if '口腔卫生' in full_text or '口腔' in full_text:
        if '好' in full_text or '良好' in full_text:
            result['oral_hygiene'] = '好'
        elif '中' in full_text or '一般' in full_text:
            result['oral_hygiene'] = '中'
        elif '差' in full_text or '不良' in full_text:
            result['oral_hygiene'] = '差'
    
    if '牙周' in full_text:
        # 提取牙周相关内容
        periodontal_match = re.search(r'牙周[：:]\s*([^\n]+)', full_text)
        if periodontal_match:
            result['periodontal'] = periodontal_match.group(1).strip()[:200]
    
    if '龋齿' in full_text or '蛀牙' in full_text:
        caries_match = re.search(r'(龋齿|蛀牙)[：:]\s*([^\n]+)', full_text)
        if caries_match:
            result['dental_caries'] = caries_match.group(2).strip()[:200]
    
    if '滞留乳牙' in full_text:
        deciduous_match = re.search(r'滞留乳牙[：:]\s*([^\n]+)', full_text)
        if deciduous_match:
            result['retained_deciduous_teeth'] = deciduous_match.group(1).strip()[:200]
    
    if '早失牙' in full_text:
        lost_match = re.search(r'早失牙[：:]\s*([^\n]+)', full_text)
        if lost_match:
            result['early_lost_teeth'] = lost_match.group(1).strip()[:200]
    
    # 2. 磨牙关系（选择题：1-8，增强版：支持文本描述）
    if '磨牙关系' in full_text:
        # 先尝试提取数字选项（1-8）
        for i in range(1, 9):
            if f'选项{i}' in full_text:
                result['molar_relationship'] = str(i)
                break
        
        # 如果没找到选项数字，尝试从文本描述中推断
        if 'molar_relationship' not in result:
            # 检查常见的磨牙关系描述
            if '中性' in full_text or '正常' in full_text or 'I类' in full_text:
                result['molar_relationship'] = '1'  # 中性关系通常对应选项1
            elif '远中' in full_text or 'II类' in full_text:
                if '完全远中' in full_text:
                    result['molar_relationship'] = '2'  # 完全远中
                else:
                    result['molar_relationship'] = '2'  # 远中关系
            elif '近中' in full_text or 'III类' in full_text:
                if '完全近中' in full_text:
                    result['molar_relationship'] = '6'  # 完全近中
                else:
                    result['molar_relationship'] = '5'  # 近中关系
            elif '尖对尖' in full_text:
                # "远中尖对尖"可能对应选项2或3
                if '远中尖对尖' in full_text:
                    result['molar_relationship'] = '2'  # 或'3'，根据具体情况
                else:
                    result['molar_relationship'] = '4'  # 尖对尖关系
            else:
                # 尝试提取磨牙关系后的第一个数字
                match = re.search(r'磨牙关系[：:\s]*([1-8])', full_text)
                if match:
                    result['molar_relationship'] = match.group(1)
    
    # 3. 前牙覆𬌗
    if '前牙覆𬌗' in full_text or '前牙覆合' in full_text:
        if '正常' in full_text:
            result['anterior_overbite'] = '正常'
        elif 'I°' in full_text or '一度' in full_text or 'I度' in full_text:
            result['anterior_overbite'] = 'I°'
        elif 'II°' in full_text or '二度' in full_text or 'II度' in full_text:
            result['anterior_overbite'] = 'II°'
        elif 'III°' in full_text or '三度' in full_text or 'III度' in full_text:
            result['anterior_overbite'] = 'III°'
        
        # 提取牙龈咬合（支持"咬伤龈肉"等描述）
        if '牙龈咬合' in full_text or '牙龈' in full_text or '咬伤龈肉' in full_text or '龈肉' in full_text:
            if '咬伤龈肉' in full_text or '咬' in full_text:
                result['gingival_bite'] = '+'
            elif '+' in full_text or '正' in full_text or '有' in full_text:
                result['gingival_bite'] = '+'
            elif '-' in full_text or '负' in full_text or '无' in full_text:
                result['gingival_bite'] = '-'
    
    # 4. 前牙覆盖（增强版：支持"深覆盖"等描述）
    if '前牙覆盖' in full_text or '覆盖' in full_text:
        if '正常' in full_text:
            result['anterior_overjet'] = '正常'
        elif '深覆盖' in full_text:
            # 深覆盖通常对应III°或更高的级别
            # 尝试提取具体度数
            if 'I°' in full_text or '一度' in full_text:
                result['anterior_overjet'] = 'I°'
            elif 'II°' in full_text or '二度' in full_text:
                result['anterior_overjet'] = 'II°'
            elif 'III°' in full_text or '三度' in full_text:
                result['anterior_overjet'] = 'III°'
            else:
                # 如果没有具体度数，深覆盖默认对应III°
                result['anterior_overjet'] = 'III°'
        elif 'I°' in full_text or '一度' in full_text:
            result['anterior_overjet'] = 'I°'
        elif 'II°' in full_text or '二度' in full_text:
            result['anterior_overjet'] = 'II°'
        elif 'III°' in full_text or '三度' in full_text:
            result['anterior_overjet'] = 'III°'
        
        # 提取测量值（mm，支持多种格式如"4mm"、"4皿"等）
        mm_patterns = [
            r'(\d+\.?\d*)\s*mm',
            r'(\d+\.?\d*)\s*皿',  # OCR可能识别为"皿"而不是"mm"
            r'深覆盖.*?(\d+\.?\d*)',
            r'覆盖.*?(\d+\.?\d*)',
        ]
        for pattern in mm_patterns:
            mm_match = re.search(pattern, full_text)
            if mm_match:
                result['anterior_overjet_mm'] = mm_match.group(1)
                break
    
    # 5. 前牙开𬌗
    if '前牙开𬌗' in full_text or '前牙开合' in full_text:
        if 'I°' in full_text:
            result['anterior_open_bite'] = 'I°'
        elif 'II°' in full_text:
            result['anterior_open_bite'] = 'II°'
        elif 'III°' in full_text:
            result['anterior_open_bite'] = 'III°'
        
        mm_match = re.search(r'(\d+\.?\d*)\s*mm', full_text)
        if mm_match:
            result['anterior_open_bite_mm'] = mm_match.group(1)
    
    # 6. 牙列拥挤
    if '上颌' in full_text and ('拥挤' in full_text or 'I°' in full_text or 'II°' in full_text or 'III°' in full_text):
        if 'I°' in full_text:
            result['upper_crowding'] = 'I°'
        elif 'II°' in full_text:
            result['upper_crowding'] = 'II°'
        elif 'III°' in full_text:
            result['upper_crowding'] = 'III°'
        
        mm_match = re.search(r'上[颌]?.*?(\d+\.?\d*)\s*mm', full_text)
        if mm_match:
            result['upper_crowding_mm'] = mm_match.group(1)
    
    if '下颌' in full_text and ('拥挤' in full_text or 'I°' in full_text or 'II°' in full_text or 'III°' in full_text):
        if 'I°' in full_text:
            result['lower_crowding'] = 'I°'
        elif 'II°' in full_text:
            result['lower_crowding'] = 'II°'
        elif 'III°' in full_text:
            result['lower_crowding'] = 'III°'
        
        mm_match = re.search(r'下[颌]?.*?(\d+\.?\d*)\s*mm', full_text)
        if mm_match:
            result['lower_crowding_mm'] = mm_match.group(1)
    
    # 7. 中线
    if '上中线' in full_text or '上颌中线' in full_text:
        if '正' in full_text or '正常' in full_text:
            result['upper_midline'] = '正'
        elif '左偏' in full_text or '左' in full_text:
            result['upper_midline'] = '左偏'
        elif '右偏' in full_text or '右' in full_text:
            result['upper_midline'] = '右偏'
        
        mm_match = re.search(r'上.*?中线.*?(\d+\.?\d*)\s*mm', full_text)
        if mm_match:
            result['upper_midline_mm'] = mm_match.group(1)
    
    if '下中线' in full_text or '下颌中线' in full_text:
        if '正' in full_text or '正常' in full_text:
            result['lower_midline'] = '正'
        elif '左偏' in full_text or '左' in full_text:
            result['lower_midline'] = '左偏'
        elif '右偏' in full_text or '右' in full_text:
            result['lower_midline'] = '右偏'
        
        mm_match = re.search(r'下.*?中线.*?(\d+\.?\d*)\s*mm', full_text)
        if mm_match:
            result['lower_midline_mm'] = mm_match.group(1)
    
    # 8. 颌体
    if '上颌' in full_text and ('正常' in full_text or '前突' in full_text or '后缩' in full_text):
        if '前突' in full_text:
            result['maxilla'] = '前突'
        elif '后缩' in full_text:
            result['maxilla'] = '后缩'
        elif '正常' in full_text:
            result['maxilla'] = '正常'
    
    if '下颌' in full_text and ('正常' in full_text or '前突' in full_text or '后缩' in full_text):
        if '前突' in full_text:
            result['mandible'] = '前突'
        elif '后缩' in full_text:
            result['mandible'] = '后缩'
        elif '正常' in full_text:
            result['mandible'] = '正常'
    
    # 9. 面部信息（增强版：支持多种面部字段）
    # 面部对称性
    if '面部' in full_text or '面郜' in full_text or '颊部' in full_text:
        if '对称' in full_text:
            result['facial_symmetry'] = '对称'
        elif '左偏' in full_text or '颊左偏' in full_text or '左侧' in full_text:
            result['facial_symmetry'] = '颊左偏'
        elif '右偏' in full_text or '颊右偏' in full_text or '右侧' in full_text:
            result['facial_symmetry'] = '颊右偏'
        elif '不对称' in full_text or '颊部不对称' in full_text:
            # 提取具体的偏斜方向
            if '左' in full_text:
                result['facial_symmetry'] = '颊左偏'
            elif '右' in full_text:
                result['facial_symmetry'] = '颊右偏'
            else:
                # 如果只是说不对称但没有具体方向，可能需要进一步处理
                result['facial_symmetry'] = '不对称'
        
        # 提取偏移量（mm）
        mm_match = re.search(r'面部.*?(\d+\.?\d*)\s*mm', full_text)
        if mm_match:
            result['facial_symmetry_mm'] = mm_match.group(1)
    
    # 侧貌
    if '侧貌' in full_text:
        if '偏凹' in full_text or '凹' in full_text:
            # 可以提取侧貌信息，但MedicalRecord模型中可能没有对应字段
            pass  # 如果需要，可以添加到other_notes
    
    # 面中1/3
    if '面中1/3' in full_text or '面中三分之一' in full_text or '面中' in full_text:
        if '正常' in full_text:
            result['middle_third'] = '正常'
        elif '凹陷' in full_text:
            result['middle_third'] = '凹陷'
        elif '过突' in full_text or '突出' in full_text:
            result['middle_third'] = '过突'
    
    # 面下1/3
    if '面下1/3' in full_text or '面下三分之一' in full_text or '面下' in full_text:
        if '正常' in full_text:
            result['lower_third'] = '正常'
        elif '过短' in full_text or '较短' in full_text or '短' in full_text:
            result['lower_third'] = '过短'
        elif '过长' in full_text or '较长' in full_text or '长' in full_text:
            result['lower_third'] = '过长'
    
    # 颏唇沟（注意OCR可能识别为"颏屑沟"）
    if '颏唇沟' in full_text or '颏屑沟' in full_text or '颊唇沟' in full_text or '唇沟' in full_text:
        if '无' in full_text or '不明显' in full_text:
            result['nasolabial_fold'] = '无'
        elif '明显' in full_text or '有' in full_text or '深' in full_text:
            if '深' in full_text:
                result['nasolabial_fold'] = '明显'  # "深"对应"明显"
            else:
                result['nasolabial_fold'] = '明显'
    
    # 开唇露齿
    if '开唇露齿' in full_text or '露齿' in full_text:
        if '无' in full_text:
            result['lip_incompetence'] = '无'
        elif '轻' in full_text or '轻度' in full_text:
            result['lip_incompetence'] = '轻'
        elif '中' in full_text or '中度' in full_text:
            result['lip_incompetence'] = '中'
        elif '重' in full_text or '重度' in full_text:
            result['lip_incompetence'] = '重'
    
    # 露龈微笑
    if '露龈微笑' in full_text or '示齿' in full_text:
        if '无' in full_text or '不明显' in full_text:
            result['buccal_fossa'] = '无'  # 如果模型中有这个字段，如果没有可以用其他字段
        elif '有' in full_text or '明显' in full_text or '稍不足' in full_text:
            result['buccal_fossa'] = '明显'
    
    # 10. 错𬌗牙齿（增强版：支持"牙合"替代"𬌗"，支持多种格式）
    # 反𬌗
    if '反𬌗' in normalized_text or '反牙合' in normalized_text or '反合' in normalized_text:
        # 尝试提取冒号后的内容
        crossbite_patterns = [
            r'反[𬌗合牙合][：:\s]+([^\n]+)',
            r'反[𬌗合牙合][：:]\s*([^\n]+)',
        ]
        crossbite_text = None
        for pattern in crossbite_patterns:
            match = re.search(pattern, normalized_text)
            if match:
                crossbite_text = match.group(1).strip()
                # 如果包含"(-"或"-)"表示无，不填写
                if crossbite_text and not re.search(r'\([-\s]*\)|[-]', crossbite_text):
                    result['crossbite'] = crossbite_text[:200]
                    break
        # 如果没找到标准格式，检查是否有"反𬌗"关键词但值为空或"-"
        if 'crossbite' not in result and '反' in normalized_text:
            # 如果明确标注为"-"或"(-)"，不填写（表示无）
            if not re.search(r'反[𬌗合牙合].*?[\(（]\s*[-]\s*[\)）]', normalized_text):
                # 尝试提取反𬌗所在行的后续内容
                for line in full_text.split('\n'):
                    normalized_line = line.replace('牙合', '𬌗')
                    if '反' in normalized_line and ('𬌗' in normalized_line or '合' in normalized_line):
                        # 提取冒号后的内容
                        match = re.search(r'反[𬌗合牙合][：:\s]*([^\n]+)', normalized_line)
                        if match:
                            text = match.group(1).strip()
                            if text and not re.search(r'\([-\s]*\)|^[-]\s*$', text):
                                result['crossbite'] = text[:200]
                                break
    
    # 下颌后退
    if '下颌后退' in full_text:
        retrusion_match = re.search(r'下颌后退[：:\s]*([^\n]+)', full_text)
        if retrusion_match:
            retrusion_text = retrusion_match.group(1).strip()
            if '可' in retrusion_text or '是' in retrusion_text or '有' in retrusion_text:
                result['mandibular_retrusion'] = '可'
            elif '否' in retrusion_text or '无' in retrusion_text or '不' in retrusion_text:
                result['mandibular_retrusion'] = '否'
    
    # 锁𬌗（支持"牙合"替代"𬌗"）
    if '锁𬌗' in normalized_text or '锁牙合' in normalized_text or '锁合' in normalized_text or '正锁𬌗' in normalized_text or '正锁牙合' in normalized_text:
        scissors_patterns = [
            r'(正)?锁[𬌗合牙合][：:\s]+([^\n]+)',
        ]
        for pattern in scissors_patterns:
            match = re.search(pattern, normalized_text)
            if match:
                scissors_text = match.group(2) if match.lastindex >= 2 else match.group(1)
                if scissors_text:
                    scissors_text = scissors_text.strip()
                    if not re.search(r'\([-\s]*\)|^[-]\s*$', scissors_text):
                        result['scissors_bite'] = scissors_text[:200]
                        break
    
    # 多生牙（支持"牙合"替代"𬌗"）
    if '多生牙' in full_text or '额外牙' in full_text:
        supernumerary_match = re.search(r'多生牙[：:\s]*([^\n]+)', full_text)
        if supernumerary_match:
            supernumerary_text = supernumerary_match.group(1).strip()
            if not re.search(r'\([-\s]*\)|^[-]\s*$', supernumerary_text):
                result['supernumerary_teeth'] = supernumerary_text[:200]
    
    # 先天缺失
    if '先天缺失' in full_text or '先天性缺失' in full_text:
        missing_match = re.search(r'先天缺失[：:\s]*([^\n]+)', full_text)
        if missing_match:
            missing_text = missing_match.group(1).strip()
            if not re.search(r'\([-\s]*\)|^[-]\s*$', missing_text):
                result['congenital_missing'] = missing_text[:200]
    
    # 发育不良
    if '发育不良' in full_text or '发育异常' in full_text:
        hypoplasia_match = re.search(r'发育不良[：:\s]*([^\n]+)', full_text)
        if hypoplasia_match:
            hypoplasia_text = hypoplasia_match.group(1).strip()
            if hypoplasia_text and not re.search(r'\([-\s]*\)|^[-]\s*$', hypoplasia_text):
                result['hypoplasia'] = hypoplasia_text[:200]
    
    # 扭转（从发育不良或错𬌗牙齿部分提取）
    if '扭转' in full_text:
        rotation_match = re.search(r'(\d+\s*)?扭转[：:\s]*([^\n]+)', full_text)
        if rotation_match:
            rotation_text = rotation_match.group(2) if rotation_match.lastindex >= 2 else rotation_match.group(1)
            if rotation_text:
                result['rotation'] = rotation_text.strip()[:200]
        # 如果没有标准格式，尝试提取包含扭转的行
        elif re.search(r'\d+.*?扭转', full_text):
            # 提取数字和"扭转"的组合（如"21扭转"）
            match = re.search(r'(\d+\s*扭转[^\n]*)', full_text)
            if match:
                result['rotation'] = match.group(1).strip()[:200]
    
    if '关节检查' in full_text:
        joint_match = re.search(r'关节检查[：:]\s*([^\n]+)', full_text)
        if joint_match:
            result['joint_examination'] = joint_match.group(1).strip()[:500]
    
    # 如果有其他备注信息，可以提取到other_notes
    if not result.get('other_notes') and len(full_text) > 50:
        # 提取一些关键词后面的内容作为备注
        other_keywords = ['备注', '其他', '说明', '补充']
        for keyword in other_keywords:
            if keyword in full_text:
                other_match = re.search(f'{keyword}[：:]\s*([^\n]+)', full_text)
                if other_match:
                    result['other_notes'] = other_match.group(1).strip()[:500]
                    break
    
    print(f"[OCR解析] 提取到 {len(result)} 个字段: {list(result.keys())}")
    return result

