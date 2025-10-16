# AI Podcast Clipper

An AI-powered application that automatically processes podcast episodes and creates social-media-ready short video clips optimized for platforms like TikTok, Instagram Reels, and YouTube Shorts.

## Features

- **Ingestion & Listening**
  - Manual upload of full-length podcast videos
  - Future: Auto-sync with RSS feeds or YouTube channels

- **Content Understanding (AI-Powered)**
  - High-accuracy transcription using Whisper
  - Semantic parsing with OpenAI to identify engaging segments
  - Extracts segments that are funny, emotionally charged, thought-provoking, or insightful
  - Prioritizes segments that are 1 minute or longer

- **Clip Generation**
  - Extracts clips based on timestamps identified by AI
  - Converts to portrait (9:16) mode automatically
  - Uses MediaPipe for face tracking to center main speaker
  - Crops dynamically to keep content framed

- **Enhancement & Gamification**
  - Dynamic captions with auto-synchronization
  - Font styling, emoji integration, and color emphasis
  - Interactive game overlay at the bottom of the video

- **Export & Publishing**
  - Export optimized video clips for social media platforms
  - Future: Integration for auto-posting

## Tech Stack

- **Frontend**: React.js
- **Backend**: Python (FastAPI)
- **AI & Processing**:
  - Whisper for transcription
  - OpenAI for content analysis
  - FFmpeg for video processing
  - MediaPipe for face tracking
- **Infrastructure**:
  - Database: SQLite (MVP), PostgreSQL (future)
  - Task Queue: Celery with Redis
  - Storage: Local (MVP), AWS S3 (future)

## Setup Instructions

### Prerequisites

- Node.js and npm
- Python 3.8+
- FFmpeg installed on your system

### Installation

1. Clone the repository
2. Set up the backend:
   ```bash
   cd backend
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   pip install -r requirements.txt
   ```
3. Set up the frontend:
   ```bash
   cd frontend
   npm install
   ```

### Configuration

Create a `.env` file in the backend directory with the following variables:

```
OPENAI_API_KEY=your_openai_api_key
```

### Running the Application

1. Start the backend server:
   ```bash
   cd backend
   python app.py
   ```
2. Start the frontend development server:
   ```bash
   cd frontend
   npm start
   ```

## Project Structure

```
ai-pod-clipper/
├── backend/              # Python backend
│   ├── app.py            # Main application entry point
│   ├── config.py         # Configuration settings
│   ├── requirements.txt  # Python dependencies
│   ├── services/         # Core services
│   │   ├── transcription.py  # Whisper transcription service
│   │   ├── content_analysis.py  # OpenAI content analysis
│   │   ├── video_processing.py  # FFmpeg video processing
│   │   └── face_tracking.py  # MediaPipe face tracking
│   └── utils/            # Utility functions
├── frontend/            # React frontend
│   ├── public/
│   ├── src/
│   │   ├── components/   # React components
│   │   ├── pages/        # Page components
│   │   ├── services/     # API services
│   │   └── App.js        # Main App component
│   ├── package.json
│   └── README.md
└── README.md            # Project documentation
```

## License

MIT