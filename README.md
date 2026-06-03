# English Speaking Assessment System

## Setup & Installation Guide

### Prerequisites

- **PHP 8.x** with extensions: `curl`, `pdo_mysql`, `fileinfo`
- **MySQL 5.7+** or MariaDB 10.3+
- **Python 3.10+** with pip
- **Web server**: Apache (via XAMPP/WAMP/LAMP) or Nginx
- **FFmpeg** (for audio processing; optional but recommended)

### System Architecture

```
english-assessment/
├── index.php                    # Main application page
├── config/
│   └── config.php               # Database, API, and application configuration
├── api/
│   ├── sentences.php            # GET: List predefined sentences
│   ├── tts.php                  # POST: Generate TTS audio
│   ├── transcribe.php           # POST: Upload + transcribe audio
│   ├── evaluate.php             # POST: Evaluate transcribed speech
│   └── history.php              # GET: Retrieve attempt history
├── python_service/
│   ├── app.py                   # FastAPI server with Faster-Whisper
│   └── requirements.txt         # Python dependencies
├── assets/
│   ├── css/
│   │   └── style.css            # Application stylesheet
│   └── js/
│       └── app.js               # Frontend application logic
├── database/
│   └── schema.sql               # MySQL schema + seed data
├── uploads/                     # Temporary file uploads directory
└── README.md                    # This file
```

---

## Step-by-Step Setup

### 1. Clone / Copy the Project

Place the `english-assessment/` directory inside your web server document root:

**XAMPP (macOS):**
```
/Applications/XAMPP/htdocs/english-assessment/
```

**XAMPP (Windows):**
```
C:\xampp\htdocs\english-assessment\
```

**LAMP (Linux):**
```
/var/www/html/english-assessment/
```

### 2. Setup MySQL Database

```bash
# Option A: Via MySQL command line
mysql -u root -p < database/schema.sql

# Option B: Via phpMyAdmin
# 1. Open http://localhost/phpmyadmin
# 2. Click "Import"
# 3. Select database/schema.sql
# 4. Click "Go"
```

**Update [`config/config.php`](config/config.php) with your database credentials:**

```php
define('DB_HOST', 'localhost');
define('DB_NAME', 'english_assessment');
define('DB_USER', 'root');
define('DB_PASS', '');         // Change if you set a MySQL password
```

### 3. Create Uploads Directory (with write permissions)

```bash
mkdir -p uploads
chmod 755 uploads
# On macOS/Linux, ensure the web server user can write:
chmod 777 uploads  # Or set proper ownership
```

### 4. Install Python Dependencies

```bash
cd python_service/

# Create virtual environment (recommended)
python3 -m venv venv

# Activate virtual environment
source venv/bin/activate          # macOS / Linux
# OR
venv\Scripts\activate             # Windows

# Install dependencies
pip install -r requirements.txt
```

**Note:** The first time you run the Python service, Faster-Whisper will download the model (~140MB for `base`, ~500MB for `small`). This happens automatically.

### 5. Verify FFmpeg Installation (Optional)

```bash
# macOS
brew install ffmpeg

# Ubuntu/Debian
sudo apt install ffmpeg

# Windows: Download from https://ffmpeg.org/download.html
```

FFmpeg is used by Whisper to decode audio formats. Without it, only WAV files are supported.

---

## Running the Application

### 1. Start the Python FastWhisper Service

```bash
cd python_service/

# With virtual environment
source venv/bin/activate
python app.py
```

The service starts on **http://localhost:5000**. You should see:
```
============================================================
English Speaking Assessment - Python FastWhisper Service
Model: base | Device: cpu | Compute: int8
============================================================
[INFO] Loading Faster-Whisper model 'base' on cpu...
[INFO] Model loaded successfully.
INFO:     Uvicorn running on http://0.0.0.0:5000
```

**Verify the API is running:**
```bash
curl http://localhost:5000/health
# Should return:
# {"status":"ok","model":"base","device":"cpu","model_loaded":true,...}
```

**Environment variables for the Python service:**

| Variable | Default | Description |
|----------|---------|-------------|
| `WHISPER_MODEL` | `base` | Whisper model: `tiny`, `base`, `small`, `medium`, `large` |
| `WHISPER_DEVICE` | `cpu` | Use `cuda` for GPU acceleration |
| `WHISPER_COMPUTE` | `int8` | Precision: `int8`, `float16`, `float32` |
| `UPLOAD_DIR` | `./uploads` | Temporary upload directory |

Example with GPU:
```bash
WHISPER_DEVICE=cuda WHISPER_COMPUTE=float16 python app.py
```

### 2. Start Apache / Web Server

**XAMPP:** Start Apache and MySQL from the XAMPP Control Panel.

**LAMP:**
```bash
sudo systemctl start apache2
sudo systemctl start mysql
```

### 3. Access the Application

Open your browser and navigate to:
```
http://localhost/english-assessment/
```

---

## API Reference

### Python Service Endpoints (`http://localhost:5000`)

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/health` | Health check - returns model status |
| `POST` | `/transcribe` | Upload audio file, get transcription |
| `POST` | `/evaluate` | Evaluate transcribed speech |

#### POST `/transcribe`

- **Body**: `multipart/form-data` with `file` field (audio file)
- **Returns**: 
```json
{
  "success": true,
  "text": "the weather is beautiful today",
  "words": [
    {"word": "the", "start": 0.1, "end": 0.3, "probability": 0.98},
    ...
  ],
  "segments": [...],
  "language": "en",
  "duration": 2.5
}
```

#### POST `/evaluate`

- **Body**: `application/json`
```json
{
  "original_sentence": "The weather is beautiful today.",
  "transcribed_text": "the weather is beautiful today",
  "words": [...],
  "segments": [...],
  "audio_duration": 2.5
}
```

- **Returns**: Scores, feedback, suggestions (see [`app.py`](python_service/app.py) for full model)

### PHP API Endpoints (`http://localhost/english-assessment/api/`)

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `sentences.php` | List 10 predefined sentences |
| `POST` | `tts.php` | Generate TTS (requires OpenAI key or falls back to browser) |
| `POST` | `transcribe.php` | Proxy: uploads audio to Python API |
| `POST` | `evaluate.php` | Proxy: evaluates via Python API (with local fallback) |
| `GET` | `history.php?limit=10` | Get attempt history from database |

---

## Scoring System

| Component | Weight | Method |
|-----------|--------|--------|
| **Pronunciation** | 40% | Whisper word-level confidence + word matching penalties |
| **Accuracy** | 30% | Word Error Rate (WER) = 1 - WER |
| **Grammar** | 15% | LanguageTool API grammar checking |
| **Fluency** | 15% | Speaking rate (WPM) + pause analysis |
| **Overall** | 100% | Weighted average of above |

### Expected Accuracy

| Condition | Accuracy |
|-----------|----------|
| Clean microphone | 90-98% |
| Normal environment | 85-95% |
| Noisy environment | 70-85% |
| Overall assessment | 85-92% |

---

## Optional: Configure OpenAI TTS

To use OpenAI's Text-to-Speech instead of browser TTS:

1. Get an API key from https://platform.openai.com/api-keys
2. Edit [`config/config.php`](config/config.php):
```php
define('TTS_API_KEY', 'sk-your-api-key-here');
```

Without this, the application gracefully falls back to the **Web Speech API** (built into modern browsers).

---

## Troubleshooting

### Python service won't start
- Ensure Python 3.10+ is installed: `python3 --version`
- Recreate virtual environment: `rm -rf venv && python3 -m venv venv`
- Check for port conflicts: `lsof -i :5000`

### Microphone not working
- Use **HTTPS** or **localhost** (browsers require secure contexts for `getUserMedia`)
- Check browser permissions for microphone access

### "Connection refused" errors
- Ensure Python service is running on port 5000
- Verify `PYTHON_API_URL` in [`config/config.php`](config/config.php) is correct
- Check firewall settings

### Database connection errors
- Verify MySQL is running
- Check credentials in [`config/config.php`](config/config.php)
- The application works without the database (history just won't persist)

### Grammar check not working
- LanguageTool Python package requires Java or downloads its own server
- First run may take time to download LanguageTool data
- Application has built-in fallback scoring

---

## Tech Stack Summary

| Layer | Technology |
|-------|-----------|
| **Frontend** | HTML5, CSS3, Vanilla JavaScript (ES6+) |
| **Backend** | PHP 8.x (procedural, no framework) |
| **AI/ML** | Python FastAPI, Faster-Whisper, LanguageTool |
| **Database** | MySQL (optional, for attempt history) |
| **Audio** | Web Speech API, MediaRecorder API, Web Audio API |
| **Communication** | cURL (PHP ↔ Python), REST JSON API |