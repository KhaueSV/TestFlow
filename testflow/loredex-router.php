<?php

$path = parse_url($_SERVER['REQUEST_URI'], PHP_URL_PATH);
if ($path === getenv('TESTFLOW_HEALTH_PATH')) {
    header('Content-Type: text/plain');
    echo $path;
    return true;
}

if (is_string($path) && preg_match('~^/(build/assets/|images/|logo\.png$|favicon\.ico$)~', $path)) {
    $public = realpath($_SERVER['DOCUMENT_ROOT']);
    $file = realpath($public . rawurldecode($path));
    $extension = strtolower(pathinfo($file ?: '', PATHINFO_EXTENSION));
    if ($file && str_starts_with($file, $public . DIRECTORY_SEPARATOR) && is_file($file)
        && in_array($extension, ['js', 'css', 'png', 'jpg', 'jpeg', 'gif', 'svg', 'ico', 'webp', 'avif', 'woff', 'woff2'], true)) {
        return false;
    }
    http_response_code(404);
    return true;
}

$_SERVER['SCRIPT_NAME'] = '/index.php';
$_SERVER['SCRIPT_FILENAME'] = $_SERVER['DOCUMENT_ROOT'] . '/index.php';
require $_SERVER['SCRIPT_FILENAME'];
