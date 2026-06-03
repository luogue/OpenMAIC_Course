/**
 * AI Course Generator Admin JavaScript
 */

jQuery(document).ready(function($) {
    'use strict';
    
    var $panel = $('#ai-course-generator-panel');
    var $button = $('#ai-generate-course');
    var $status = $('#ai-generator-status');
    var $progress = $('#ai-generator-progress');
    var $progressBar = $progress.find('.progress-fill');
    var $progressText = $progress.find('.progress-text');
    var $topic = $('#ai-course-topic');
    var $level = $('#ai-course-level');
    var $enableQuiz = $('#ai-course-enable-quiz');
    
    // AI Generate Course Button Click
    $button.on('click', function() {
        var topic = $.trim($topic.val());
        var level = $level.val();
        var enableQuiz = $enableQuiz.is(':checked');
        
        if (!topic) {
            showError(__('请输入课程主题', 'ai-course-generator'));
            return;
        }
        
        generateCourse(topic, level, enableQuiz);
    });
    
    /**
     * Generate course via AJAX
     */
    function generateCourse(topic, level, enableQuiz) {
        showLoading(true);
        showStatus('info', __('正在生成课程，请稍候...', 'ai-course-generator'));
        
        $.ajax({
            url: aiCourseGenerator.ajax_url,
            type: 'POST',
            data: {
                action: 'ai_generate_course',
                nonce: aiCourseGenerator.nonce,
                topic: topic,
                level: level,
                enable_quiz: enableQuiz
            },
            success: function(response) {
                if (response.success) {
                    var data = response.data;
                    
                    if (data.pollUrl) {
                        // Start polling for completion
                        showProgress();
                        pollCourseStatus(data.pollUrl, data.pollIntervalMs || 5000);
                    } else if (data.result && data.result.classroomId) {
                        // Course generated immediately
                        fetchCourseData(data.result.classroomId);
                    } else {
                        showError(__('无法获取课程数据', 'ai-course-generator'));
                        showLoading(false);
                    }
                } else {
                    showError(response.data.message || __('生成失败', 'ai-course-generator'));
                    showLoading(false);
                }
            },
            error: function(xhr, status, error) {
                showError(__('请求失败: ') + error);
                showLoading(false);
            }
        });
    }
    
    /**
     * Poll course generation status
     */
    function pollCourseStatus(pollUrl, interval) {
        $.ajax({
            url: aiCourseGenerator.ajax_url,
            type: 'POST',
            data: {
                action: 'ai_poll_course_status',
                nonce: aiCourseGenerator.nonce,
                job_id: extractJobId(pollUrl)
            },
            success: function(response) {
                if (response.success) {
                    var data = response.data;
                    updateProgress(data.progress || 0, data.status);
                    
                    if (data.status === 'succeeded' || data.status === 'completed') {
                        // Course generation complete
                        if (data.result && data.result.classroomId) {
                            fetchCourseData(data.result.classroomId);
                        } else {
                            showError(__('课程生成成功但缺少数据', 'ai-course-generator'));
                            showLoading(false);
                        }
                    } else if (data.status === 'failed') {
                        showError(data.error || __('课程生成失败', 'ai-course-generator'));
                        showLoading(false);
                    } else {
                        // Continue polling
                        setTimeout(function() {
                            pollCourseStatus(pollUrl, interval);
                        }, interval);
                    }
                } else {
                    showError(response.data.message || __('轮询失败', 'ai-course-generator'));
                    showLoading(false);
                }
            },
            error: function() {
                // Retry on error
                setTimeout(function() {
                    pollCourseStatus(pollUrl, interval);
                }, interval);
            }
        });
    }
    
    /**
     * Fetch complete course data
     */
    function fetchCourseData(classroomId) {
        var apiUrl = aiCourseGenerator.openmaic_url.replace(/\/$/, '') + '/api/classroom/' + classroomId;
        
        $.ajax({
            url: apiUrl,
            type: 'GET',
            success: function(courseData) {
                // Transform data to Academy LMS format
                var transformedData = transformCourseData(courseData);
                
                // Insert course into Academy LMS
                insertCourse(transformedData);
            },
            error: function() {
                // Fallback: try to get from local storage
                showError(__('无法获取课程数据，尝试本地解析...', 'ai-course-generator'));
                showLoading(false);
            }
        });
    }
    
    /**
     * Insert course into Academy LMS
     */
    function insertCourse(courseData) {
        showStatus('info', __('正在创建课程...', 'ai-course-generator'));
        
        $.ajax({
            url: aiCourseGenerator.ajax_url,
            type: 'POST',
            data: {
                action: 'ai_insert_course',
                nonce: aiCourseGenerator.nonce,
                course_data: JSON.stringify(courseData)
            },
            success: function(response) {
                if (response.success) {
                    showStatus('success', __('课程创建成功！', 'ai-course-generator'));
                    
                    // Refresh page after delay
                    setTimeout(function() {
                        window.location.href = response.data.edit_url;
                    }, 2000);
                } else {
                    showError(response.data.message || __('创建课程失败', 'ai-course-generator'));
                    showLoading(false);
                }
            },
            error: function() {
                showError(__('创建课程失败', 'ai-course-generator'));
                showLoading(false);
            }
        });
    }
    
    /**
     * Transform OpenMAIC data to Academy LMS format
     */
    function transformCourseData(openmaicData) {
        var transformed = {
            title: openmaicData.stage?.name || openmaicData.title || '未命名课程',
            description: openmaicData.stage?.languageDirective || '',
            chapters: []
        };
        
        // Process scenes as chapters/sections
        if (openmaicData.scenes && Array.isArray(openmaicData.scenes)) {
            var currentChapter = null;
            var chapterIndex = 0;
            
            openmaicData.scenes.forEach(function(scene, index) {
                // Create new chapter every 3 scenes (adjust as needed)
                if (index % 3 === 0) {
                    chapterIndex++;
                    currentChapter = {
                        id: 'chapter_' + chapterIndex,
                        title: scene.title || '第 ' + chapterIndex + ' 章',
                        description: '',
                        sections: []
                    };
                    transformed.chapters.push(currentChapter);
                }
                
                if (currentChapter) {
                    var sectionContent = '';
                    
                    // Extract content from scene
                    if (scene.content && scene.content.canvas && scene.content.canvas.elements) {
                        scene.content.canvas.elements.forEach(function(element) {
                            if (element.type === 'text' && element.content) {
                                sectionContent += element.content + '\n';
                            }
                        });
                    }
                    
                    currentChapter.sections.push({
                        id: 'section_' + index,
                        title: scene.title || '课时 ' + (index + 1),
                        description: '',
                        content: sectionContent || scene.content?.text || '',
                        quiz: []
                    });
                }
            });
        }
        
        return transformed;
    }
    
    /**
     * Extract job ID from poll URL
     */
    function extractJobId(url) {
        var parts = url.split('/');
        return parts[parts.length - 1];
    }
    
    /**
     * Update progress bar
     */
    function updateProgress(percent, status) {
        $progressBar.width(percent + '%');
        $progressText.text(status || __('处理中...', 'ai-course-generator'));
    }
    
    /**
     * Show loading state
     */
    function showLoading(loading) {
        $button.prop('disabled', loading);
        $button.find('.spinner').toggle(loading);
        
        if (loading) {
            $button.text('');
        } else {
            $button.text(__('🎯 AI 生成课程', 'ai-course-generator'));
        }
    }
    
    /**
     * Show status message
     */
    function showStatus(type, message) {
        $status.show();
        $status.removeClass('status-error status-success status-info');
        $status.addClass('status-' + type);
        $status.text(message);
    }
    
    /**
     * Show error message
     */
    function showError(message) {
        showStatus('error', message);
    }
    
    /**
     * Show progress bar
     */
    function showProgress() {
        $progress.show();
        updateProgress(0, __('初始化...', 'ai-course-generator'));
    }
});
