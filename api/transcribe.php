<?php
/**
 * Transcribe API Endpoint
 * Uploads audio to Python FastWhisper service for transcription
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

// Check if file was uploaded
if (!isset($_FILES['audio']) || $_FILES['audio']['error'] !== UPLOAD_ERR_OK) {
    http_response_code(400);
    $errorMsg = 'No audio file uploaded';
    if (isset($_FILES['audio'])) {
        $errorCodes = [
            UPLOAD_ERR_INI_SIZE => 'File exceeds upload_max_filesize',
            UPLOAD_ERR_FORM_SIZE => 'File exceeds MAX_FILE_SIZE',
            UPLOAD_ERR_PARTIAL => 'File was only partially uploaded',
            UPLOAD_ERR_NO_FILE => 'No file was uploaded',
            UPLOAD_ERR_NO_TMP_DIR => 'Missing temporary folder',
            UPLOAD_ERR_CANT_WRITE => 'Failed to write file to disk',
        ];
        $errorMsg = $errorCodes[$_FILES['audio']['error']] ?? 'Upload error code: ' . $_FILES['audio']['error'];
    }
    echo json_encode(['error' => $errorMsg]);
    exit;
}

$file = $_FILES['audio'];

// Validate file size
if ($file['size'] > MAX_UPLOAD_SIZE) {
    http_response_code(400);
    echo json_encode(['error' => 'File too large. Maximum size: ' . (MAX_UPLOAD_SIZE / 1024 / 1024) . 'MB']);
    exit;
}

// Save uploaded file temporarily
$tempFilename = 'recording_' . time() . '_' . bin2hex(random_bytes(4)) . '.webm';
$tempPath = UPLOAD_DIR . $tempFilename;

if (!move_uploaded_file($file['tmp_name'], $tempPath)) {
    http_response_code(500);
    echo json_encode(['error' => 'Failed to save uploaded file']);
    exit;
}

// Send to Python FastWhisper API
$result = callPythonAPI('/transcribe', [], ['file' => $tempPath]);

// Clean up temp file
@unlink($tempPath);

if (isset($result['error'])) {
    http_response_code(500);
    echo json_encode(['error' => $result['error']]);
    exit;
}

echo json_encode($result);