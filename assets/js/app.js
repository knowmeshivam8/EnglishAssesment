/**
 * English Speaking Assessment - Main Application
 * Handles sentence selection, TTS playback, recording, transcription, and evaluation
 */

class SpeakingAssessment {
    constructor() {
        this.state = {
            sentences: [],
            selectedSentence: null,
            isRecording: false,
            isPlaying: false,
            mediaRecorder: null,
            audioChunks: [],
            audioBlob: null,
            transcriptionResult: null,
            evaluationResult: null,
            speechSynth: null,
            audioContext: null,
            analyser: null,
            recordingStartTime: 0,
            recordingDuration: 0,
        };

        this.apiBase = 'api/';
        this.init();
    }

    init() {
        this.cacheDOM();
        this.bindEvents();
        this.loadSentences();
        this.initSpeechSynth();
    }

    cacheDOM() {
        // Navigation
        this.navTabs = document.querySelectorAll('.nav-tab');
        this.practiceView = document.getElementById('practice-view');
        this.historyView = document.getElementById('history-view');

        // Practice
        this.sentenceList = document.getElementById('sentenceList');
        this.practicePanel = document.getElementById('practicePanel');
        this.practicePlaceholder = document.querySelector('.practice-placeholder');
        this.practiceContent = document.getElementById('practiceContent');
        this.sentenceText = document.getElementById('sentenceText');

        // Audio controls
        this.btnPlay = document.getElementById('btnPlay');
        this.btnPause = document.getElementById('btnPause');
        this.btnReplay = document.getElementById('btnReplay');

        // Recording
        this.btnRecord = document.getElementById('btnRecord');
        this.btnStop = document.getElementById('btnStop');
        this.recordingStatus = document.getElementById('recordingStatus');

        // Progress
        this.progressBar = document.getElementById('progressBar');
        this.progressFill = document.getElementById('progressFill');
        this.progressText = document.getElementById('progressText');

        // Visualizer
        this.audioVisualizer = document.getElementById('audioVisualizer');
        this.visualizerCanvas = document.getElementById('visualizerCanvas');

        // Results
        this.resultsDashboard = document.getElementById('resultsDashboard');
        this.resultOriginal = document.getElementById('resultOriginal');
        this.resultRecognized = document.getElementById('resultRecognized');
        this.overallScoreValue = document.getElementById('overallScoreValue');
        this.scoreCircle = document.getElementById('scoreCircle');
        this.pronunciationBar = document.getElementById('pronunciationBar');
        this.pronunciationScore = document.getElementById('pronunciationScore');
        this.accuracyBar = document.getElementById('accuracyBar');
        this.accuracyScore = document.getElementById('accuracyScore');
        this.grammarBar = document.getElementById('grammarBar');
        this.grammarScore = document.getElementById('grammarScore');
        this.fluencyBar = document.getElementById('fluencyBar');
        this.fluencyScore = document.getElementById('fluencyScore');
        this.feedbackList = document.getElementById('feedbackList');
        this.suggestionsList = document.getElementById('suggestionsList');
        this.grammarCard = document.getElementById('grammarCard');
        this.grammarIssues = document.getElementById('grammarIssues');
        this.btnNewPractice = document.getElementById('btnNewPractice');

        // Error breakdown
        this.errorBreakdownCard = document.getElementById('errorBreakdownCard');
        this.substitutionCount = document.getElementById('substitutionCount');
        this.deletionCount = document.getElementById('deletionCount');
        this.insertionCount = document.getElementById('insertionCount');

        // Word analysis
        this.wordAnalysisCard = document.getElementById('wordAnalysisCard');
        this.wordAnalysisGrid = document.getElementById('wordAnalysisGrid');

        // History
        this.historyTableBody = document.getElementById('historyTableBody');
        this.noHistory = document.getElementById('noHistory');

        // Toast
        this.toastContainer = document.getElementById('toastContainer');
    }

    bindEvents() {
        // Navigation
        this.navTabs.forEach(tab => {
            tab.addEventListener('click', () => this.switchTab(tab.dataset.tab));
        });

        // Audio
        this.btnPlay.addEventListener('click', () => this.playTTS());
        this.btnPause.addEventListener('click', () => this.pauseTTS());
        this.btnReplay.addEventListener('click', () => this.replayTTS());

        // Recording
        this.btnRecord.addEventListener('click', () => this.startRecording());
        this.btnStop.addEventListener('click', () => this.stopRecording());

        // New Practice
        this.btnNewPractice.addEventListener('click', () => this.resetPractice());
    }

    // =========================================================================
    // Navigation
    // =========================================================================

    switchTab(tabName) {
        this.navTabs.forEach(t => t.classList.toggle('active', t.dataset.tab === tabName));
        this.practiceView.classList.toggle('active', tabName === 'practice');
        this.practiceView.classList.toggle('hidden', tabName !== 'practice');
        this.historyView.classList.toggle('active', tabName === 'history');
        this.historyView.classList.toggle('hidden', tabName !== 'history');

        if (tabName === 'history') {
            this.loadHistory();
        }
    }

    // =========================================================================
    // Sentences
    // =========================================================================

    async loadSentences() {
        try {
            const response = await fetch(this.apiBase + 'sentences.php');
            const data = await response.json();

            if (data.success && data.sentences) {
                this.state.sentences = data.sentences;
                this.renderSentenceList();
            } else {
                this.showToast('Failed to load sentences', 'error');
            }
        } catch (err) {
            console.error('Error loading sentences:', err);
            this.showToast('Network error loading sentences', 'error');
        }
    }

    renderSentenceList() {
        this.sentenceList.innerHTML = this.state.sentences.map(s => `
            <div class="sentence-item ${this.state.selectedSentence?.id === s.id ? 'selected' : ''}"
                 data-id="${s.id}"
                 data-sentence="${this.escapeHTML(s.sentence)}">
                ${this.escapeHTML(s.sentence)}
                <span class="badge badge-${s.difficulty}">${s.difficulty}</span>
            </div>
        `).join('');

        this.sentenceList.querySelectorAll('.sentence-item').forEach(item => {
            item.addEventListener('click', () => {
                const id = parseInt(item.dataset.id);
                const sentence = item.dataset.sentence;
                this.selectSentence(id, sentence);
            });
        });
    }

    selectSentence(id, sentence) {
        this.state.selectedSentence = { id, sentence };
        this.sentenceText.textContent = sentence;
        this.practicePlaceholder.classList.add('hidden');
        this.practiceContent.classList.remove('hidden');
        this.resultsDashboard.classList.add('hidden');

        // Stop any playing audio
        this.stopTTS();

        this.renderSentenceList();
        this.showToast(`Selected: "${sentence.substring(0, 40)}..."`, 'info');
    }

    // =========================================================================
    // Text-to-Speech (Web Speech API)
    // =========================================================================

    initSpeechSynth() {
        this.state.speechSynth = window.speechSynthesis;
    }

    playTTS() {
        if (!this.state.selectedSentence) {
            this.showToast('Please select a sentence first', 'warning');
            return;
        }

        this.stopTTS();

        const utterance = new SpeechSynthesisUtterance(this.state.selectedSentence.sentence);
        utterance.lang = 'en-US';
        utterance.rate = 0.9;
        utterance.pitch = 1.0;
        utterance.voice = this.getEnglishVoice();

        utterance.onstart = () => {
            this.state.isPlaying = true;
            this.btnPlay.classList.add('hidden');
            this.btnPause.classList.remove('hidden');
        };

        utterance.onend = () => {
            this.state.isPlaying = false;
            this.btnPlay.classList.remove('hidden');
            this.btnPause.classList.add('hidden');
        };

        utterance.onerror = (e) => {
            console.error('Speech error:', e);
            this.state.isPlaying = false;
            this.btnPlay.classList.remove('hidden');
            this.btnPause.classList.add('hidden');
        };

        this.state.speechSynth.speak(utterance);
        this.showToast('Playing audio...', 'info');
    }

    pauseTTS() {
        if (this.state.speechSynth.speaking && !this.state.speechSynth.paused) {
            this.state.speechSynth.pause();
            this.state.isPlaying = false;
            this.btnPlay.classList.remove('hidden');
            this.btnPause.classList.add('hidden');
        }
    }

    stopTTS() {
        this.state.speechSynth.cancel();
        this.state.isPlaying = false;
        this.btnPlay.classList.remove('hidden');
        this.btnPause.classList.add('hidden');
    }

    replayTTS() {
        this.playTTS();
    }

    getEnglishVoice() {
        const voices = this.state.speechSynth.getVoices();
        // Prefer high-quality English voices
        const preferred = voices.find(v =>
            v.lang.startsWith('en') && v.name.includes('Google') ||
            v.lang.startsWith('en') && v.name.includes('Samantha') ||
            v.lang.startsWith('en') && v.name.includes('Daniel') ||
            v.lang.startsWith('en') && v.name.includes('Microsoft')
        );
        return preferred || voices.find(v => v.lang.startsWith('en')) || voices[0];
    }

    // =========================================================================
    // Recording
    // =========================================================================

    async startRecording() {
        if (!this.state.selectedSentence) {
            this.showToast('Please select a sentence first', 'warning');
            return;
        }

        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
            this.showToast('Microphone access not supported in this browser', 'error');
            return;
        }

        try {
            const stream = await navigator.mediaDevices.getUserMedia({
                audio: {
                    echoCancellation: true,
                    noiseSuppression: true,
                    autoGainControl: true,
                }
            });

            // Setup audio context for visualization
            this.setupVisualizer(stream);

            // Determine best supported format
            const mimeType = this.getSupportedMimeType();

            this.state.mediaRecorder = new MediaRecorder(stream, { mimeType });
            this.state.audioChunks = [];
            this.state.recordingStartTime = Date.now();

            this.state.mediaRecorder.ondataavailable = (event) => {
                if (event.data.size > 0) {
                    this.state.audioChunks.push(event.data);
                }
            };

            this.state.mediaRecorder.onstop = async () => {
                stream.getTracks().forEach(track => track.stop());
                const mimeType = this.state.mediaRecorder.mimeType;
                this.state.audioBlob = new Blob(this.state.audioChunks, { type: mimeType });
                this.state.recordingDuration = (Date.now() - this.state.recordingStartTime) / 1000;

                // Stop visualizer
                this.stopVisualizer();

                await this.processRecording();
            };

            this.state.mediaRecorder.start(100); // Collect data every 100ms
            this.state.isRecording = true;

            this.btnRecord.classList.add('hidden');
            this.btnStop.classList.remove('hidden');
            this.recordingStatus.classList.remove('hidden');
            this.btnRecord.classList.add('recording');
            this.audioVisualizer.classList.remove('hidden');

            this.showToast('Recording started...', 'info');

        } catch (err) {
            console.error('Recording error:', err);
            if (err.name === 'NotAllowedError') {
                this.showToast('Microphone access denied. Please allow microphone access.', 'error');
            } else {
                this.showToast('Failed to start recording: ' + err.message, 'error');
            }
        }
    }

    stopRecording() {
        if (this.state.mediaRecorder && this.state.isRecording) {
            this.state.mediaRecorder.stop();
            this.state.isRecording = false;

            this.btnRecord.classList.remove('hidden');
            this.btnStop.classList.add('hidden');
            this.recordingStatus.classList.add('hidden');
            this.btnRecord.classList.remove('recording');
        }
    }

    getSupportedMimeType() {
        const types = [
            'audio/webm',
            'audio/webm;codecs=opus',
            'audio/ogg;codecs=opus',
            'audio/mp4',
            'audio/wav',
        ];
        for (const type of types) {
            if (MediaRecorder.isTypeSupported(type)) {
                return type;
            }
        }
        return 'audio/webm';
    }

    // =========================================================================
    // Audio Visualizer
    // =========================================================================

    setupVisualizer(stream) {
        try {
            this.state.audioContext = new (window.AudioContext || window.webkitAudioContext)();
            this.state.analyser = this.state.audioContext.createAnalyser();
            this.state.analyser.fftSize = 256;
            const source = this.state.audioContext.createMediaStreamSource(stream);
            source.connect(this.state.analyser);

            this.animateVisualizer();
        } catch (err) {
            console.warn('Visualizer setup failed:', err);
        }
    }

    animateVisualizer() {
        if (!this.state.analyser || !this.state.isRecording) return;

        const canvas = this.visualizerCanvas;
        const ctx = canvas.getContext('2d');
        const bufferLength = this.state.analyser.frequencyBinCount;
        const dataArray = new Uint8Array(bufferLength);

        const draw = () => {
            if (!this.state.isRecording) return;

            requestAnimationFrame(draw);
            this.state.analyser.getByteFrequencyData(dataArray);

            // Resize canvas if needed
            const rect = canvas.parentElement.getBoundingClientRect();
            canvas.width = rect.width * devicePixelRatio;
            canvas.height = 60 * devicePixelRatio;
            canvas.style.width = rect.width + 'px';
            canvas.style.height = '60px';

            ctx.clearRect(0, 0, canvas.width, canvas.height);
            ctx.scale(devicePixelRatio, devicePixelRatio);

            const barWidth = (rect.width / bufferLength) * 2.5;
            let x = 0;

            for (let i = 0; i < bufferLength; i++) {
                const barHeight = (dataArray[i] / 255) * 50;
                const gradient = ctx.createLinearGradient(0, 60, 0, 60 - barHeight);
                gradient.addColorStop(0, '#4f46e5');
                gradient.addColorStop(1, '#10b981');

                ctx.fillStyle = gradient;
                ctx.fillRect(x, 60 - barHeight, barWidth - 1, barHeight);
                x += barWidth;
            }
        };

        draw();
    }

    stopVisualizer() {
        if (this.state.audioContext) {
            this.state.audioContext.close().catch(() => { });
            this.state.audioContext = null;
            this.state.analyser = null;
        }
        this.audioVisualizer.classList.add('hidden');
    }

    // =========================================================================
    // Processing Pipeline
    // =========================================================================

    async processRecording() {
        if (!this.state.audioBlob) {
            this.showToast('No recording available', 'error');
            return;
        }

        this.showProgress(true, 'Transcribing speech...', 25);

        try {
            // Step 1: Transcribe via Python FastWhisper API
            const transcription = await this.transcribeAudio(this.state.audioBlob);

            if (!transcription.success) {
                this.showProgress(false);
                this.showToast('Transcription failed: ' + (transcription.error || 'Unknown error'), 'error');
                return;
            }

            this.state.transcriptionResult = transcription;
            this.showProgress(true, 'Evaluating speech...', 65);

            // Handle empty transcription
            if (!transcription.text || transcription.text.trim() === '') {
                transcription.text = '';
            }

            // Step 2: Evaluate via Python evaluation API
            const evaluation = await this.evaluateSpeech(
                this.state.selectedSentence.sentence,
                transcription.text,
                transcription.segments || [],
                transcription.words || [],
                this.state.recordingDuration
            );

            if (!evaluation.success) {
                this.showProgress(false);
                this.showToast('Evaluation failed: ' + (evaluation.error || 'Unknown error'), 'error');
                return;
            }

            this.state.evaluationResult = evaluation;
            this.showProgress(true, 'Generating results...', 90);

            // Brief delay for smooth UX
            await new Promise(r => setTimeout(r, 500));
            this.showProgress(true, 'Done!', 100);
            await new Promise(r => setTimeout(r, 300));
            this.showProgress(false);

            // Step 3: Display results
            this.displayResults(evaluation);

        } catch (err) {
            console.error('Processing error:', err);
            this.showProgress(false);
            this.showToast('Processing failed: ' + err.message, 'error');
        }
    }

    async transcribeAudio(blob) {
        const formData = new FormData();
        const ext = blob.type.includes('webm') ? 'webm' :
            blob.type.includes('ogg') ? 'ogg' :
                blob.type.includes('wav') ? 'wav' : 'webm';
        formData.append('audio', blob, `recording.${ext}`);

        const response = await fetch(this.apiBase + 'transcribe.php', {
            method: 'POST',
            body: formData,
        });

        if (!response.ok) {
            const errorData = await response.json().catch(() => ({}));
            throw new Error(errorData.error || `HTTP ${response.status}`);
        }

        return response.json();
    }

    async evaluateSpeech(originalSentence, transcribedText, segments, words, audioDuration) {
        const payload = {
            original_sentence: originalSentence,
            transcribed_text: transcribedText,
            sentence_id: this.state.selectedSentence?.id,
            segments: segments,
            words: words,
            audio_duration: audioDuration,
        };

        const response = await fetch(this.apiBase + 'evaluate.php', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload),
        });

        if (!response.ok) {
            const errorData = await response.json().catch(() => ({}));
            throw new Error(errorData.error || `HTTP ${response.status}`);
        }

        return response.json();
    }

    // =========================================================================
    // Results Display
    // =========================================================================

    displayResults(evaluation) {
        const scores = evaluation.scores || {};

        // Original vs Recognized
        this.resultOriginal.textContent = evaluation.original_sentence;
        this.resultRecognized.textContent = evaluation.recognized_text || '(no speech detected)';

        // Overall score
        const overall = scores.overall_score || 0;
        this.overallScoreValue.textContent = Math.round(overall);
        this.setScoreColor(this.overallScoreValue, overall);

        // Animate score circle
        const circumference = 2 * Math.PI * 52; // r=52
        const offset = circumference - (overall / 100) * circumference;
        setTimeout(() => {
            this.scoreCircle.style.strokeDashoffset = offset;
            this.scoreCircle.style.stroke = this.getScoreColor(overall);
        }, 100);

        // Score bars
        this.setScoreBar('pronunciation', scores.pronunciation_score || 0);
        this.setScoreBar('accuracy', scores.accuracy_score || 0);
        this.setScoreBar('grammar', scores.grammar_score || 0);
        this.setScoreBar('fluency', scores.fluency_score || 0);

        // Feedback
        this.feedbackList.innerHTML = (evaluation.feedback || []).map(f =>
            `<li>${this.escapeHTML(f)}</li>`
        ).join('');

        // Suggestions
        this.suggestionsList.innerHTML = (evaluation.suggestions || []).map(s =>
            `<li>${this.escapeHTML(s)}</li>`
        ).join('');

        // Grammar issues
        const issues = evaluation.grammar_issues || [];
        if (issues.length > 0) {
            this.grammarCard.classList.remove('hidden');
            this.grammarIssues.innerHTML = issues.map(issue => `
                <div class="grammar-issue-item">
                    <p>${this.escapeHTML(issue.message)}</p>
                    ${issue.replacements && issue.replacements.length > 0 ?
                    `<span class="replacements">Suggestion: ${issue.replacements.slice(0, 3).join(', ')}</span>` : ''}
                </div>
            `).join('');
        } else {
            this.grammarCard.classList.add('hidden');
        }

        // Error breakdown
        const breakdown = evaluation.error_breakdown || {};
        if (breakdown.total_errors > 0 || breakdown.substitutions > 0 ||
            breakdown.deletions > 0 || breakdown.insertions > 0) {
            this.errorBreakdownCard.classList.remove('hidden');
            this.substitutionCount.textContent = breakdown.substitutions || 0;
            this.deletionCount.textContent = breakdown.deletions || 0;
            this.insertionCount.textContent = breakdown.insertions || 0;
        } else {
            this.errorBreakdownCard.classList.add('hidden');
        }

        // Word-by-word analysis
        const wordAnalysis = evaluation.word_analysis || [];
        if (wordAnalysis.length > 0) {
            this.wordAnalysisCard.classList.remove('hidden');
            this.wordAnalysisGrid.innerHTML = wordAnalysis.map(w => {
                const catClass = `wa-${w.category}`;
                const icon = {
                    'correct': '✓',
                    'substituted': '~',
                    'deleted': '✗',
                    'inserted': '+',
                    'partial': '≈',
                }[w.category] || '?';
                const tooltip = {
                    'correct': 'Correctly spoken',
                    'substituted': 'Different word spoken',
                    'deleted': 'Word was missed',
                    'inserted': 'Extra word added',
                    'partial': 'Partially correct',
                }[w.category] || w.category;

                return `
                    <div class="wa-item ${catClass}" title="${tooltip}">
                        <span class="wa-icon">${icon}</span>
                        <div class="wa-words">
                            <span class="wa-ref">${this.escapeHTML(w.reference_word || '—')}</span>
                            <span class="wa-arrow">→</span>
                            <span class="wa-hyp ${w.category === 'deleted' ? 'wa-missing' : ''}">${this.escapeHTML(w.recognized_word || '(missed)')}</span>
                        </div>
                        ${w.confidence > 0 ? `<span class="wa-confidence">${Math.round(w.confidence * 100)}%</span>` : ''}
                    </div>
                `;
            }).join('');
        } else {
            this.wordAnalysisCard.classList.add('hidden');
        }

        // Show the dashboard
        this.resultsDashboard.classList.remove('hidden');
        this.resultsDashboard.scrollIntoView({ behavior: 'smooth', block: 'start' });

        this.showToast(`Assessment complete! Overall: ${Math.round(overall)}/100`, 'success');
    }

    setScoreBar(type, score) {
        const barMap = {
            pronunciation: [this.pronunciationBar, this.pronunciationScore],
            accuracy: [this.accuracyBar, this.accuracyScore],
            grammar: [this.grammarBar, this.grammarScore],
            fluency: [this.fluencyBar, this.fluencyScore],
        };
        const [barEl, scoreEl] = barMap[type];
        if (!barEl || !scoreEl) return;

        setTimeout(() => {
            barEl.style.width = score + '%';
        }, 200);
        scoreEl.textContent = Math.round(score);
        this.setScoreColor(scoreEl, score);
    }

    getScoreColor(score) {
        if (score >= 80) return 'var(--success)';
        if (score >= 60) return 'var(--warning)';
        return 'var(--danger)';
    }

    setScoreColor(element, score) {
        element.classList.remove('score-green', 'score-yellow', 'score-red');
        if (score >= 80) element.classList.add('score-green');
        else if (score >= 60) element.classList.add('score-yellow');
        else element.classList.add('score-red');
    }

    // =========================================================================
    // Progress
    // =========================================================================

    showProgress(show, text = '', percent = 0) {
        if (show) {
            this.progressBar.classList.remove('hidden');
            this.progressText.textContent = text;
            this.progressFill.style.width = percent + '%';
        } else {
            this.progressBar.classList.add('hidden');
            this.progressFill.style.width = '0%';
            this.progressText.textContent = '';
        }
    }

    // =========================================================================
    // History
    // =========================================================================

    async loadHistory() {
        try {
            const response = await fetch(this.apiBase + 'history.php');
            const data = await response.json();

            this.historyTableBody.innerHTML = '';

            if (data.success && data.attempts && data.attempts.length > 0) {
                this.noHistory.classList.add('hidden');
                data.attempts.forEach(attempt => {
                    const row = document.createElement('tr');
                    row.innerHTML = `
                        <td>${this.formatDate(attempt.created_at)}</td>
                        <td title="${this.escapeHTML(attempt.original_text)}">${this.truncate(attempt.original_text, 40)}</td>
                        <td title="${this.escapeHTML(attempt.recognized_text)}">${this.truncate(attempt.recognized_text, 40)}</td>
                        <td>${this.scoreTag(attempt.pronunciation_score)}</td>
                        <td>${this.scoreTag(attempt.accuracy_score)}</td>
                        <td>${this.scoreTag(attempt.grammar_score)}</td>
                        <td>${this.scoreTag(attempt.fluency_score)}</td>
                        <td>${this.scoreTag(attempt.overall_score)}</td>
                    `;
                    this.historyTableBody.appendChild(row);
                });
            } else {
                this.noHistory.classList.remove('hidden');
            }
        } catch (err) {
            console.error('Error loading history:', err);
            this.noHistory.classList.remove('hidden');
        }
    }

    scoreTag(score) {
        score = parseFloat(score) || 0;
        const cls = score >= 80 ? 'high' : score >= 60 ? 'medium' : 'low';
        return `<span class="score-tag ${cls}">${Math.round(score)}</span>`;
    }

    // =========================================================================
    // Reset
    // =========================================================================

    resetPractice() {
        this.resultsDashboard.classList.add('hidden');
        this.stopTTS();
        this.state.transcriptionResult = null;
        this.state.evaluationResult = null;
        this.state.audioBlob = null;

        this.resultsDashboard.scrollIntoView({ behavior: 'smooth', block: 'start' });
        this.showToast('Ready for a new sentence!', 'info');
    }

    // =========================================================================
    // Utilities
    // =========================================================================

    showToast(message, type = 'info') {
        const toast = document.createElement('div');
        toast.className = `toast toast-${type}`;
        toast.textContent = message;
        this.toastContainer.appendChild(toast);

        setTimeout(() => {
            toast.style.opacity = '0';
            toast.style.transition = 'opacity 300ms ease';
            setTimeout(() => toast.remove(), 300);
        }, 3500);
    }

    escapeHTML(str) {
        const div = document.createElement('div');
        div.textContent = str;
        return div.innerHTML;
    }

    truncate(str, len) {
        if (!str) return '';
        return str.length > len ? str.substring(0, len) + '...' : str;
    }

    formatDate(dateStr) {
        if (!dateStr) return '';
        const d = new Date(dateStr);
        return d.toLocaleDateString('en-IN', {
            day: 'numeric',
            month: 'short',
            hour: '2-digit',
            minute: '2-digit',
        });
    }
}

// Initialize on DOM ready
document.addEventListener('DOMContentLoaded', () => {
    // Preload speech synthesis voices
    if (window.speechSynthesis) {
        window.speechSynthesis.getVoices();
    }
    // Start the application
    window.app = new SpeakingAssessment();
});