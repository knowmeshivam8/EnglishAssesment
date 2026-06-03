<?php
/**
 * History API Endpoint
 * Returns user attempt history
 */

require_once __DIR__ . '/../config/config.php';

header('Content-Type: application/json');
header('Access-Control-Allow-Origin: *');
header('Access-Control-Allow-Methods: GET, OPTIONS');
header('Access-Control-Allow-Headers: Content-Type');

if ($_SERVER['REQUEST_METHOD'] === 'OPTIONS') {
    http_response_code(200);
    exit;
}

if ($_SERVER['REQUEST_METHOD'] !== 'GET') {
    http_response_code(405);
    echo json_encode(['error' => 'Method not allowed']);
    exit;
}

$limit = isset($_GET['limit']) ? min((int)$_GET['limit'], 50) : 10;
$history = getAttemptHistory($limit);

echo json_encode(['success' => true, 'attempts' => $history]);