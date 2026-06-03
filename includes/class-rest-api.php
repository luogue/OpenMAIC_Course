<?php
/**
 * AI Course Generator REST API Handler
 * 
 * Handles AJAX requests for course generation
 */

class AI_Course_Generator_REST_API {
    
    /**
     * Run the REST API handler
     */
    public function run() {
        add_action('wp_ajax_ai_generate_course', array($this, 'handle_generate_course'));
        add_action('wp_ajax_ai_poll_course_status', array($this, 'handle_poll_course_status'));
        add_action('wp_ajax_ai_insert_course', array($this, 'handle_insert_course'));
    }
    
    /**
     * Handle course generation request
     */
    public function handle_generate_course() {
        // Verify nonce
        if (!wp_verify_nonce($_POST['nonce'], 'ai_course_generator_nonce')) {
            wp_send_json_error(array('message' => __('无效的请求', 'ai-course-generator')));
        }
        
        // Get parameters
        $topic = isset($_POST['topic']) ? sanitize_text_field($_POST['topic']) : '';
        $level = isset($_POST['level']) ? sanitize_text_field($_POST['level']) : 'beginner';
        $enable_quiz = isset($_POST['enable_quiz']) ? (bool)$_POST['enable_quiz'] : true;
        
        if (empty($topic)) {
            wp_send_json_error(array('message' => __('请输入课程主题', 'ai-course-generator')));
        }
        
        // Call OpenMAIC API
        $openmaic_url = get_option('ai_course_generator_openmaic_url', 'http://localhost:3000');
        $api_url = rtrim($openmaic_url, '/') . '/api/generate-classroom';
        
        $body = array(
            'requirement' => sprintf(__('创建一个关于 %s 的课程，目标水平：%s', 'ai-course-generator'), $topic, $this->get_level_label($level)),
            'enableWebSearch' => false,
            'enableImageGeneration' => false,
            'enableVideoGeneration' => false,
            'enableTTS' => false,
            'agentMode' => 'default',
        );
        
        $response = wp_remote_post($api_url, array(
            'headers' => array('Content-Type' => 'application/json'),
            'body' => json_encode($body),
            'timeout' => 30,
        ));
        
        if (is_wp_error($response)) {
            wp_send_json_error(array('message' => __('连接 OpenMAIC 服务失败: ' . $response->get_error_message(), 'ai-course-generator')));
        }
        
        $status_code = wp_remote_retrieve_response_code($response);
        $response_body = wp_remote_retrieve_body($response);
        
        if ($status_code != 200) {
            wp_send_json_error(array('message' => __('OpenMAIC 服务返回错误: ' . $status_code, 'ai-course-generator')));
        }
        
        $data = json_decode($response_body, true);
        
        if (json_last_error() !== JSON_ERROR_NONE) {
            wp_send_json_error(array('message' => __('无法解析响应数据', 'ai-course-generator')));
        }
        
        wp_send_json_success($data);
    }
    
    /**
     * Handle course status polling
     */
    public function handle_poll_course_status() {
        if (!wp_verify_nonce($_POST['nonce'], 'ai_course_generator_nonce')) {
            wp_send_json_error(array('message' => __('无效的请求', 'ai-course-generator')));
        }
        
        $job_id = isset($_POST['job_id']) ? sanitize_text_field($_POST['job_id']) : '';
        
        if (empty($job_id)) {
            wp_send_json_error(array('message' => __('缺少任务 ID', 'ai-course-generator')));
        }
        
        $openmaic_url = get_option('ai_course_generator_openmaic_url', 'http://localhost:3000');
        $api_url = rtrim($openmaic_url, '/') . '/api/generate-classroom/' . $job_id;
        
        $response = wp_remote_get($api_url, array('timeout' => 30));
        
        if (is_wp_error($response)) {
            wp_send_json_error(array('message' => __('连接失败', 'ai-course-generator')));
        }
        
        $data = json_decode(wp_remote_retrieve_body($response), true);
        
        if (json_last_error() !== JSON_ERROR_NONE) {
            wp_send_json_error(array('message' => __('无法解析响应', 'ai-course-generator')));
        }
        
        wp_send_json_success($data);
    }
    
    /**
     * Handle course insertion into Academy LMS
     */
    public function handle_insert_course() {
        if (!wp_verify_nonce($_POST['nonce'], 'ai_course_generator_nonce')) {
            wp_send_json_error(array('message' => __('无效的请求', 'ai-course-generator')));
        }
        
        $course_data = isset($_POST['course_data']) ? json_decode(stripslashes($_POST['course_data']), true) : null;
        
        if (empty($course_data)) {
            wp_send_json_error(array('message' => __('缺少课程数据', 'ai-course-generator')));
        }
        
        try {
            $course_id = $this->create_academy_course($course_data);
            wp_send_json_success(array(
                'message' => __('课程创建成功', 'ai-course-generator'),
                'course_id' => $course_id,
                'edit_url' => get_edit_post_link($course_id)
            ));
        } catch (Exception $e) {
            wp_send_json_error(array('message' => __('创建课程失败: ' . $e->getMessage(), 'ai-course-generator')));
        }
    }
    
    /**
     * Create course in Academy LMS
     */
    private function create_academy_course($course_data) {
        global $wpdb;
        
        // Create course post
        $course_post = array(
            'post_title' => $course_data['title'],
            'post_content' => $course_data['description'],
            'post_type' => 'academy_course',
            'post_status' => 'draft',
            'post_author' => get_current_user_id(),
        );
        
        $course_id = wp_insert_post($course_post);
        
        if (is_wp_error($course_id)) {
            throw new Exception(__('创建课程失败', 'ai-course-generator'));
        }
        
        // Set course meta (Academy LMS specific)
        update_post_meta($course_id, 'academy_course_duration', '0');
        update_post_meta($course_id, 'academy_course_level', 'beginner');
        update_post_meta($course_id, 'academy_course_language', 'zh_CN');
        update_post_meta($course_id, 'academy_course_price', '0');
        update_post_meta($course_id, 'academy_course_enroll_count', '0');
        
        // Create chapters and lessons
        $chapter_order = 1;
        foreach ($course_data['chapters'] as $chapter) {
            $chapter_id = $this->create_chapter($course_id, $chapter, $chapter_order);
            $chapter_order++;
            
            // Create lessons for this chapter
            $lesson_order = 1;
            foreach ($chapter['sections'] as $section) {
                $this->create_lesson($course_id, $chapter_id, $section, $lesson_order);
                $lesson_order++;
            }
        }
        
        return $course_id;
    }
    
    /**
     * Create chapter
     */
    private function create_chapter($course_id, $chapter_data, $order) {
        $chapter_post = array(
            'post_title' => $chapter_data['title'],
            'post_content' => $chapter_data['description'],
            'post_type' => 'academy_chapter',
            'post_status' => 'publish',
            'post_parent' => $course_id,
            'menu_order' => $order,
        );
        
        $chapter_id = wp_insert_post($chapter_post);
        
        if (is_wp_error($chapter_id)) {
            throw new Exception(__('创建章节失败', 'ai-course-generator'));
        }
        
        update_post_meta($chapter_id, 'academy_chapter_course', $course_id);
        
        return $chapter_id;
    }
    
    /**
     * Create lesson
     */
    private function create_lesson($course_id, $chapter_id, $lesson_data, $order) {
        $lesson_post = array(
            'post_title' => $lesson_data['title'],
            'post_content' => $lesson_data['content'],
            'post_type' => 'academy_lesson',
            'post_status' => 'publish',
            'post_parent' => $chapter_id,
            'menu_order' => $order,
        );
        
        $lesson_id = wp_insert_post($lesson_post);
        
        if (is_wp_error($lesson_id)) {
            throw new Exception(__('创建课时失败', 'ai-course-generator'));
        }
        
        update_post_meta($lesson_id, 'academy_lesson_course', $course_id);
        update_post_meta($lesson_id, 'academy_lesson_chapter', $chapter_id);
        update_post_meta($lesson_id, 'academy_lesson_duration', '0');
        update_post_meta($lesson_id, 'academy_lesson_type', 'text');
        
        // Add quiz if exists
        if (!empty($lesson_data['quiz'])) {
            $this->create_quiz($lesson_id, $lesson_data['quiz']);
        }
        
        return $lesson_id;
    }
    
    /**
     * Create quiz
     */
    private function create_quiz($lesson_id, $quiz_data) {
        // This is a simplified version - actual implementation depends on Academy LMS quiz structure
        // You may need to use academy_lms_insert_quiz function if available
        
        foreach ($quiz_data as $question) {
            $question_post = array(
                'post_title' => $question['question'],
                'post_content' => json_encode($question),
                'post_type' => 'academy_quiz',
                'post_status' => 'publish',
                'post_parent' => $lesson_id,
            );
            
            wp_insert_post($question_post);
        }
    }
    
    /**
     * Get level label
     */
    private function get_level_label($level) {
        $labels = array(
            'beginner' => __('零基础', 'ai-course-generator'),
            'intermediate' => __('初级', 'ai-course-generator'),
            'advanced' => __('中级', 'ai-course-generator'),
            'expert' => __('高级', 'ai-course-generator'),
        );
        
        return isset($labels[$level]) ? $labels[$level] : $level;
    }
}
?>