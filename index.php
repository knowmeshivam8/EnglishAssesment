<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>English Speaking Assessment</title>
    <link rel="stylesheet" href="assets/css/style.css">
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
</head>
<body>
    <div class="app-container">
        <!-- Header -->
        <header class="app-header">
            <div class="logo">
                <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z"/>
                    <path d="M19 10v2a7 7 0 0 1-14 0v-2"/>
                    <line x1="12" y1="19" x2="12" y2="23"/>
                    <line x1="8" y1="23" x2="16" y2="23"/>
                </svg>
                <h1>English Speaking Assessment</h1>
            </div>
            <nav class="nav-tabs">
                <button class="nav-tab active" data-tab="practice">Practice</button>
                <button class="nav-tab" data-tab="history">History</button>
            </nav>
        </header>

        <!-- Main Content -->
        <main class="app-main">
            <!-- Practice View -->
            <section id="practice-view" class="view active">
                <div class="practice-layout">
                    <!-- Left Panel: Sentence Selection -->
                    <div class="panel sentence-panel">
                        <h2>Select a Sentence</h2>
                        <div class="sentence-list" id="sentenceList">
                            <!-- Populated by JavaScript -->
                        </div>
                    </div>

                    <!-- Right Panel: Practice Area -->
                    <div class="panel practice-panel" id="practicePanel">
                        <div class="practice-placeholder">
                            <svg width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" opacity="0.3">
                                <path d="M15 15l-2 5L9 9l11 4-5 2zm0 0l5 5M7.188 2.239l.777 2.897M5.136 7.965l-2.898-.777M13.95 4.05l-2.122 2.122m-5.657 5.656l-2.12 2.122"/>
                            </svg>
                            <p>Select a sentence from the list to begin practicing</p>
                        </div>
                        <div class="practice-content hidden" id="practiceContent">
                            <!-- Selected Sentence -->
                            <div class="selected-sentence" id="selectedSentence">
                                <span class="label">Sentence:</span>
                                <p class="sentence-text" id="sentenceText"></p>
                            </div>

                            <!-- Audio Controls -->
                            <div class="audio-controls">
                                <button class="btn btn-play" id="btnPlay" title="Play TTS">
                                    <svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor">
                                        <polygon points="5 3 19 12 5 21 5 3"/>
                                    </svg>
                                    Play Audio
                                </button>
                                <button class="btn btn-pause hidden" id="btnPause" title="Pause">
                                    <svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor">
                                        <rect x="6" y="4" width="4" height="16"/>
                                        <rect x="14" y="4" width="4" height="16"/>
                                    </svg>
                                    Pause
                                </button>
                                <button class="btn btn-replay" id="btnReplay" title="Replay">
                                    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                                        <polyline points="1 4 1 10 7 10"/>
                                        <path d="M3.51 15a9 9 0 1 0 2.13-9.36L1 10"/>
                                    </svg>
                                    Replay
                                </button>
                            </div>

                            <!-- Recording Controls -->
                            <div class="recording-section">
                                <button class="btn btn-record" id="btnRecord">
                                    <span class="record-icon"></span>
                                    Start Recording
                                </button>
                                <button class="btn btn-stop hidden" id="btnStop">
                                    <svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor">
                                        <rect x="6" y="6" width="12" height="12" rx="1"/>
                                    </svg>
                                    Stop Recording
                                </button>
                                <div class="recording-status hidden" id="recordingStatus">
                                    <span class="pulse"></span>
                                    Recording...
                                </div>
                            </div>

                            <!-- Progress Indicator -->
                            <div class="progress-bar hidden" id="progressBar">
                                <div class="progress-fill" id="progressFill"></div>
                                <span class="progress-text" id="progressText">Processing...</span>
                            </div>

                            <!-- Audio Visualization -->
                            <div class="audio-visualizer hidden" id="audioVisualizer">
                                <canvas id="visualizerCanvas"></canvas>
                            </div>
                        </div>
                    </div>
                </div>

                <!-- Results Dashboard (shown after evaluation) -->
                <div class="results-dashboard hidden" id="resultsDashboard">
                    <h2>Assessment Results</h2>
                    <div class="results-grid">
                        <!-- Original vs Recognized -->
                        <div class="result-card comparison-card">
                            <div class="comparison-row">
                                <div class="comparison-col">
                                    <h4>Original Sentence</h4>
                                    <p class="original-text" id="resultOriginal"></p>
                                </div>
                                <div class="comparison-col">
                                    <h4>Recognized Speech</h4>
                                    <p class="recognized-text" id="resultRecognized"></p>
                                </div>
                            </div>
                        </div>

                        <!-- Overall Score -->
                        <div class="result-card overall-card">
                            <h4>Overall Score</h4>
                            <div class="score-circle" id="overallScoreCircle">
                                <svg viewBox="0 0 120 120">
                                    <circle class="bg-circle" cx="60" cy="60" r="52"/>
                                    <circle class="fg-circle" cx="60" cy="60" r="52" id="scoreCircle"/>
                                </svg>
                                <span class="score-value" id="overallScoreValue">0</span>
                            </div>
                        </div>

                        <!-- Score Breakdown -->
                        <div class="result-card scores-card">
                            <h4>Score Breakdown</h4>
                            <div class="score-bars">
                                <div class="score-bar-row">
                                    <span class="score-label">Pronunciation</span>
                                    <div class="score-bar-track">
                                        <div class="score-bar-fill pronunciation-fill" id="pronunciationBar"></div>
                                    </div>
                                    <span class="score-number" id="pronunciationScore">0</span>
                                </div>
                                <div class="score-bar-row">
                                    <span class="score-label">Accuracy</span>
                                    <div class="score-bar-track">
                                        <div class="score-bar-fill accuracy-fill" id="accuracyBar"></div>
                                    </div>
                                    <span class="score-number" id="accuracyScore">0</span>
                                </div>
                                <div class="score-bar-row">
                                    <span class="score-label">Grammar</span>
                                    <div class="score-bar-track">
                                        <div class="score-bar-fill grammar-fill" id="grammarBar"></div>
                                    </div>
                                    <span class="score-number" id="grammarScore">0</span>
                                </div>
                                <div class="score-bar-row">
                                    <span class="score-label">Fluency</span>
                                    <div class="score-bar-track">
                                        <div class="score-bar-fill fluency-fill" id="fluencyBar"></div>
                                    </div>
                                    <span class="score-number" id="fluencyScore">0</span>
                                </div>
                            </div>
                        </div>

                        <!-- Feedback -->
                        <div class="result-card feedback-card">
                            <h4>Feedback</h4>
                            <ul class="feedback-list" id="feedbackList"></ul>
                        </div>

                        <!-- Suggestions -->
                        <div class="result-card suggestions-card">
                            <h4>Improvement Suggestions</h4>
                            <ul class="suggestions-list" id="suggestionsList"></ul>
                        </div>

                        <!-- Grammar Issues -->
                        <div class="result-card grammar-card hidden" id="grammarCard">
                            <h4>Grammar Issues Detected</h4>
                            <div class="grammar-issues" id="grammarIssues"></div>
                        </div>

                        <!-- Error Breakdown -->
                        <div class="result-card error-breakdown-card hidden" id="errorBreakdownCard">
                            <h4>Error Breakdown</h4>
                            <div class="error-summary">
                                <div class="error-stat substitutions">
                                    <span class="error-count" id="substitutionCount">0</span>
                                    <span class="error-label">Substituted</span>
                                </div>
                                <div class="error-stat deletions">
                                    <span class="error-count" id="deletionCount">0</span>
                                    <span class="error-label">Missed</span>
                                </div>
                                <div class="error-stat insertions">
                                    <span class="error-count" id="insertionCount">0</span>
                                    <span class="error-label">Extra</span>
                                </div>
                            </div>
                        </div>

                        <!-- Word-by-Word Analysis -->
                        <div class="result-card word-analysis-card hidden" id="wordAnalysisCard">
                            <h4>Word-by-Word Analysis</h4>
                            <div class="word-analysis-grid" id="wordAnalysisGrid">
                                <!-- Populated by JS -->
                            </div>
                        </div>
                    </div>

                    <div class="results-actions">
                        <button class="btn btn-primary" id="btnNewPractice">Try Another Sentence</button>
                    </div>
                </div>
            </section>

            <!-- History View -->
            <section id="history-view" class="view hidden">
                <h2>Practice History</h2>
                <div class="history-table-container">
                    <table class="history-table">
                        <thead>
                            <tr>
                                <th>Date</th>
                                <th>Sentence</th>
                                <th>Recognized As</th>
                                <th>Pronunciation</th>
                                <th>Accuracy</th>
                                <th>Grammar</th>
                                <th>Fluency</th>
                                <th>Overall</th>
                            </tr>
                        </thead>
                        <tbody id="historyTableBody">
                            <!-- Populated by JavaScript -->
                        </tbody>
                    </table>
                    <div class="no-history hidden" id="noHistory">
                        <p>No practice attempts yet. Start practicing!</p>
                    </div>
                </div>
            </section>
        </main>

        <!-- Toast Notifications -->
        <div class="toast-container" id="toastContainer"></div>
    </div>

    <script src="assets/js/app.js"></script>
</body>
</html>