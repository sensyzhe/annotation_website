/**
 * 口腔图片标注系统
 * 支持牙位、牙体疾病、牙周疾病、修复体、发育异常、牙列异常的标注
 * 使用ES5语法以避免兼容性问题
 */

// 字段名到中文标签的统一映射（与表单定义保持一致）
var FIELD_LABEL_MAP = {
    // 通用字段
    'tooth_position': '牙位',
    'notes': '备注',
    
    // 牙体疾病字段
    'disease_type': '疾病类型',
    'caries_degree': '病变程度',
    'defect_range': '缺损范围',
    'defect_cause': '缺损原因',
    'tetracycline_degree': '着色程度',
    'tetracycline_range': '着色范围',
    'fluorosis_degree': '病变程度',
    'fluorosis_range': '病变范围',
    'wear_degree': '磨损程度',
    
    // 牙周疾病字段
    'periodontal_disease_type': '疾病类型',
    'gingivitis_degree': '炎症程度',
    'gingivitis_color': '颜色',
    'gingivitis_morphology': '形态',
    'recession_location': '退缩部位',
    'recession_degree': '退缩程度',
    'root_exposure': '牙根暴露情况',
    
    // 修复体字段
    'restoration_type': '修复体类型',
    'restoration_material': '修复材料',
    'restoration_location': '修复位置',
    
    // 发育异常字段
    'anomaly_type': '异常类型',
    'anomaly_category': '异常类别',
    'eruption_status': '萌出状态',
    'eruption_delay': '萌出延迟',
    'shedding_status': '脱落情况',
    'ectopic_direction': '异位方向',
    'has_impaction': '有阻生',
    'impaction_position': '阻生位置',
    'impaction_degree': '阻生程度',
    
    // 牙列异常字段
    'dentition_type': '异常类型',
    'crowding_degree': '拥挤程度',
    'spacing_degree': '稀疏程度',
    'crossbite_degree': '反合程度',
    'overjet_degree': '深覆盖程度',
    'overbite_degree': '深覆合程度'
};

// 选项值到中文的映射（与表单选项保持一致）
var FIELD_VALUE_MAP = {
    // 疾病类型
    'disease_type': {
        'caries': '龋齿',
        'defect': '牙体缺损',
        'tetracycline': '四环素牙',
        'fluorosis': '氟斑牙',
        'demineralization': '牙面脱矿',
        'crack': '釉质裂纹',
        'wear': '磨损'
    },
    
    // 牙周疾病类型
    'periodontal_disease_type': {
        'gingivitis': '牙龈炎症',
        'recession': '牙龈退缩'
    },
    
    // 修复体类型（值本身就是中文，不需要映射）
    
    // 异常类别
    'anomaly_category': {
        'number': '牙齿数目异常',
        'morphology': '牙齿形态异常',
        'eruption': '牙齿萌出异常'
    },
    
    // 异常类型（发育异常）
    'anomaly_type': {
        '多生牙': '多生牙',
        '缺牙': '缺牙',
        '畸形中央尖': '畸形中央尖',
        '牙中牙': '牙中牙',
        '融合牙': '融合牙',
        '双生牙': '双生牙',
        '过小牙': '过小牙',
        '过大牙': '过大牙',
        '萌出过早': '萌出过早',
        '萌出过迟': '萌出过迟',
        '异位萌出': '异位萌出'
    },
    
    // 牙列异常类型
    'dentition_type': {
        'crowding': '牙列拥挤',
        'spacing': '牙列间隙',
        'anterior_crossbite': '前牙反合',
        'deep_overjet': '前牙深覆盖',
        'deep_overbite': '前牙深覆合',
        'posterior_crossbite': '后牙反合',
        'scissor_bite': '后牙锁合'
    }
};

// 获取字段值的中文显示（如果字段值需要转换）
function getFieldValueDisplay(fieldName, fieldValue) {
    if (!fieldValue || fieldValue === '') {
        return fieldValue;
    }
    
    // 如果字段值映射存在，使用映射
    if (FIELD_VALUE_MAP[fieldName] && FIELD_VALUE_MAP[fieldName][fieldValue]) {
        return FIELD_VALUE_MAP[fieldName][fieldValue];
    }
    
    // 否则直接返回原值（可能已经是中文）
    return fieldValue;
}

function OralAnnotationSystem(config) {
    var self = this;
    
    this.canvas = document.getElementById(config.canvasId);
    this.ctx = this.canvas.getContext('2d');
    this.image = document.getElementById(config.imageElementId);
    this.patientId = config.patientId;
    this.oralImageId = config.oralImageId;
    this.saveUrl = config.saveUrl;
    this.loadUrl = config.loadUrl;
    this.completeUrl = config.completeUrl;
    this.redirectUrl = config.redirectUrl; // 完成后的跳转URL
    
    // 标注数据
    this.annotations = [];
    this.currentAnnotationType = 'tooth_position';
    this.currentDentitionType = 'permanent';
    this.selectedAnnotationIndex = -1;
    
    // 绘制模式和状态
    this.drawMode = 'freehand'; // 'polygon' 或 'freehand'
    this.isDrawing = false;
    this.currentPoints = [];
    this.currentPath = []; // 曲线绘制路径
    
    // 颜色映射
    this.colorMap = {
        tooth_position: '#198754',
        tooth_disease: '#dc3545',
        periodontal: '#ffc107',
        restoration: '#17a2b8',
        developmental: '#6c757d',
        dentition: '#343a40'
    };
    
    // 缩放相关状态
    this.imageScale = 1.0;
    this.imagePanX = 0;
    this.imagePanY = 0;
    this.minScale = 0.1;
    this.maxScale = 5.0;
    this.scaleStep = 0.1;
    
    this.init();
}

// 初始化
OralAnnotationSystem.prototype.init = function() {
    this.initCanvas();
    this.initEventListeners();
    this.loadAnnotations();
};

// 初始化Canvas
OralAnnotationSystem.prototype.initCanvas = function() {
    var self = this;
    if (this.image.complete) {
        this.resizeCanvas();
        this.updateImageTransform();
    } else {
        this.image.onload = function() {
            self.resizeCanvas();
            self.updateImageTransform();
        };
    }
    // 初始化缩放事件
    this.initZoomEvents();
};

// 调整Canvas大小
OralAnnotationSystem.prototype.resizeCanvas = function() {
    // Canvas大小使用原始图片尺寸（不使用缩放，因为绘制时会考虑缩放，通过CSS transform显示）
    this.canvas.width = this.image.width;
    this.canvas.height = this.image.height;
    
    // 更新Canvas的CSS样式以匹配图片的显示（包括缩放和偏移）
    this.updateCanvasStyle();
    
    this.redrawCanvas();
};

// 更新Canvas样式以匹配图片的显示
OralAnnotationSystem.prototype.updateCanvasStyle = function() {
    if (!this.canvas || !this.image) return;
    
    // 设置Canvas的transform以匹配图片
    this.canvas.style.transform = `translate(${this.imagePanX}px, ${this.imagePanY}px) scale(${this.imageScale})`;
    this.canvas.style.transformOrigin = '0 0';
};

// 更新图片和Canvas的transform
OralAnnotationSystem.prototype.updateImageTransform = function() {
    if (!this.image) return;
    
    // 更新图片的transform
    this.image.style.transform = `translate(${this.imagePanX}px, ${this.imagePanY}px) scale(${this.imageScale})`;
    this.image.style.transformOrigin = '0 0';
    
    // 更新Canvas的transform
    this.updateCanvasStyle();
};

// 初始化事件监听
OralAnnotationSystem.prototype.initEventListeners = function() {
    var self = this;
    
    // 画布事件
    this.canvas.addEventListener('mousedown', function(e) { self.handleMouseDown(e); });
    this.canvas.addEventListener('mousemove', function(e) { self.handleMouseMove(e); });
    this.canvas.addEventListener('mouseup', function(e) { self.handleMouseUp(e); });
    this.canvas.addEventListener('contextmenu', function(e) { self.handleRightClick(e); });
    
    // 键盘事件
    document.addEventListener('keydown', function(e) { self.handleKeyDown(e); });
    
    // 牙列类型选择
    $('#dentitionType').change(function(e) {
        self.currentDentitionType = $(e.target).val();
        self.updateAttributesPanel();
    });
    
    // 标注类型按钮
    $('.annotation-type-btn').click(function(e) {
        $('.annotation-type-btn').removeClass('active');
        $(e.currentTarget).addClass('active');
        self.currentAnnotationType = $(e.currentTarget).data('type');
        self.updateAttributesPanel();
        self.updateToolIndicator();
        self.resetDrawing();
    });
    
    // 绘制模式切换
    $('input[name="drawMode"]').change(function() {
        self.drawMode = $(this).val();
        self.resetDrawing();
    });
    
    // 初始化属性面板
    this.updateAttributesPanel();
    this.updateToolIndicator();
};

// 处理鼠标按下
OralAnnotationSystem.prototype.handleMouseDown = function(e) {
    if (e.button !== 0) return; // 只处理左键
    
    // 如果不需要绘制，不响应鼠标事件
    if (!this.requiresDrawing()) {
        return;
    }
    
    var coords = this.getCanvasCoords(e);
    
    if (this.drawMode === 'polygon') {
        // 多边形模式
        if (!this.isDrawing) {
            // 开始新的绘制时，清除选中状态，避免影响上一个标注
            this.selectedAnnotationIndex = -1;
            this.isDrawing = true;
            this.currentPoints = [coords];
        } else {
            this.currentPoints.push(coords);
        }
        this.redrawCanvas();
        this.drawCurrentPolygon();
    } else if (this.drawMode === 'freehand') {
        // 曲线绘制模式（类似PPT的曲线功能：点击多个点，自动用曲线连接）
        if (!this.isDrawing) {
            // 开始新的绘制时，清除选中状态，避免影响上一个标注
            this.selectedAnnotationIndex = -1;
            this.isDrawing = true;
            this.currentPath = [coords];
        } else {
            // 添加新点
            this.currentPath.push(coords);
        }
        this.redrawCanvas();
        this.drawCurrentPath();
    }
};

// 处理鼠标移动
OralAnnotationSystem.prototype.handleMouseMove = function(e) {
    // 如果不需要绘制，不响应鼠标事件
    if (!this.requiresDrawing()) {
        return;
    }
    
    var coords = this.getCanvasCoords(e);
    
    if (this.drawMode === 'polygon' && this.isDrawing && this.currentPoints.length > 0) {
        // 多边形预览
        this.redrawCanvas();
        this.drawCurrentPolygon();
        
        // 显示预览线（canvas使用原始尺寸，直接使用原始坐标）
        var lastPoint = this.currentPoints[this.currentPoints.length - 1];
        var lastX = lastPoint.x;
        var lastY = lastPoint.y;
        var coordsX = coords.x;
        var coordsY = coords.y;
        
        this.ctx.strokeStyle = this.getColor() + '80';
        this.ctx.lineWidth = 2;
        this.ctx.setLineDash([5, 5]);
        this.ctx.beginPath();
        this.ctx.moveTo(lastX, lastY);
        this.ctx.lineTo(coordsX, coordsY);
        this.ctx.stroke();
        this.ctx.setLineDash([]);
    } else if (this.drawMode === 'freehand' && this.isDrawing && this.currentPath.length > 0) {
        // 曲线绘制预览：显示如果点击鼠标当前位置，完整曲线会是什么样子
        this.redrawCanvas();
        
        // 先绘制当前已有点之间的曲线
        this.drawCurrentPath();
        
        // 创建包含鼠标位置的预览路径
        var previewPath = this.currentPath.slice(); // 复制当前路径
        previewPath.push(coords); // 添加鼠标位置作为预览点
        
        // 绘制预览曲线（包含鼠标位置）
        this.drawPreviewPath(previewPath);
        
        // 在鼠标位置显示预览点标记（canvas使用原始尺寸，直接使用原始坐标）
        var coordsX = coords.x;
        var coordsY = coords.y;
        this.ctx.fillStyle = this.getColor() + '80'; // 半透明
        this.ctx.beginPath();
        this.ctx.arc(coordsX, coordsY, 5, 0, 2 * Math.PI);
        this.ctx.fill();
    }
};

// 处理鼠标释放
OralAnnotationSystem.prototype.handleMouseUp = function(e) {
    // 曲线绘制模式不需要在鼠标释放时处理（使用点击方式）
};

// 处理右键点击
OralAnnotationSystem.prototype.handleRightClick = function(e) {
    e.preventDefault();
    
    // 如果不需要绘制，不响应右键事件
    if (!this.requiresDrawing()) {
        return false;
    }
    
    if (this.drawMode === 'polygon' && this.isDrawing && this.currentPoints.length >= 3) {
        this.finishDrawing();
    } else if (this.drawMode === 'freehand' && this.isDrawing && this.currentPath.length >= 2) {
        // 曲线绘制模式：右键完成绘制
        this.finishDrawing();
    }
    
    return false;
};

// 处理键盘事件
OralAnnotationSystem.prototype.handleKeyDown = function(e) {
    if (e.key === 'Escape') {
        this.resetDrawing();
    }
};

// 获取Canvas坐标
OralAnnotationSystem.prototype.getCanvasCoords = function(e) {
    if (!this.canvas || !this.image) return {x: 0, y: 0};
    
    // 获取图片容器的位置
    var container = this.image.parentElement;
    var containerRect = container.getBoundingClientRect();
    
    // 计算相对于容器的坐标
    var x = e.clientX - containerRect.left;
    var y = e.clientY - containerRect.top;
    
    // 考虑容器的padding和border
    var containerStyle = window.getComputedStyle(container);
    var paddingLeft = parseFloat(containerStyle.paddingLeft) || 0;
    var paddingTop = parseFloat(containerStyle.paddingTop) || 0;
    x -= paddingLeft;
    y -= paddingTop;
    
    // 转换为相对于原始图片的坐标（考虑缩放和偏移）
    x = (x - this.imagePanX) / this.imageScale;
    y = (y - this.imagePanY) / this.imageScale;
    
    // 确保坐标在图片范围内
    x = Math.max(0, Math.min(x, this.image.width));
    y = Math.max(0, Math.min(y, this.image.height));
    
    return {x: x, y: y};
};

// 获取当前颜色
OralAnnotationSystem.prototype.getColor = function() {
    return this.colorMap[this.currentAnnotationType] || '#000000';
};

// 绘制当前多边形
OralAnnotationSystem.prototype.drawCurrentPolygon = function() {
    if (this.currentPoints.length < 1) return;
    
    var color = this.getColor();
    
    // 将原始图片坐标转换为canvas坐标
    // currentPoints存储的是原始图片坐标（通过getCanvasCoords获取，已经是原始图片尺寸的坐标）
    // canvas使用原始尺寸，通过CSS transform缩放，所以绘制时直接使用原始坐标
    var canvasPoints = [];
    for (var i = 0; i < this.currentPoints.length; i++) {
        // currentPoints中的坐标已经是原始图片坐标，canvas使用原始尺寸，直接使用即可
        var x = this.currentPoints[i].x;
        var y = this.currentPoints[i].y;
        canvasPoints.push({x: x, y: y});
    }
    
    // 绘制顶点
    this.ctx.fillStyle = color;
    this.ctx.strokeStyle = color;
    this.ctx.lineWidth = 3;
    
    for (var i = 0; i < canvasPoints.length; i++) {
        var point = canvasPoints[i];
        this.ctx.beginPath();
        this.ctx.arc(point.x, point.y, 5, 0, 2 * Math.PI);
        this.ctx.fill();
        
        // 第一个点用黄色标记
        if (i === 0) {
            this.ctx.fillStyle = '#FFFF00';
            this.ctx.beginPath();
            this.ctx.arc(point.x, point.y, 3, 0, 2 * Math.PI);
            this.ctx.fill();
            this.ctx.fillStyle = color;
        }
    }
    
    // 绘制边
    if (canvasPoints.length > 1) {
        this.ctx.beginPath();
        this.ctx.moveTo(canvasPoints[0].x, canvasPoints[0].y);
        for (var i = 1; i < canvasPoints.length; i++) {
            this.ctx.lineTo(canvasPoints[i].x, canvasPoints[i].y);
        }
        this.ctx.stroke();
    }
};

// Catmull-Rom样条曲线插值函数
// 根据4个控制点P0, P1, P2, P3和参数t (0-1)计算曲线上的点
OralAnnotationSystem.prototype.catmullRomPoint = function(p0, p1, p2, p3, t) {
    var t2 = t * t;
    var t3 = t2 * t;
    
    // Catmull-Rom样条矩阵系数
    var x = 0.5 * (
        (2 * p1.x) +
        (-p0.x + p2.x) * t +
        (2 * p0.x - 5 * p1.x + 4 * p2.x - p3.x) * t2 +
        (-p0.x + 3 * p1.x - 3 * p2.x + p3.x) * t3
    );
    
    var y = 0.5 * (
        (2 * p1.y) +
        (-p0.y + p2.y) * t +
        (2 * p0.y - 5 * p1.y + 4 * p2.y - p3.y) * t2 +
        (-p0.y + 3 * p1.y - 3 * p2.y + p3.y) * t3
    );
    
    return { x: x, y: y };
};

// 绘制路径的辅助函数（用于绘制实际路径和预览路径）
OralAnnotationSystem.prototype.drawPathCurve = function(path, isPreview) {
    if (path.length < 2) return;
    
    var color = this.getColor();
    var strokeColor = isPreview ? color + '80' : color; // 预览用半透明
    var lineWidth = isPreview ? 2 : 3;
    var lineDash = isPreview ? [5, 5] : [];
    
    this.ctx.strokeStyle = strokeColor;
    this.ctx.lineWidth = lineWidth;
    this.ctx.lineCap = 'round';
    this.ctx.lineJoin = 'round';
    this.ctx.setLineDash(lineDash);
    this.ctx.beginPath();
    
    // 移动到第一个点
    this.ctx.moveTo(path[0].x, path[0].y);
    
    // 如果点数少于4个，使用简单的直线或二次贝塞尔曲线
    if (path.length === 2) {
        // 两个点：直线
        this.ctx.lineTo(path[1].x, path[1].y);
    } else if (path.length === 3) {
        // 三个点：使用Catmull-Rom曲线，确保经过所有点
        // 第一段：从path[0]到path[1]
        var p0_1 = path[0];
        var p1_1 = path[0];
        var p2_1 = path[1];
        var p3_1 = path[2];
        var segments = 20;
        for (var j = 1; j <= segments; j++) {
            var t = j / segments;
            var point = this.catmullRomPoint(p0_1, p1_1, p2_1, p3_1, t);
            this.ctx.lineTo(point.x, point.y);
        }
        // 第二段：从path[1]到path[2]
        var p0_2 = path[0];
        var p1_2 = path[1];
        var p2_2 = path[2];
        var p3_2 = path[2];
        for (var j = 1; j <= segments; j++) {
            var t = j / segments;
            var point = this.catmullRomPoint(p0_2, p1_2, p2_2, p3_2, t);
            this.ctx.lineTo(point.x, point.y);
        }
    } else {
        // 四个或更多点：使用Catmull-Rom样条曲线
        // 对于从点i到点i+1的曲线段，需要4个控制点
        for (var i = 0; i < path.length - 1; i++) {
            // 获取4个控制点：p0, p1, p2, p3
            // Catmull-Rom曲线从p1到p2，所以p1=path[i], p2=path[i+1]
            var p0, p1, p2, p3;
            
            if (i === 0) {
                // 第一段：p0使用第一个点（重复），p1=path[0], p2=path[1], p3=path[2]
                p0 = path[0];
                p1 = path[0];
                p2 = path[1];
                p3 = path.length > 2 ? path[2] : path[1];
            } else if (i === path.length - 2) {
                // 最后一段：p0=path[i-1], p1=path[i], p2=path[i+1], p3使用最后一个点（重复）
                p0 = path[i - 1];
                p1 = path[i];
                p2 = path[i + 1];
                p3 = path[i + 1];
            } else {
                // 中间段：正常使用4个点
                p0 = path[i - 1];
                p1 = path[i];
                p2 = path[i + 1];
                p3 = path[i + 2];
            }
            
            // 生成曲线段（使用多个细分点使曲线平滑）
            var segments = 20; // 每段曲线的细分点数
            for (var j = 1; j <= segments; j++) {
                var t = j / segments;
                var point = this.catmullRomPoint(p0, p1, p2, p3, t);
                this.ctx.lineTo(point.x, point.y);
            }
        }
    }
    
    this.ctx.stroke();
    this.ctx.setLineDash([]);
    
    // 注意：如果需要闭合曲线，调用者需要手动添加闭合线段
};

// 绘制当前路径（曲线绘制 - Catmull-Rom样条曲线，类似PPT的曲线功能）
OralAnnotationSystem.prototype.drawCurrentPath = function() {
    if (this.currentPath.length < 1) return;
    
    var color = this.getColor();
    
    // 将原始图片坐标转换为canvas坐标
    // currentPath存储的是原始图片坐标（通过getCanvasCoords获取，已经是原始图片尺寸的坐标）
    // canvas使用原始尺寸，通过CSS transform缩放，所以绘制时直接使用原始坐标
    var canvasPath = [];
    for (var i = 0; i < this.currentPath.length; i++) {
        // currentPath中的坐标已经是原始图片坐标，canvas使用原始尺寸，直接使用即可
        var x = this.currentPath[i].x;
        var y = this.currentPath[i].y;
        canvasPath.push({x: x, y: y});
    }
    
    // 绘制顶点（类似多边形模式）
    this.ctx.fillStyle = color;
    this.ctx.strokeStyle = color;
    this.ctx.lineWidth = 3;
    
    for (var i = 0; i < canvasPath.length; i++) {
        var point = canvasPath[i];
        this.ctx.beginPath();
        this.ctx.arc(point.x, point.y, 5, 0, 2 * Math.PI);
        this.ctx.fill();
        
        // 第一个点用黄色标记
        if (i === 0) {
            this.ctx.fillStyle = '#FFFF00';
            this.ctx.beginPath();
            this.ctx.arc(point.x, point.y, 3, 0, 2 * Math.PI);
            this.ctx.fill();
            this.ctx.fillStyle = color;
        }
    }
    
    // 如果有至少2个点，绘制曲线（绘制过程中不闭合，完成时才闭合）
    if (canvasPath.length >= 2) {
        this.drawPathCurve(canvasPath, false);
        // 绘制过程中不显示闭合线段，只有完成绘制后才闭合
    }
};

// 绘制预览路径（包含鼠标位置的完整曲线预览，不闭合）
OralAnnotationSystem.prototype.drawPreviewPath = function(previewPath) {
    if (previewPath.length < 2) return;
    
    // canvas使用原始尺寸，通过CSS transform缩放，所以绘制时直接使用原始坐标
    // previewPath中的坐标已经是原始图片坐标，直接使用即可
    // 只绘制曲线，不绘制顶点标记（顶点标记在drawCurrentPath中已绘制）
    // 预览时不闭合，让用户看到曲线效果
    this.drawPathCurve(previewPath, true);
};

// 通过表单完成标注（不需要绘制）
OralAnnotationSystem.prototype.completeAnnotationFromForm = function() {
    // 收集属性
    var attributes = this.collectAttributes();
    if (!attributes) {
        alert('请填写完整的标注信息');
        return;
    }
    
    // 创建标注对象（不需要points）
    var annotation = {
        annotation_type: this.currentAnnotationType,
        dentition_type: this.currentDentitionType,
        attributes: attributes,
        points: null, // 不需要绘制
        color: this.getColor(),
        tooth_position: attributes.tooth_position || null, // 如果有牙位信息，提取出来
        notes: $('#annotationNotes').val() || '', // 备注信息
        visible: true // 默认可见
    };
    
    // 添加到标注列表
    this.annotations.push(annotation);
    // 自动选中新创建的标注，这样用户修改表单时能自动更新
    this.selectedAnnotationIndex = this.annotations.length - 1;
    
    // 更新标注列表显示
    this.updateAnnotationsList();
    
    // 不清空表单，保留以便用户继续编辑
    // this.resetForm();
    
    alert('标注已添加！');
};

// 完成绘制
OralAnnotationSystem.prototype.finishDrawing = function() {
    // 如果不需要绘制，直接返回
    if (!this.requiresDrawing()) {
        return;
    }
    
    var points;
    
    if (this.drawMode === 'polygon') {
        if (this.currentPoints.length < 3) {
            alert('多边形至少需要3个顶点');
            this.resetDrawing();
            return;
        }
        points = this.currentPoints;
    } else if (this.drawMode === 'freehand') {
        if (this.currentPath.length < 2) {
            alert('曲线至少需要2个点');
            this.resetDrawing();
            return;
        }
        // 曲线绘制模式：直接使用所有点击的点（不需要简化，因为已经是点击的点）
        points = this.currentPath;
    }
    
    // 收集属性
    var attributes = this.collectAttributes();
    if (!attributes) {
        this.resetDrawing();
        return;
    }
    
    // 将drawMode添加到attributes中，确保保存到后端
    attributes.drawMode = this.drawMode;
    
    // 转换为相对坐标（使用原始图片尺寸，而不是canvas尺寸）
    var originalWidth = this.image.width;
    var originalHeight = this.image.height;
    var relativePoints = [];
    for (var i = 0; i < points.length; i++) {
        relativePoints.push({
            x: points[i].x / originalWidth,
            y: points[i].y / originalHeight
        });
    }
    
    // 创建标注对象
    var annotation = {
        annotation_type: this.currentAnnotationType,
        tooth_position: attributes.tooth_position || null,
        points: relativePoints,
        color: this.getColor(),
        attributes: attributes,
        notes: $('#annotationNotes').val() || '',
        visible: true, // 默认可见
        drawMode: this.drawMode // 保存绘制模式，用于区分多边形和曲线（同时保存在attributes中）
    };
    
    this.annotations.push(annotation);
    // 完成绘制后，清除选中状态，避免影响下一个标注的绘制
    this.selectedAnnotationIndex = -1;
    this.resetDrawing();
    this.updateAnnotationsList();
    this.redrawCanvas();  // 重绘以确保取消选中状态的显示
    // 不清空备注，保留以便用户继续编辑
};

// 重置绘制状态
OralAnnotationSystem.prototype.resetDrawing = function() {
    this.isDrawing = false;
    this.currentPoints = [];
    this.currentPath = [];
    this.redrawCanvas();
};

// 重置表单
OralAnnotationSystem.prototype.resetForm = function() {
    // 重置所有表单字段
    $('#attributesPanel form').each(function() {
        $(this)[0].reset();
    });
};

// 重绘Canvas
OralAnnotationSystem.prototype.redrawCanvas = function() {
    this.ctx.clearRect(0, 0, this.canvas.width, this.canvas.height);
    
    // 绘制所有已完成的标注（只绘制可见的）
    for (var i = 0; i < this.annotations.length; i++) {
        var ann = this.annotations[i];
        // 确保visible属性存在，默认为true
        if (ann.visible === undefined) {
            ann.visible = true;
        }
        // 只绘制可见的标注
        if (ann.visible) {
            this.drawAnnotation(ann, i === this.selectedAnnotationIndex);
        }
    }
    
    // 绘制当前正在绘制的内容
    if (this.isDrawing) {
        if (this.drawMode === 'polygon' && this.currentPoints.length > 0) {
            this.drawCurrentPolygon();
        } else if (this.drawMode === 'freehand' && this.currentPath.length > 0) {
            this.drawCurrentPath();
        }
    }
};

// 绘制单个标注
OralAnnotationSystem.prototype.drawAnnotation = function(ann, isSelected) {
    if (!ann.points || ann.points.length < 2) return;
    
    // 转换为绝对坐标（使用原始图片尺寸，canvas使用原始尺寸，通过CSS transform缩放）
    var originalWidth = this.image.width;
    var originalHeight = this.image.height;
    var points = [];
    for (var i = 0; i < ann.points.length; i++) {
        // 相对坐标转换为原始图片坐标（canvas使用原始尺寸，不需要乘以scale）
        var x = ann.points[i].x * originalWidth;
        var y = ann.points[i].y * originalHeight;
        points.push({x: x, y: y});
    }
    
    this.ctx.strokeStyle = isSelected ? '#FFFF00' : ann.color;
    this.ctx.fillStyle = (ann.color || '#000000') + '30';
    this.ctx.lineWidth = isSelected ? 4 : 2;
    
    // 判断是曲线还是多边形（优先使用drawMode属性，如果没有则根据点数判断）
    var drawMode = ann.drawMode;
    // 如果顶层没有drawMode，尝试从attributes中读取
    if (!drawMode && ann.attributes) {
        try {
            var attrs = typeof ann.attributes === 'string' ? JSON.parse(ann.attributes) : ann.attributes;
            if (attrs && attrs.drawMode) {
                drawMode = attrs.drawMode;
                // 同时更新顶层的drawMode，方便后续使用
                ann.drawMode = drawMode;
            }
        } catch(e) {
            console.warn('解析attributes失败:', e);
        }
    }
    // 判断是否为曲线：只有当drawMode明确为'freehand'时才是曲线
    // 如果drawMode为'polygon'或未设置，都按多边形处理
    var isCurve = drawMode === 'freehand';
    
    if (isCurve) {
        // 绘制曲线（闭合）
        this.ctx.beginPath();
        this.drawPathCurveForPoints(points, false, true);  // 第三个参数表示需要闭合
        // 曲线填充和描边
        this.ctx.closePath();
        this.ctx.fill();
        this.ctx.stroke();
    } else {
        // 绘制多边形（闭合）
        this.ctx.beginPath();
        this.ctx.moveTo(points[0].x, points[0].y);
        for (var i = 1; i < points.length; i++) {
            this.ctx.lineTo(points[i].x, points[i].y);
        }
        this.ctx.closePath();
        this.ctx.fill();
        this.ctx.stroke();
    }
    
    // 绘制标签
    var label = this.getAnnotationLabel(ann);
    this.ctx.font = 'bold 14px Arial';
    this.ctx.fillStyle = ann.color || '#000000';
    var textWidth = this.ctx.measureText(label).width;
    
    var labelX = points[0].x;
    var labelY = Math.max(points[0].y - 10, 20);
    
    this.ctx.fillRect(labelX, labelY - 18, textWidth + 10, 22);
    this.ctx.fillStyle = '#FFFFFF';
    this.ctx.fillText(label, labelX + 5, labelY);
};

// 为点数组绘制曲线（用于绘制已保存的标注）
OralAnnotationSystem.prototype.drawPathCurveForPoints = function(points, isPreview, shouldClose) {
    if (points.length < 2) return;
    
    // 注意：这个函数在drawAnnotation中被调用，此时this.getColor()可能返回的是当前标注类型的颜色
    // 但我们需要使用标注本身的颜色，所以颜色应该在调用前设置好
    var lineWidth = isPreview ? 2 : (this.ctx.lineWidth || 2);
    var lineDash = isPreview ? [5, 5] : [];
    
    this.ctx.lineCap = 'round';
    this.ctx.lineJoin = 'round';
    this.ctx.setLineDash(lineDash);
    
    // 移动到第一个点
    this.ctx.moveTo(points[0].x, points[0].y);
    
    // 如果点数少于4个，使用简单的直线或Catmull-Rom曲线
    if (points.length === 2) {
        // 两个点：直线
        this.ctx.lineTo(points[1].x, points[1].y);
        // 如果需要闭合，添加闭合曲线段
        if (shouldClose) {
            // 使用第一个点和第二个点作为控制点，创建闭合曲线
            var p0 = points[1];
            var p1 = points[1];
            var p2 = points[0];
            var p3 = points[0];
            var segments = 20;
            for (var j = 1; j <= segments; j++) {
                var t = j / segments;
                var point = this.catmullRomPoint(p0, p1, p2, p3, t);
                this.ctx.lineTo(point.x, point.y);
            }
        }
    } else if (points.length === 3) {
        // 三个点：使用Catmull-Rom曲线，确保经过所有点
        // 第一段：从points[0]到points[1]
        var p0_1 = points[0];
        var p1_1 = points[0];
        var p2_1 = points[1];
        var p3_1 = points[2];
        var segments = 20;
        for (var j = 1; j <= segments; j++) {
            var t = j / segments;
            var point = this.catmullRomPoint(p0_1, p1_1, p2_1, p3_1, t);
            this.ctx.lineTo(point.x, point.y);
        }
        // 第二段：从points[1]到points[2]
        var p0_2 = points[0];
        var p1_2 = points[1];
        var p2_2 = points[2];
        var p3_2 = points[2];
        for (var j = 1; j <= segments; j++) {
            var t = j / segments;
            var point = this.catmullRomPoint(p0_2, p1_2, p2_2, p3_2, t);
            this.ctx.lineTo(point.x, point.y);
        }
        // 如果需要闭合，添加从最后一个点到第一个点的曲线段
        if (shouldClose) {
            var p0_close = points[1];
            var p1_close = points[2];
            var p2_close = points[0];
            var p3_close = points[0];
            for (var j = 1; j <= segments; j++) {
                var t = j / segments;
                var point = this.catmullRomPoint(p0_close, p1_close, p2_close, p3_close, t);
                this.ctx.lineTo(point.x, point.y);
            }
        }
    } else {
        // 四个或更多点：使用Catmull-Rom样条曲线
        for (var i = 0; i < points.length - 1; i++) {
            // 获取4个控制点
            var p0, p1, p2, p3;
            
            if (i === 0) {
                // 第一段：p0使用第一个点（重复），p1=points[0], p2=points[1], p3=points[2]
                p0 = points[0];
                p1 = points[0];
                p2 = points[1];
                p3 = points.length > 2 ? points[2] : points[1];
            } else if (i === points.length - 2) {
                // 最后一段：p0=points[i-1], p1=points[i], p2=points[i+1], p3使用最后一个点（重复）
                p0 = points[i - 1];
                p1 = points[i];
                p2 = points[i + 1];
                p3 = points[i + 1];
            } else {
                // 中间段：正常使用4个点
                p0 = points[i - 1];
                p1 = points[i];
                p2 = points[i + 1];
                p3 = points[i + 2];
            }
            
            // 生成曲线段
            var segments = 20;
            for (var j = 1; j <= segments; j++) {
                var t = j / segments;
                var point = this.catmullRomPoint(p0, p1, p2, p3, t);
                this.ctx.lineTo(point.x, point.y);
            }
        }
        
        // 如果需要闭合，添加从最后一个点到第一个点的曲线段
        if (shouldClose && points.length >= 3) {
            var lastIdx = points.length - 1;
            var p0_close, p1_close, p2_close, p3_close;
            
            if (points.length === 4) {
                // 四个点：使用倒数第二个点、最后一个点、第一个点、第二个点
                p0_close = points[lastIdx - 1];
                p1_close = points[lastIdx];
                p2_close = points[0];
                p3_close = points[1];
            } else {
                // 更多点：使用倒数第二个点、最后一个点、第一个点、第二个点
                p0_close = points[lastIdx - 1];
                p1_close = points[lastIdx];
                p2_close = points[0];
                p3_close = points[1];
            }
            
            var segments = 20;
            for (var j = 1; j <= segments; j++) {
                var t = j / segments;
                var point = this.catmullRomPoint(p0_close, p1_close, p2_close, p3_close, t);
                this.ctx.lineTo(point.x, point.y);
            }
        }
    }
    
    this.ctx.setLineDash([]);
};

// 获取标注标签
OralAnnotationSystem.prototype.getAnnotationLabel = function(ann) {
    var typeNames = {
        tooth_position: '牙位',
        tooth_disease: '牙体',
        periodontal: '牙周',
        restoration: '修复',
        developmental: '发育',
        dentition: '牙列'
    };
    
    var label = typeNames[ann.annotation_type] || '标注';
    
    if (ann.tooth_position) {
        label += ': ' + ann.tooth_position;
    }
    
    return label;
};

// 切换标注显示/隐藏
OralAnnotationSystem.prototype.toggleAnnotationVisibility = function(index) {
    if (index < 0 || index >= this.annotations.length) {
        return;
    }
    
    var ann = this.annotations[index];
    // 确保visible属性存在
    if (ann.visible === undefined) {
        ann.visible = true;
    }
    
    ann.visible = !ann.visible;
    this.redrawCanvas();
    this.updateAnnotationsList();
};

// 隐藏所有标注
OralAnnotationSystem.prototype.hideAllAnnotations = function() {
    for (var i = 0; i < this.annotations.length; i++) {
        this.annotations[i].visible = false;
    }
    this.redrawCanvas();
    this.updateAnnotationsList();
};

// 显示所有标注
OralAnnotationSystem.prototype.showAllAnnotations = function() {
    for (var i = 0; i < this.annotations.length; i++) {
        this.annotations[i].visible = true;
    }
    this.redrawCanvas();
    this.updateAnnotationsList();
};

// 更新标注列表
OralAnnotationSystem.prototype.updateAnnotationsList = function() {
    var container = $('#annotationsList');
    var count = this.annotations.length;
    
    if (count === 0) {
        container.html('<p class="text-muted small text-center mb-0">暂无标注</p>');
        return;
    }
    
    var typeNames = {
        tooth_position: '牙位标注',
        tooth_disease: '牙体疾病',
        periodontal: '牙周疾病',
        restoration: '修复体',
        developmental: '发育异常',
        dentition: '牙列异常'
    };
    
    var html = '';
    var visibleCount = 0;
    for (var i = 0; i < this.annotations.length; i++) {
        var ann = this.annotations[i];
        // 确保visible属性存在，默认为true
        if (ann.visible === undefined) {
            ann.visible = true;
        }
        if (ann.visible) {
            visibleCount++;
        }
        
        var selected = i === this.selectedAnnotationIndex ? 'selected' : '';
        var hiddenClass = !ann.visible ? 'opacity-50' : '';
        
        html += '<div class="card mb-2 annotation-card ' + selected + ' ' + hiddenClass + '" onclick="window.oralAnnotation.selectAnnotation(' + i + ')">';
        html += '  <div class="card-body p-2">';
        html += '    <div class="d-flex justify-content-between align-items-start">';
        html += '      <div class="flex-grow-1">';
        if (!ann.visible) {
            html += '        <span class="badge bg-secondary badge-annotation-type mb-1"><i class="bi bi-eye-slash"></i> 已隐藏</span><br>';
        }
        html += '        <span class="badge badge-annotation-type" style="background-color: ' + ann.color + '">' + typeNames[ann.annotation_type] + '</span>';
        if (ann.tooth_position) {
            html += '        <span class="badge bg-secondary badge-annotation-type">' + ann.tooth_position + '</span>';
        }
        // 只有有勾画点的标注才显示点数
        if (ann.points && Array.isArray(ann.points) && ann.points.length > 0) {
            html += '        <div class="small text-muted mt-1">' + ann.points.length + '个点</div>';
        } else {
            html += '        <div class="small text-muted mt-1">表单标注</div>';
        }
        if (ann.notes) {
            html += '        <div class="small text-muted mt-1">' + ann.notes + '</div>';
        }
        html += '      </div>';
        html += '      <div class="btn-group-vertical btn-group-sm">';
        html += '        <button class="btn btn-sm ' + (ann.visible ? 'btn-outline-secondary' : 'btn-outline-success') + '" onclick="window.oralAnnotation.toggleAnnotationVisibility(' + i + '); event.stopPropagation();" title="' + (ann.visible ? '隐藏' : '显示') + '">';
        html += '          <i class="bi ' + (ann.visible ? 'bi-eye-slash' : 'bi-eye') + '"></i>';
        html += '        </button>';
        html += '        <button class="btn btn-sm btn-outline-danger" onclick="window.oralAnnotation.deleteAnnotation(' + i + '); event.stopPropagation();" title="删除">';
        html += '          <i class="bi bi-trash"></i>';
        html += '        </button>';
        html += '      </div>';
        html += '    </div>';
        html += '  </div>';
        html += '</div>';
    }
    
    // 更新可见标注数量显示
    $('#annotationCount').text(visibleCount + '/' + this.annotations.length);
    
    container.html(html);
};

// 选择标注
OralAnnotationSystem.prototype.selectAnnotation = function(index) {
    if (index < 0 || index >= this.annotations.length) {
        return;
    }
    
    this.selectedAnnotationIndex = index;
    var selectedAnn = this.annotations[index];
    
    // 切换到对应的标注类型
    this.currentAnnotationType = selectedAnn.annotation_type;
    
    // 更新标注类型按钮状态
    $('.annotation-type-btn').removeClass('active');
    $('.annotation-type-btn[data-type="' + selectedAnn.annotation_type + '"]').addClass('active');
    
    // 更新属性面板（这会重新生成表单并绑定事件监听器）
    this.updateAttributesPanel();
    
    // 延迟填充表单数据，确保事件监听器已绑定
    var self = this;
    setTimeout(function() {
        // 填充表单数据
        if (selectedAnn.attributes) {
            self.fillFormData(selectedAnn.attributes);
        }
        
        // 填充备注
        if (selectedAnn.notes) {
            $('#annotationNotes').val(selectedAnn.notes);
        } else {
            $('#annotationNotes').val('');
        }
    }, 150);  // 延迟时间要大于updateAttributesPanel中的setTimeout(100)
    
    // 更新工具指示器
    this.updateToolIndicator();
    
    this.redrawCanvas();
    this.updateAnnotationsList();
};

// 删除标注
OralAnnotationSystem.prototype.deleteAnnotation = function(index) {
    if (confirm('确定删除此标注吗？')) {
        this.annotations.splice(index, 1);
        if (this.selectedAnnotationIndex === index) {
            this.selectedAnnotationIndex = -1;
        } else if (this.selectedAnnotationIndex > index) {
            this.selectedAnnotationIndex--;
        }
        this.updateAnnotationsList();
        this.redrawCanvas();
    }
};

// 更新工具指示器
OralAnnotationSystem.prototype.updateToolIndicator = function() {
    var typeNames = {
        tooth_position: '牙位标注',
        tooth_disease: '牙体疾病标注',
        periodontal: '牙周疾病标注',
        restoration: '修复体标注',
        developmental: '发育异常标注',
        dentition: '牙列异常标注'
    };
    
    $('#toolText').text(typeNames[this.currentAnnotationType] || '标注');
    $('#toolIndicator').css('background-color', this.getColor());
};

// 收集属性
OralAnnotationSystem.prototype.collectAttributes = function() {
    var formId = '#form_' + this.currentAnnotationType;
    var form = $(formId);
    
    if (form.length === 0) {
        return {};
    }
    
    var attributes = {};
    
    // 收集表单数据
    form.find('input, select, textarea').each(function() {
        var name = $(this).attr('name');
        var value = $(this).val();
        var type = $(this).attr('type');
        
        if (name) {
            if (type === 'radio') {
                // 单选按钮：只保存选中的值
                if ($(this).is(':checked')) {
                    attributes[name] = value;
                }
            } else if (type === 'checkbox') {
                // 复选框：收集所有选中的值（作为数组）
                if (!attributes[name]) {
                    attributes[name] = [];
                }
                if ($(this).is(':checked')) {
                    attributes[name].push(value);
                }
            } else {
                // 其他类型（text, select, textarea等）
                if (value !== null && value !== undefined && value !== '') {
                    attributes[name] = value;
                }
            }
        }
    });
    
    // 清理空的复选框数组
    for (var key in attributes) {
        if (Array.isArray(attributes[key]) && attributes[key].length === 0) {
            delete attributes[key];
        }
    }
    
    return attributes;
};

// 填充表单数据
OralAnnotationSystem.prototype.fillFormData = function(attributes) {
    if (!attributes || typeof attributes !== 'object') {
        return;
    }
    
    var formId = '#form_' + this.currentAnnotationType;
    var form = $(formId);
    
    if (form.length === 0) {
        return;
    }
    
    // 临时禁用事件监听，避免填充时触发更新
    form.find('input, select, textarea').off('change.annotationUpdate input.annotationUpdate');
    
    // 填充表单字段
    for (var name in attributes) {
        var value = attributes[name];
        var field = form.find('[name="' + name + '"]');
        
        if (field.length > 0) {
            var fieldType = field.attr('type');
            
            if (fieldType === 'checkbox') {
                // 复选框：先取消所有选中，然后选中对应的值
                form.find('[name="' + name + '"]').prop('checked', false);
                if (Array.isArray(value)) {
                    for (var i = 0; i < value.length; i++) {
                        form.find('[name="' + name + '"][value="' + value[i] + '"]').prop('checked', true);
                    }
                } else if (value) {
                    form.find('[name="' + name + '"][value="' + value + '"]').prop('checked', true);
                }
            } else if (fieldType === 'radio') {
                // 单选按钮
                form.find('[name="' + name + '"][value="' + value + '"]').prop('checked', true);
            } else {
                // 其他类型（select, input, textarea）
                field.val(value);
            }
        }
    }
    
    // 触发change事件以更新动态字段（如疾病类型的子字段）
    var self = this;
    setTimeout(function() {
        form.find('select[name="disease_type"], select[name="anomaly_type"], select[name="anomaly_type"]').trigger('change');
        // 更新疾病类型相关的表单字段
        if (self.currentAnnotationType === 'tooth_disease') {
            self.updateDiseaseFormFields();
        }
        if (self.currentAnnotationType === 'developmental') {
            self.updateDevelopmentalFormFields();
        }
        if (self.currentAnnotationType === 'dentition') {
            self.updateDentitionFormFields();
        }
        
        // 重新绑定事件监听器（在updateAttributesPanel中会重新绑定，这里确保绑定）
        // 注意：updateAttributesPanel已经在selectAnnotation中被调用，所以这里不需要重复绑定
        // 但为了确保，我们可以在这里也绑定一次
        if (self.selectedAnnotationIndex >= 0 && 
            self.selectedAnnotationIndex < self.annotations.length) {
            // 事件监听器会在updateAttributesPanel的setTimeout中绑定，这里不需要重复
        }
    }, 100);
};

// 加载标注
OralAnnotationSystem.prototype.loadAnnotations = function() {
    var self = this;
    $.ajax({
        url: this.loadUrl,
        type: 'GET',
        success: function(response) {
            if (response.success) {
                self.annotations = response.annotations || [];
                // 确保所有标注都有visible属性（兼容旧数据）
                // 同时确保drawMode从attributes中提取到顶层（如果存在）
                for (var i = 0; i < self.annotations.length; i++) {
                    if (self.annotations[i].visible === undefined) {
                        self.annotations[i].visible = true;
                    }
                    // 确保attributes是对象（后端返回的已经是对象）
                    var ann = self.annotations[i];
                    if (ann.attributes) {
                        // 如果attributes是字符串，解析它
                        if (typeof ann.attributes === 'string') {
                            try {
                                ann.attributes = JSON.parse(ann.attributes);
                            } catch(e) {
                                console.warn('解析attributes失败:', e);
                                ann.attributes = {};
                            }
                        }
                        // 从attributes中提取drawMode到顶层
                        if (ann.attributes.drawMode && !ann.drawMode) {
                            ann.drawMode = ann.attributes.drawMode;
                        }
                    }
                }
                self.updateAnnotationsList();
                self.redrawCanvas();
            }
        },
        error: function(xhr, status, error) {
            console.error('加载标注失败:', error);
        }
    });
};

// 保存标注
OralAnnotationSystem.prototype.saveAnnotations = function() {
    var self = this;
    
    // 在保存之前，检查是否有未保存的表单数据需要更新
    // 如果当前正在编辑一个标注，先更新它的属性
    if (this.selectedAnnotationIndex >= 0 && this.selectedAnnotationIndex < this.annotations.length) {
        var selectedAnn = this.annotations[this.selectedAnnotationIndex];
        // 如果当前标注类型与选中的标注类型匹配，更新属性
        if (selectedAnn.annotation_type === this.currentAnnotationType) {
            var updatedAttributes = this.collectAttributes();
            // 更新标注的属性（即使attributes为空对象也要更新，以清除之前的属性）
            selectedAnn.attributes = updatedAttributes || {};
            // 确保drawMode被保存到attributes中（如果标注已有drawMode，保留它）
            if (selectedAnn.drawMode) {
                selectedAnn.attributes.drawMode = selectedAnn.drawMode;
            }
            // 更新牙位（如果表单中有）
            if (updatedAttributes && updatedAttributes.tooth_position) {
                selectedAnn.tooth_position = updatedAttributes.tooth_position;
            } else if (updatedAttributes && !updatedAttributes.tooth_position) {
                // 如果表单中没有牙位，但之前有，保留之前的（或者清空，根据需求）
                // 这里保留之前的牙位，因为可能只是修改了其他属性
            }
            // 更新备注
            var notes = $('#annotationNotes').val();
            if (notes !== undefined && notes !== null) {
                selectedAnn.notes = notes;
            }
        }
    }
    
    // 确保所有标注的drawMode都被保存到attributes中
    for (var i = 0; i < this.annotations.length; i++) {
        var ann = this.annotations[i];
        // 如果标注有drawMode，确保它也在attributes中
        if (ann.drawMode) {
            // 确保attributes是对象
            if (!ann.attributes || typeof ann.attributes !== 'object') {
                ann.attributes = ann.attributes ? (typeof ann.attributes === 'string' ? JSON.parse(ann.attributes) : {}) : {};
            }
            ann.attributes.drawMode = ann.drawMode;
        }
    }
    
    $.ajax({
        url: this.saveUrl,
        type: 'POST',
        contentType: 'application/json',
        data: JSON.stringify({
            annotations: this.annotations
        }),
        success: function(response) {
            if (response.success) {
                alert('标注保存成功！');
            } else {
                alert('保存失败：' + response.message);
            }
        },
        error: function(xhr, status, error) {
            alert('保存失败，请重试。错误：' + error);
        }
    });
};

// 完成标注
OralAnnotationSystem.prototype.completeAnnotation = function() {
    var self = this;
    
    // 在完成之前，先保存当前表单的修改（如果有）
    if (this.selectedAnnotationIndex >= 0 && this.selectedAnnotationIndex < this.annotations.length) {
        var selectedAnn = this.annotations[this.selectedAnnotationIndex];
        if (selectedAnn.annotation_type === this.currentAnnotationType) {
            var updatedAttributes = this.collectAttributes();
            if (updatedAttributes && Object.keys(updatedAttributes).length > 0) {
                selectedAnn.attributes = updatedAttributes;
                if (updatedAttributes.tooth_position) {
                    selectedAnn.tooth_position = updatedAttributes.tooth_position;
                }
                var notes = $('#annotationNotes').val();
                if (notes !== undefined && notes !== null) {
                    selectedAnn.notes = notes;
                }
            }
        }
    }
    
    $.ajax({
        url: this.completeUrl,
        type: 'POST',
        contentType: 'application/json',
        data: JSON.stringify({
            annotations: this.annotations
        }),
        success: function(response) {
            if (response.success) {
                alert('标注完成并提交审核成功！');
                // 使用配置中的跳转URL，如果没有则使用默认URL（包含/annotation前缀）
                var redirectUrl = self.redirectUrl || ('/annotation/patient/' + self.patientId);
                window.location.href = redirectUrl;
            } else {
                alert('操作失败：' + response.message);
            }
        },
        error: function(xhr, status, error) {
            var errorMsg = '操作失败，请重试';
            if (xhr.responseJSON && xhr.responseJSON.message) {
                errorMsg = '操作失败：' + xhr.responseJSON.message;
            } else if (xhr.status === 0) {
                errorMsg = '网络错误，请检查网络连接';
            } else {
                errorMsg = '操作失败：' + error + ' (状态码: ' + xhr.status + ')';
            }
            alert(errorMsg);
        }
    });
};

// 判断当前标注类型是否需要绘制
OralAnnotationSystem.prototype.requiresDrawing = function() {
    // 需要绘制的类型（根据用户规范）：
    // 1. 牙位标注 - 需要勾画
    // 2. 牙体疾病中的特定类型需要勾画：
    //    - 龋齿：病变部位勾画
    //    - 牙体缺损：勾画缺损部位
    //    - 牙面脱矿：勾画缺损部位
    //    - 釉质裂纹：勾画隐裂部位
    //    - 磨损：勾画磨损部位
    // 其他类型（四环素牙、氟斑牙、牙周疾病、修复体、发育异常、牙列异常）都不需要勾画
    
    if (this.currentAnnotationType === 'tooth_position') {
        return true; // 牙位标注 - 需要勾画
    }
    if (this.currentAnnotationType === 'tooth_disease') {
        // 检查疾病类型
        var diseaseType = $('[name="disease_type"]').val();
        // 需要勾画的疾病类型：龋齿、牙体缺损、牙面脱矿、釉质裂纹、磨损
        if (diseaseType === '龋齿' || diseaseType === '牙体缺损' || 
            diseaseType === '牙面脱矿' || diseaseType === '釉质裂纹' || 
            diseaseType === '磨损') {
            return true;
        }
        // 四环素牙、氟斑牙不需要勾画，只需要表单填写
        return false;
    }
    // 其他类型（牙周疾病、修复体、发育异常、牙列异常）都不需要绘制，只需要表单填写
    return false;
};

// 更新属性面板
OralAnnotationSystem.prototype.updateAttributesPanel = function() {
    var panel = $('#attributesPanel');
    var html = '';
    
    switch (this.currentAnnotationType) {
        case 'tooth_position':
            html = this.getToothPositionForm();
            break;
        case 'tooth_disease':
            html = this.getToothDiseaseForm();
            break;
        case 'periodontal':
            html = this.getPeriodontalForm();
            break;
        case 'restoration':
            html = this.getRestorationForm();
            break;
        case 'developmental':
            html = this.getDevelopmentalForm();
            break;
        case 'dentition':
            html = this.getDentitionForm();
            break;
    }
    
    panel.html(html);
    
    // 如果不需要绘制，添加"完成标注"按钮
    var self = this;
    setTimeout(function() {
        if (!self.requiresDrawing()) {
            // 添加完成标注按钮
            if ($('#completeAnnotationBtn').length === 0) {
                var btn = $('<button type="button" class="btn btn-sm btn-success w-100 mt-2" id="completeAnnotationBtn">' +
                    '<i class="bi bi-check-circle"></i> 完成标注</button>');
                btn.click(function() {
                    self.completeAnnotationFromForm();
                });
                panel.append(btn);
            }
        } else {
            // 移除完成标注按钮（如果需要绘制）
            $('#completeAnnotationBtn').remove();
        }
        
        // 为疾病类型选择添加事件监听，动态显示/隐藏字段
        $('#form_tooth_disease [name="disease_type"]').off('change').on('change', function() {
            self.updateDiseaseFormFields();
            // 疾病类型改变后，需要重新检查是否需要绘制，并更新按钮
            if (!self.requiresDrawing()) {
                // 添加完成标注按钮
                if ($('#completeAnnotationBtn').length === 0) {
                    var btn = $('<button type="button" class="btn btn-sm btn-success w-100 mt-2" id="completeAnnotationBtn">' +
                        '<i class="bi bi-check-circle"></i> 完成标注</button>');
                    btn.click(function() {
                        self.completeAnnotationFromForm();
                    });
                    $('#attributesPanel').append(btn);
                }
            } else {
                // 移除完成标注按钮（如果需要绘制）
                $('#completeAnnotationBtn').remove();
            }
        });
        if ($('#form_tooth_disease').length > 0) {
            self.updateDiseaseFormFields();
        }
        
        // 为牙周疾病类型添加事件监听
        $('#form_periodontal [name="periodontal_disease_type"]').off('change').on('change', function() {
            self.updatePeriodontalFormFields();
        });
        if ($('#form_periodontal').length > 0) {
            self.updatePeriodontalFormFields();
        }
        
        // 为牙列异常类型添加事件监听
        $('#form_dentition [name="anomaly_type"]').off('change').on('change', function() {
            self.updateDentitionFormFields();
        });
        if ($('#form_dentition').length > 0) {
            self.updateDentitionFormFields();
        }
        
        // 为发育异常类型添加事件监听
        $('#form_developmental [name="anomaly_type"]').off('change').on('change', function() {
            self.updateDevelopmentalFormFields();
        });
        if ($('#form_developmental').length > 0) {
            self.updateDevelopmentalFormFields();
        }
        
        // 为所有表单字段添加change事件监听，自动更新当前选中的标注
        var formId = '#form_' + self.currentAnnotationType;
        var form = $(formId);
        if (form.length > 0) {
            // 移除之前的事件监听，避免重复绑定
            form.find('input, select, textarea').off('change.annotationUpdate input.annotationUpdate');
            
            // 定义更新函数
            var updateAnnotationData = function() {
                // 如果当前有选中的标注，且标注类型匹配，自动更新标注属性
                if (self.selectedAnnotationIndex >= 0 && 
                    self.selectedAnnotationIndex < self.annotations.length &&
                    self.annotations[self.selectedAnnotationIndex].annotation_type === self.currentAnnotationType) {
                    
                    var updatedAttributes = self.collectAttributes();
                    if (updatedAttributes !== null && updatedAttributes !== undefined) {
                        // 立即更新标注的属性
                        self.annotations[self.selectedAnnotationIndex].attributes = updatedAttributes;
                        
                        // 更新牙位
                        if (updatedAttributes.tooth_position) {
                            self.annotations[self.selectedAnnotationIndex].tooth_position = updatedAttributes.tooth_position;
                        }
                        
                        // 更新备注
                        var notes = $('#annotationNotes').val();
                        if (notes !== undefined && notes !== null) {
                            self.annotations[self.selectedAnnotationIndex].notes = notes;
                        }
                        
                        console.log('[实时更新] 标注索引:', self.selectedAnnotationIndex, '属性:', updatedAttributes);
                        
                        // 更新标注列表显示
                        self.updateAnnotationsList();
                        
                        // 重绘画布以反映更新
                        self.redrawCanvas();
                    }
                }
            };
            
            // 为所有表单字段添加change和input事件监听（实时更新）
            form.find('input, select, textarea').on('change.annotationUpdate input.annotationUpdate', function() {
                updateAnnotationData();
            });
            
            // 为checkbox和radio添加click事件监听（确保立即响应）
            form.find('input[type="checkbox"], input[type="radio"]').on('click.annotationUpdate', function() {
                // 延迟执行，确保值已更新
                setTimeout(function() {
                    updateAnnotationData();
                }, 10);
            });
            
            // 为备注字段添加input事件监听（实时更新）
            $('#annotationNotes').off('input.annotationUpdate').on('input.annotationUpdate', function() {
                if (self.selectedAnnotationIndex >= 0 && 
                    self.selectedAnnotationIndex < self.annotations.length &&
                    self.annotations[self.selectedAnnotationIndex].annotation_type === self.currentAnnotationType) {
                    var notes = $(this).val();
                    self.annotations[self.selectedAnnotationIndex].notes = notes || '';
                    console.log('[实时更新] 备注:', notes);
                    // 更新标注列表显示
                    self.updateAnnotationsList();
                }
            });
        }
    }, 100);
};

// 更新发育异常表单字段
OralAnnotationSystem.prototype.updateDevelopmentalFormFields = function() {
    var anomalyType = $('#form_developmental [name="anomaly_type"]').val();
    
    // 隐藏所有属性
    $('#form_developmental .developmental-attrs').hide();
    
    // 根据异常类型显示相应属性
    if (anomalyType === '异位萌出') {
        $('#ectopic_direction_attrs').show();
    }
};

// 获取牙位标注表单
OralAnnotationSystem.prototype.getToothPositionForm = function() {
    var self = this;
    var html = '<form id="form_tooth_position">' +
        '<div class="mb-2">' +
        '<label class="form-label small mb-1">牙位</label>' +
        this.getToothSelector() +
        '</div>' +
        '<div class="mb-2">' +
        '<label class="form-label small mb-1">萌出状态</label>' +
        '<select class="form-select form-select-sm" name="eruption_status">' +
        '<option value="未萌出">未萌出</option>' +
        '<option value="萌出中">萌出中</option>' +
        '<option value="完全萌出" selected>完全萌出</option>' +
        '</select>' +
        '</div>';
    
    if (this.currentDentitionType !== 'deciduous') {
        html += '<div class="mb-2">' +
            '<label class="form-label small mb-1">' +
            '<input type="checkbox" name="has_impaction" id="hasImpaction"> 有阻生' +
            '</label>' +
            '<div id="impactionDetails" style="display:none;">' +
            '<select class="form-select form-select-sm mb-1" name="impaction_position">' +
            '<option value="水平阻生">水平阻生</option>' +
            '<option value="近中阻生">近中阻生</option>' +
            '<option value="远中阻生">远中阻生</option>' +
            '</select>' +
            '<select class="form-select form-select-sm" name="impaction_degree">' +
            '<option value="轻度">轻度</option>' +
            '<option value="中度">中度</option>' +
            '<option value="重度">重度</option>' +
            '</select>' +
            '</div>' +
            '</div>';
    }
    
    if (this.currentDentitionType !== 'permanent') {
        html += '<div class="mb-2">' +
            '<label class="form-label small mb-1">脱落情况（乳牙）</label>' +
            '<select class="form-select form-select-sm" name="shedding_status">' +
            '<option value="未脱落">未脱落</option>' +
            '<option value="部分脱落">部分脱落</option>' +
            '<option value="完全脱落">完全脱落</option>' +
            '</select>' +
            '</div>';
    }
    
    html += '<div class="mb-2">' +
        '<label class="form-label small mb-1">备注</label>' +
        '<textarea class="form-control form-control-sm" id="annotationNotes" rows="2"></textarea>' +
        '</div>' +
        '</form>';
    
    // 使用setTimeout确保DOM已渲染
    setTimeout(function() {
        // 绑定阻生复选框事件
        $('#hasImpaction').off('change').on('change', function() {
            if ($(this).is(':checked')) {
                $('#impactionDetails').slideDown(200);
            } else {
                $('#impactionDetails').slideUp(200);
            }
        });
    }, 100);
    
    return html;
};

// 获取牙体疾病表单
OralAnnotationSystem.prototype.getToothDiseaseForm = function() {
    var self = this;
    return '<form id="form_tooth_disease">' +
        '<div class="alert alert-info py-2 mb-2" style="font-size: 11px;">' +
        '<i class="bi bi-info-circle"></i> <strong>提示：</strong>龋齿、牙体缺损、牙面脱矿、釉质裂纹、磨损需要勾画病变部位；四环素牙、氟斑牙只需填写表单' +
        '</div>' +
        '<div class="mb-2">' +
        '<label class="form-label small mb-1">牙位</label>' +
        this.getToothSelector() +
        '</div>' +
        '<div class="mb-2">' +
        '<label class="form-label small mb-1">疾病类型</label>' +
        '<select class="form-select form-select-sm" name="disease_type">' +
        '<option value="龋齿">龋齿（需勾画病变部位）</option>' +
        '<option value="牙体缺损">牙体缺损（需勾画缺损部位）</option>' +
        '<option value="四环素牙">四环素牙（仅表单）</option>' +
        '<option value="氟斑牙">氟斑牙（仅表单）</option>' +
        '<option value="牙面脱矿">牙面脱矿（需勾画缺损部位）</option>' +
        '<option value="釉质裂纹">釉质裂纹（需勾画隐裂部位）</option>' +
        '<option value="磨损">磨损（需勾画磨损部位）</option>' +
        '</select>' +
        '</div>' +
        
        // 龋齿属性
        '<div id="caries_attrs" class="disease-attrs" style="display:none;">' +
        '<div class="mb-2">' +
        '<label class="form-label small mb-1">病变程度</label>' +
        '<select class="form-select form-select-sm" name="caries_degree">' +
        '<option value="浅龋">浅龋（龋坏限于牙釉质）</option>' +
        '<option value="中龋">中龋（龋坏累及牙本质浅层）</option>' +
        '<option value="深龋">深龋（龋坏累及牙本质深层）</option>' +
        '</select>' +
        '</div>' +
        '</div>' +
        
        // 牙体缺损属性
        '<div id="defect_attrs" class="disease-attrs" style="display:none;">' +
        '<div class="mb-2">' +
        '<label class="form-label small mb-1">缺损范围</label>' +
        '<select class="form-select form-select-sm" name="defect_range">' +
        '<option value="小范围">小范围（≤牙体表面积1/4）</option>' +
        '<option value="中范围">中范围（1/4＜面积≤1/2）</option>' +
        '<option value="大范围">大范围（面积＞1/2）</option>' +
        '</select>' +
        '</div>' +
        '<div class="mb-2">' +
        '<label class="form-label small mb-1">缺损原因</label>' +
        '<select class="form-select form-select-sm" name="defect_cause">' +
        '<option value="外伤">外伤</option>' +
        '<option value="龋坏">龋坏</option>' +
        '<option value="磨损">磨损</option>' +
        '<option value="酸蚀">酸蚀</option>' +
        '<option value="发育异常">发育异常</option>' +
        '</select>' +
        '</div>' +
        '</div>' +
        
        // 四环素牙属性
        '<div id="tetracycline_attrs" class="disease-attrs" style="display:none;">' +
        '<div class="mb-2">' +
        '<label class="form-label small mb-1">着色程度</label>' +
        '<select class="form-select form-select-sm" name="tetracycline_degree">' +
        '<option value="轻度">轻度（牙面呈淡黄色或淡灰色）</option>' +
        '<option value="中度">中度（牙面呈黄色或灰色）</option>' +
        '<option value="重度">重度（牙面呈棕褐色、灰褐色或黑色）</option>' +
        '</select>' +
        '</div>' +
        '<div class="mb-2">' +
        '<label class="form-label small mb-1">着色范围</label>' +
        '<select class="form-select form-select-sm" name="tetracycline_range">' +
        '<option value="局部">局部（单个牙面或部分区域着色）</option>' +
        '<option value="全部">全部（全牙面着色）</option>' +
        '</select>' +
        '</div>' +
        '</div>' +
        
        // 氟斑牙属性
        '<div id="fluorosis_attrs" class="disease-attrs" style="display:none;">' +
        '<div class="mb-2">' +
        '<label class="form-label small mb-1">病变程度</label>' +
        '<select class="form-select form-select-sm" name="fluorosis_degree">' +
        '<option value="白垩型">白垩型（牙面呈白垩色条纹或斑块）</option>' +
        '<option value="着色型">着色型（牙面呈黄色、棕色或褐色斑块）</option>' +
        '<option value="缺损型">缺损型（牙面出现凹陷缺损）</option>' +
        '</select>' +
        '</div>' +
        '<div class="mb-2">' +
        '<label class="form-label small mb-1">病变范围</label>' +
        '<select class="form-select form-select-sm" name="fluorosis_range">' +
        '<option value="单个牙">单个牙</option>' +
        '<option value="多个牙">多个牙</option>' +
        '<option value="全口牙">全口牙</option>' +
        '</select>' +
        '</div>' +
        '</div>' +
        
        // 磨损属性
        '<div id="wear_attrs" class="disease-attrs" style="display:none;">' +
        '<div class="mb-2">' +
        '<label class="form-label small mb-1">磨损程度</label>' +
        '<select class="form-select form-select-sm" name="wear_degree">' +
        '<option value="轻度">轻度（牙釉质轻度磨损，牙合面形态基本正常）</option>' +
        '<option value="中度">中度（牙釉质明显磨损，牙本质暴露面积≤牙合面1/2）</option>' +
        '<option value="重度">重度（牙本质暴露面积＞1/2，甚至牙髓暴露或牙冠大部分缺损）</option>' +
        '</select>' +
        '</div>' +
        '</div>' +
        
        '<div class="mb-2">' +
        '<label class="form-label small mb-1">备注</label>' +
        '<textarea class="form-control form-control-sm" id="annotationNotes" rows="2"></textarea>' +
        '</div>' +
        '</form>';
};

// 更新疾病表单字段（动态显示/隐藏）
OralAnnotationSystem.prototype.updateDiseaseFormFields = function() {
    var diseaseType = $('#form_tooth_disease [name="disease_type"]').val();
    
    // 隐藏所有疾病属性
    $('#form_tooth_disease .disease-attrs').hide();
    
    // 根据疾病类型显示相应属性
    if (diseaseType === '龋齿') {
        $('#caries_attrs').show();
    } else if (diseaseType === '牙体缺损') {
        $('#defect_attrs').show();
    } else if (diseaseType === '四环素牙') {
        $('#tetracycline_attrs').show();
    } else if (diseaseType === '氟斑牙') {
        $('#fluorosis_attrs').show();
    } else if (diseaseType === '磨损') {
        $('#wear_attrs').show();
    }
    // 牙面脱矿和釉质裂纹不需要额外属性
};

// 获取牙周疾病表单
OralAnnotationSystem.prototype.getPeriodontalForm = function() {
    return '<form id="form_periodontal">' +
        '<div class="mb-2">' +
        '<label class="form-label small mb-1">牙位</label>' +
        this.getToothSelector() +
        '</div>' +
        '<div class="mb-2">' +
        '<label class="form-label small mb-1">疾病类型</label>' +
        '<select class="form-select form-select-sm" name="periodontal_disease_type">' +
        '<option value="牙龈炎症">牙龈炎症</option>' +
        '<option value="牙龈退缩">牙龈退缩</option>' +
        '</select>' +
        '</div>' +
        
        // 牙龈炎症属性
        '<div id="gingivitis_attrs" class="periodontal-attrs" style="display:none;">' +
        '<div class="mb-2">' +
        '<label class="form-label small mb-1">炎症程度</label>' +
        '<select class="form-select form-select-sm" name="gingivitis_degree">' +
        '<option value="轻度">轻度（牙龈轻度充血、水肿，探诊不出血或轻度出血）</option>' +
        '<option value="中度">中度（牙龈明显充血、水肿，探诊出血明显）</option>' +
        '<option value="重度">重度（牙龈重度充血、水肿，伴溃疡或坏死，探诊出血严重，可有自发性出血）</option>' +
        '</select>' +
        '</div>' +
        '<div class="mb-2">' +
        '<label class="form-label small mb-1">颜色</label>' +
        '<select class="form-select form-select-sm" name="gingivitis_color">' +
        '<option value="正常色">正常色</option>' +
        '<option value="淡红色→鲜红色">淡红色→鲜红色</option>' +
        '<option value="鲜红色→暗红色">鲜红色→暗红色</option>' +
        '<option value="暗红色→紫红色">暗红色→紫红色</option>' +
        '<option value="瘀斑或苍白">瘀斑或苍白</option>' +
        '</select>' +
        '</div>' +
        '<div class="mb-2">' +
        '<label class="form-label small mb-1">形态</label>' +
        '<select class="form-select form-select-sm" name="gingivitis_morphology">' +
        '<option value="正常形态">正常形态</option>' +
        '<option value="龈乳头轻度水肿，点彩略减少">龈乳头轻度水肿，点彩略减少</option>' +
        '<option value="龈乳头明显肿胀，边缘圆钝，点彩明显减少或消失">龈乳头明显肿胀，边缘圆钝，点彩明显减少或消失</option>' +
        '<option value="牙龈整体肿胀，边缘与牙面分离，龈乳头呈球状或半球状隆起，甚至覆盖部分牙面，点彩完全消失">牙龈整体肿胀，边缘与牙面分离，龈乳头呈球状或半球状隆起，甚至覆盖部分牙面，点彩完全消失</option>' +
        '</select>' +
        '</div>' +
        '</div>' +
        
        // 牙龈退缩属性
        '<div id="recession_attrs" class="periodontal-attrs" style="display:none;">' +
        '<div class="mb-2">' +
        '<label class="form-label small mb-1">退缩部位</label>' +
        '<select class="form-select form-select-sm" name="recession_location">' +
        '<option value="唇颊侧">唇颊侧</option>' +
        '<option value="舌腭侧">舌腭侧</option>' +
        '</select>' +
        '</div>' +
        '<div class="mb-2">' +
        '<label class="form-label small mb-1">退缩程度</label>' +
        '<select class="form-select form-select-sm" name="recession_degree">' +
        '<option value="轻度">轻度（牙龈退缩≤1mm）</option>' +
        '<option value="中度">中度（1mm＜牙龈退缩≤3mm）</option>' +
        '<option value="重度">重度（牙龈退缩＞3mm）</option>' +
        '</select>' +
        '</div>' +
        '<div class="mb-2">' +
        '<label class="form-label small mb-1">牙根暴露情况</label>' +
        '<select class="form-select form-select-sm" name="root_exposure">' +
        '<option value="部分暴露">部分暴露</option>' +
        '<option value="完全暴露">完全暴露</option>' +
        '</select>' +
        '</div>' +
        '</div>' +
        
        '<div class="mb-2">' +
        '<label class="form-label small mb-1">备注</label>' +
        '<textarea class="form-control form-control-sm" id="annotationNotes" rows="2"></textarea>' +
        '</div>' +
        '</form>';
};

// 更新牙周疾病表单字段
OralAnnotationSystem.prototype.updatePeriodontalFormFields = function() {
    var diseaseType = $('#form_periodontal [name="periodontal_disease_type"]').val();
    
    // 隐藏所有属性
    $('#form_periodontal .periodontal-attrs').hide();
    
    // 根据疾病类型显示相应属性
    if (diseaseType === '牙龈炎症') {
        $('#gingivitis_attrs').show();
    } else if (diseaseType === '牙龈退缩') {
        $('#recession_attrs').show();
    }
};

// 获取字段名到中文标签的映射（使用统一的字段标签定义）
OralAnnotationSystem.prototype.getFieldLabelMap = function() {
    // 直接返回统一的字段标签映射
    return FIELD_LABEL_MAP;
};

// 获取修复体表单
OralAnnotationSystem.prototype.getRestorationForm = function() {
    return '<form id="form_restoration">' +
        '<div class="mb-2">' +
        '<label class="form-label small mb-1">牙位</label>' +
        this.getToothSelector() +
        '</div>' +
        '<div class="mb-2">' +
        '<label class="form-label small mb-1">修复体类型</label>' +
        '<select class="form-select form-select-sm" name="restoration_type">' +
        '<option value="树脂充填体">树脂充填体</option>' +
        '<option value="玻璃离子充填体">玻璃离子充填体</option>' +
        '<option value="水门汀充填体">水门汀充填体</option>' +
        '<option value="金属充填体">金属充填体</option>' +
        '<option value="树脂嵌体">树脂嵌体</option>' +
        '<option value="瓷嵌体">瓷嵌体</option>' +
        '<option value="金属嵌体">金属嵌体</option>' +
        '<option value="金属全冠">金属全冠</option>' +
        '<option value="烤瓷全冠">烤瓷全冠</option>' +
        '<option value="全瓷全冠">全瓷全冠</option>' +
        '<option value="树脂贴面">树脂贴面</option>' +
        '<option value="瓷贴面">瓷贴面</option>' +
        '<option value="金属固定桥">金属固定桥</option>' +
        '<option value="烤瓷固定桥">烤瓷固定桥</option>' +
        '<option value="全瓷固定桥">全瓷固定桥</option>' +
        '<option value="种植体基台">种植体基台</option>' +
        '<option value="种植体上部修复体">种植体上部修复体</option>' +
        '</select>' +
        '</div>' +
        '<div class="mb-2">' +
        '<label class="form-label small mb-1">备注</label>' +
        '<textarea class="form-control form-control-sm" id="annotationNotes" rows="2"></textarea>' +
        '</div>' +
        '</form>';
};

// 获取发育异常表单
OralAnnotationSystem.prototype.getDevelopmentalForm = function() {
    return '<form id="form_developmental">' +
        '<div class="mb-2">' +
        '<label class="form-label small mb-1">异常类别</label>' +
        '<select class="form-select form-select-sm" name="anomaly_category">' +
        '<option value="牙齿数目异常">牙齿数目异常</option>' +
        '<option value="牙齿形态异常">牙齿形态异常</option>' +
        '<option value="牙齿萌出异常">牙齿萌出异常</option>' +
        '</select>' +
        '</div>' +
        '<div class="mb-2">' +
        '<label class="form-label small mb-1">牙位</label>' +
        this.getToothSelector() +
        '</div>' +
        '<div class="mb-2">' +
        '<label class="form-label small mb-1">异常类型</label>' +
        '<select class="form-select form-select-sm" name="anomaly_type">' +
        '<option value="多生牙">多生牙</option>' +
        '<option value="缺牙">缺牙</option>' +
        '<option value="畸形中央尖">畸形中央尖</option>' +
        '<option value="牙中牙">牙中牙</option>' +
        '<option value="融合牙">融合牙</option>' +
        '<option value="双生牙">双生牙</option>' +
        '<option value="过小牙">过小牙</option>' +
        '<option value="过大牙">过大牙</option>' +
        '<option value="萌出过早">萌出过早</option>' +
        '<option value="萌出过迟">萌出过迟</option>' +
        '<option value="异位萌出">异位萌出</option>' +
        '</select>' +
        '</div>' +
        // 异位萌出方向
        '<div id="ectopic_direction_attrs" class="developmental-attrs" style="display:none;">' +
        '<div class="mb-2">' +
        '<label class="form-label small mb-1">异位方向</label>' +
        '<select class="form-select form-select-sm" name="ectopic_direction">' +
        '<option value="唇向异位">唇向异位</option>' +
        '<option value="舌向异位">舌向异位</option>' +
        '<option value="颊向异位">颊向异位</option>' +
        '<option value="腭向异位">腭向异位</option>' +
        '</select>' +
        '</div>' +
        '</div>' +
        '<div class="mb-2">' +
        '<label class="form-label small mb-1">备注</label>' +
        '<textarea class="form-control form-control-sm" id="annotationNotes" rows="2"></textarea>' +
        '</div>' +
        '</form>';
};

// 获取牙列异常表单
OralAnnotationSystem.prototype.getDentitionForm = function() {
    return '<form id="form_dentition">' +
        '<div class="mb-2">' +
        '<label class="form-label small mb-1">牙位（可多选）</label>' +
        this.getToothSelector() +
        '</div>' +
        '<div class="mb-2">' +
        '<label class="form-label small mb-1">异常类型</label>' +
        '<select class="form-select form-select-sm" name="anomaly_type">' +
        '<option value="牙列拥挤">牙列拥挤</option>' +
        '<option value="牙列间隙">牙列间隙</option>' +
        '<option value="前牙反合">前牙反合</option>' +
        '<option value="前牙深覆盖">前牙深覆盖</option>' +
        '<option value="前牙深覆合">前牙深覆合</option>' +
        '<option value="后牙反合">后牙反合</option>' +
        '<option value="后牙锁合">后牙锁合</option>' +
        '</select>' +
        '</div>' +
        
        // 牙列拥挤程度
        '<div id="crowding_attrs" class="dentition-attrs" style="display:none;">' +
        '<div class="mb-2">' +
        '<label class="form-label small mb-1">拥挤程度</label>' +
        '<select class="form-select form-select-sm" name="crowding_degree">' +
        '<option value="轻度">轻度（牙弓间隙差≤4mm）</option>' +
        '<option value="中度">中度（4mm＜间隙差≤8mm）</option>' +
        '<option value="重度">重度（间隙差＞8mm）</option>' +
        '</select>' +
        '</div>' +
        '</div>' +
        
        // 牙列间隙程度
        '<div id="spacing_attrs" class="dentition-attrs" style="display:none;">' +
        '<div class="mb-2">' +
        '<label class="form-label small mb-1">稀疏程度</label>' +
        '<select class="form-select form-select-sm" name="spacing_degree">' +
        '<option value="轻度">轻度（间隙总量≤4mm）</option>' +
        '<option value="中度">中度（4mm＜间隙总量≤8mm）</option>' +
        '<option value="重度">重度（间隙总量＞8mm）</option>' +
        '</select>' +
        '</div>' +
        '</div>' +
        
        // 前牙反合程度
        '<div id="anterior_crossbite_attrs" class="dentition-attrs" style="display:none;">' +
        '<div class="mb-2">' +
        '<label class="form-label small mb-1">反合程度</label>' +
        '<select class="form-select form-select-sm" name="crossbite_degree">' +
        '<option value="轻度">轻度（下前牙覆盖上前牙≤1mm）</option>' +
        '<option value="中度">中度（1mm＜覆盖≤3mm）</option>' +
        '<option value="重度">重度（覆盖＞3mm）</option>' +
        '</select>' +
        '</div>' +
        '</div>' +
        
        // 前牙深覆盖程度
        '<div id="deep_overjet_attrs" class="dentition-attrs" style="display:none;">' +
        '<div class="mb-2">' +
        '<label class="form-label small mb-1">深覆盖程度</label>' +
        '<select class="form-select form-select-sm" name="overjet_degree">' +
        '<option value="轻度">轻度（覆盖≤3mm）</option>' +
        '<option value="中度">中度（3mm＜覆盖≤5mm）</option>' +
        '<option value="重度">重度（覆盖＞5mm）</option>' +
        '</select>' +
        '</div>' +
        '</div>' +
        
        // 前牙深覆合程度
        '<div id="deep_overbite_attrs" class="dentition-attrs" style="display:none;">' +
        '<div class="mb-2">' +
        '<label class="form-label small mb-1">深覆合程度</label>' +
        '<select class="form-select form-select-sm" name="overbite_degree">' +
        '<option value="轻度">轻度（下前牙咬在上前牙舌侧牙冠1/3以内）</option>' +
        '<option value="中度">中度（咬在1/3-2/3之间）</option>' +
        '<option value="重度">重度（咬在2/3以上或咬及牙龈）</option>' +
        '</select>' +
        '</div>' +
        '</div>' +
        
        '<div class="mb-2">' +
        '<label class="form-label small mb-1">备注</label>' +
        '<textarea class="form-control form-control-sm" id="annotationNotes" rows="2"></textarea>' +
        '</div>' +
        '</form>';
};

// 更新牙列异常表单字段
OralAnnotationSystem.prototype.updateDentitionFormFields = function() {
    var anomalyType = $('#form_dentition [name="anomaly_type"]').val();
    
    // 隐藏所有属性
    $('#form_dentition .dentition-attrs').hide();
    
    // 根据异常类型显示相应属性
    if (anomalyType === '牙列拥挤') {
        $('#crowding_attrs').show();
    } else if (anomalyType === '牙列间隙') {
        $('#spacing_attrs').show();
    } else if (anomalyType === '前牙反合') {
        $('#anterior_crossbite_attrs').show();
    } else if (anomalyType === '前牙深覆盖') {
        $('#deep_overjet_attrs').show();
    } else if (anomalyType === '前牙深覆合') {
        $('#deep_overbite_attrs').show();
    }
    // posterior_crossbite和scissor_bite只需要标注牙位，不需要程度
};

// 获取牙位选择器
OralAnnotationSystem.prototype.getToothSelector = function() {
    var html = '<select class="form-select form-select-sm" name="tooth_position">';
    
    if (this.currentDentitionType === 'permanent' || this.currentDentitionType === 'mixed') {
        html += '<optgroup label="恒牙">';
        // 右上颌 11-18
        for (var i = 1; i <= 8; i++) {
            html += '<option value="1' + i + '">1' + i + '</option>';
        }
        // 左上颌 21-28
        for (var i = 1; i <= 8; i++) {
            html += '<option value="2' + i + '">2' + i + '</option>';
        }
        // 左下颌 31-38
        for (var i = 1; i <= 8; i++) {
            html += '<option value="3' + i + '">3' + i + '</option>';
        }
        // 右下颌 41-48
        for (var i = 1; i <= 8; i++) {
            html += '<option value="4' + i + '">4' + i + '</option>';
        }
        html += '</optgroup>';
    }
    
    if (this.currentDentitionType === 'deciduous' || this.currentDentitionType === 'mixed') {
        html += '<optgroup label="乳牙">';
        // 右上颌 A1-A5
        for (var i = 1; i <= 5; i++) {
            html += '<option value="A' + i + '">A' + i + '</option>';
        }
        // 左上颌 B1-B5
        for (var i = 1; i <= 5; i++) {
            html += '<option value="B' + i + '">B' + i + '</option>';
        }
        // 左下颌 C1-C5
        for (var i = 1; i <= 5; i++) {
            html += '<option value="C' + i + '">C' + i + '</option>';
        }
        // 右下颌 D1-D5
        for (var i = 1; i <= 5; i++) {
            html += '<option value="D' + i + '">D' + i + '</option>';
        }
        html += '</optgroup>';
    }
    
    html += '<optgroup label="其他">';
    html += '<option value="多生牙">多生牙</option>';
    html += '<option value="融合牙">融合牙</option>';
    html += '</optgroup>';
    
    html += '</select>';
    
    return html;
};

// ==================== 缩放功能 ====================

// 初始化缩放事件
OralAnnotationSystem.prototype.initZoomEvents = function() {
    var self = this;
    var container = this.image ? this.image.parentElement : null;
    if (!container) return;
    
    // 鼠标滚轮缩放
    container.addEventListener('wheel', function(e) {
        if (e.ctrlKey || e.metaKey) {  // Ctrl/Cmd + 滚轮
            e.preventDefault();
            var delta = e.deltaY > 0 ? -self.scaleStep : self.scaleStep;
            self.zoomImage(delta, e.clientX, e.clientY);
        }
    }, { passive: false });
};

// 缩放图片
OralAnnotationSystem.prototype.zoomImage = function(delta, centerX, centerY) {
    if (!this.image) return;
    
    var currentScale = this.imageScale;
    var newScale = currentScale + delta;
    
    // 限制缩放范围
    newScale = Math.max(this.minScale, Math.min(this.maxScale, newScale));
    
    if (newScale === currentScale) return;
    
    // 如果指定了中心点，以该点为中心缩放
    if (centerX !== undefined && centerY !== undefined) {
        var container = this.image.parentElement;
        var containerRect = container.getBoundingClientRect();
        var containerStyle = window.getComputedStyle(container);
        var paddingLeft = parseFloat(containerStyle.paddingLeft) || 0;
        var paddingTop = parseFloat(containerStyle.paddingTop) || 0;
        
        // 计算相对于容器的坐标
        var x = centerX - containerRect.left - paddingLeft;
        var y = centerY - containerRect.top - paddingTop;
        
        // 计算缩放中心点相对于图片的坐标
        var imgX = (x - this.imagePanX) / currentScale;
        var imgY = (y - this.imagePanY) / currentScale;
        
        // 调整偏移量，使缩放中心点保持不变
        this.imagePanX = x - imgX * newScale;
        this.imagePanY = y - imgY * newScale;
    }
    
    this.imageScale = newScale;
    this.resizeCanvas();
    this.updateImageTransform();
    this.updateZoomButtons();
};

// 放大
OralAnnotationSystem.prototype.zoomIn = function() {
    this.zoomImage(this.scaleStep);
};

// 缩小
OralAnnotationSystem.prototype.zoomOut = function() {
    this.zoomImage(-this.scaleStep);
};

// 重置缩放
OralAnnotationSystem.prototype.zoomReset = function() {
    this.imageScale = 1.0;
    this.imagePanX = 0;
    this.imagePanY = 0;
    
    this.resizeCanvas();
    this.updateImageTransform();
    this.updateZoomButtons();
};

// 适应窗口
OralAnnotationSystem.prototype.zoomFit = function() {
    if (!this.image) return;
    
    var container = this.image.parentElement;
    var containerRect = container.getBoundingClientRect();
    var containerStyle = window.getComputedStyle(container);
    var paddingLeft = parseFloat(containerStyle.paddingLeft) || 0;
    var paddingRight = parseFloat(containerStyle.paddingRight) || 0;
    var paddingTop = parseFloat(containerStyle.paddingTop) || 0;
    var paddingBottom = parseFloat(containerStyle.paddingBottom) || 0;
    
    var availableWidth = containerRect.width - paddingLeft - paddingRight;
    var availableHeight = containerRect.height - paddingTop - paddingBottom;
    
    var imgWidth = this.image.width;
    var imgHeight = this.image.height;
    
    // 计算适应窗口的缩放比例
    var scaleX = availableWidth / imgWidth;
    var scaleY = availableHeight / imgHeight;
    var scale = Math.min(scaleX, scaleY, 1.0);  // 不超过原始大小
    
    this.imageScale = scale;
    this.imagePanX = paddingLeft;
    this.imagePanY = paddingTop;
    
    this.resizeCanvas();
    this.updateImageTransform();
    this.updateZoomButtons();
};

// 更新缩放按钮状态
OralAnnotationSystem.prototype.updateZoomButtons = function() {
    var scale = this.imageScale;
    var scalePercent = Math.round(scale * 100);
    
    // 更新缩放比例显示
    $('.zoom-level').text(scalePercent + '%');
    
    // 更新按钮状态
    $('.btn-zoom-reset').prop('disabled', scale === 1.0);
};
