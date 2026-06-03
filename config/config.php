<?php
/**
 * Application Configuration
 * English Speaking Assessment System
 */

// Database configuration
// Use 127.0.0.1 instead of "localhost" to force TCP (avoids Unix socket defaulting to wrong MySQL instance)
define('DB_HOST', '127.0.0.1');
define('DB_PORT', '3307');
define('DB_NAME', 'english_assessment');
define('DB_USER', 'root');
define('DB_PASS', '');

// Python API service configuration
define('PYTHON_API_URL', 'http://localhost:5001');

// TTS configuration (OpenAI TTS or equivalent)
define('TTS_API_KEY', '');  // Set your OpenAI API key here
define('TTS_API_URL', 'https://api.openai.com/v1/audio/speech');

// LanguageTool API (free tier - no key needed for local, or use public API)
define('LANGUAGETOOL_API_URL', 'https://api.languagetool.org/v2/check');

// File upload paths
define('UPLOAD_DIR', __DIR__ . '/../uploads/');
define('MAX_UPLOAD_SIZE', 10 * 1024 * 1024); // 10MB

// Session configuration
ini_set('session.cookie_httponly', 1);
ini_set('session.use_only_cookies', 1);
session_start();

// Long-lived requests: transcribe + evaluate can take time (model loading, LanguageTool download)
ini_set('max_execution_time', 300);
ini_set('max_input_time', 300);

// Error reporting (disable in production)
error_reporting(E_ALL);
ini_set('display_errors', 0);
ini_set('log_errors', 1);

/**
 * Get database connection
 */
function getDBConnection() {
    static $pdo = null;
    if ($pdo === null) {
        try {
            $dsn = "mysql:host=" . DB_HOST . ";port=" . DB_PORT . ";dbname=" . DB_NAME . ";charset=utf8mb4";
            $pdo = new PDO($dsn, DB_USER, DB_PASS, [
                PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
                PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
                PDO::ATTR_EMULATE_PREPARES => false,
            ]);
        } catch (PDOException $e) {
            error_log("Database connection failed: " . $e->getMessage());
            return null;
        }
    }
    return $pdo;
}

/**
 * Call Python API endpoint
 */
function callPythonAPI($endpoint, $data = [], $files = null) {
    $url = PYTHON_API_URL . $endpoint;
    
    $ch = curl_init();
    curl_setopt($ch, CURLOPT_URL, $url);
    curl_setopt($ch, CURLOPT_RETURNTRANSFER, true);
    curl_setopt($ch, CURLOPT_TIMEOUT, 300);        // 5 min for long evaluate calls
    curl_setopt($ch, CURLOPT_CONNECTTIMEOUT, 10);  // connection timeout

    if ($files) {
        // Multipart form data with file upload
        $postFields = [];
        foreach ($data as $key => $value) {
            $postFields[$key] = $value;
        }
        foreach ($files as $key => $filePath) {
            $postFields[$key] = new CURLFile($filePath);
        }
        curl_setopt($ch, CURLOPT_POST, true);
        curl_setopt($ch, CURLOPT_POSTFIELDS, $postFields);
    } elseif (!empty($data)) {
        curl_setopt($ch, CURLOPT_POST, true);
        curl_setopt($ch, CURLOPT_POSTFIELDS, json_encode($data));
        curl_setopt($ch, CURLOPT_HTTPHEADER, ['Content-Type: application/json']);
    }
    
    $response = curl_exec($ch);
    $httpCode = curl_getinfo($ch, CURLINFO_HTTP_CODE);
    $curlError = curl_error($ch);
    
    if ($curlError) {
        error_log("Python API call failed: " . $curlError);
        return ['error' => 'API connection failed: ' . $curlError];
    }
    
    $decoded = json_decode($response, true);
    if (json_last_error() !== JSON_ERROR_NONE) {
        error_log("Invalid JSON from Python API: " . $response);
        return ['error' => 'Invalid API response', 'raw' => $response];
    }
    
    $decoded['http_code'] = $httpCode;
    return $decoded;
}

/**
 * Generate TTS audio for a sentence using OpenAI TTS
 */
function generateTTS($sentence) {
    if (empty(TTS_API_KEY)) {
        return ['error' => 'TTS API key not configured'];
    }
    
    $ch = curl_init();
    curl_setopt($ch, CURLOPT_URL, TTS_API_URL);
    curl_setopt($ch, CURLOPT_RETURNTRANSFER, true);
    curl_setopt($ch, CURLOPT_POST, true);
    curl_setopt($ch, CURLOPT_HTTPHEADER, [
        'Authorization: Bearer ' . TTS_API_KEY,
        'Content-Type: application/json',
    ]);
    curl_setopt($ch, CURLOPT_POSTFIELDS, json_encode([
        'model' => 'tts-1',
        'input' => $sentence,
        'voice' => 'alloy',
        'response_format' => 'mp3',
    ]));
    
    $response = curl_exec($ch);
    $httpCode = curl_getinfo($ch, CURLINFO_HTTP_CODE);
    
    if ($httpCode !== 200) {
        return ['error' => 'TTS generation failed', 'http_code' => $httpCode];
    }
    
    // Save to file
    $filename = 'tts_' . md5($sentence) . '.mp3';
    $filepath = UPLOAD_DIR . $filename;
    file_put_contents($filepath, $response);
    
    return ['success' => true, 'filename' => $filename, 'url' => 'uploads/' . $filename];
}

/**
 * Grammar check using LanguageTool API
 */
function checkGrammar($text) {
    $ch = curl_init();
    curl_setopt($ch, CURLOPT_URL, LANGUAGETOOL_API_URL);
    curl_setopt($ch, CURLOPT_RETURNTRANSFER, true);
    curl_setopt($ch, CURLOPT_POST, true);
    curl_setopt($ch, CURLOPT_HTTPHEADER, [
        'Content-Type: application/x-www-form-urlencoded',
    ]);
    curl_setopt($ch, CURLOPT_POSTFIELDS, http_build_query([
        'text' => $text,
        'language' => 'en-US',
    ]));
    
    $response = curl_exec($ch);
    $httpCode = curl_getinfo($ch, CURLINFO_HTTP_CODE);
    
    if ($httpCode !== 200) {
        return ['error' => 'Grammar check failed', 'matches' => []];
    }
    
    $result = json_decode($response, true);
    return [
        'success' => true,
        'matches' => $result['matches'] ?? [],
    ];
}

/**
 * Save attempt to database
 */
function saveAttempt($sentenceId, $originalSentence, $recognizedText, $scores) {
    $pdo = getDBConnection();
    if (!$pdo) return false;
    
    try {
        $stmt = $pdo->prepare("
            INSERT INTO attempts 
            (sentence_id, original_text, recognized_text, pronunciation_score, 
             accuracy_score, grammar_score, fluency_score, overall_score, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, NOW())
        ");
        $stmt->execute([
            $sentenceId,
            $originalSentence,
            $recognizedText,
            $scores['pronunciation_score'] ?? 0,
            $scores['accuracy_score'] ?? 0,
            $scores['grammar_score'] ?? 0,
            $scores['fluency_score'] ?? 0,
            $scores['overall_score'] ?? 0,
        ]);
        return $pdo->lastInsertId();
    } catch (PDOException $e) {
        error_log("Failed to save attempt: " . $e->getMessage());
        return false;
    }
}

/**
 * Get user history
 */
function getAttemptHistory($limit = 10) {
    $pdo = getDBConnection();
    if (!$pdo) return [];
    
    try {
        $stmt = $pdo->query("
            SELECT * FROM attempts 
            ORDER BY created_at DESC 
            LIMIT " . (int)$limit
        );
        return $stmt->fetchAll();
    } catch (PDOException $e) {
        error_log("Failed to fetch history: " . $e->getMessage());
        return [];
    }
}