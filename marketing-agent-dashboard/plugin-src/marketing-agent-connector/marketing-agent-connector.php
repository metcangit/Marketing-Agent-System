<?php
/**
 * Plugin Name: Marketing Agent Connector
 * Description: Exposes a token-authenticated REST endpoint so the Marketing Agent platform can read your pages/posts for SEO auditing, instead of scraping your site.
 * Version: 1.3.0
 * Author: Marketing Agent
 */

if (!defined('ABSPATH')) {
    exit;
}

define('MAGENT_TOKEN_OPTION', 'marketing_agent_token');

/**
 * Generate a token once on activation. Never overwrite an existing token on
 * reactivation, since that would silently break an already-connected dashboard.
 */
function magent_activate() {
    if (!get_option(MAGENT_TOKEN_OPTION)) {
        add_option(MAGENT_TOKEN_OPTION, bin2hex(random_bytes(32)));
    }
}
register_activation_hook(__FILE__, 'magent_activate');

/**
 * Admin page (Settings > Marketing Agent) showing the token so the site owner
 * can copy it into the Marketing Agent dashboard.
 */
function magent_admin_menu() {
    add_options_page(
        'Marketing Agent Connector',
        'Marketing Agent',
        'manage_options',
        'marketing-agent-connector',
        'magent_render_settings_page'
    );
}
add_action('admin_menu', 'magent_admin_menu');

function magent_render_settings_page() {
    if (!current_user_can('manage_options')) {
        return;
    }
    $token = get_option(MAGENT_TOKEN_OPTION);
    ?>
    <div class="wrap">
        <h1>Marketing Agent Connector</h1>
        <p>Copy this access token into the Marketing Agent dashboard when connecting this site:</p>
        <p>
            <input
                type="text"
                readonly="readonly"
                value="<?php echo esc_attr($token); ?>"
                style="width: 420px; font-family: monospace;"
                onclick="this.select();"
            />
        </p>
        <p>Endpoint: <code><?php echo esc_html(rest_url('agent/v1/pages')); ?></code></p>
    </div>
    <?php
}

/**
 * REST endpoint: GET /wp-json/agent/v1/pages
 * Authenticated via the X-Agent-Token header, compared to the stored token
 * with hash_equals() to avoid timing attacks.
 */
function magent_register_routes() {
    register_rest_route('agent/v1', '/pages', array(
        'methods' => 'GET',
        'callback' => 'magent_get_pages',
        'permission_callback' => 'magent_check_token',
    ));
    register_rest_route('agent/v1', '/publish', array(
        'methods' => 'POST',
        'callback' => 'magent_publish_post',
        'permission_callback' => 'magent_check_token',
    ));
}
add_action('rest_api_init', 'magent_register_routes');

function magent_check_token(WP_REST_Request $request) {
    $provided = $request->get_header('x-agent-token');
    $expected = get_option(MAGENT_TOKEN_OPTION);
    if (!$provided || !$expected || !hash_equals($expected, $provided)) {
        return new WP_Error('rest_forbidden', 'Invalid or missing access token.', array('status' => 403));
    }
    return true;
}

function magent_get_pages(WP_REST_Request $request) {
    $query = new WP_Query(array(
        'post_type' => array('page', 'post'),
        'post_status' => 'publish',
        'posts_per_page' => -1,
        'no_found_rows' => true,
        'orderby' => 'date',
        'order' => 'DESC',
    ));

    $results = array();
    foreach ($query->posts as $post) {
        // Read Yoast SEO's postmeta if present; most sites running an SEO
        // plugin use these keys. Falls back to null (handled dashboard-side)
        // when no SEO plugin is installed.
        $meta_title = get_post_meta($post->ID, '_yoast_wpseo_title', true);
        $meta_description = get_post_meta($post->ID, '_yoast_wpseo_metadesc', true);

        $results[] = array(
            'id' => $post->ID,
            'type' => $post->post_type, // 'post' or 'page' - lets callers tell blog posts from static pages
            'title' => get_the_title($post),
            'url' => get_permalink($post),
            'date' => $post->post_date_gmt,
            'meta_title' => $meta_title ? $meta_title : null,
            'meta_description' => $meta_description ? $meta_description : null,
            'content' => $post->post_content,
        );
    }

    wp_reset_postdata();

    return rest_ensure_response($results);
}

/**
 * REST endpoint: POST /wp-json/agent/v1/publish
 * Creates a post from a Marketing Agent draft: title, content, Yoast meta
 * (if present), categories/tags (created if they don't exist), and an
 * optional base64-encoded featured image.
 */
function magent_publish_post(WP_REST_Request $request) {
    $body = $request->get_json_params();
    $title = isset($body['title']) ? sanitize_text_field($body['title']) : '';
    $content = isset($body['content']) ? wp_kses_post($body['content']) : '';
    $status = (isset($body['status']) && $body['status'] === 'publish') ? 'publish' : 'draft';

    if (!$title || !$content) {
        return new WP_Error('magent_invalid', 'title and content are required.', array('status' => 400));
    }

    $post_id = wp_insert_post(array(
        'post_title' => $title,
        'post_content' => $content,
        'post_status' => $status,
        'post_type' => 'post',
    ), true);

    if (is_wp_error($post_id)) {
        return new WP_Error('magent_publish_failed', $post_id->get_error_message(), array('status' => 500));
    }

    if (!empty($body['meta_title'])) {
        update_post_meta($post_id, '_yoast_wpseo_title', sanitize_text_field($body['meta_title']));
    }
    if (!empty($body['meta_description'])) {
        update_post_meta($post_id, '_yoast_wpseo_metadesc', sanitize_text_field($body['meta_description']));
    }

    if (!empty($body['categories']) && is_array($body['categories'])) {
        $category_ids = array();
        foreach ($body['categories'] as $category_name) {
            $category_name = sanitize_text_field($category_name);
            $term = term_exists($category_name, 'category');
            if (!$term) {
                $term = wp_insert_term($category_name, 'category');
            }
            if (!is_wp_error($term)) {
                $category_ids[] = (int) $term['term_id'];
            }
        }
        if ($category_ids) {
            wp_set_post_categories($post_id, $category_ids);
        }
    }

    if (!empty($body['tags']) && is_array($body['tags'])) {
        wp_set_post_tags($post_id, array_map('sanitize_text_field', $body['tags']));
    }

    $featured_image_result = array(
        'uploaded' => false,
        'attachment_id' => null,
        'error' => null,
    );
    if (!empty($body['featured_image_base64'])) {
        $featured_image_result = magent_attach_featured_image($post_id, $body['featured_image_base64'], $title);
    }

    return rest_ensure_response(array(
        'id' => $post_id,
        'url' => get_permalink($post_id),
        'status' => get_post_status($post_id),
        'featured_image_uploaded' => $featured_image_result['uploaded'],
        'featured_image_attachment_id' => $featured_image_result['attachment_id'],
        'featured_image_error' => $featured_image_result['error'],
    ));
}

function magent_attach_featured_image($post_id, $base64_data, $title) {
    require_once ABSPATH . 'wp-admin/includes/image.php';
    require_once ABSPATH . 'wp-admin/includes/file.php';
    require_once ABSPATH . 'wp-admin/includes/media.php';

    $decoded = base64_decode($base64_data, true);
    if (!$decoded) {
        return array(
            'uploaded' => false,
            'attachment_id' => null,
            'error' => 'Featured image was not valid base64.',
        );
    }

    $image_info = getimagesizefromstring($decoded);
    if (!$image_info || empty($image_info['mime'])) {
        return array(
            'uploaded' => false,
            'attachment_id' => null,
            'error' => 'Featured image data was not a recognized image.',
        );
    }

    $extensions = array(
        'image/jpeg' => 'jpg',
        'image/png' => 'png',
        'image/webp' => 'webp',
        'image/gif' => 'gif',
    );
    $mime_type = $image_info['mime'];
    $extension = isset($extensions[$mime_type]) ? $extensions[$mime_type] : 'png';
    $filename = sanitize_file_name($title) . '.' . $extension;

    $upload = wp_upload_bits($filename, null, $decoded);
    if (!empty($upload['error'])) {
        return array(
            'uploaded' => false,
            'attachment_id' => null,
            'error' => $upload['error'],
        );
    }

    $attachment = array(
        'post_mime_type' => $mime_type,
        'post_title' => sanitize_file_name($title),
        'post_content' => '',
        'post_status' => 'inherit',
    );
    $attachment_id = wp_insert_attachment($attachment, $upload['file'], $post_id);
    if (is_wp_error($attachment_id)) {
        return array(
            'uploaded' => false,
            'attachment_id' => null,
            'error' => $attachment_id->get_error_message(),
        );
    }
    $attachment_data = wp_generate_attachment_metadata($attachment_id, $upload['file']);
    wp_update_attachment_metadata($attachment_id, $attachment_data);
    $thumbnail_result = set_post_thumbnail($post_id, $attachment_id);
    if (!$thumbnail_result) {
        return array(
            'uploaded' => false,
            'attachment_id' => $attachment_id,
            'error' => 'WordPress uploaded the image but did not set it as the featured image.',
        );
    }

    return array(
        'uploaded' => true,
        'attachment_id' => $attachment_id,
        'error' => null,
    );
}
