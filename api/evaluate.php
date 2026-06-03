<?php
/**
 * Evaluate API Endpoint
 * Sends original + transcribed text to Python evaluation engine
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

$originalSentence = trim($input['original_sentence'] ?? '');
$transcribedText = trim($input['transcribed_text'] ?? '');
$sentenceId = $input['sentence_id'] ?? null;
$segments = $input['segments'] ?? [];
$words = $input['words'] ?? [];
$audioDuration = floatval($input['audio_duration'] ?? 0);

if (empty($originalSentence)) {
    http_response_code(400);
    echo json_encode(['error' => 'Original sentence is required']);
    exit;
}

if (empty($transcribedText)) {
    // No speech detected - return zero scores
    $result = [
        'success' => true,
        'original_sentence' => $originalSentence,
        'recognized_text' => '(no speech detected)',
        'scores' => [
            'pronunciation_score' => 0,
            'accuracy_score' => 0,
            'grammar_score' => 0,
            'fluency_score' => 0,
            'overall_score' => 0,
        ],
        'feedback' => ['No speech was detected. Please try recording again.'],
        'suggestions' => ['Ensure your microphone is working and speak clearly.'],
        'grammar_issues' => [],
        'wer' => 1.0,
    ];
} else {
    // Send to Python evaluation API
    $payload = [
        'original_sentence' => $originalSentence,
        'transcribed_text' => $transcribedText,
        'segments' => $segments,
        'words' => $words,
        'audio_duration' => $audioDuration,
    ];

    $result = callPythonAPI('/evaluate', $payload);

    if (isset($result['error'])) {
        // Fallback: calculate locally if Python API is unavailable
        $result = evaluateLocally($originalSentence, $transcribedText);
    }
}

// Save attempt to database
if ($sentenceId) {
    saveAttempt(
        $sentenceId,
        $originalSentence,
        $transcribedText ?: '(no speech detected)',
        $result['scores'] ?? []
    );
}

echo json_encode($result);

/**
 * Local fallback evaluation when Python API is unavailable
 */
function evaluateLocally($original, $recognized) {
    // Simple word-by-word comparison
    $origWords = explode(' ', strtolower(trim($original)));
    $recWords = explode(' ', strtolower(trim($recognized)));
    
    $totalWords = count($origWords);
    $matchedWords = 0;
    
    foreach ($origWords as $i => $word) {
        if (isset($recWords[$i]) && $recWords[$i] === $word) {
            $matchedWords++;
        }
    }
    
    $pronunciation = $totalWords > 0 ? round(($matchedWords / $totalWords) * 100, 2) : 0;
    $accuracy = $pronunciation;
    $grammar = 75.0; // neutral fallback
    $fluency = 60.0; // neutral fallback
    $overall = round(
        $pronunciation * 0.4 + $accuracy * 0.3 + $grammar * 0.15 + $fluency * 0.15,
        2
    );
    
    return [
        'success' => true,
        'original_sentence' => $original,
        'recognized_text' => $recognized,
        'scores' => [
            'pronunciation_score' => $pronunciation,
            'accuracy_score' => $accuracy,
            'grammar_score' => $grammar,
            'fluency_score' => $fluency,
            'overall_score' => $overall,
        ],
        'feedback' => [
            "Pronunciation: {$pronunciation}/100",
            "Accuracy: {$accuracy}/100",
            "Grammar: {$grammar}/100 (estimated - Python service unavailable)",
            "Fluency: {$fluency}/100 (estimated - Python service unavailable)",
        ],
        'suggestions' => [
            'Note: Running in fallback mode. Start the Python service for full evaluation.',
            'Practice speaking clearly and matching the original sentence.',
        ],
        'grammar_issues' => [],
        'wer' => $totalWords > 0 ? round(1 - ($matchedWords / $totalWords), 4) : 1.0,
    ];
}