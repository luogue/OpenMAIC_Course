<?php
/**
 * AI Course Generator Core Class
 * 
 * Handles admin UI integration and Academy LMS hooks
 */

class AI_Course_Generator {
    
    /**
     * Run the plugin
     */
    public function run() {
        add_action('admin_enqueue_scripts', array($this, 'enqueue_admin_scripts'));
        add_action('admin_menu', array($this, 'add_settings_page'));
        add_action('add_meta_boxes', array($this, 'add_ai_generator_metabox'));
    }
    
    /**
     * Enqueue admin scripts and styles
     */
    public function enqueue_admin_scripts($hook) {
        // Only load on course post type pages
        global $post;
        if ($hook == 'post-new.php' || $hook == 'post.php') {
            if (isset($post) && $post->post_type == 'academy_course') {
                wp_enqueue_script(
                    'ai-course-generator-admin',
                    AI_COURSE_GENERATOR_PLUGIN_URL . 'assets/js/admin.js',
                    array('jquery'),
                    AI_COURSE_GENERATOR_VERSION,
                    true
                );
                
                // Localize script with AJAX URL
                wp_localize_script('ai-course-generator-admin', 'aiCourseGenerator', array(
                    'ajax_url' => admin_url('admin-ajax.php'),
                    'openmaic_url' => get_option('ai_course_generator_openmaic_url', 'http://localhost:3000'),
                    'nonce' => wp_create_nonce('ai_course_generator_nonce')
                ));
                
                wp_enqueue_style(
                    'ai-course-generator-admin',
                    AI_COURSE_GENERATOR_PLUGIN_URL . 'assets/css/admin.css',
                    array(),
                    AI_COURSE_GENERATOR_VERSION
                );
            }
        }
    }
    
    /**
     * Add settings page
     */
    public function add_settings_page() {
        add_options_page(
            __('AI Course Generator Settings', 'ai-course-generator'),
            __('AI Course Generator', 'ai-course-generator'),
            'manage_options',
            'ai-course-generator-settings',
            array($this, 'render_settings_page')
        );
    }
    
    /**
     * Render settings page
     */
    public function render_settings_page() {
        ?>
        <div class="wrap">
            <h1><?php echo esc_html(get_admin_page_title()); ?></h1>
            <form method="post" action="options.php">
                <?php
                settings_fields('ai_course_generator_settings');
                do_settings_sections('ai-course-generator-settings');
                submit_button();
                ?>
            </form>
        </div>
        <?php
    }
    
    /**
     * Add AI Generator metabox to course edit page
     */
    public function add_ai_generator_metabox() {
        add_meta_box(
            'ai_course_generator_metabox',
            __('AI 课程生成', 'ai-course-generator'),
            array($this, 'render_ai_generator_metabox'),
            'academy_course',
            'side',
            'high'
        );
    }
    
    /**
     * Render AI Generator metabox
     */
    public function render_ai_generator_metabox($post) {
        ?>
        <div id="ai-course-generator-panel">
            <div class="form-group">
                <label for="ai-course-topic"><?php _e('课程主题', 'ai-course-generator'); ?></label>
                <input type="text" id="ai-course-topic" class="widefat" placeholder="<?php _e('例如：Python 编程入门', 'ai-course-generator'); ?>">
            </div>
            
            <div class="form-group">
                <label for="ai-course-level"><?php _e('目标水平', 'ai-course-generator'); ?></label>
                <select id="ai-course-level" class="widefat">
                    <option value="beginner"><?php _e('零基础', 'ai-course-generator'); ?></option>
                    <option value="intermediate"><?php _e('初级', 'ai-course-generator'); ?></option>
                    <option value="advanced"><?php _e('中级', 'ai-course-generator'); ?></option>
                    <option value="expert"><?php _e('高级', 'ai-course-generator'); ?></option>
                </select>
            </div>
            
            <div class="form-group">
                <label for="ai-course-features">
                    <input type="checkbox" id="ai-course-enable-quiz" checked>
                    <?php _e('生成测验题', 'ai-course-generator'); ?>
                </label>
            </div>
            
            <button id="ai-generate-course" class="button button-primary button-large widefat">
                <span class="spinner" style="display:none;"></span>
                <?php _e('🎯 AI 生成课程', 'ai-course-generator'); ?>
            </button>
            
            <div id="ai-generator-status" class="status-message" style="display:none;"></div>
            
            <div id="ai-generator-progress" style="display:none;">
                <div class="progress-bar">
                    <div class="progress-fill"></div>
                </div>
                <div class="progress-text"></div>
            </div>
        </div>
        <?php
    }
    
    /**
     * Register settings
     */
    public static function register_settings() {
        register_setting('ai_course_generator_settings', 'ai_course_generator_openmaic_url');
        register_setting('ai_course_generator_settings', 'ai_course_generator_api_key');
        
        add_settings_section(
            'ai_course_generator_settings_section',
            __('OpenMAIC API 设置', 'ai-course-generator'),
            array(__CLASS__, 'render_settings_section'),
            'ai-course-generator-settings'
        );
        
        add_settings_field(
            'ai_course_generator_openmaic_url',
            __('OpenMAIC 服务地址', 'ai-course-generator'),
            array(__CLASS__, 'render_openmaic_url_field'),
            'ai-course-generator-settings',
            'ai_course_generator_settings_section'
        );
        
        add_settings_field(
            'ai_course_generator_api_key',
            __('API Key（可选）', 'ai-course-generator'),
            array(__CLASS__, 'render_api_key_field'),
            'ai-course-generator-settings',
            'ai_course_generator_settings_section'
        );
    }
    
    public static function render_settings_section() {
        echo '<p>' . __('配置 OpenMAIC 服务地址和认证信息', 'ai-course-generator') . '</p>';
    }
    
    public static function render_openmaic_url_field() {
        $value = get_option('ai_course_generator_openmaic_url', 'http://localhost:3000');
        echo '<input type="text" name="ai_course_generator_openmaic_url" value="' . esc_attr($value) . '" class="regular-text" placeholder="http://localhost:3000">';
    }
    
    public static function render_api_key_field() {
        $value = get_option('ai_course_generator_api_key', '');
        echo '<input type="text" name="ai_course_generator_api_key" value="' . esc_attr($value) . '" class="regular-text" placeholder="' . __('如需要认证，请输入 API Key', 'ai-course-generator') . '">';
    }
}

// Register settings on init
add_action('admin_init', array('AI_Course_Generator', 'register_settings'));
?>