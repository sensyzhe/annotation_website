/**
 * 统一面部图片标注系统
 * 支持同时标注所有面部图片（正面照、侧面照、微笑照）
 * 使用ES5语法确保兼容性
 */

function FacialAnnotationUnifiedSystem(config) {
    var self = this;
    
    this.patientId = config.patientId;
    this.saveUrl = config.saveUrl;
    this.loadUrl = config.loadUrl;
    this.completeUrl = config.completeUrl;
    this.autoAnnotateUrl = config.autoAnnotateUrl;
    this.autoFrontalUrl = config.autoFrontalUrl;
    this.autoFrontal106Url = config.autoFrontal106Url;
    this.autoLipContourUrl = config.autoLipContourUrl;
    
    // 当前状态
    this.currentPhotoType = null;  // 'frontal', 'lateral', 'smile'
    this.currentImageId = null;
    this.currentCanvas = null;
    this.currentCtx = null;
    this.currentImage = null;
    this.selectedLandmarkIndex = -1;  // 选中的特征点索引
    
    // 标注数据（按图片ID组织，每张图片有独立的特征点）
    // {
    //   "image_123": {"landmark_points": [...], "annotation_data": {...}, "photo_type": "frontal", "lip_contours": {...}},
    //   ...
    // }
    this.annotations = {};  // 按图片ID存储
    this.imagePhotoTypes = {};  // 存储每张图片的photo_type: {imageId: photoType}
    this.imageIdByType = { frontal: null, lateral: null, smile: null };  // 新增：每个类型对应的唯一imageId
    
    // 新增: 每个类型的表单数据内存存储
    this.annotationDataByType = { frontal: {}, lateral: {}, smile: {} };
    
    // 初始化图片ID和photo_type的映射（统一使用字符串格式）
    if (config.frontalImages) {
        for (var i = 0; i < config.frontalImages.length; i++) {
            var imageId = String(config.frontalImages[i]);  // 统一转换为字符串
            this.imagePhotoTypes[imageId] = 'frontal';
            // 初始化空数据
            if (!this.annotations[imageId]) {
                this.annotations[imageId] = {
                    landmark_points: [],
                    annotation_data: {},
                    photo_type: 'frontal',
                    lip_contours: null
                };
            }
        }
    }
    if (config.lateralImages) {
        for (var i = 0; i < config.lateralImages.length; i++) {
            var imageId = String(config.lateralImages[i]);  // 统一转换为字符串
            this.imagePhotoTypes[imageId] = 'lateral';
            if (!this.annotations[imageId]) {
                this.annotations[imageId] = {
                    landmark_points: [],
                    annotation_data: {},
                    photo_type: 'lateral',
                    lip_contours: null
                };
            }
        }
    }
    if (config.smileImages) {
        for (var i = 0; i < config.smileImages.length; i++) {
            var imageId = String(config.smileImages[i]);  // 统一转换为字符串
            this.imagePhotoTypes[imageId] = 'smile';
            if (!this.annotations[imageId]) {
                this.annotations[imageId] = {
                    landmark_points: [],
                    annotation_data: {},
                    photo_type: 'smile',
                    lip_contours: null
                };
            }
        }
    }
    
    // 设置每个类型的唯一imageId
    this.imageIdByType.frontal = config.frontalImages && config.frontalImages.length > 0 ? String(config.frontalImages[0]) : null;
    this.imageIdByType.lateral = config.lateralImages && config.lateralImages.length > 0 ? String(config.lateralImages[0]) : null;
    this.imageIdByType.smile = config.smileImages && config.smileImages.length > 0 ? String(config.smileImages[0]) : null;
    
    this.init();
}

// 左右镜像映射表（用于在标注界面和医学标准之间转换）
// 标注界面：用户按直觉标注（图像左侧=左，图像右侧=右）
// 医学标准：按患者自身左右（图像左侧=右，图像右侧=左）
FacialAnnotationUnifiedSystem.prototype.leftRightMapping = {
    // 正面照需要镜像的特征点
    '左瞳孔中心点': '右瞳孔中心点',
    '右瞳孔中心点': '左瞳孔中心点',
    '左颧骨点': '右颧骨点',
    '右颧骨点': '左颧骨点',
    '左下颌角点': '右下颌角点',
    '右下颌角点': '左下颌角点',
    '左嘴角点': '右嘴角点',
    '右嘴角点': '左嘴角点'
};

// 将标注界面的左右转换为医学标准（保存时调用）
// 用户标注的"左"（图像左侧）→ 医学标准的"右"（患者右侧）
FacialAnnotationUnifiedSystem.prototype.convertToMedicalStandard = function(landmark) {
    var mappedName = this.leftRightMapping[landmark.name];
    if (mappedName) {
        return {
            name: mappedName,
            x: landmark.x,
            y: landmark.y
        };
    }
    return landmark; // 不需要转换的特征点直接返回
};

// 将医学标准的左右转换为标注界面显示（加载时调用）
// 医学标准的"左"（患者左侧）→ 显示用的"右"（图像右侧）
FacialAnnotationUnifiedSystem.prototype.convertToDisplayStandard = function(landmark) {
    var mappedName = this.leftRightMapping[landmark.name];
    if (mappedName) {
        return {
            name: mappedName,
            x: landmark.x,
            y: landmark.y
        };
    }
    return landmark; // 不需要转换的特征点直接返回
};

// 初始化
FacialAnnotationUnifiedSystem.prototype.init = function() {
    this.initTabs();
    this.initImageSwitching();
    this.initForm();
    this.loadAnnotations();
};

// 初始化标签页
FacialAnnotationUnifiedSystem.prototype.initTabs = function() {
    var self = this;
    
    // 标签页切换事件
    $('#photoTypeTabs button').on('shown.bs.tab', function(e) {
        var photoType = $(e.target).data('photo-type');
        self.switchPhotoType(photoType);
    });
    
    // 初始化第一个标签页
    var firstTab = $('#photoTypeTabs button.active');
    if (firstTab.length > 0) {
        var photoType = firstTab.data('photo-type');
        this.switchPhotoType(photoType);
    }
};

// 切换照片类型
FacialAnnotationUnifiedSystem.prototype.switchPhotoType = function(photoType) {
    // 保存当前类型的数据
    if (this.currentPhotoType && this.currentPhotoType !== photoType) {
        this.saveCurrentImageAnnotations();
    }
    
    this.currentPhotoType = photoType;
    
    // 显示/隐藏标注提示（仅正面照需要）
    if (photoType === 'frontal') {
        $('#annotationHint').show();
    } else {
        $('#annotationHint').hide();
    }
    
    // 更新特征点类型下拉框
    this.updateLandmarkTypeSelect(photoType);
    
    // 初始化当前类型的图片（直接使用唯一的imageId）
    var imageId = this.imageIdByType[photoType];
    if (imageId) {
        var imageListItem = $('#' + photoType + '-image-list .image-list-item[data-image-id="' + imageId + '"]');
        if (imageListItem.length > 0) {
            var imagePath = imageListItem.data('image-path');
            // 标记为active（虽然只有一个）
            imageListItem.siblings().removeClass('active');
            imageListItem.addClass('active');
            // switchImage 会处理 Canvas 事件绑定、表单更新、重绘等，所以这里不需要重复调用
            this.switchImage(photoType, imageId, imagePath);
        } else {
            console.warn('[切换照片类型] 未找到图片列表项, photoType:', photoType, 'imageId:', imageId);
            // 即使找不到列表项，也尝试设置 Canvas（可能图片已加载）
            var canvasId = photoType + '-canvas';
            var imageElementId = photoType + '-image';
            this.currentCanvas = document.getElementById(canvasId);
            if (this.currentCanvas) {
                this.currentCtx = this.currentCanvas.getContext('2d');
                this.currentImage = document.getElementById(imageElementId);
                this.currentImageId = imageId;
                this.initCanvasEvents();
                this.updateForm(photoType);
                this.updateLandmarksList();
                this.redrawCanvas();
            }
        }
    } else {
        console.warn('[切换照片类型] 该类型没有图片, photoType:', photoType);
        // 清空当前状态
        this.currentImageId = null;
        this.currentCanvas = null;
        this.currentCtx = null;
        this.currentImage = null;
        this.updateForm(photoType);
        this.updateLandmarksList();
    }
};

// 初始化图片切换
FacialAnnotationUnifiedSystem.prototype.initImageSwitching = function() {
    var self = this;
    
    // 图片列表点击事件
    $('.image-list-item').click(function(e) {
        e.preventDefault();
        var photoType = $(this).closest('[data-photo-type]').data('photo-type') || 
                       $(this).closest('.tab-pane').data('photo-type');
        var imageId = $(this).data('image-id');
        var imagePath = $(this).data('image-path');
        
        // 更新活动状态
        $(this).siblings().removeClass('active');
        $(this).addClass('active');
        
        self.switchImage(photoType, imageId, imagePath);
    });
};

// 切换图片
FacialAnnotationUnifiedSystem.prototype.switchImage = function(photoType, imageId, imagePath) {
    // 统一将imageId转换为字符串，确保格式一致
    imageId = String(imageId);
    
    // 保存当前图片的标注数据（如果有）
    if (this.currentImageId && String(this.currentImageId) !== imageId) {
        this.saveCurrentImageAnnotations();
    }
    
    // 重置选中状态
    this.selectedLandmarkIndex = -1;
    
    this.currentPhotoType = photoType;
    this.currentImageId = imageId;
    
    var canvasId = photoType + '-canvas';
    var imageElementId = photoType + '-image';
    
    this.currentCanvas = document.getElementById(canvasId);
    this.currentCtx = this.currentCanvas.getContext('2d');
    this.currentImage = document.getElementById(imageElementId);
    
    // 检查AI识别状态
    var imageListItem = $('.image-list-item[data-image-id="' + imageId + '"]');
    var aiStatus = imageListItem.data('ai-status') || 'pending';
    var isProcessing = aiStatus === 'processing' || aiStatus === 'pending';
    
    // 显示/隐藏AI识别提示
    var alertElement = $('#ai-processing-alert');
    if (isProcessing) {
        alertElement.removeClass('d-none');
        // 禁用Canvas交互
        if (this.currentCanvas) {
            this.currentCanvas.style.pointerEvents = 'none';
            this.currentCanvas.style.opacity = '0.6';
        }
    } else {
        alertElement.addClass('d-none');
        // 启用Canvas交互
        if (this.currentCanvas) {
            this.currentCanvas.style.pointerEvents = 'auto';
            this.currentCanvas.style.opacity = '1';
        }
    }
    
    // 确保当前图片有标注数据
    if (!this.annotations[imageId]) {
        this.annotations[imageId] = {
            landmark_points: [],
            annotation_data: {},
            photo_type: photoType,
            lip_contours: null
        };
    }
    
    // 更新图片源
    this.currentImage.src = imagePath;
    
    // 初始化Canvas
    var self = this;
    if (this.currentImage.complete) {
        this.resizeCanvas();
    } else {
        this.currentImage.onload = function() {
            self.resizeCanvas();
        };
    }
    
    // 绑定Canvas事件（只有在非处理状态时才绑定）
    if (!isProcessing) {
        this.initCanvasEvents();
    }
    
    // 更新表单（加载当前图片的表单数据）
    this.updateForm(photoType);
    
    // 重绘特征点（显示当前图片的特征点）
    this.redrawCanvas();
    this.updateLandmarksList();
    // 更新下拉框（标记已标注的点为灰色）
    this.updateLandmarkTypeSelect(photoType);
};

// 保存当前图片的标注数据（切换图片前调用）
FacialAnnotationUnifiedSystem.prototype.saveCurrentImageAnnotations = function() {
    if (!this.currentPhotoType) return;
    
    // 由于实时监听已更新 annotationDataByType，这里只需确保收集一次（作为备份）
    var formData = this.collectFormData(this.currentPhotoType);
    this.annotationDataByType[this.currentPhotoType] = formData;
    
    console.log('[保存当前] 类型:', this.currentPhotoType, '数据:', formData);
};

// 初始化Canvas事件
FacialAnnotationUnifiedSystem.prototype.initCanvasEvents = function() {
    var self = this;
    
    // 移除旧的事件监听器（通过克隆节点）
    if (this.currentCanvas) {
        var newCanvas = this.currentCanvas.cloneNode(true);
        this.currentCanvas.parentNode.replaceChild(newCanvas, this.currentCanvas);
        this.currentCanvas = newCanvas;
        this.currentCtx = this.currentCanvas.getContext('2d');
        
        // 重新绑定点击事件
        this.currentCanvas.addEventListener('click', function(e) {
            self.handleCanvasClick(e);
        });
    }
};

// 调整Canvas大小
FacialAnnotationUnifiedSystem.prototype.resizeCanvas = function() {
    if (!this.currentCanvas || !this.currentImage) return;
    
    this.currentCanvas.width = this.currentImage.width;
    this.currentCanvas.height = this.currentImage.height;
    this.redrawCanvas();
};

// 处理Canvas点击
FacialAnnotationUnifiedSystem.prototype.handleCanvasClick = function(e) {
    if (!this.currentImageId) {
        console.warn('[特征点标记] 当前图片ID未设置');
        return;
    }
    
    // 确保使用字符串格式的imageId
    var imageId = String(this.currentImageId);
    
    var coords = this.getCanvasCoords(e);
    var landmarkType = $('#landmarkType').val();
    
    if (!landmarkType) {
        alert('请先选择特征点类型');
        return;
    }
    
    // 确保当前图片有标注数据
    if (!this.annotations[imageId]) {
        this.annotations[imageId] = {
            landmark_points: [],
            annotation_data: {},
            photo_type: this.currentPhotoType
        };
    }
    
    var landmarkPoints = this.annotations[imageId].landmark_points;
    
    // 确保landmark_points是数组
    if (!Array.isArray(landmarkPoints)) {
        landmarkPoints = [];
        this.annotations[imageId].landmark_points = landmarkPoints;
    }
    
    // 如果当前有选中的特征点，更新它的位置
    if (this.selectedLandmarkIndex >= 0 && this.selectedLandmarkIndex < landmarkPoints.length) {
        var selectedLandmark = landmarkPoints[this.selectedLandmarkIndex];
        // 如果选中的特征点类型与下拉框一致，更新位置
        if (selectedLandmark.name === landmarkType) {
            selectedLandmark.x = coords.x / this.currentCanvas.width;
            selectedLandmark.y = coords.y / this.currentCanvas.height;
            console.log('[特征点标记] 更新选中特征点位置:', landmarkType, selectedLandmark);
            this.redrawCanvas();
            this.updateLandmarksList();
            return;
        }
    }
    
    // 检查是否已存在该类型的特征点
    var existingIndex = -1;
    for (var i = 0; i < landmarkPoints.length; i++) {
        if (landmarkPoints[i].name === landmarkType) {
            existingIndex = i;
            break;
        }
    }
    
    // 转换为相对坐标
    var relativeCoords = {
        name: landmarkType,
        x: coords.x / this.currentCanvas.width,
        y: coords.y / this.currentCanvas.height
    };
    
    if (existingIndex >= 0) {
        // 更新现有特征点（同类型只能有一个）
        landmarkPoints[existingIndex] = relativeCoords;
        this.selectedLandmarkIndex = existingIndex;
        console.log('[特征点标记] 更新特征点:', landmarkType, relativeCoords);
    } else {
        // 添加新特征点（不同类型可以多个）
        landmarkPoints.push(relativeCoords);
        this.selectedLandmarkIndex = landmarkPoints.length - 1;
        console.log('[特征点标记] 添加特征点:', landmarkType, relativeCoords);
    }
    
    console.log('[特征点标记] 当前特征点数量:', landmarkPoints.length);
    
    this.redrawCanvas();
    this.updateLandmarksList();
    // 更新下拉框（标记已标注的点为灰色）
    this.updateLandmarkTypeSelect(this.currentPhotoType);
};

// 获取Canvas坐标
FacialAnnotationUnifiedSystem.prototype.getCanvasCoords = function(e) {
    var rect = this.currentCanvas.getBoundingClientRect();
    return {
        x: e.clientX - rect.left,
        y: e.clientY - rect.top
    };
};

// 重绘Canvas
FacialAnnotationUnifiedSystem.prototype.redrawCanvas = function() {
    if (!this.currentCanvas || !this.currentCtx || !this.currentImageId) return;
    
    this.currentCtx.clearRect(0, 0, this.currentCanvas.width, this.currentCanvas.height);
    
    // 获取当前图片的特征点（统一使用字符串格式）
    var imageIdStr = String(this.currentImageId);
    var currentImageData = this.annotations[imageIdStr];
    
    if (!currentImageData) {
        console.log('[重绘Canvas] 未找到当前图片的标注数据，imageId:', imageIdStr, 'annotations keys:', Object.keys(this.annotations));
        return;
    }
    
    var landmarkPoints = currentImageData.landmark_points || [];
    console.log('[重绘Canvas] 绘制特征点，imageId:', imageIdStr, '特征点数量:', landmarkPoints.length);
    
    // 绘制唇缘轮廓（如果存在）
    var lipContours = currentImageData.lip_contours;
    if (lipContours) {
        this.drawLipContours(lipContours);
    }
    
    // 绘制所有特征点
    for (var i = 0; i < landmarkPoints.length; i++) {
        this.drawLandmark(landmarkPoints[i], i === this.selectedLandmarkIndex);
    }
};

// 绘制单个特征点
FacialAnnotationUnifiedSystem.prototype.drawLandmark = function(landmark, isSelected) {
    var x = landmark.x * this.currentCanvas.width;
    var y = landmark.y * this.currentCanvas.height;
    
    // 微笑照的特征点大小减半
    var isSmile = this.currentPhotoType === 'smile';
    var radius = isSelected ? (isSmile ? 2.5 : 5) : (isSmile ? 2 : 4);
    var outerRadius = isSelected ? (isSmile ? 4 : 8) : 0;
    
    // 绘制特征点（选中的用不同颜色和大小，但都更小）
    if (isSelected) {
        this.currentCtx.fillStyle = '#0066ff';
        this.currentCtx.strokeStyle = '#ffffff';
        this.currentCtx.lineWidth = 2;
        
        // 选中的特征点（缩小）
        this.currentCtx.beginPath();
        this.currentCtx.arc(x, y, radius, 0, 2 * Math.PI);
        this.currentCtx.fill();
        this.currentCtx.stroke();
        
        // 绘制外圈高亮（缩小）
        this.currentCtx.strokeStyle = '#0066ff';
        this.currentCtx.lineWidth = 1.5;
        this.currentCtx.beginPath();
        this.currentCtx.arc(x, y, outerRadius, 0, 2 * Math.PI);
        this.currentCtx.stroke();
    } else {
        this.currentCtx.fillStyle = '#ff0000';
        this.currentCtx.strokeStyle = '#ffffff';
        this.currentCtx.lineWidth = 1.5;
        
        this.currentCtx.beginPath();
        this.currentCtx.arc(x, y, radius, 0, 2 * Math.PI);
        this.currentCtx.fill();
        this.currentCtx.stroke();
    }
    
    // 绘制标签（显示缩写，放在点的右侧）
    var abbreviation = this.getLandmarkAbbreviation(this.currentPhotoType, landmark.name);
    
    this.currentCtx.font = 'bold 11px Arial';
    this.currentCtx.fillStyle = isSelected ? '#0066ff' : '#000000';
    this.currentCtx.strokeStyle = '#ffffff';
    this.currentCtx.lineWidth = 2;
    
    // 文字位置：点在左侧，文字在右侧
    var textX = x + 8;  // 点在左侧，文字在右侧，间距8像素
    var textY = y + 4;  // 垂直居中（稍微偏下一点，因为文字基线）
    
    // 绘制文字背景
    this.currentCtx.strokeText(abbreviation, textX, textY);
    this.currentCtx.fillText(abbreviation, textX, textY);
};

// 绘制唇缘轮廓
FacialAnnotationUnifiedSystem.prototype.drawLipContours = function(lipContours) {
    if (!this.currentCanvas || !this.currentCtx) return;
    
    var canvasWidth = this.currentCanvas.width;
    var canvasHeight = this.currentCanvas.height;
    
    // 绘制外唇轮廓（优先使用平滑版本）
    var outerLip = lipContours.outer_lip_smooth || lipContours.outer_lip;
    if (outerLip && outerLip.length > 0) {
        this.currentCtx.beginPath();
        this.currentCtx.strokeStyle = '#00ff00';  // 绿色
        this.currentCtx.lineWidth = 2;
        this.currentCtx.lineJoin = 'round';
        this.currentCtx.lineCap = 'round';
        
        for (var i = 0; i < outerLip.length; i++) {
            var x = outerLip[i].x * canvasWidth;
            var y = outerLip[i].y * canvasHeight;
            if (i === 0) {
                this.currentCtx.moveTo(x, y);
            } else {
                this.currentCtx.lineTo(x, y);
            }
        }
        this.currentCtx.closePath();
        this.currentCtx.stroke();
    }
    
    // 绘制内唇轮廓（优先使用平滑版本）
    var innerLip = lipContours.inner_lip_smooth || lipContours.inner_lip;
    if (innerLip && innerLip.length > 0) {
        this.currentCtx.beginPath();
        this.currentCtx.strokeStyle = '#ff00ff';  // 洋红色
        this.currentCtx.lineWidth = 2;
        this.currentCtx.lineJoin = 'round';
        this.currentCtx.lineCap = 'round';
        
        for (var i = 0; i < innerLip.length; i++) {
            var x = innerLip[i].x * canvasWidth;
            var y = innerLip[i].y * canvasHeight;
            if (i === 0) {
                this.currentCtx.moveTo(x, y);
            } else {
                this.currentCtx.lineTo(x, y);
            }
        }
        this.currentCtx.closePath();
        this.currentCtx.stroke();
    }
};

// 特征点定义（全称和缩写）
FacialAnnotationUnifiedSystem.prototype.landmarkDefinitions = {
    frontal: [
        {fullName: '左瞳孔中心点', abbreviation: '左瞳孔'},
        {fullName: '右瞳孔中心点', abbreviation: '右瞳孔'},
        {fullName: '左颧骨点', abbreviation: '左颧骨'},
        {fullName: '右颧骨点', abbreviation: '右颧骨'},
        {fullName: '左下颌角点', abbreviation: '左下颌角'},
        {fullName: '右下颌角点', abbreviation: '右下颌角'},
        {fullName: '左嘴角点', abbreviation: '左嘴角'},
        {fullName: '右嘴角点', abbreviation: '右嘴角'},
        {fullName: '颏点', abbreviation: '颏点'}
    ],
    lateral: [
        {fullName: '眉间点', abbreviation: 'G'},
        {fullName: '软组织鼻根点', abbreviation: 'N\''},
        {fullName: '鼻梁点', abbreviation: 'Bri'},
        {fullName: '鼻顶点', abbreviation: 'Prn'},
        {fullName: '鼻小柱点', abbreviation: 'Cm'},
        {fullName: '鼻中隔下点', abbreviation: 'Sn'},
        {fullName: '软组织上牙槽座点', abbreviation: 'A\''},
        {fullName: '上唇缘点', abbreviation: 'UL\''},
        {fullName: '上唇突点', abbreviation: 'Ls'},
        {fullName: '上口点', abbreviation: 'Stms'},
        {fullName: '下口点', abbreviation: 'Stmi'},
        {fullName: '下唇突点', abbreviation: 'Li'},
        {fullName: '下唇缘点', abbreviation: 'LL\''},
        {fullName: '颏唇沟点', abbreviation: 'Si'},
        {fullName: '软组织颏前点', abbreviation: 'Pog\''},
        {fullName: '软组织颏顶点', abbreviation: 'Gn\''},
        {fullName: '软组织颏下点', abbreviation: 'Me\''}
    ],
    smile: [
        {fullName: '牙部特征点1', abbreviation: '1', description: '最左侧'},
        {fullName: '牙部特征点2', abbreviation: '2', description: '偏左侧'},
        {fullName: '牙部特征点3', abbreviation: '3', description: '中线'},
        {fullName: '牙部特征点4', abbreviation: '4', description: '偏右侧'},
        {fullName: '牙部特征点5', abbreviation: '5', description: '最右侧'}
    ]
};

// 获取特征点的缩写（画布上显示用，不包含描述）
FacialAnnotationUnifiedSystem.prototype.getLandmarkAbbreviation = function(photoType, fullName) {
    var landmarks = this.landmarkDefinitions[photoType];
    if (!landmarks) return fullName;
    
    for (var i = 0; i < landmarks.length; i++) {
        if (landmarks[i].fullName === fullName) {
            return landmarks[i].abbreviation;
        }
    }
    return fullName; // 如果找不到，返回原名称
};

// 获取特征点的显示文本（选项和列表用，包含描述）
FacialAnnotationUnifiedSystem.prototype.getLandmarkDisplayText = function(photoType, fullName) {
    var landmarks = this.landmarkDefinitions[photoType];
    if (!landmarks) return fullName;
    
    for (var i = 0; i < landmarks.length; i++) {
        if (landmarks[i].fullName === fullName) {
            // 如果有description，显示为"全称(描述)"，否则显示"全称 (缩写)"
            if (landmarks[i].description) {
                return fullName + '(' + landmarks[i].description + ')';
            } else {
                return fullName + ' (' + landmarks[i].abbreviation + ')';
            }
        }
    }
    return fullName; // 如果找不到，返回原名称
};

// 更新特征点类型下拉框
FacialAnnotationUnifiedSystem.prototype.updateLandmarkTypeSelect = function(photoType) {
    var select = $('#landmarkType');
    
    // 保存当前选中的值
    var currentValue = select.val();
    
    select.empty();
    
    var landmarks = this.landmarkDefinitions[photoType] || [];
    
    // 获取当前图片已标记的特征点名称
    var markedLandmarks = [];
    if (this.currentImageId) {
        var imageIdStr = String(this.currentImageId);
        var currentImageData = this.annotations[imageIdStr];
        if (currentImageData && currentImageData.landmark_points) {
            for (var j = 0; j < currentImageData.landmark_points.length; j++) {
                markedLandmarks.push(currentImageData.landmark_points[j].name);
            }
        }
    }
    
    for (var i = 0; i < landmarks.length; i++) {
        var landmark = landmarks[i];
        // 使用统一的显示文本函数
        var displayText = this.getLandmarkDisplayText(photoType, landmark.fullName);
        
        // 检查是否已标记
        var isMarked = markedLandmarks.indexOf(landmark.fullName) >= 0;
        
        var option = $('<option>', {
            value: landmark.fullName,  // value存储全称
            text: displayText
        });
        
        // 如果已标记，设置为灰色（但仍可选择）
        if (isMarked) {
            option.css('color', '#999999');
            // 在文本前添加标记
            option.text('✓ ' + displayText);
        }
        
        select.append(option);
    }
    
    // 恢复之前选中的值（如果该值仍然存在）
    if (currentValue && select.find('option[value="' + currentValue + '"]').length > 0) {
        select.val(currentValue);
    }
};

// 更新特征点列表
FacialAnnotationUnifiedSystem.prototype.updateLandmarksList = function() {
    if (!this.currentImageId) return;
    
    var container = $('#landmarksList');
    // 统一使用字符串格式
    var imageIdStr = String(this.currentImageId);
    var currentImageData = this.annotations[imageIdStr];
    
    if (!currentImageData) {
        console.log('[更新特征点列表] 未找到当前图片的标注数据，imageId:', imageIdStr, 'annotations keys:', Object.keys(this.annotations));
        container.html('<p class="text-muted small text-center mb-0">暂无特征点</p>');
        $('#landmarkCount').text(0);
        return;
    }
    
    var landmarkPoints = currentImageData.landmark_points || [];
    var count = landmarkPoints.length;
    console.log('[更新特征点列表] imageId:', imageIdStr, '特征点数量:', count);
    
    $('#landmarkCount').text(count);
    
    if (count === 0) {
        container.html('<p class="text-muted small text-center mb-0">暂无特征点</p>');
        return;
    }
    
    var html = '';
    for (var i = 0; i < landmarkPoints.length; i++) {
        var landmark = landmarkPoints[i];
        var selected = i === this.selectedLandmarkIndex ? 'border-primary bg-light' : '';
        // 使用显示文本函数，显示带描述的文本
        var displayText = this.getLandmarkDisplayText(this.currentPhotoType, landmark.name);
        html += '<div class="card mb-1 ' + selected + '" style="cursor: pointer;" onclick="window.facialAnnotation.selectLandmark(' + i + '); event.stopPropagation();">';
        html += '  <div class="card-body p-2">';
        html += '    <div class="d-flex justify-content-between align-items-center">';
        html += '      <span class="small">' + displayText + '</span>';
        html += '      <button class="btn btn-sm btn-outline-danger" onclick="window.facialAnnotation.deleteLandmark(' + i + '); event.stopPropagation();">';
        html += '        <i class="bi bi-trash"></i>';
        html += '      </button>';
        html += '    </div>';
        html += '  </div>';
        html += '</div>';
    }
    
    container.html(html);
};

// 选中特征点
FacialAnnotationUnifiedSystem.prototype.selectLandmark = function(index) {
    if (!this.currentImageId) return;
    
    // 统一使用字符串格式
    var imageIdStr = String(this.currentImageId);
    var currentImageData = this.annotations[imageIdStr];
    if (!currentImageData || !currentImageData.landmark_points) return;
    
    if (index < 0 || index >= currentImageData.landmark_points.length) {
        this.selectedLandmarkIndex = -1;
        this.updateLandmarksList();
        this.redrawCanvas();
        return;
    }
    
    this.selectedLandmarkIndex = index;
    var selectedLandmark = currentImageData.landmark_points[index];
    
    // 更新特征点类型下拉框
    $('#landmarkType').val(selectedLandmark.name);
    
    // 更新列表显示（高亮选中项）
    this.updateLandmarksList();
    
    // 重绘Canvas（高亮选中的特征点）
    this.redrawCanvas();
};

// 删除特征点
FacialAnnotationUnifiedSystem.prototype.deleteLandmark = function(index) {
    if (!this.currentImageId) return;
    
    if (confirm('确定删除此特征点吗？')) {
        // 统一使用字符串格式
        var imageIdStr = String(this.currentImageId);
        var currentImageData = this.annotations[imageIdStr];
        if (currentImageData && currentImageData.landmark_points) {
            currentImageData.landmark_points.splice(index, 1);
            
            // 更新选中索引
            if (this.selectedLandmarkIndex === index) {
                this.selectedLandmarkIndex = -1;
            } else if (this.selectedLandmarkIndex > index) {
                this.selectedLandmarkIndex--;
            }
            
            this.redrawCanvas();
            this.updateLandmarksList();
            // 更新下拉框（标记已标注的点为灰色）
            this.updateLandmarkTypeSelect(this.currentPhotoType);
        }
    }
};

// 初始化表单
FacialAnnotationUnifiedSystem.prototype.initForm = function() {
    // 表单将在switchPhotoType时更新
};

// 更新表单
FacialAnnotationUnifiedSystem.prototype.updateForm = function(photoType) {
    var formHtml = '';
    
    if (photoType === 'frontal') {
        formHtml = this.getFrontalForm();
    } else if (photoType === 'lateral') {
        formHtml = this.getLateralForm();
    } else if (photoType === 'smile') {
        formHtml = this.getSmileForm();
    }
    
    $('#annotationForm').html(formHtml);
    
    // 填充已有数据（使用setTimeout确保DOM已更新）
    var self = this;
    setTimeout(function() {
        var annotationData = self.annotationDataByType[photoType] || {};
        console.log('[更新表单] 填充数据，类型:', photoType, '数据:', annotationData);
        self.fillFormData(photoType, annotationData);
        
        // 新增: 添加实时变更监听器，模仿特征点的即时更新逻辑
        var form = $('#' + photoType + 'Form');
        form.find('input, select, textarea').off('change input').on('change input', function() {
            var name = $(this).attr('name');
            if (!name) return;
            
            var type = $(this).attr('type');
            var tagName = $(this).prop('tagName').toLowerCase();
            
            if (type === 'checkbox') {
                // 复选框：收集所有选中的值
                if (!self.annotationDataByType[photoType][name]) {
                    self.annotationDataByType[photoType][name] = [];
                }
                var checkedValues = form.find('[name="' + name + '"]:checked').map(function() {
                    return $(this).val();
                }).get();
                self.annotationDataByType[photoType][name] = checkedValues;
            } else if (type === 'radio') {
                // 单选按钮：只收集选中的值
                var checkedRadio = form.find('[name="' + name + '"]:checked');
                if (checkedRadio.length > 0) {
                    self.annotationDataByType[photoType][name] = checkedRadio.val();
                }
            } else if (tagName === 'select') {
                // select：收集值
                self.annotationDataByType[photoType][name] = $(this).val() || '';
            } else {
                // 其他类型（input, textarea）：收集值
                self.annotationDataByType[photoType][name] = $(this).val() || '';
            }
            
            console.log('[实时更新] 类型:', photoType, '字段:', name, '值:', self.annotationDataByType[photoType][name]);
        });
    }, 50);
};

// 获取表单HTML
FacialAnnotationUnifiedSystem.prototype.getFrontalForm = function() {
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
        '<input class="form-check-input" type="checkbox" name="asymmetric_parts" value="眼部（眼睑、眼裂）">' +
        '<label class="form-check-label small">眼部（眼睑、眼裂）</label>' +
        '</div>' +
        '<div class="form-check form-check-inline">' +
        '<input class="form-check-input" type="checkbox" name="asymmetric_parts" value="鼻部（鼻梁、鼻翼）">' +
        '<label class="form-check-label small">鼻部（鼻梁、鼻翼）</label>' +
        '</div>' +
        '<div class="form-check form-check-inline">' +
        '<input class="form-check-input" type="checkbox" name="asymmetric_parts" value="唇部（唇红缘、口角）">' +
        '<label class="form-check-label small">唇部（唇红缘、口角）</label>' +
        '</div>' +
        '<div class="form-check form-check-inline">' +
        '<input class="form-check-input" type="checkbox" name="asymmetric_parts" value="颊部（苹果肌区、面颊）">' +
        '<label class="form-check-label small">颊部（苹果肌区、面颊）</label>' +
        '</div>' +
        '<div class="form-check form-check-inline">' +
        '<input class="form-check-input" type="checkbox" name="asymmetric_parts" value="下颌部（下颌角、颏部）">' +
        '<label class="form-check-label small">下颌部（下颌角、颏部）</label>' +
        '</div>' +
        '</div>' +
        '<div class="mb-2">' +
        '<label class="form-label small">不对称差异程度(mm)</label>' +
        '<input type="number" class="form-control form-control-sm" name="difference_mm" step="0.1" placeholder="请输入差异程度">' +
        '</div>' +
        '</div>' +
        
        '<div class="form-section">' +
        '<h6>静态唇相关标注</h6>' +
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
        '<option value="覆盖过多，示齿不足">覆盖过多，示齿不足</option>' +
        '</select>' +
        '</div>' +
        '<div class="mb-2">' +
        '<label class="form-label small">暴露牙冠长度(mm)</label>' +
        '<input type="number" class="form-control form-control-sm" name="exposure_mm" step="0.1" placeholder="覆盖不足时填写">' +
        '</div>' +
        '</div>' +
        
        '<div class="form-section">' +
        '<h6>颏部及周围形态标注</h6>' +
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
        '<small class="form-text text-muted">紧张时唇肌隆起程度</small>' +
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
        '<option value="轻度">轻度（视觉评估）</option>' +
        '<option value="中度">中度（视觉评估）</option>' +
        '<option value="重度">重度（视觉评估）</option>' +
        '</select>' +
        '</div>' +
        '</div>' +
        
        '<div class="mb-2">' +
        '<label class="form-label small">备注</label>' +
        '<textarea class="form-control form-control-sm" name="notes" rows="3" placeholder="可填写其他观察内容"></textarea>' +
        '</div>' +
        '</form>';
};

FacialAnnotationUnifiedSystem.prototype.getLateralForm = function() {
    return '<form id="lateralForm">' +
        '<div class="form-section">' +
        '<h6>面部侧面型标注</h6>' +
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
        '<h6>面部比例标注</h6>' +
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
        '<textarea class="form-control form-control-sm" name="notes" rows="3" placeholder="可填写其他观察内容"></textarea>' +
        '</div>' +
        '</form>';
};

FacialAnnotationUnifiedSystem.prototype.getSmileForm = function() {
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
        '<option value="露齿过多">露齿过多（暴露牙冠>2/3，甚至暴露牙根）</option>' +
        '</select>' +
        '</div>' +
        '</div>' +
        
        '<div class="form-section">' +
        '<h6>龈微笑标注</h6>' +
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
        '</div>' +
        
        '<div class="form-section">' +
        '<h6>笑线高度</h6>' +
        '<div class="mb-2">' +
        '<label class="form-label small">笑线类型</label>' +
        '<select class="form-select form-select-sm" name="smile_line_type">' +
        '<option value="低笑线">低笑线（微笑时仅暴露牙齿切端或牙合面，无牙龈暴露）</option>' +
        '<option value="中笑线">中笑线（暴露牙齿大部分牙冠，牙龈暴露≤1mm）</option>' +
        '<option value="高笑线">高笑线（暴露牙齿全部牙冠，牙龈暴露>1mm）</option>' +
        '</select>' +
        '</div>' +
        '<div class="mb-2">' +
        '<label class="form-label small">笑线对称性</label>' +
        '<select class="form-select form-select-sm" name="smile_symmetry">' +
        '<option value="对称">左右对称（两侧暴露牙冠/牙龈高度一致）</option>' +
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
        '<h6>中线标注（牙齿中线与面部中线对齐关系）</h6>' +
        '<div class="mb-2">' +
        '<label class="form-label small">上牙中线</label>' +
        '<div class="form-check">' +
        '<input class="form-check-input" type="radio" name="upper_midline" id="upper_midline_align" value="对齐">' +
        '<label class="form-check-label small" for="upper_midline_align">与面部正中线对齐</label>' +
        '</div>' +
        '<div class="form-check">' +
        '<input class="form-check-input" type="radio" name="upper_midline" id="upper_midline_deviation" value="偏斜">' +
        '<label class="form-check-label small" for="upper_midline_deviation">偏斜</label>' +
        '</div>' +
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
        '<input type="number" class="form-control form-control-sm" name="upper_deviation_mm" step="0.1" placeholder="偏斜时填写">' +
        '</div>' +
        '<div class="mb-2">' +
        '<label class="form-label small">下牙中线</label>' +
        '<div class="form-check">' +
        '<input class="form-check-input" type="radio" name="lower_midline" id="lower_midline_align" value="对齐">' +
        '<label class="form-check-label small" for="lower_midline_align">与面部正中线对齐</label>' +
        '</div>' +
        '<div class="form-check">' +
        '<input class="form-check-input" type="radio" name="lower_midline" id="lower_midline_deviation" value="偏斜">' +
        '<label class="form-check-label small" for="lower_midline_deviation">偏斜</label>' +
        '</div>' +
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
        '<input type="number" class="form-control form-control-sm" name="lower_deviation_mm" step="0.1" placeholder="偏斜时填写">' +
        '</div>' +
        '<div class="mb-2">' +
        '<label class="form-label small">上下中线协调性</label>' +
        '<div class="form-check">' +
        '<input class="form-check-input" type="radio" name="midline_coordination" id="midline_align" value="对齐">' +
        '<label class="form-check-label small" for="midline_align">对齐</label>' +
        '</div>' +
        '<div class="form-check">' +
        '<input class="form-check-input" type="radio" name="midline_coordination" id="midline_offset" value="错开">' +
        '<label class="form-check-label small" for="midline_offset">错开</label>' +
        '</div>' +
        '</div>' +
        '<div class="mb-2">' +
        '<label class="form-label small">错开距离(mm)</label>' +
        '<input type="number" class="form-control form-control-sm" name="offset_mm" step="0.1" placeholder="错开时填写">' +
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
        '<textarea class="form-control form-control-sm" name="notes" rows="3" placeholder="可填写其他观察内容"></textarea>' +
        '</div>' +
        '</form>';
};

// 填充表单数据
FacialAnnotationUnifiedSystem.prototype.fillFormData = function(photoType, data) {
    if (!data || typeof data !== 'object') {
        console.log('[填充表单] 数据为空或格式不正确:', data);
        return;
    }
    
    var formId = '#' + photoType + 'Form';
    var form = $(formId);
    
    if (!form.length) {
        console.warn('[填充表单] 表单不存在:', formId);
        return;
    }
    
    console.log('[填充表单] 开始填充，表单ID:', formId, '数据:', data);
    var filledCount = 0;
    
    for (var name in data) {
        var value = data[name];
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
                filledCount++;
            } else if (fieldType === 'radio') {
                // 单选按钮
                form.find('[name="' + name + '"][value="' + value + '"]').prop('checked', true);
                filledCount++;
            } else {
                // 其他类型（select, input, textarea）
                field.val(value);
                filledCount++;
            }
        } else {
            console.warn('[填充表单] 字段不存在:', name);
        }
    }
    
    console.log('[填充表单] 填充完成，填充了', filledCount, '个字段');
};

// 收集表单数据
FacialAnnotationUnifiedSystem.prototype.collectFormData = function(photoType) {
    var formId = '#' + photoType + 'Form';
    var form = $(formId);
    var data = {};
    
    if (!form.length) return data;
    
    form.find('input, select, textarea').each(function() {
        var name = $(this).attr('name');
        var value = $(this).val();
        var type = $(this).attr('type');
        
        if (name) {
            if (type === 'checkbox') {
                // 复选框：收集所有选中的值
                if (!data[name]) data[name] = [];
                if ($(this).is(':checked')) {
                    data[name].push(value);
                }
            } else if (type === 'radio') {
                // 单选按钮：只收集选中的值
                if ($(this).is(':checked')) {
                    data[name] = value;
                }
            } else {
                // 其他类型（select, input, textarea）
                data[name] = value;
            }
        }
    });
    
    return data;
};

// 加载标注数据
FacialAnnotationUnifiedSystem.prototype.loadAnnotations = function() {
    var self = this;
    
    $.ajax({
        url: this.loadUrl,
        type: 'GET',
        success: function(response) {
            console.log('[加载标注] 收到响应:', response);
            
            if (response && (response.success !== false)) {
                // 只支持新格式：按图片ID存储
                if (response.annotations_by_image) {
                    for (var imageId in response.annotations_by_image) {
                        var imageIdStr = String(imageId);  // 统一转换为字符串
                        
                        // 加载时：将医学标准的左右转换为标注界面显示
                        var displayLandmarks = [];
                        var medicalLandmarks = response.annotations_by_image[imageId].landmark_points || [];
                        for (var i = 0; i < medicalLandmarks.length; i++) {
                            displayLandmarks.push(self.convertToDisplayStandard(medicalLandmarks[i]));
                        }
                        
                        self.annotations[imageIdStr] = {
                            landmark_points: displayLandmarks,
                            annotation_data: response.annotations_by_image[imageId].annotation_data || {},
                            photo_type: response.annotations_by_image[imageId].photo_type || self.imagePhotoTypes[imageIdStr],
                            lip_contours: response.annotations_by_image[imageId].lip_contours || null  // 加载唇边缘数据
                        };
                    }
                } else {
                    console.warn('[加载标注] 响应中没有annotations_by_image字段');
                }
                
                console.log('[加载标注] 数据加载成功:');
                console.log('[加载标注] annotations keys:', Object.keys(self.annotations));
                for (var imgId in self.annotations) {
                    var ann = self.annotations[imgId];
                    console.log('[加载标注] 图片', imgId, '- 特征点数量:', ann.landmark_points ? ann.landmark_points.length : 0, 
                                '- 标注数据keys:', Object.keys(ann.annotation_data || {}));
                }
                
                // 新增: 从加载的数据填充 this.annotationDataByType（取每个类型第一个图片的数据）
                var typesProcessed = { frontal: false, lateral: false, smile: false };
                for (var imgId in self.annotations) {
                    var ann = self.annotations[imgId];
                    var type = ann.photo_type;
                    if (type && !typesProcessed[type] && ann.annotation_data) {
                        self.annotationDataByType[type] = ann.annotation_data;
                        typesProcessed[type] = true;
                        console.log('[加载标注] 填充 annotationDataByType[' + type + ']:', self.annotationDataByType[type]);
                    }
                }
                
                // 加载备注
                if (response.notes) {
                    $('[name="notes"]').val(response.notes);
                }
            } else {
                console.warn('[加载标注] 响应格式不正确，使用默认数据。响应:', response);
            }
            
            // 更新当前类型的表单和重绘（无论是否加载成功，都要更新）
            if (self.currentImageId) {
                var currentImageIdStr = String(self.currentImageId);
                console.log('[加载标注] 更新表单和重绘，当前图片ID:', currentImageIdStr);
                console.log('[加载标注] 当前图片的标注数据:', self.annotations[currentImageIdStr]);
                self.updateForm(self.currentPhotoType);
                self.redrawCanvas();
                self.updateLandmarksList();
            } else if (self.currentPhotoType) {
                console.log('[加载标注] 更新表单和重绘，当前类型:', self.currentPhotoType);
                self.updateForm(self.currentPhotoType);
                self.redrawCanvas();
                self.updateLandmarksList();
            } else {
                console.warn('[加载标注] currentImageId 和 currentPhotoType 都未设置，等待切换照片');
            }
        },
        error: function(xhr, status, error) {
            console.error('[加载标注] 加载失败:', error, '状态码:', xhr.status);
            
            // 更新当前类型的表单
            if (self.currentImageId) {
                self.updateForm(self.currentPhotoType);
                self.redrawCanvas();
                self.updateLandmarksList();
            } else if (self.currentPhotoType) {
                self.updateForm(self.currentPhotoType);
                self.redrawCanvas();
                self.updateLandmarksList();
            }
            
            // 显示错误提示（但不阻止使用）
            if (xhr.status === 500) {
                console.warn('[加载标注] 服务器错误，使用默认数据继续操作');
            }
        }
    });
};

// 保存标注数据（返回Promise以便链式调用）
FacialAnnotationUnifiedSystem.prototype.saveAnnotations = function(showAlert) {
    var self = this;
    // 默认不显示alert（用于completeAnnotation调用），如果showAlert为true则显示
    showAlert = showAlert !== undefined ? showAlert : false;
    
    // 保存当前类型的表单数据（作为最后备份，因为实时监听已更新）
    if (this.currentPhotoType) {
        var formData = this.collectFormData(this.currentPhotoType);
        this.annotationDataByType[this.currentPhotoType] = formData;
        console.log('[保存] 当前类型数据备份:', this.currentPhotoType, formData);
    }
    
    // 按图片ID组织数据（模仿特征点的保存逻辑：直接从内存对象读取）
    var annotationsByImage = {};
    for (var imageId in this.annotations) {
        var ann = this.annotations[imageId];
        var photoType = ann.photo_type || this.imagePhotoTypes[imageId];
        
        // 从 annotationDataByType 获取表单数据（就像特征点从 annotations[imageId].landmark_points 获取一样）
        ann.annotation_data = this.annotationDataByType[photoType] || {};
        
        var hasLandmarks = ann.landmark_points && ann.landmark_points.length > 0;
        var hasAnnotationData = Object.keys(ann.annotation_data).length > 0;
        
        if (hasLandmarks || hasAnnotationData) {
            // 保存时：将标注界面的左右转换为医学标准（特征点）
            var medicalLandmarks = [];
            if (ann.landmark_points && ann.landmark_points.length > 0) {
                for (var i = 0; i < ann.landmark_points.length; i++) {
                    medicalLandmarks.push(this.convertToMedicalStandard(ann.landmark_points[i]));
                }
            }
            
            annotationsByImage[imageId] = {
                landmark_points: medicalLandmarks,
                annotation_data: ann.annotation_data,  // 直接从 annotationDataByType 获取
                photo_type: photoType,
                lip_contours: ann.lip_contours || null
            };
        }
    }
    
    console.log('[保存] annotationDataByType:', JSON.stringify(this.annotationDataByType, null, 2));
    console.log('[保存] 准备发送的数据:');
    console.log('[保存] annotationsByImage keys:', Object.keys(annotationsByImage));
    console.log('[保存] annotationsByImage:', JSON.stringify(annotationsByImage, null, 2));
    
    // 检查是否为空（如果为空，说明没有任何标注数据，但仍然尝试保存，让后端处理）
    if (Object.keys(annotationsByImage).length === 0) {
        console.warn('[保存面部标注] 警告：annotationsByImage为空，没有可保存的数据！');
        console.warn('[保存面部标注] this.annotations内容:', JSON.stringify(this.annotations, null, 2));
        // 即使为空，也发送一个空对象，让后端知道保存操作已完成
        // 但不阻止保存操作，因为可能用户只是想保存表单数据
    }
    
    return $.ajax({
        url: this.saveUrl,
        type: 'POST',
        contentType: 'application/json',
        data: JSON.stringify({
            annotations_by_image: annotationsByImage,  // 改为按图片ID存储
            notes: $('[name="notes"]').val() || ''
        }),
        success: function(response) {
            if (response.success) {
                if (showAlert) {
                    alert('面部标注保存成功！');
                } else {
                    console.log('面部标注保存成功');
                }
            } else {
                alert('保存失败：' + response.message);
            }
        },
        error: function(xhr, status, error) {
            var errorMsg = '保存失败，请重试。';
            if (xhr.responseJSON && xhr.responseJSON.message) {
                errorMsg = '保存失败：' + xhr.responseJSON.message;
            } else if (xhr.status === 0) {
                errorMsg = '网络错误，请检查网络连接';
            } else {
                errorMsg = '保存失败：' + error + ' (状态码: ' + xhr.status + ')';
            }
            alert(errorMsg);
        }
    });
};

// 自动提取唇缘轮廓（使用InsightFace模型）
FacialAnnotationUnifiedSystem.prototype.autoLipContour = function() {
    var self = this;
    
    if (!this.currentImageId) {
        alert('请先选择一张图片');
        return;
    }
    
    if (this.currentPhotoType !== 'smile') {
        alert('唇缘提取仅支持微笑照');
        return;
    }
    
    // 确认是否覆盖现有唇缘
    var imageIdStr = String(this.currentImageId);
    var currentImageData = this.annotations[imageIdStr];
    var hasExistingLipContours = currentImageData && currentImageData.lip_contours;
    
    var confirmMsg = '是否使用AI自动提取当前微笑照的唇缘轮廓？\n\n注意：牙部特征点需要手动标注。';
    if (hasExistingLipContours) {
        confirmMsg = '当前图片已有唇缘轮廓，自动提取将覆盖现有轮廓。是否继续？\n\n注意：牙部特征点需要手动标注。';
    }
    
    if (!confirm(confirmMsg)) {
        return;
    }
    
    // 禁用按钮，显示加载状态
    var btn = $('#autoLipContourBtn');
    var originalText = btn.html();
    btn.prop('disabled', true);
    btn.html('<span class="spinner-border spinner-border-sm" role="status" aria-hidden="true"></span> 提取中...');
    
    // 调用API
    $.ajax({
        url: this.autoLipContourUrl,
        type: 'POST',
        contentType: 'application/json',
        data: JSON.stringify({
            image_id: this.currentImageId
        }),
        success: function(response) {
            btn.prop('disabled', false);
            btn.html(originalText);
            
            if (response.success) {
                // 确保当前图片有标注数据对象
                var imageIdStr = String(self.currentImageId);
                if (!self.annotations[imageIdStr]) {
                    self.annotations[imageIdStr] = {
                        landmark_points: [],
                        annotation_data: {},
                        photo_type: self.currentPhotoType,
                        lip_contours: null
                    };
                }
                
                // 保存唇缘轮廓数据
                self.annotations[imageIdStr].lip_contours = {
                    outer_lip: response.outer_lip || [],
                    inner_lip: response.inner_lip || [],
                    outer_lip_smooth: response.outer_lip_smooth || [],
                    inner_lip_smooth: response.inner_lip_smooth || []
                };
                
                // 若存在牙部特征点，自动填充
                if (response.teeth_landmarks && response.teeth_landmarks.length > 0) {
                    var teethNames = ['牙部特征点1', '牙部特征点2', '牙部特征点3', '牙部特征点4', '牙部特征点5'];
                    self.annotations[imageIdStr].landmark_points = self.annotations[imageIdStr].landmark_points.filter(function(point) {
                        return teethNames.indexOf(point.name) < 0;
                    });
                    
                    for (var i = 0; i < response.teeth_landmarks.length; i++) {
                        var teethPoint = response.teeth_landmarks[i];
                        self.annotations[imageIdStr].landmark_points.push({
                            name: teethPoint.name,
                            x: teethPoint.x,
                            y: teethPoint.y
                        });
                    }
                }
                
                // 更新显示
                self.redrawCanvas();
                self.updateLandmarksList();
                self.updateLandmarkTypeSelect(self.currentPhotoType);
                
                var outerCount = response.outer_lip ? response.outer_lip.length : 0;
                var innerCount = response.inner_lip ? response.inner_lip.length : 0;
                var teethCount = response.teeth_landmarks ? response.teeth_landmarks.length : 0;
                alert('唇缘提取成功！\n外唇轮廓: ' + outerCount + ' 点\n内唇轮廓: ' + innerCount + ' 点\n牙部特征点: ' + teethCount + ' 个\n\n绿色线条：外唇轮廓\n洋红色线条：内唇轮廓');
            } else {
                alert('唇缘提取失败：' + (response.message || '未知错误'));
            }
        },
        error: function(xhr, status, error) {
            btn.prop('disabled', false);
            btn.html(originalText);
            
            var errorMsg = '唇缘提取失败，请重试';
            if (xhr.responseJSON && xhr.responseJSON.message) {
                errorMsg = '唇缘提取失败：' + xhr.responseJSON.message;
            } else if (xhr.status === 0) {
                errorMsg = '网络错误，请检查网络连接';
            } else {
                errorMsg = '唇缘提取失败：' + error + ' (状态码: ' + xhr.status + ')';
            }
            alert(errorMsg);
        }
    });
};

// 完成标注
FacialAnnotationUnifiedSystem.prototype.completeAnnotation = function() {
    var self = this;
    
    // 先保存当前数据，等待保存完成后再执行完成操作
    this.saveAnnotations().then(function() {
        // 保存成功后，标记为完成
        return $.ajax({
            url: self.completeUrl,
            type: 'POST',
            success: function(response) {
                if (response.success) {
                    alert('面部标注完成并提交审核成功！');
                    // 使用配置中的跳转URL，如果没有则使用默认URL（包含/annotation前缀）
                    var redirectUrl = self.redirectUrl || ('/annotation/patient/' + self.patientId);
                    window.location.href = redirectUrl;
                } else {
                    alert('提交审核失败：' + response.message);
                }
            },
            error: function(xhr, status, error) {
                var errorMsg = '提交审核失败，请重试';
                if (xhr.responseJSON && xhr.responseJSON.message) {
                    errorMsg = '提交审核失败：' + xhr.responseJSON.message;
                } else if (xhr.status === 0) {
                    errorMsg = '网络错误，请检查网络连接';
                }
                alert(errorMsg);
            }
        });
    }).fail(function(xhr, status, error) {
        // 保存失败，不执行完成操作
        console.error('保存失败，无法完成标注', error);
    });
};

// 自动标注（使用MMPose模型）
FacialAnnotationUnifiedSystem.prototype.autoAnnotate = function() {
    var self = this;
    
    if (!this.currentImageId) {
        alert('请先选择一张侧面照');
        return;
    }
    
    if (this.currentPhotoType !== 'lateral') {
        alert('自动标注仅支持侧面照');
        return;
    }
    
    // 确认是否覆盖现有标注
    var imageIdStr = String(this.currentImageId);
    var currentImageData = this.annotations[imageIdStr];
    var hasExistingLandmarks = currentImageData && currentImageData.landmark_points && currentImageData.landmark_points.length > 0;
    
    var confirmMsg = '是否使用AI自动标注当前侧面照？';
    if (hasExistingLandmarks) {
        confirmMsg = '当前图片已有标注，自动标注将覆盖现有特征点。是否继续？';
    }
    
    if (!confirm(confirmMsg)) {
        return;
    }
    
    // 禁用按钮，显示加载状态
    var btn = $('#autoAnnotateBtn');
    var originalText = btn.html();
    btn.prop('disabled', true);
    btn.html('<span class="spinner-border spinner-border-sm" role="status" aria-hidden="true"></span> 标注中...');
    
    // 调用API
    $.ajax({
        url: this.autoAnnotateUrl,
        type: 'POST',
        contentType: 'application/json',
        data: JSON.stringify({
            image_id: this.currentImageId
        }),
        success: function(response) {
            btn.prop('disabled', false);
            btn.html(originalText);
            
            if (response.success && response.landmarks) {
                // 确保当前图片有标注数据对象
                var imageIdStr = String(self.currentImageId);
                if (!self.annotations[imageIdStr]) {
                    self.annotations[imageIdStr] = {
                        landmark_points: [],
                        annotation_data: {},
                        photo_type: self.currentPhotoType
                    };
                }
                
                // 清空现有特征点（如果用户确认覆盖）
                self.annotations[imageIdStr].landmark_points = [];
                
                // 添加自动检测的特征点
                var landmarks = response.landmarks;
                for (var i = 0; i < landmarks.length; i++) {
                    var landmark = landmarks[i];
                    self.annotations[imageIdStr].landmark_points.push({
                        name: landmark.name,
                        x: landmark.x,
                        y: landmark.y
                    });
                }
                
                // 更新显示
                self.redrawCanvas();
                self.updateLandmarksList();
                
                alert('自动标注成功！已检测到 ' + landmarks.length + ' 个特征点。\n请检查标注位置，如有需要可手动调整。');
            } else {
                alert('自动标注失败：' + (response.message || '未知错误'));
            }
        },
        error: function(xhr, status, error) {
            btn.prop('disabled', false);
            btn.html(originalText);
            
            var errorMsg = '自动标注失败，请重试';
            if (xhr.responseJSON && xhr.responseJSON.message) {
                errorMsg = '自动标注失败：' + xhr.responseJSON.message;
            } else if (xhr.status === 0) {
                errorMsg = '网络错误，请检查网络连接';
            } else {
                errorMsg = '自动标注失败：' + error + ' (状态码: ' + xhr.status + ')';
            }
            alert(errorMsg);
        }
    });
};

// 自动提取正面照特征点（左/右颧骨 + 牙部特征点AI辅助仅提供颧骨点）
FacialAnnotationUnifiedSystem.prototype.autoFrontalFeatures = function() {
    var self = this;
    
    if (!this.currentImageId) {
        alert('请先选择一张正面照');
        return;
    }
    
    if (this.currentPhotoType !== 'frontal') {
        alert('自动提取仅支持正面照');
        return;
    }
    
    // 检查是否已有颧骨点
    var imageIdStr = String(this.currentImageId);
    var currentImageData = this.annotations[imageIdStr];
    var hasExistingCheek = false;
    if (currentImageData && currentImageData.landmark_points) {
        for (var i = 0; i < currentImageData.landmark_points.length; i++) {
            if (currentImageData.landmark_points[i].name === '左颧骨点' ||
                currentImageData.landmark_points[i].name === '右颧骨点') {
                hasExistingCheek = true;
                break;
            }
        }
    }
    
    var confirmMsg = '是否使用AI自动提取左/右颧骨点？';
    if (hasExistingCheek) {
        confirmMsg = '当前图片已有颧骨点，自动提取将覆盖现有位置。是否继续？';
    }
    
    if (!confirm(confirmMsg)) {
        return;
    }
    
    var btn = $('#autoFrontalBtn');
    var originalText = btn.html();
    btn.prop('disabled', true);
    btn.html('<span class="spinner-border spinner-border-sm" role="status" aria-hidden="true"></span> 提取中...');
    
    $.ajax({
        url: this.autoFrontalUrl,
        type: 'POST',
        contentType: 'application/json',
        data: JSON.stringify({
            image_id: this.currentImageId
        }),
        success: function(response) {
            btn.prop('disabled', false);
            btn.html(originalText);
            
            if (response.success && response.landmarks) {
                if (!self.annotations[imageIdStr]) {
                    self.annotations[imageIdStr] = {
                        landmark_points: [],
                        annotation_data: {},
                        photo_type: self.currentPhotoType
                    };
                }
                
                // 移除旧的颧骨点
                self.annotations[imageIdStr].landmark_points = self.annotations[imageIdStr].landmark_points.filter(function(point) {
                    return point.name !== '左颧骨点' && point.name !== '右颧骨点';
                });
                
                // 添加新的颧骨点（AI返回的是医学标准，需要转换为显示标准）
                for (var i = 0; i < response.landmarks.length; i++) {
                    var landmark = response.landmarks[i];
                    var displayLandmark = self.convertToDisplayStandard({
                        name: landmark.name,
                        x: landmark.x,
                        y: landmark.y
                    });
                    self.annotations[imageIdStr].landmark_points.push(displayLandmark);
                }
                
                self.redrawCanvas();
                self.updateLandmarksList();
                self.updateLandmarkTypeSelect(self.currentPhotoType);
                
                alert('正面特征点自动提取成功！已更新左/右颧骨点。');
            } else {
                alert('正面特征点提取失败：' + (response.message || '未知错误'));
            }
        },
        error: function(xhr, status, error) {
            btn.prop('disabled', false);
            btn.html(originalText);
            
            var errorMsg = '正面特征点提取失败，请重试';
            if (xhr.responseJSON && xhr.responseJSON.message) {
                errorMsg = '正面特征点提取失败：' + xhr.responseJSON.message;
            } else if (xhr.status === 0) {
                errorMsg = '网络错误，请检查网络连接';
            } else {
                errorMsg = '正面特征点提取失败：' + error + ' (状态码: ' + xhr.status + ')';
            }
            alert(errorMsg);
        }
    });
};

// 使用106点模型自动提取正面照特征点
FacialAnnotationUnifiedSystem.prototype.autoFrontalFeatures106 = function() {
    var self = this;
    
    if (!this.currentImageId) {
        alert('请先选择一张正面照');
        return;
    }
    
    if (this.currentPhotoType !== 'frontal') {
        alert('自动提取仅支持正面照');
        return;
    }
    
    // 检查是否已有特征点
    var imageIdStr = String(this.currentImageId);
    var currentImageData = this.annotations[imageIdStr];
    var hasExistingLandmarks = false;
    var existingNames = [];
    if (currentImageData && currentImageData.landmark_points) {
        for (var i = 0; i < currentImageData.landmark_points.length; i++) {
            var name = currentImageData.landmark_points[i].name;
            if (['左瞳孔中心点', '右瞳孔中心点', '左下颌角点', '右下颌角点', '左嘴角点', '右嘴角点', '颏点'].indexOf(name) >= 0) {
                hasExistingLandmarks = true;
                existingNames.push(name);
            }
        }
    }
    
    var confirmMsg = '是否使用106点模型自动提取正面照特征点？\n将提取：左/右瞳孔、左/右下颌角、左/右嘴角、颏点';
    if (hasExistingLandmarks) {
        confirmMsg = '当前图片已有以下特征点：' + existingNames.join('、') + '\n自动提取将覆盖这些特征点。是否继续？';
    }
    
    if (!confirm(confirmMsg)) {
        return;
    }
    
    var btn = $('#autoFrontal106Btn');
    var originalText = btn.html();
    btn.prop('disabled', true);
    btn.html('<span class="spinner-border spinner-border-sm" role="status" aria-hidden="true"></span> 提取中...');
    
    $.ajax({
        url: this.autoFrontal106Url,
        type: 'POST',
        contentType: 'application/json',
        data: JSON.stringify({
            image_id: this.currentImageId
        }),
        success: function(response) {
            btn.prop('disabled', false);
            btn.html(originalText);
            
            if (response.success && response.landmarks) {
                if (!self.annotations[imageIdStr]) {
                    self.annotations[imageIdStr] = {
                        landmark_points: [],
                        annotation_data: {},
                        photo_type: self.currentPhotoType
                    };
                }
                
                // 移除旧的正面特征点（保留其他特征点如颧骨点）
                self.annotations[imageIdStr].landmark_points = self.annotations[imageIdStr].landmark_points.filter(function(point) {
                    return ['左瞳孔中心点', '右瞳孔中心点', '左下颌角点', '右下颌角点', '左嘴角点', '右嘴角点', '颏点'].indexOf(point.name) < 0;
                });
                
                // 添加新的特征点（AI返回的是医学标准，需要转换为显示标准）
                for (var i = 0; i < response.landmarks.length; i++) {
                    var landmark = response.landmarks[i];
                    var displayLandmark = self.convertToDisplayStandard({
                        name: landmark.name,
                        x: landmark.x,
                        y: landmark.y
                    });
                    self.annotations[imageIdStr].landmark_points.push(displayLandmark);
                }
                
                self.redrawCanvas();
                self.updateLandmarksList();
                self.updateLandmarkTypeSelect(self.currentPhotoType);
                
                alert('106点模型提取成功！已更新 ' + response.landmarks.length + ' 个特征点。');
            } else {
                alert('106点模型提取失败：' + (response.message || '未知错误'));
            }
        },
        error: function(xhr, status, error) {
            btn.prop('disabled', false);
            btn.html(originalText);
            
            var errorMsg = '106点模型提取失败，请重试';
            if (xhr.responseJSON && xhr.responseJSON.message) {
                errorMsg = '106点模型提取失败：' + xhr.responseJSON.message;
            } else if (xhr.status === 0) {
                errorMsg = '网络错误，请检查网络连接';
            } else {
                errorMsg = '106点模型提取失败：' + error + ' (状态码: ' + xhr.status + ')';
            }
            alert(errorMsg);
        }
    });
};
