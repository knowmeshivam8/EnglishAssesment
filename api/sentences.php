<?php
/**
 * Sentences API Endpoint
 * Returns the list of predefined sentences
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

// Predefined sentences
$sentences = [
    ['id' => 1, 'sentence' => 'The weather is beautiful today.', 'difficulty' => 'easy'],
    ['id' => 2, 'sentence' => 'I enjoy learning new technologies.', 'difficulty' => 'easy'],
    ['id' => 3, 'sentence' => 'Artificial intelligence is changing the world.', 'difficulty' => 'medium'],
    ['id' => 4, 'sentence' => 'Practice makes perfect.', 'difficulty' => 'easy'],
    ['id' => 5, 'sentence' => 'I would like to improve my English speaking skills.', 'difficulty' => 'medium'],
    ['id' => 6, 'sentence' => 'Reading books helps expand knowledge.', 'difficulty' => 'easy'],
    ['id' => 7, 'sentence' => 'Success comes from consistent effort.', 'difficulty' => 'medium'],
    ['id' => 8, 'sentence' => 'Communication is an important life skill.', 'difficulty' => 'medium'],
    ['id' => 9, 'sentence' => 'Technology makes our lives easier.', 'difficulty' => 'easy'],
    ['id' => 10, 'sentence' => 'Learning never stops.', 'difficulty' => 'easy'],
];

echo json_encode(['success' => true, 'sentences' => $sentences]);