"""
大模型工具模块 - 使用大模型处理OCR识别结果，自动填充病历表单
支持多种大模型API：OpenAI、Claude、通义千问、文心一言等
"""
import os
import json
import re
from typing import Dict, Any, Optional

# 尝试加载.env文件（如果python-dotenv已安装）
try:
    from dotenv import load_dotenv
    basedir = os.path.dirname(os.path.dirname(__file__))
    env_path = os.path.join(basedir, '.env')
    if os.path.exists(env_path):
        load_dotenv(env_path)
except ImportError:
    pass  # python-dotenv未安装，使用系统环境变量

# 大模型配置（从环境变量读取）
LLM_PROVIDER = os.getenv('LLM_PROVIDER', 'openai')  # openai, claude, qwen, wenxin
LLM_API_KEY = os.getenv('LLM_API_KEY', '')
LLM_BASE_URL = os.getenv('LLM_BASE_URL', '')  # 自定义API地址（用于国内API）

def call_llm_api(prompt: str, system_prompt: str = None, max_tokens: int = 2000) -> Optional[str]:
    """
    调用大模型API
    
    Args:
        prompt: 用户提示词
        system_prompt: 系统提示词
        max_tokens: 最大输出token数
    
    Returns:
        API返回的文本内容，失败返回None
    """
    if not LLM_API_KEY:
        print("[LLM] ⚠️ 未配置LLM_API_KEY，跳过大模型处理")
        return None
    
    try:
        if LLM_PROVIDER == 'openai':
            return _call_openai(prompt, system_prompt, max_tokens)
        elif LLM_PROVIDER == 'claude':
            return _call_claude(prompt, system_prompt, max_tokens)
        elif LLM_PROVIDER == 'qwen':
            return _call_qwen(prompt, system_prompt, max_tokens)
        elif LLM_PROVIDER == 'wenxin':
            return _call_wenxin(prompt, system_prompt, max_tokens)
        else:
            print(f"[LLM] ❌ 不支持的大模型提供商: {LLM_PROVIDER}")
            return None
    except Exception as e:
        print(f"[LLM] ❌ 调用大模型API失败: {type(e).__name__}: {e}")
        import traceback
        print(f"[LLM] 错误堆栈:\n{traceback.format_exc()}")
        return None

def _call_openai(prompt: str, system_prompt: str = None, max_tokens: int = 2000) -> Optional[str]:
    """调用OpenAI API"""
    try:
        import openai
        
        # 设置API密钥和基础URL
        client = openai.OpenAI(
            api_key=LLM_API_KEY,
            base_url=LLM_BASE_URL if LLM_BASE_URL else None
        )
        
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        response = client.chat.completions.create(
            model=os.getenv('LLM_MODEL', 'gpt-4o-mini'),
            messages=messages,
            max_tokens=max_tokens,
            temperature=0.3  # 降低温度，提高准确性
        )
        
        return response.choices[0].message.content
    except ImportError:
        print("[LLM] ❌ 未安装openai库，请运行: pip install openai")
        return None

def _call_claude(prompt: str, system_prompt: str = None, max_tokens: int = 2000) -> Optional[str]:
    """调用Claude API (Anthropic)"""
    try:
        import anthropic
        
        client = anthropic.Anthropic(api_key=LLM_API_KEY)
        
        # Claude使用system参数
        system = system_prompt if system_prompt else ""
        
        message = client.messages.create(
            model=os.getenv('LLM_MODEL', 'claude-3-5-sonnet-20241022'),
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": "user", "content": prompt}]
        )
        
        return message.content[0].text
    except ImportError:
        print("[LLM] ❌ 未安装anthropic库，请运行: pip install anthropic")
        return None

def _call_qwen(prompt: str, system_prompt: str = None, max_tokens: int = 2000) -> Optional[str]:
    """调用通义千问API（阿里云）"""
    try:
        import dashscope
        from dashscope import Generation
        
        dashscope.api_key = LLM_API_KEY
        
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        model_name = os.getenv('LLM_MODEL', 'qwen-turbo')
        print(f"[LLM] 📞 调用通义千问API，模型: {model_name}")
        
        response = Generation.call(
            model=model_name,
            messages=messages,
            max_tokens=max_tokens,
            temperature=0.3
        )
        
        if response.status_code == 200:
            content = response.output.choices[0].message.content
            print(f"[LLM] ✅ 通义千问API调用成功，返回长度: {len(content)}字符")
            return content
        else:
            error_msg = response.message if hasattr(response, 'message') else f"状态码: {response.status_code}"
            print(f"[LLM] ❌ 通义千问API错误: {error_msg}")
            if hasattr(response, 'request_id'):
                print(f"[LLM] 请求ID: {response.request_id}")
            return None
    except ImportError:
        print("[LLM] ❌ 未安装dashscope库，请运行: pip install dashscope")
        return None
    except Exception as e:
        print(f"[LLM] ❌ 通义千问API调用异常: {type(e).__name__}: {e}")
        import traceback
        print(f"[LLM] 错误堆栈:\n{traceback.format_exc()}")
        return None

def _call_wenxin(prompt: str, system_prompt: str = None, max_tokens: int = 2000) -> Optional[str]:
    """调用文心一言API（百度）"""
    try:
        import requests
        
        # 文心一言需要access_token
        # 这里简化处理，实际需要先获取access_token
        access_token = LLM_API_KEY  # 假设LLM_API_KEY存储的是access_token
        
        url = f"https://aip.baidubce.com/rpc/2.0/ai_custom/v1/wenxinworkshop/chat/completions?access_token={access_token}"
        
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        payload = {
            "messages": messages,
            "max_output_tokens": max_tokens,
            "temperature": 0.3
        }
        
        response = requests.post(url, json=payload, timeout=30)
        response.raise_for_status()
        result = response.json()
        
        if 'result' in result:
            return result['result']
        else:
            print(f"[LLM] ❌ 文心一言API错误: {result}")
            return None
    except ImportError:
        print("[LLM] ❌ 未安装requests库，请运行: pip install requests")
        return None

def parse_ocr_to_medical_record(ocr_text: str) -> Dict[str, Any]:
    """
    使用大模型解析OCR文本，提取病历结构化信息
    
    Args:
        ocr_text: OCR识别的完整文本
    
    Returns:
        结构化的病历数据字典
    """
    if not ocr_text or not ocr_text.strip():
        print("[LLM] ⚠️ OCR文本为空，跳过解析")
        return {}
    
    # 构建系统提示词
    system_prompt = """你是一位专业的正畸医疗信息提取专家。请从OCR识别的病历文本中提取结构化信息，并返回JSON格式。

请仔细分析文本内容，严格按照提供的JSON结构提取信息。对于每个字段：
- 只提取文本中明确提到的信息，不要猜测或编造
- 对于选择题（如"选项"字段），请返回具体选项值（如"有"/"无"、"是"/"否"、"男"/"女"等）
- 对于日期，请保持原格式（如"2025-10-23"）
- 对于数值，请提取具体数字（如"2mm"、"11岁4月"、"II°"等）
- 对于牙位，请提取具体牙位（如"21"表示左上1号牙）
- 如果某项信息在文本中找不到，请返回空字符串""或null
- 返回的JSON必须格式正确，可以被解析
- 请尽量提取所有能识别到的详细信息

请直接返回JSON对象，不要包含其他说明文字。"""

    # 构建用户提示词（使用与 medical_record.html 一致的英文字段名）
    user_prompt = f"""请从以下OCR识别的病历文本中提取结构化信息：

{ocr_text}

请返回JSON格式，严格按照以下字段结构（使用英文字段名，与表单字段名一致）：
{{
  "basic_info": {{
    "hospital_name": "",
    "internal_record_id": "",
    "doctor_name": "",
    "patient_name": "",
    "gender": "男/女",
    "age": "",
    "birth_date": "",
    "ethnicity": "",
    "occupation": "",
    "phone": "",
    "address": "",
    "visit_date": ""
  }},
  "chief_complaint": "患者因\"________________________（如：牙齿排列不齐X年，影响美观/咬合；前牙反颌，咀嚼不适等）\"就诊，要求正畸治疗，病程______年/月",
  "present_illness": {{
    "onset_time": "",
    "initial_manifestation": "",
    "progress": "逐渐加重/无明显变化/时轻时重",
    "progress_detail": "",
    "treatment": {{
      "time": "",
      "method": "",
      "effect": ""
    }},
    "concomitant": {{
      "have": "有/无",
      "detail": ""
    }},
    "hygiene": {{
      "brush_freq": "",
      "brush_method": "",
      "use_floss": "是/否"
    }},
    "treatment_have": "有/无"
  }},
  "past_history": {{
    "systemic": {{
      "have": "有/无",
      "detail": "",
      "treatment": ""
    }},
    "allergy": {{
      "have": "有/无",
      "allergen": "",
      "reaction": ""
    }},
    "infection": {{
      "have": "有/无",
      "detail": ""
    }},
    "surgery": {{
      "have": "有/无",
      "name": "",
      "time": "",
      "recovery": ""
    }},
    "trauma": {{
      "have": "有/无",
      "site": "",
      "time": "",
      "recovery": ""
    }},
    "ent": {{
      "have": "有/无",
      "disease": "",
      "dx_time": "",
      "tx": "药物治疗/手术治疗/未治疗",
      "surgery_name": "",
      "surgery_time": "",
      "status": "已痊愈/症状缓解/仍有症状",
      "status_detail": ""
    }},
    "oral_history": {{
      "caries": {{
        "have": "有/无",
        "teeth": "",
        "method": "",
        "time": ""
      }},
      "perio": {{
        "have": "有/无",
        "dx": "",
        "tx": "",
        "time": "",
        "status": ""
      }},
      "extraction": {{
        "have": "有/无",
        "teeth": "",
        "reason": "",
        "time": ""
      }},
      "prosthesis": {{
        "have": "有/无",
        "teeth": "",
        "type": "",
        "time": ""
      }},
      "implant": {{
        "have": "有/无",
        "teeth": "",
        "time": ""
      }},
      "other": {{
        "have": "有/无",
        "detail": ""
      }}
    }},
    "bad_habits": {{
      "oral_breathe": {{
        "have": "有/无",
        "start": "",
        "duration": "",
        "freq": "偶尔/经常/持续",
        "corrected": "是/否",
        "corrected_time": "",
        "cause": ""
      }},
      "sucking": {{
        "have": "有/无",
        "item": "",
        "start": "",
        "duration": "",
        "freq": "偶尔/经常",
        "corrected": "是/否"
      }},
      "lips_cheek": {{
        "have": "有/无",
        "type": "咬上唇/咬下唇/咬颊",
        "start": "",
        "duration": "",
        "freq": "偶尔/经常",
        "corrected": "是/否"
      }},
      "tongue": {{
        "have": "有/无",
        "site": "前牙区/后牙区",
        "start": "",
        "duration": "",
        "freq": "偶尔/经常",
        "corrected": "是/否"
      }},
      "chewing": {{
        "have": "有/无",
        "side": "左侧/右侧",
        "reason": "龋齿疼痛/缺牙/不明",
        "duration": "",
        "corrected": "是/否"
      }},
      "other": {{
        "have": "有/无",
        "detail": "",
        "start": "",
        "duration": "",
        "corrected": "是/否"
      }}
    }}
  }},
  "family_history": {{
    "malocclusion": {{
      "have": "有/无",
      "relation": "",
      "type": ""
    }},
    "genetic": {{
      "have": "有/无",
      "name": "",
      "mode": ""
    }}
  }},
  "intraoral_examination": {{
    "oral_hygiene": "好/一般/差/极差",
    "dental_calculus": "+/++/+++",
    "soft_plaque": "少量/中量/大量",
    "gingival_color": "正常（粉红色）/暗红/鲜红/苍白",
    "gingival_color_teeth": "",
    "gingival_shape": "正常/肿胀/增生/萎缩",
    "gingival_shape_teeth": "",
    "gingival_shape_exposure": "",
    "gingival_texture": "坚韧/松软/脆弱",
    "gingival_texture_teeth": "",
    "gingival_bleeding": "无出血/点状出血/片状出血",
    "gingival_bleeding_teeth": "",
    "gingival_bleeding_index": "",
    "gingival_pus": "有/无",
    "gingival_pus_teeth": "",
    "gingival_pus_nature": "稀薄/黏稠",
    "tooth_mobility": "",
    "dentition_type": "恒牙列/混合牙列/乳牙列",
    "occlusion_type": "恒/替/乳",
    "dentition_completeness": "恒牙列齐全/乳牙滞留/恒牙萌出不全/多生牙/缺失牙",
    "retained_deciduous_teeth": "",
    "unerupted_teeth": "",
    "unerupted_reason": "",
    "supernumerary_teeth": "",
    "supernumerary_shape": "",
    "missing_teeth": "",
    "missing_reason": "",
    "decayed_teeth": "",
    "upper_arrangement": "整齐/拥挤/间隙",
    "lower_arrangement": "整齐/拥挤/间隙",
    "upper_crowding_mm": "",
    "upper_spacing_mm": "",
    "lower_crowding_mm": "",
    "lower_spacing_mm": "",
    "molar_relationship_left": "中性/近中超一个牙尖/近中尖对尖/完全近中/中性偏近中/远中超一个牙尖/远中尖对尖/完全远中/中性偏远中",
    "molar_relationship_right": "中性/近中超一个牙尖/近中尖对尖/完全近中/中性偏近中/远中超一个牙尖/远中尖对尖/完全远中/中性偏远中",
    "canine_relationship_left": "近中/中性/远中",
    "canine_relationship_right": "近中/中性/远中",
    "occlusal_curve": "",
    "anterior_overbite": "I°/II°/III°",
    "gingival_bite": "-/+",
    "anterior_overjet_type": "反颌/深覆盖",
    "anterior_overjet_mm": "",
    "upper_arch_width": "正常/宽/窄",
    "lower_arch_width": "正常/宽/窄",
    "occlusal_curve_depth": "",
    "occlusal_curve_depth_arch": "",
    "upper_midline": "左/右",
    "upper_midline_mm": "",
    "lower_midline": "左/右",
    "lower_midline_mm": "",
    "keratinized_gum": "薄龈型/厚龈型",
    "crossbite": "",
    "mandibular_retrusion": "可/否",
    "scissors_bite": "",
    "reverse_scissors_bite": "",
    "congenital_missing": "",
    "hypoplasia": "",
    "labial_buccal": "",
    "lingual_palatal": "",
    "supraposition": "",
    "infraposition": "",
    "transposition": ""
  }},
  "facial_examination": {{
    "frontal": {{
      "eo_frontal": "对称/不对称",
      "eo_frontal_detail": ""
    }},
    "proportion": {{
      "middle_third": "协调/凹陷/前突/过长/过短",
      "lower_third": "协调/前突/过长/过短"
    }},
    "eo_profile": "直面型/凸面型（轻度）/凸面型（中度）/凸面型（重度）/凹面型（轻度）/凹面型（中度）/凹面型（重度）",
    "lip": {{
      "eo_lip": "正常/厚唇/薄唇/唇短缩/唇闭合不全",
      "eo_lip_mm": ""
    }},
    "mentolabial": {{
      "eo_mentolabial": "深/不明显/平坦/闭嘴紧张",
      "eo_mentolabial_fossa": "无/浅/深"
    }},
    "lip_teeth": {{
      "eo_lip_teeth_static": "唇覆盖牙冠1/3/唇覆盖过多/唇覆盖不足",
      "eo_lip_teeth_static_mm": "",
      "eo_lip_teeth_dynamic": "露齿正常（暴露牙冠1/2-2/3）/露龈微笑（轻度）/露龈微笑（中度）/露龈微笑（重度）/露齿过少",
      "eo_lip_teeth_dynamic_mm": ""
    }},
    "tmj": {{
      "tenderness": {{
        "tmj_tenderness": "无压痛/有压痛",
        "tmj_tenderness_site": "左侧/右侧/双侧",
        "tmj_tenderness_degree": "轻度/中度/重度"
      }},
      "tmj_mouth_open": "",
      "tmj_mouth_type": "正常（直线）/偏斜/绞锁",
      "tmj_mouth_side": "左侧/右侧",
      "tmj_mouth_distance": "",
      "click": {{
        "tmj_click": "无/有",
        "tmj_click_side": "左侧/右侧/双侧",
        "tmj_click_time": "开口时/闭口时/全程",
        "tmj_click_nature": "清脆/沉闷"
      }}
    }}
  }},
  "auxiliary_examination": {{
    "ceph": {{
      "date": "",
      "note": ""
    }},
    "opg": {{
      "date": "",
      "root_resorption": {{
        "have": "有/无",
        "teeth": "",
        "degree": "轻度/中度/重度"
      }},
      "impacted": {{
        "have": "有/无",
        "teeth": ""
      }},
      "bone_lesion": {{
        "have": "有/无",
        "detail": ""
      }},
      "periodontal_bone": ""
    }},
    "cbct": "",
    "other": ""
  }},
  "diagnosis": {{
    "primary_diagnosis": "",
    "secondary_diagnosis": ""
  }},
  "treatment_plan": {{
    "goal": "",
    "appliance": {{
      "types": "",
      "fixed_types": "",
      "mixed_detail": ""
    }},
    "extraction": {{
      "have": "是/否",
      "teeth": "",
      "reason": ""
    }},
    "auxiliary": {{
      "have": "有/无",
      "detail": "",
      "start": "",
      "end": ""
    }},
    "duration": {{
      "months": "",
      "start": "",
      "end": ""
    }}
  }}
}}"""

    print("[LLM] 🚀 开始调用大模型解析OCR文本...")
    print(f"[LLM] 📝 OCR文本长度: {len(ocr_text)}字符")
    
    response = call_llm_api(user_prompt, system_prompt, max_tokens=3000)
    
    if not response:
        print("[LLM] ❌ 大模型API调用失败")
        return {}
    
    print(f"[LLM] ✅ 大模型返回结果（长度: {len(response)}字符）")
    print(f"[LLM] 📄 返回完整内容:")
    print(response)
    print("[LLM] " + "=" * 60)
    
    # 尝试从响应中提取JSON
    try:
        # 移除可能的markdown代码块标记
        response = response.strip()
        if response.startswith('```json'):
            response = response[7:]
        elif response.startswith('```'):
            response = response[3:]
        if response.endswith('```'):
            response = response[:-3]
        response = response.strip()
        
        # 解析JSON
        parsed_data = json.loads(response)
        print("[LLM] ✅ JSON解析成功")
        return parsed_data
    except json.JSONDecodeError as e:
        print(f"[LLM] ❌ JSON解析失败: {e}")
        print(f"[LLM] 响应内容: {response[:500]}...")
        
        # 尝试使用正则表达式提取JSON
        json_match = re.search(r'\{.*\}', response, re.DOTALL)
        if json_match:
            try:
                parsed_data = json.loads(json_match.group())
                print("[LLM] ✅ 使用正则表达式提取JSON成功")
                return parsed_data
            except:
                pass
        
        return {}

def format_medical_record_data(parsed_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    将大模型解析的数据格式化为数据库字段格式
    现在 prompt 使用与 medical_record.html 一致的英文字段名，直接映射即可
    
    Args:
        parsed_data: 大模型解析的原始数据（使用英文字段名，与表单字段名一致）
    
    Returns:
        格式化后的数据，可直接用于数据库更新
    """
    formatted = {}
    
    # 基本信息（扁平结构）
    if 'basic_info' in parsed_data:
        basic = parsed_data['basic_info']
        if isinstance(basic, dict):
            formatted.update({
                'hospital_name': basic.get('hospital_name', '') or '',
                'internal_record_id': basic.get('internal_record_id', '') or '',
                'doctor_name': basic.get('doctor_name', '') or '',
                'patient_name': basic.get('patient_name', '') or '',
                'gender': basic.get('gender', '') or '',
                'age': basic.get('age', '') or '',
                'birth_date': basic.get('birth_date', '') or '',
                'ethnicity': basic.get('ethnicity', '') or '',
                'occupation': basic.get('occupation', '') or '',
                'phone': basic.get('phone', '') or '',
                'address': basic.get('address', '') or '',
                'visit_date': basic.get('visit_date', '') or '',
            })
    
    # 主诉（字符串）
    if 'chief_complaint' in parsed_data:
        formatted['chief_complaint'] = parsed_data.get('chief_complaint', '') or ''
        # 尝试提取病程
        if '病程' in formatted['chief_complaint']:
            try:
                formatted['disease_duration'] = formatted['chief_complaint'].split('病程')[1].split('年/月')[0].strip()
            except:
                pass
    
    # 现病史（JSON格式存储）
    if 'present_illness' in parsed_data:
        pi = parsed_data['present_illness']
        if isinstance(pi, dict):
            formatted['present_illness'] = json.dumps(pi, ensure_ascii=False)
        else:
            formatted['present_illness'] = str(pi) or ''
    
    # 既往史（JSON格式存储）
    if 'past_history' in parsed_data:
        ph = parsed_data['past_history']
        if isinstance(ph, dict):
            formatted['past_history'] = json.dumps(ph, ensure_ascii=False)
        else:
            formatted['past_history'] = str(ph) or ''
    
    # 家族史（JSON格式存储）
    if 'family_history' in parsed_data:
        fh = parsed_data['family_history']
        if isinstance(fh, dict):
            formatted['family_history'] = json.dumps(fh, ensure_ascii=False)
        else:
            formatted['family_history'] = str(fh) or ''
    
    # 口腔内检查（扁平结构，直接映射）
    if 'intraoral_examination' in parsed_data:
        intraoral = parsed_data['intraoral_examination']
        if isinstance(intraoral, dict):
            for key, value in intraoral.items():
                if value:
                    formatted[key] = value if isinstance(value, str) else str(value)
    
    # 口腔外检查（JSON格式存储，同时提取扁平字段以便自动填充）
    if 'facial_examination' in parsed_data:
        fe = parsed_data['facial_examination']
        if isinstance(fe, dict):
            formatted['facial_examination'] = json.dumps(fe, ensure_ascii=False)
            
            # 提取扁平字段（与 HTML 表单字段名匹配）
            # frontal
            if 'frontal' in fe and isinstance(fe['frontal'], dict):
                frontal = fe['frontal']
                formatted['eo_frontal'] = frontal.get('eo_frontal', '') or ''
                formatted['eo_frontal_detail'] = frontal.get('eo_frontal_detail', '') or ''
            
            # proportion
            if 'proportion' in fe and isinstance(fe['proportion'], dict):
                proportion = fe['proportion']
                formatted['middle_third'] = proportion.get('middle_third', '') or ''
                formatted['lower_third'] = proportion.get('lower_third', '') or ''
            
            # profile
            if 'eo_profile' in fe:
                formatted['eo_profile'] = fe.get('eo_profile', '') or ''
            
            # lip
            if 'lip' in fe and isinstance(fe['lip'], dict):
                lip = fe['lip']
                formatted['eo_lip'] = lip.get('eo_lip', '') or ''
                formatted['eo_lip_mm'] = lip.get('eo_lip_mm', '') or ''
            
            # mentolabial
            if 'mentolabial' in fe and isinstance(fe['mentolabial'], dict):
                mentolabial = fe['mentolabial']
                formatted['eo_mentolabial'] = mentolabial.get('eo_mentolabial', '') or ''
                formatted['eo_mentolabial_fossa'] = mentolabial.get('eo_mentolabial_fossa', '') or ''
            
            # lip_teeth
            if 'lip_teeth' in fe and isinstance(fe['lip_teeth'], dict):
                lip_teeth = fe['lip_teeth']
                formatted['eo_lip_teeth_static'] = lip_teeth.get('eo_lip_teeth_static', '') or ''
                formatted['eo_lip_teeth_static_mm'] = lip_teeth.get('eo_lip_teeth_static_mm', '') or ''
                formatted['eo_lip_teeth_dynamic'] = lip_teeth.get('eo_lip_teeth_dynamic', '') or ''
                formatted['eo_lip_teeth_dynamic_mm'] = lip_teeth.get('eo_lip_teeth_dynamic_mm', '') or ''
            
            # tmj
            if 'tmj' in fe and isinstance(fe['tmj'], dict):
                tmj = fe['tmj']
                if 'tenderness' in tmj and isinstance(tmj['tenderness'], dict):
                    tenderness = tmj['tenderness']
                    formatted['tmj_tenderness'] = tenderness.get('tmj_tenderness', '') or ''
                    formatted['tmj_tenderness_site'] = tenderness.get('tmj_tenderness_site', '') or ''
                    formatted['tmj_tenderness_degree'] = tenderness.get('tmj_tenderness_degree', '') or ''
                formatted['tmj_mouth_open'] = tmj.get('tmj_mouth_open', '') or ''
                formatted['tmj_mouth_type'] = tmj.get('tmj_mouth_type', '') or ''
                formatted['tmj_mouth_side'] = tmj.get('tmj_mouth_side', '') or ''
                formatted['tmj_mouth_distance'] = tmj.get('tmj_mouth_distance', '') or ''
                if 'click' in tmj and isinstance(tmj['click'], dict):
                    click = tmj['click']
                    formatted['tmj_click'] = click.get('tmj_click', '') or ''
                    formatted['tmj_click_side'] = click.get('tmj_click_side', '') or ''
                    formatted['tmj_click_time'] = click.get('tmj_click_time', '') or ''
                    formatted['tmj_click_nature'] = click.get('tmj_click_nature', '') or ''
        else:
            formatted['facial_examination'] = str(fe) or ''
    
    # 辅助检查（JSON格式存储）
    if 'auxiliary_examination' in parsed_data:
        aux = parsed_data['auxiliary_examination']
        if isinstance(aux, dict):
            formatted['auxiliary_examination'] = json.dumps(aux, ensure_ascii=False)
        else:
            formatted['auxiliary_examination'] = str(aux) or ''
    
    # 诊断（扁平结构）
    if 'diagnosis' in parsed_data:
        diag = parsed_data['diagnosis']
        if isinstance(diag, dict):
            formatted['primary_diagnosis'] = diag.get('primary_diagnosis', '') or ''
            formatted['secondary_diagnosis'] = diag.get('secondary_diagnosis', '') or ''
    
    # 治疗计划（JSON格式存储）
    if 'treatment_plan' in parsed_data:
        tp = parsed_data['treatment_plan']
        if isinstance(tp, dict):
            formatted['treatment_plan'] = json.dumps(tp, ensure_ascii=False)
        else:
            formatted['treatment_plan'] = str(tp) or ''
    
    # 移除空值
    formatted = {k: v for k, v in formatted.items() if v}
    return formatted

