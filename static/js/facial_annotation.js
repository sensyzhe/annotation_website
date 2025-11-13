/**
 * 面部图片标注系统
 * 支持特征点标记 + 表单填写
 * 使用ES5语法确保兼容性
 */

function FacialAnnotationSystem(config) {
    var self = this;
    
    this.canvas = document.getElementById(config.canvasId);
    this.ctx = this.canvas.getContext('2d');
    this.image = document.getElementById(config.imageElementId);
    this.patientId = config.patientId;
    this.oralImageId = config.oralImageId;
    this.photoType = config.photoType;
    this.saveUrl = config.saveUrl;
    this.loadUrl = config.loadUrl;
    this.completeUrl = config.completeUrl;
    this.redirectUrl = config.redirectUrl;  // 完成后的跳转URL
    
    // 标注数据
    this.landmarkPoints = [];  // 特征点: [{name: "鼻尖", x: 0.5, y: 0.4}, ...]
    this.annotationData = {};  // 表单数据
    this.measurements = {};    // 测量数据
    this.notes = '';
    
    this.init();
}

// 初始化
FacialAnnotationSystem.prototype.init = function() {
    this.initCanvas();
    this.initEventListeners();
    this.initForm();
    this.loadAnnotations();
};

// 初始化Canvas
FacialAnnotationSystem.prototype.initCanvas = function() {
    var self = this;
    if (this.image.complete) {
        this.resizeCanvas();
    } else {
        this.image.onload = function() {
            self.resizeCanvas();
        };
    }
};

// 调整Canvas大小
FacialAnnotationSystem.prototype.resizeCanvas = function() {
    this.canvas.width = this.image.width;
    this.canvas.height = this.image.height;
    this.redrawCanvas();
};

// 初始化事件监听
FacialAnnotationSystem.prototype.initEventListeners = function() {
    var self = this;
    
    // Canvas点击事件 - 添加特征点
    this.canvas.addEventListener('click', function(e) {
        self.handleCanvasClick(e);
    });
    
    // 特征点类型选择变化
    $('#landmarkType').change(function() {
        // 可以添加特征点类型变化的处理逻辑
    });
};

// 处理Canvas点击
FacialAnnotationSystem.prototype.handleCanvasClick = function(e) {
    var coords = this.getCanvasCoords(e);
    var landmarkType = $('#landmarkType').val();
    
    if (!landmarkType) {
        alert('请先选择特征点类型');
        return;
    }
    
    // 检查是否已存在该类型的特征点
    var existingIndex = -1;
    for (var i = 0; i < this.landmarkPoints.length; i++) {
        if (this.landmarkPoints[i].name === landmarkType) {
            existingIndex = i;
            break;
        }
    }
    
    // 转换为相对坐标
    var relativeCoords = {
        name: landmarkType,
        x: coords.x / this.canvas.width,
        y: coords.y / this.canvas.height
    };
    
    if (existingIndex >= 0) {
        // 更新现有特征点
        this.landmarkPoints[existingIndex] = relativeCoords;
    } else {
        // 添加新特征点
        this.landmarkPoints.push(relativeCoords);
    }
    
    this.redrawCanvas();
    this.updateLandmarksList();
    
    console.log('特征点已添加/更新:', landmarkType, coords);
};

// 获取Canvas坐标
FacialAnnotationSystem.prototype.getCanvasCoords = function(e) {
    var rect = this.canvas.getBoundingClientRect();
    return {
        x: e.clientX - rect.left,
        y: e.clientY - rect.top
    };
};

// 重绘Canvas
FacialAnnotationSystem.prototype.redrawCanvas = function() {
    this.ctx.clearRect(0, 0, this.canvas.width, this.canvas.height);
    
    // 绘制所有特征点
    for (var i = 0; i < this.landmarkPoints.length; i++) {
        this.drawLandmark(this.landmarkPoints[i]);
    }
};

// 绘制单个特征点
FacialAnnotationSystem.prototype.drawLandmark = function(landmark) {
    var x = landmark.x * this.canvas.width;
    var y = landmark.y * this.canvas.height;
    
    // 绘制特征点
    this.ctx.fillStyle = '#ff0000';
    this.ctx.strokeStyle = '#ffffff';
    this.ctx.lineWidth = 2;
    
    this.ctx.beginPath();
    this.ctx.arc(x, y, 6, 0, 2 * Math.PI);
    this.ctx.fill();
    this.ctx.stroke();
    
    // 绘制标签
    this.ctx.font = 'bold 12px Arial';
    this.ctx.fillStyle = '#000000';
    this.ctx.strokeStyle = '#ffffff';
    this.ctx.lineWidth = 3;
    
    var textWidth = this.ctx.measureText(landmark.name).width;
    var textX = x - textWidth / 2;
    var textY = y - 15;
    
    // 绘制文字背景
    this.ctx.strokeText(landmark.name, textX, textY);
    this.ctx.fillText(landmark.name, textX, textY);
};

// 更新特征点列表
FacialAnnotationSystem.prototype.updateLandmarksList = function() {
    var container = $('#landmarksList');
    var count = this.landmarkPoints.length;
    
    $('#landmarkCount').text(count);
    
    if (count === 0) {
        container.html('<p class="text-muted small text-center mb-0">暂无特征点</p>');
        return;
    }
    
    var html = '';
    for (var i = 0; i < this.landmarkPoints.length; i++) {
        var landmark = this.landmarkPoints[i];
        html += '<div class="card mb-1">';
        html += '  <div class="card-body p-2">';
        html += '    <div class="d-flex justify-content-between align-items-center">';
        html += '      <span class="small">' + landmark.name + '</span>';
        html += '      <button class="btn btn-sm btn-outline-danger" onclick="window.facialAnnotation.deleteLandmark(' + i + ')">';
        html += '        <i class="bi bi-trash"></i>';
        html += '      </button>';
        html += '    </div>';
        html += '  </div>';
        html += '</div>';
    }
    
    container.html(html);
};

// 删除特征点
FacialAnnotationSystem.prototype.deleteLandmark = function(index) {
    if (confirm('确定删除此特征点吗？')) {
        this.landmarkPoints.splice(index, 1);
        this.redrawCanvas();
        this.updateLandmarksList();
    }
};

// 初始化表单
FacialAnnotationSystem.prototype.initForm = function() {
    var formHtml = '';
    
    if (this.photoType === 'frontal') {
        formHtml = this.getFrontalForm();
    } else if (this.photoType === 'lateral') {
        formHtml = this.getLateralForm();
    } else if (this.photoType === 'smile') {
        formHtml = this.getSmileForm();
    }
    
    $('#annotationForm').html(formHtml);
};

// 正面照表单
FacialAnnotationSystem.prototype.getFrontalForm = function() {
    return '<form id="frontalForm">' +
        '<div class="form-section">' +
        '<h6>面部对称性</h6>' +
        '<div class="mb-2">' +
        '<label class="form-label small">对称状态</label>' +
        '<select class="form-select form-select-sm" name="symmetry_status">' +
        '<option value="对称">对称</option>' +
        '<option value="不对称">不对称</option>' +
        '</select>' +
        '</div>' +
        '<div class="mb-2">' +
        '<label class="form-label small">不对称部位</label>' +
        '<div class="form-check form-check-inline">' +
        '<input class="form-check-input" type="checkbox" name="asymmetric_parts" value="额部">' +
        '<label class="form-check-label small">额部</label>' +
        '</div>' +
        '<div class="form-check form-check-inline">' +
        '<input class="form-check-input" type="checkbox" name="asymmetric_parts" value="眼部">' +
        '<label class="form-check-label small">眼部</label>' +
        '</div>' +
        '<div class="form-check form-check-inline">' +
        '<input class="form-check-input" type="checkbox" name="asymmetric_parts" value="鼻部">' +
        '<label class="form-check-label small">鼻部</label>' +
        '</div>' +
        '<div class="form-check form-check-inline">' +
        '<input class="form-check-input" type="checkbox" name="asymmetric_parts" value="唇部">' +
        '<label class="form-check-label small">唇部</label>' +
        '</div>' +
        '<div class="form-check form-check-inline">' +
        '<input class="form-check-input" type="checkbox" name="asymmetric_parts" value="颊部">' +
        '<label class="form-check-label small">颊部</label>' +
        '</div>' +
        '<div class="form-check form-check-inline">' +
        '<input class="form-check-input" type="checkbox" name="asymmetric_parts" value="下颌部">' +
        '<label class="form-check-label small">下颌部</label>' +
        '</div>' +
        '</div>' +
        '<div class="mb-2">' +
        '<label class="form-label small">不对称差异程度(mm)</label>' +
        '<input type="number" class="form-control form-control-sm" name="difference_mm" step="0.1">' +
        '</div>' +
        '</div>' +
        
        '<div class="form-section">' +
        '<h6>静态唇相关</h6>' +
        '<div class="mb-2">' +
        '<label class="form-label small">唇形</label>' +
        '<select class="form-select form-select-sm" name="lip_shape">' +
        '<option value="正常">正常</option>' +
        '<option value="厚唇">厚唇</option>' +
        '<option value="薄唇">薄唇</option>' +
        '<option value="唇短缩">唇短缩</option>' +
        '</select>' +
        '</div>' +
        '<div class="mb-2">' +
        '<label class="form-label small">唇闭合状态</label>' +
        '<select class="form-select form-select-sm" name="lip_closure">' +
        '<option value="闭合">闭合（双唇无缝隙）</option>' +
        '<option value="唇闭合不全">唇闭合不全</option>' +
        '</select>' +
        '</div>' +
        '<div class="mb-2">' +
        '<label class="form-label small">静态唇覆盖</label>' +
        '<select class="form-select form-select-sm" name="lip_coverage">' +
        '<option value="覆盖牙冠1/3">覆盖牙冠1/3（正常）</option>' +
        '<option value="覆盖过多">覆盖过多（超过牙冠1/3）</option>' +
        '<option value="覆盖不足">覆盖不足</option>' +
        '</select>' +
        '</div>' +
        '<div class="mb-2">' +
        '<label class="form-label small">暴露牙冠长度(mm)</label>' +
        '<input type="number" class="form-control form-control-sm" name="exposure_mm" step="0.1">' +
        '</div>' +
        '</div>' +
        
        '<div class="form-section">' +
        '<h6>颏部及周围形态</h6>' +
        '<div class="mb-2">' +
        '<label class="form-label small">颏唇沟</label>' +
        '<select class="form-select form-select-sm" name="labiomental_groove">' +
        '<option value="深">深</option>' +
        '<option value="不明显">不明显</option>' +
        '<option value="平坦">平坦</option>' +
        '</select>' +
        '</div>' +
        '<div class="mb-2">' +
        '<label class="form-label small">闭嘴紧张</label>' +
        '<select class="form-select form-select-sm" name="tension_degree">' +
        '<option value="">无</option>' +
        '<option value="轻度">轻度</option>' +
        '<option value="中度">中度</option>' +
        '<option value="重度">重度</option>' +
        '</select>' +
        '</div>' +
        '<div class="mb-2">' +
        '<label class="form-label small">颏窝</label>' +
        '<select class="form-select form-select-sm" name="mental_fossa">' +
        '<option value="无">无</option>' +
        '<option value="浅">浅</option>' +
        '<option value="深">深</option>' +
        '</select>' +
        '</div>' +
        '<div class="mb-2">' +
        '<label class="form-label small">颏窝深度</label>' +
        '<select class="form-select form-select-sm" name="fossa_depth">' +
        '<option value="">无</option>' +
        '<option value="轻度">轻度</option>' +
        '<option value="中度">中度</option>' +
        '<option value="重度">重度</option>' +
        '</select>' +
        '</div>' +
        '</div>' +
        
        '<div class="mb-2">' +
        '<label class="form-label small">备注</label>' +
        '<textarea class="form-control form-control-sm" name="notes" rows="3"></textarea>' +
        '</div>' +
        '</form>';
};

// 侧面照表单
FacialAnnotationSystem.prototype.getLateralForm = function() {
    return '<form id="lateralForm">' +
        '<div class="form-section">' +
        '<h6>面部侧面型</h6>' +
        '<div class="mb-2">' +
        '<label class="form-label small">侧面型分类</label>' +
        '<select class="form-select form-select-sm" name="profile_type">' +
        '<option value="直面型">直面型</option>' +
        '<option value="凸面型">凸面型</option>' +
        '<option value="凹面型">凹面型</option>' +
        '</select>' +
        '</div>' +
        '<div class="mb-2">' +
        '<label class="form-label small">侧面型主导因素</label>' +
        '<select class="form-select form-select-sm" name="dominant_factor">' +
        '<option value="上颌前突">上颌前突</option>' +
        '<option value="下颌后缩">下颌后缩</option>' +
        '<option value="双颌前突">双颌前突</option>' +
        '<option value="下颌前突">下颌前突</option>' +
        '</select>' +
        '</div>' +
        '<div class="mb-2">' +
        '<label class="form-label small">垂直类型</label>' +
        '<select class="form-select form-select-sm" name="vertical_type">' +
        '<option value="低角">低角</option>' +
        '<option value="均角">均角</option>' +
        '<option value="高角">高角</option>' +
        '</select>' +
        '</div>' +
        '</div>' +
        
        '<div class="form-section">' +
        '<h6>面部比例</h6>' +
        '<div class="mb-2">' +
        '<label class="form-label small">中1/3（眉弓-鼻底）</label>' +
        '<select class="form-select form-select-sm" name="middle_third">' +
        '<option value="协调">协调</option>' +
        '<option value="凹陷">凹陷</option>' +
        '<option value="前突">前突</option>' +
        '<option value="过长">过长</option>' +
        '<option value="过短">过短</option>' +
        '</select>' +
        '</div>' +
        '<div class="mb-2">' +
        '<label class="form-label small">下1/3（鼻底-颏底）</label>' +
        '<select class="form-select form-select-sm" name="lower_third">' +
        '<option value="协调">协调</option>' +
        '<option value="过短">过短</option>' +
        '<option value="过长">过长</option>' +
        '</select>' +
        '</div>' +
        '</div>' +
        
        '<div class="mb-2">' +
        '<label class="form-label small">备注</label>' +
        '<textarea class="form-control form-control-sm" name="notes" rows="3"></textarea>' +
        '</div>' +
        '</form>';
};

// 微笑照表单
FacialAnnotationSystem.prototype.getSmileForm = function() {
    return '<form id="smileForm">' +
        '<div class="form-section">' +
        '<h6>颌平面</h6>' +
        '<div class="mb-2">' +
        '<label class="form-label small">颌平面状态</label>' +
        '<select class="form-select form-select-sm" name="occlusal_plane">' +
        '<option value="正常">正常</option>' +
        '<option value="偏斜">偏斜</option>' +
        '</select>' +
        '</div>' +
        '<div class="mb-2">' +
        '<label class="form-label small">偏斜方向</label>' +
        '<select class="form-select form-select-sm" name="cant_direction">' +
        '<option value="">无偏斜</option>' +
        '<option value="左侧高">左侧高</option>' +
        '<option value="右侧高">右侧高</option>' +
        '</select>' +
        '</div>' +
        '</div>' +
        
        '<div class="form-section">' +
        '<h6>动态唇齿关系</h6>' +
        '<div class="mb-2">' +
        '<label class="form-label small">露齿状态</label>' +
        '<select class="form-select form-select-sm" name="exposure_status">' +
        '<option value="露齿正常">露齿正常（暴露牙冠1/2-2/3）</option>' +
        '<option value="露齿过少">露齿过少（暴露牙冠<1/2）</option>' +
        '<option value="露齿过多">露齿过多（暴露牙冠>2/3）</option>' +
        '</select>' +
        '</div>' +
        '</div>' +
        
        '<div class="form-section">' +
        '<h6>龈微笑</h6>' +
        '<div class="mb-2">' +
        '<label class="form-label small">露龈情况</label>' +
        '<select class="form-select form-select-sm" name="gingival_exposure">' +
        '<option value="无露龈">无露龈</option>' +
        '<option value="有露龈">有露龈</option>' +
        '</select>' +
        '</div>' +
        '<div class="mb-2">' +
        '<label class="form-label small">露龈程度</label>' +
        '<select class="form-select form-select-sm" name="gingival_degree">' +
        '<option value="">无露龈</option>' +
        '<option value="轻度">轻度（≤1mm）</option>' +
        '<option value="中度">中度（1-2mm）</option>' +
        '<option value="重度">重度（>2mm）</option>' +
        '</select>' +
        '</div>' +
        '<div class="mb-2">' +
        '<label class="form-label small">露龈程度(mm)</label>' +
        '<input type="number" class="form-control form-control-sm" name="exposure_mm" step="0.1">' +
        '</div>' +
        '</div>' +
        
        '<div class="form-section">' +
        '<h6>笑线高度</h6>' +
        '<div class="mb-2">' +
        '<label class="form-label small">笑线类型</label>' +
        '<select class="form-select form-select-sm" name="smile_line_type">' +
        '<option value="低笑线">低笑线</option>' +
        '<option value="中笑线">中笑线</option>' +
        '<option value="高笑线">高笑线</option>' +
        '</select>' +
        '</div>' +
        '<div class="mb-2">' +
        '<label class="form-label small">笑线对称性</label>' +
        '<select class="form-select form-select-sm" name="smile_symmetry">' +
        '<option value="对称">对称</option>' +
        '<option value="不对称">不对称</option>' +
        '</select>' +
        '</div>' +
        '<div class="mb-2">' +
        '<label class="form-label small">偏斜方向</label>' +
        '<select class="form-select form-select-sm" name="smile_cant">' +
        '<option value="">对称</option>' +
        '<option value="左侧高">左侧高</option>' +
        '<option value="右侧高">右侧高</option>' +
        '</select>' +
        '</div>' +
        '</div>' +
        
        '<div class="form-section">' +
        '<h6>中线标注</h6>' +
        '<div class="mb-2">' +
        '<label class="form-label small">上牙中线</label>' +
        '<select class="form-select form-select-sm" name="upper_midline">' +
        '<option value="对齐">与面部正中线对齐</option>' +
        '<option value="偏斜">偏斜</option>' +
        '</select>' +
        '</div>' +
        '<div class="mb-2">' +
        '<label class="form-label small">上中线偏斜方向</label>' +
        '<select class="form-select form-select-sm" name="upper_deviation">' +
        '<option value="">对齐</option>' +
        '<option value="左">左</option>' +
        '<option value="右">右</option>' +
        '</select>' +
        '</div>' +
        '<div class="mb-2">' +
        '<label class="form-label small">上中线偏斜距离(mm)</label>' +
        '<input type="number" class="form-control form-control-sm" name="upper_deviation_mm" step="0.1">' +
        '</div>' +
        '<div class="mb-2">' +
        '<label class="form-label small">下牙中线</label>' +
        '<select class="form-select form-select-sm" name="lower_midline">' +
        '<option value="对齐">与面部正中线对齐</option>' +
        '<option value="偏斜">偏斜</option>' +
        '</select>' +
        '</div>' +
        '<div class="mb-2">' +
        '<label class="form-label small">下中线偏斜方向</label>' +
        '<select class="form-select form-select-sm" name="lower_deviation">' +
        '<option value="">对齐</option>' +
        '<option value="左">左</option>' +
        '<option value="右">右</option>' +
        '</select>' +
        '</div>' +
        '<div class="mb-2">' +
        '<label class="form-label small">下中线偏斜距离(mm)</label>' +
        '<input type="number" class="form-control form-control-sm" name="lower_deviation_mm" step="0.1">' +
        '</div>' +
        '<div class="mb-2">' +
        '<label class="form-label small">上下中线协调性</label>' +
        '<select class="form-select form-select-sm" name="midline_coordination">' +
        '<option value="对齐">对齐</option>' +
        '<option value="错开">错开</option>' +
        '</select>' +
        '</div>' +
        '<div class="mb-2">' +
        '<label class="form-label small">错开距离(mm)</label>' +
        '<input type="number" class="form-control form-control-sm" name="offset_mm" step="0.1">' +
        '</div>' +
        '<div class="mb-2">' +
        '<label class="form-label small">错开方向</label>' +
        '<select class="form-select form-select-sm" name="offset_direction">' +
        '<option value="">对齐</option>' +
        '<option value="上中线偏左">上中线偏左相对下中线</option>' +
        '<option value="上中线偏右">上中线偏右相对下中线</option>' +
        '</select>' +
        '</div>' +
        '</div>' +
        
        '<div class="mb-2">' +
        '<label class="form-label small">备注</label>' +
        '<textarea class="form-control form-control-sm" name="notes" rows="3"></textarea>' +
        '</div>' +
        '</form>';
};

// 收集表单数据
FacialAnnotationSystem.prototype.collectFormData = function() {
    var formId = '#' + this.photoType + 'Form';
    var form = $(formId);
    var data = {};
    
    // 收集所有表单字段
    form.find('input, select, textarea').each(function() {
        var name = $(this).attr('name');
        var value = $(this).val();
        var type = $(this).attr('type');
        
        if (name) {
            if (type === 'checkbox') {
                if (!data[name]) data[name] = [];
                if ($(this).is(':checked')) {
                    data[name].push(value);
                }
            } else {
                data[name] = value;
            }
        }
    });
    
    return data;
};

// 填充表单数据
FacialAnnotationSystem.prototype.fillFormData = function(data) {
    var formId = '#' + this.photoType + 'Form';
    var form = $(formId);
    
    for (var name in data) {
        var value = data[name];
        var field = form.find('[name="' + name + '"]');
        
        if (field.length > 0) {
            if (field.attr('type') === 'checkbox') {
                // 复选框
                if (Array.isArray(value)) {
                    for (var i = 0; i < value.length; i++) {
                        form.find('[name="' + name + '"][value="' + value[i] + '"]').prop('checked', true);
                    }
                }
            } else {
                // 其他类型
                field.val(value);
            }
        }
    }
};

// 加载标注数据
FacialAnnotationSystem.prototype.loadAnnotations = function() {
    var self = this;
    $.ajax({
        url: this.loadUrl,
        type: 'GET',
        success: function(response) {
            if (response.success && response.annotation) {
                var annotation = response.annotation;
                
                // 加载特征点
                self.landmarkPoints = annotation.landmark_points || [];
                
                // 加载表单数据
                if (annotation.annotation_data) {
                    self.fillFormData(annotation.annotation_data);
                }
                
                // 加载备注
                if (annotation.notes) {
                    $('[name="notes"]').val(annotation.notes);
                }
                
                self.redrawCanvas();
                self.updateLandmarksList();
                
                console.log('标注数据加载成功');
            }
        },
        error: function(xhr, status, error) {
            console.error('加载标注数据失败:', error);
        }
    });
};

// 保存标注数据
FacialAnnotationSystem.prototype.saveAnnotations = function() {
    var annotationData = this.collectFormData();
    
    $.ajax({
        url: this.saveUrl,
        type: 'POST',
        contentType: 'application/json',
        data: JSON.stringify({
            annotation_data: annotationData,
            landmark_points: this.landmarkPoints,
            measurements: this.measurements,
            notes: $('[name="notes"]').val()
        }),
        success: function(response) {
            if (response.success) {
                alert('面部标注保存成功！');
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
FacialAnnotationSystem.prototype.completeAnnotation = function() {
    var self = this;
    
    // 先保存当前数据
    var annotationData = this.collectFormData();
    
    $.ajax({
        url: this.saveUrl,
        type: 'POST',
        contentType: 'application/json',
        data: JSON.stringify({
            annotation_data: annotationData,
            landmark_points: this.landmarkPoints,
            measurements: this.measurements,
            notes: $('[name="notes"]').val()
        }),
        success: function(response) {
            if (response.success) {
                // 标记为完成
                $.ajax({
                    url: self.completeUrl,
                    type: 'POST',
                    success: function(completeResponse) {
                        if (completeResponse.success) {
                            alert('面部标注完成并提交审核成功！');
                            // 使用配置中的跳转URL，如果没有则使用默认URL（包含/annotation前缀）
                            var redirectUrl = self.redirectUrl || ('/annotation/patient/' + self.patientId);
                            window.location.href = redirectUrl;
                        } else {
                            alert('提交审核失败：' + completeResponse.message);
                        }
                    },
                    error: function() {
                        alert('提交审核失败，请重试');
                    }
                });
            } else {
                alert('保存失败：' + response.message);
            }
        },
        error: function(xhr, status, error) {
            alert('保存失败，请重试。错误：' + error);
        }
    });
};
