<?php
/**
 * Plugin Name: AI Course Generator for Academy LMS
 * Plugin URI: https://github.com/THU-MAIC/OpenMAIC
 * Description: 集成 OpenMAIC AI 课程生成功能到 Academy LMS
 * Version: 1.0.0
 * Author: OpenMAIC Team
 * Author URI: https://maic.tsinghua.edu.cn
 * License: GPLv2 or later
 * Text Domain: ai-course-generator
 */

if (!defined('ABSPATH')) {
    exit; // Exit if accessed directly
}

// Define constants
define('AI_COURSE_GENERATOR_VERSION', '1.0.0');
define('AI_COURSE_GENERATOR_PLUGIN_DIR', plugin_dir_path(__FILE__));
define('AI_COURSE_GENERATOR_PLUGIN_URL', plugin_dir_url(__FILE__));

// Include required files
require_once AI_COURSE_GENERATOR_PLUGIN_DIR . 'includes/class-ai-course-generator.php';
require_once AI_COURSE_GENERATOR_PLUGIN_DIR . 'includes/class-rest-api.php';

// Initialize the plugin
function ai_course_generator_init() {
    $plugin = new AI_Course_Generator();
    $plugin->run();
    
    $rest_api = new AI_Course_Generator_REST_API();
    $rest_api->run();
}
add_action('plugins_loaded', 'ai_course_generator_init');

// Activation hook
function ai_course_generator_activate() {
    // Add default settings
    add_option('ai_course_generator_openmaic_url', 'http://localhost:3000');
    add_option('ai_course_generator_api_key', '');
}
register_activation_hook(__FILE__, 'ai_course_generator_activate');

// Deactivation hook
function ai_course_generator_deactivate() {
    // Clean up if needed
}
register_deactivation_hook(__FILE__, 'ai_course_generator_deactivate');
?>