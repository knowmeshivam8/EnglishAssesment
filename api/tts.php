<?php
/**
 * TTS API Endpoint
 * Proxies TTS requests - generates audio for a sentence
 */

require_once __DIR__ . '/../config/config.php';

header('Content-Type: application/json');
header('Access-Control-Allow-Origin: *');
header('Access-Control-Allow-Methods: POST, OPTIONS');
header('Access-Control-Allow-Headers: Content-Type');

if ($_SERVER['REQUEST_METHOD'] === 'OPTIONS') {
    http_response_code(200);
    exit;
}

if ($_SERVER['REQUEST_METHOD'] !== 'POST') {
    http_response_code(405);
    echo json_encode(['error' => 'Method not allowed']);
    exit;
}

$input = json_decode(file_get_contents('php://input'), true);
$sentence = trim($input['sentence'] ?? '');

if (empty($sentence)) {
    http_response_code(400);
    echo json_encode(['error' => 'Sentence is required']);
    exit;
}

// Try to generate TTS via API
$result = generateTTS($sentence);

if (isset($result['error'])) {
    // If TTS API key not configured, return a message
    // The frontend can fall back to browser TTS (Web Speech API)
    http_response_code(503);
    echo json_encode([
        'error' => $result['error'],
        'fallback' => true,
        'message' => 'TTS API not configured. Using browser speech synthesis as fallback.'
    ]);
    exit;
}

echo json_encode($result);