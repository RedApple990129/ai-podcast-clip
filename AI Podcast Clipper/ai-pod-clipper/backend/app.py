import os
import uvicorn
from fastapi import FastAPI, UploadFile, File, Form, BackgroundTasks, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, HttpUrl
from typing import List, Optional, Dict, Any, Union
import uuid
import json
import shutil
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import datetime
import asyncio

# Import services
from services.transcription import transcribe_audio, load_model
from services.content_analysis import analyze_content
from services.video_processing import process_video, create_clip, generate_thumbnail
from services.face_tracking import track_faces

# Import S3 client
from utils.s3_storage import s3_client

# Import YouTube downloader (both original and new Sieve version)
from utils.youtube_downloader import download_youtube_video
from utils.sieve_downloader import download_youtube_video_sieve

# Import configuration
from config import settings

# Set up logging
import logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')

# Create FastAPI app
app = FastAPI(title="AI Podcast Clipper API")

# Pre-load the Whisper model
whisper_model = None

@app.on_event("startup")
async def startup_event():
    global whisper_model
    try:
        logging.info("Pre-loading Whisper model...")
        # Check for GPU availability
        import torch
        device = "cuda" if torch.cuda.is_available() else "cpu"
        if device == "cuda":
            logging.info(f"GPU detected: {torch.cuda.get_device_name(0)}")
            logging.info(f"CUDA version: {torch.version.cuda}")
            logging.info(f"Total GPU memory: {torch.cuda.get_device_properties(0).total_memory / 1e9:.2f} GB")
        else:
            logging.warning("No GPU detected. Using CPU for transcription (will be slower)")
        
        whisper_model = load_model(model_size="base")
        logging.info("Whisper model loaded successfully.")
    except Exception as e:
        logging.error(f"Error loading Whisper model: {str(e)}", exc_info=True)
        # We'll continue without pre-loading and let the transcribe_audio function
        # handle model loading when needed

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # For production, specify the actual frontend URL
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Create upload and output directories if they don't exist
upload_dir = Path("uploads")
output_dir = Path("outputs")
static_dir = Path("static")  # Add static directory for default assets
upload_dir.mkdir(exist_ok=True)
output_dir.mkdir(exist_ok=True)
static_dir.mkdir(exist_ok=True)

# Create default thumbnail if it doesn't exist
default_thumbnail_path = static_dir / "default_thumbnail.jpg"
if not default_thumbnail_path.exists():
    try:
        # Create a simple default thumbnail - a colored rectangle with text
        img = Image.new('RGB', (640, 360), color=(109, 40, 217))  # Brand purple color
        d = ImageDraw.Draw(img)
        try:
            font = ImageFont.truetype("arial.ttf", 36)
        except IOError:
            font = ImageFont.load_default()
        d.text((220, 160), "No Thumbnail", fill=(255, 255, 255), font=font)
        img.save(default_thumbnail_path)
        logging.info(f"Created default thumbnail at {default_thumbnail_path}")
    except Exception as e:
        logging.error(f"Failed to create default thumbnail: {str(e)}")

# Mount static files for serving uploads and outputs
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")
app.mount("/outputs", StaticFiles(directory="outputs"), name="outputs")
app.mount("/static", StaticFiles(directory="static"), name="static")

# Models
class ClipRequest(BaseModel):
    video_id: str
    start_time: float
    end_time: float
    title: Optional[str] = None

class ProcessingStatus(BaseModel):
    task_id: str
    status: str
    progress: Optional[float] = None
    message: Optional[str] = None
    
class S3UploadRequest(BaseModel):
    filename: str
    content_type: str = "video/mp4"

# Add new model for YouTube URL
class YouTubeRequest(BaseModel):
    url: HttpUrl
    auto_process: bool = True

# In-memory storage for task status (replace with a proper database in production)
tasks = {}

# Routes
@app.get("/")
async def read_root():
    return {"message": "Welcome to AI Podcast Clipper API"}

@app.get("/health")
async def health_check():
    """Health check endpoint to verify the API is running"""
    return {"status": "ok", "whisper_model_loaded": whisper_model is not None}

@app.get("/heartbeat")
async def heartbeat():
    """Enhanced heartbeat endpoint that provides system status information
    and acts as a lightweight ping even when the server is busy
    """
    # Get current active tasks count
    active_tasks = len([t for t in tasks.values() if t.get("status") == "processing" 
                       or t.get("status") == "transcribing" or t.get("status") == "analyzing"])
    
    # Get completed tasks count
    completed_tasks = len([t for t in tasks.values() if t.get("status") == "completed"])
    
    # Get failed tasks count
    failed_tasks = len([t for t in tasks.values() if t.get("status") == "error"])
    
    # Calculate average progress of active tasks
    active_task_progress = [t.get("progress", 0) for t in tasks.values() 
                           if t.get("status") in ["processing", "transcribing", "analyzing"]]
    avg_progress = sum(active_task_progress) / max(len(active_task_progress), 1)
    
    # Basic system info
    import psutil
    try:
        cpu_percent = psutil.cpu_percent(interval=0.1)
        memory = psutil.virtual_memory()
        memory_percent = memory.percent
    except ImportError:
        cpu_percent = None
        memory_percent = None
    
    return {
        "status": "ok",
        "timestamp": str(datetime.datetime.now()),
        "system": {
            "cpu_percent": cpu_percent,
            "memory_percent": memory_percent,
        },
        "tasks": {
            "active": active_tasks,
            "completed": completed_tasks,
            "failed": failed_tasks,
            "avg_progress": round(avg_progress, 2) if active_tasks > 0 else 0
        }
    }

@app.post("/upload")
async def upload_video(file: UploadFile = File(...)):
    # Generate a unique ID for the video
    video_id = str(uuid.uuid4())
    
    # Create a directory for this video
    video_dir = upload_dir / video_id
    video_dir.mkdir(exist_ok=True)
    
    # Save the uploaded file
    file_path = video_dir / file.filename
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    
    logging.info(f"Video uploaded successfully: {file_path}")
    
    # Return the video ID without starting processing
    return {"video_id": video_id, "filename": file.filename, "status": "uploaded"}

@app.get("/status/{task_id}")
async def get_status(task_id: str):
    if task_id not in tasks:
        raise HTTPException(status_code=404, detail="Task not found")
    
    return tasks[task_id]

@app.get("/clips/{video_id}")
async def get_clips(video_id: str):
    # In a real implementation, this would fetch from a database
    clips_dir = output_dir / video_id
    if not clips_dir.exists():
        return {"clips": []}
    
    # Check for metadata file
    metadata_file = clips_dir / "metadata.json"
    if metadata_file.exists():
        with open(metadata_file, "r") as f:
            return json.load(f)
    
    return {"clips": []}

@app.post("/process-video/{video_id}")
async def process_video_endpoint(video_id: str, background_tasks: BackgroundTasks):
    """Start processing a previously uploaded video to generate clips"""
    # Find the original video
    video_dir = upload_dir / video_id
    if not video_dir.exists():
        raise HTTPException(status_code=404, detail="Video not found")
    
    # Find the first video file in the directory
    video_files = list(video_dir.glob("*.*"))
    if not video_files:
        raise HTTPException(status_code=404, detail="Video file not found")
    
    video_path = str(video_files[0])
    
    # Create a task for processing
    task_id = str(uuid.uuid4())
    tasks[task_id] = {
        "status": "processing",
        "progress": 0,
        "message": "Starting video processing",
        "video_id": video_id,
        "file_path": video_path
    }
    
    # Start background processing
    background_tasks.add_task(
        process_podcast, 
        task_id=task_id,
        video_id=video_id,
        file_path=video_path
    )
    
    return {"task_id": task_id, "video_id": video_id, "status": "processing"}

@app.post("/generate-clip")
async def generate_clip(background_tasks: BackgroundTasks, request: ClipRequest):
    # Find the original video
    video_dir = upload_dir / request.video_id
    if not video_dir.exists():
        raise HTTPException(status_code=404, detail="Video not found")
    
    # Find the first video file in the directory
    video_files = list(video_dir.glob("*.*"))
    if not video_files:
        raise HTTPException(status_code=404, detail="Video file not found")
    
    video_path = str(video_files[0])
    
    # Create a task for clip generation
    task_id = str(uuid.uuid4())
    tasks[task_id] = {
        "status": "processing",
        "progress": 0,
        "message": "Starting clip generation",
        "video_id": request.video_id,
    }
    
    # Start background processing
    background_tasks.add_task(
        generate_clip_task,
        task_id=task_id,
        video_id=request.video_id,
        video_path=video_path,
        start_time=request.start_time,
        end_time=request.end_time,
        title=request.title
    )
    
    return {"task_id": task_id}

@app.post("/s3-upload-url")
async def get_s3_upload_url(request: S3UploadRequest):
    """Generate a presigned URL for direct S3 upload from the frontend"""
    if not s3_client.available:
        raise HTTPException(status_code=501, detail="S3 direct upload not configured")
        
    # Generate a unique ID for this video
    video_id = str(uuid.uuid4())
    
    # Generate a presigned POST URL
    presigned_data = s3_client.generate_presigned_post(
        video_id=video_id,
        filename=request.filename,
        content_type=request.content_type
    )
    
    if not presigned_data:
        raise HTTPException(status_code=500, detail="Failed to generate upload URL")
        
    return {
        "upload_url": presigned_data["url"],
        "upload_fields": presigned_data["fields"],
        "video_id": video_id,
        "s3_key": presigned_data["s3_key"]
    }

@app.post("/register-s3-upload")
async def register_uploaded_file(video_id: str = Form(...), s3_key: str = Form(...), filename: str = Form(...)):
    """Register a file that was directly uploaded to S3"""
    if not s3_client.available:
        raise HTTPException(status_code=501, detail="S3 direct upload not configured")
        
    # Create a record of this upload
    logging.info(f"Registering S3 upload: video_id={video_id}, s3_key={s3_key}, filename={filename}")
    
    return {
        "video_id": video_id,
        "s3_key": s3_key,
        "filename": filename,
        "status": "uploaded"
    }

@app.post("/process-s3-video/{video_id}")
async def process_s3_video(video_id: str, s3_key: str, background_tasks: BackgroundTasks):
    """Start processing a video that was uploaded to S3"""
    if not s3_client.available:
        raise HTTPException(status_code=501, detail="S3 direct upload not configured")
        
    try:
        # Create a local directory for this video
        video_dir = upload_dir / video_id
        video_dir.mkdir(exist_ok=True)
        
        # Get the filename from the S3 key
        filename = os.path.basename(s3_key)
        local_path = str(video_dir / filename)
        
        # Create a task for processing immediately
        task_id = str(uuid.uuid4())
        tasks[task_id] = {
            "status": "downloading",
            "progress": 0,
            "message": "Downloading file from S3",
            "video_id": video_id,
            "file_path": local_path,
            "s3_key": s3_key
        }
        
        # Start background processing that will first download the file
        background_tasks.add_task(
            process_s3_podcast, 
            task_id=task_id,
            video_id=video_id,
            s3_key=s3_key,
            local_path=local_path
        )
        
        # Return immediately with task ID
        return {"task_id": task_id, "video_id": video_id, "status": "downloading"}
        
    except Exception as e:
        logging.error(f"Error processing S3 video: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")

@app.post("/youtube-download")
async def download_from_youtube(background_tasks: BackgroundTasks, request: YouTubeRequest):
    """Download a video from YouTube and optionally start processing it"""
    try:
        # Generate a unique ID for the video
        video_id = str(uuid.uuid4())
        
        # Create a directory for this video
        video_dir = upload_dir / video_id
        video_dir.mkdir(exist_ok=True)
        
        # Create a task ID
        task_id = str(uuid.uuid4())
        
        # Initialize task status
        tasks[task_id] = {
            "status": "downloading",
            "progress": 0,
            "message": "Starting YouTube download...",
            "created_at": datetime.datetime.now().isoformat(),
            "updated_at": datetime.datetime.now().isoformat(),
            "video_id": video_id
        }
        
        # Start download in background
        background_tasks.add_task(
            process_youtube_download,
            task_id=task_id,
            video_id=video_id,
            url=str(request.url),
            video_dir=video_dir,
            auto_process=request.auto_process
        )
        
        return {
            "video_id": video_id,
            "task_id": task_id,
            "status": "downloading"
        }
        
    except Exception as e:
        logging.error(f"Error in YouTube download: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error downloading YouTube video: {str(e)}")

async def process_youtube_download(task_id: str, video_id: str, url: str, video_dir: Path, auto_process: bool = True):
    """Process a YouTube download in the background"""
    try:
        # Update task status
        tasks[task_id] = {
            "status": "downloading",
            "progress": 10,
            "message": "Downloading video from YouTube...",
            "created_at": datetime.datetime.now().isoformat(),
            "updated_at": datetime.datetime.now().isoformat(),
            "video_id": video_id
        }
        logging.info(f"Task {task_id}: Starting YouTube download for URL: {url}")
        
        # Download the video using our Sieve utility instead of pytube
        file_path, title, video_info = await download_youtube_video_sieve(url, video_dir)
        
        if not file_path or not title:
            logging.error(f"Task {task_id}: Download failed - no file path or title returned")
            tasks[task_id] = {
                "status": "error",
                "progress": 0,
                "message": "Failed to download YouTube video",
                "updated_at": datetime.datetime.now().isoformat()
            }
            return
            
        # Update task status
        logging.info(f"Task {task_id}: Download completed successfully. File: {file_path}")
        tasks[task_id] = {
            "status": "downloaded",
            "progress": 100,
            "message": "YouTube video downloaded successfully",
            "video_info": {
                "video_id": video_id,
                "filename": Path(file_path).name,
                "title": title,
                "thumbnail": video_info.get("thumbnail_url") if video_info else None,
                "duration": video_info.get("length_seconds") if video_info else None
            },
            "updated_at": datetime.datetime.now().isoformat(),
            "video_id": video_id
        }
        
        # Add a small delay to ensure the frontend can poll the "downloaded" status
        # before we start processing
        logging.info(f"Task {task_id}: Waiting 5 seconds before starting processing")
        await asyncio.sleep(5)
        
        # Start processing if requested
        if auto_process:
            try:
                # Create a new task ID for processing
                process_task_id = str(uuid.uuid4())
                logging.info(f"Task {task_id}: Created process task ID: {process_task_id}")
                
                # Initialize processing task
                tasks[process_task_id] = {
                    "status": "queued",
                    "progress": 0,
                    "message": "Queued for processing",
                    "created_at": datetime.datetime.now().isoformat(),
                    "updated_at": datetime.datetime.now().isoformat(),
                    "video_id": video_id,
                    "original_task_id": task_id
                }
                
                # Update the original task with the processing task ID before starting processing
                tasks[task_id]["process_task_id"] = process_task_id
                tasks[task_id]["status"] = "processing_started"
                tasks[task_id]["message"] = "Processing has started"
                tasks[task_id]["updated_at"] = datetime.datetime.now().isoformat()
                logging.info(f"Task {task_id}: Status updated to processing_started, linked to process task {process_task_id}")
                
                # Verify the task status was updated correctly
                logging.info(f"Task {task_id} current status: {tasks[task_id].get('status')}, message: {tasks[task_id].get('message')}")
                logging.info(f"Task {task_id} has process_task_id: {tasks[task_id].get('process_task_id')}")
                
                # Ensure the process_task_id is set in the task before starting processing
                if "process_task_id" not in tasks[task_id]:
                    logging.warning(f"Task {task_id}: process_task_id not set properly, setting it now")
                    tasks[task_id]["process_task_id"] = process_task_id
                
                # Start processing and pass the original task ID
                await process_podcast(process_task_id, video_id, file_path, original_task_id=task_id)
                
                # Double-check that the task status was updated after processing
                logging.info(f"After processing - Task {task_id} status: {tasks[task_id].get('status')}, process_task_id: {tasks[task_id].get('process_task_id')}")
                logging.info(f"Process task {process_task_id} status: {tasks[process_task_id].get('status') if process_task_id in tasks else 'not found'}")
            
            except Exception as process_error:
                logging.error(f"Error starting processing for task {task_id}: {str(process_error)}", exc_info=True)
                # Update the task status to reflect the error
                tasks[task_id].update({
                    "status": "error",
                    "message": f"Error starting processing: {str(process_error)}",
                    "updated_at": datetime.datetime.now().isoformat()
                })
            
    except Exception as e:
        logging.error(f"Error in YouTube download process: {str(e)}", exc_info=True)
        tasks[task_id] = {
            "status": "error",
            "progress": 0,
            "message": f"Error processing YouTube download: {str(e)}",
            "updated_at": datetime.datetime.now().isoformat()
        }

# New background task for S3 processing
async def process_s3_podcast(task_id: str, video_id: str, s3_key: str, local_path: str):
    try:
        # First download the file from S3
        logging.info(f"Downloading file from S3: {s3_key} to {local_path}")
        
        # Download the file from S3
        success = s3_client.download_from_s3(s3_key, local_path)
        
        if not success:
            tasks[task_id]["status"] = "error"
            tasks[task_id]["message"] = "Failed to download file from S3"
            logging.error(f"Failed to download file from S3: {s3_key}")
            return
            
        # Update task status
        tasks[task_id]["status"] = "processing"
        tasks[task_id]["message"] = "File downloaded, starting processing"
        tasks[task_id]["progress"] = 5
        
        # Now continue with regular processing
        await process_podcast(task_id, video_id, local_path)
        
    except Exception as e:
        logging.error(f"Error in S3 processing: {str(e)}")
        tasks[task_id]["status"] = "error"
        tasks[task_id]["message"] = f"Error: {str(e)}"

# Background tasks
async def process_podcast(task_id: str, video_id: str, file_path: str, original_task_id: str = None):
    try:
        global whisper_model
        logging.info(f"Starting podcast processing for task {task_id}, video {video_id}")
        
        # Update task status
        tasks[task_id] = {
            "status": "transcribing",
            "progress": 10,
            "message": "Transcribing audio",
            "video_id": video_id,
            "created_at": datetime.datetime.now().isoformat(),
            "updated_at": datetime.datetime.now().isoformat()
        }
        
        # Also update the original task if it exists
        if original_task_id and original_task_id in tasks:
            tasks[original_task_id].update({
                "status": "transcribing",
                "progress": 10,
                "message": "Transcribing audio",
                "updated_at": datetime.datetime.now().isoformat()
            })
        
        logging.info(f"Starting transcription for {file_path}")
        
        # Check if file exists
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Video file not found at path: {file_path}")
        
        # Transcribe the audio using the pre-loaded model
        try:
            transcript = await transcribe_audio(file_path, model_size="base")
            if not transcript or not transcript.get('segments'):
                raise ValueError("Transcription failed or returned empty segments")
            logging.info(f"Transcription completed with {len(transcript.get('segments', []))} segments")
        except Exception as e:
            logging.error(f"Transcription failed: {str(e)}")
            
            # Try one more time with CPU-only mode
            logging.info("Retrying transcription with CPU-only mode")
            try:
                # Force CPU transcription by temporarily setting CUDA_VISIBLE_DEVICES
                original_cuda_devices = os.environ.get('CUDA_VISIBLE_DEVICES')
                os.environ['CUDA_VISIBLE_DEVICES'] = ''
                
                # Reload the model on CPU
                from services.transcription import load_model
                cpu_model = load_model(model_size="base")
                
                # Transcribe with CPU
                import whisper
                audio_path = file_path
                if not file_path.lower().endswith(('.mp3', '.wav', '.flac', '.aac')):
                    from services.transcription import extract_audio
                    audio_path = extract_audio(file_path)
                
                transcript = whisper.transcribe(cpu_model, audio_path, fp16=False)
                
                # Restore original CUDA settings
                if original_cuda_devices is not None:
                    os.environ['CUDA_VISIBLE_DEVICES'] = original_cuda_devices
                else:
                    os.environ.pop('CUDA_VISIBLE_DEVICES', None)
                    
                if not transcript or not transcript.get('segments'):
                    raise ValueError("CPU transcription failed or returned empty segments")
                logging.info(f"CPU transcription completed with {len(transcript.get('segments', []))} segments")
            except Exception as cpu_error:
                logging.error(f"CPU transcription also failed: {str(cpu_error)}")
                raise ValueError(f"Transcription failed after multiple attempts: {str(e)}")
        
        # Update task status
        tasks[task_id].update({
            "status": "analyzing",
            "progress": 40,
            "message": "Analyzing content",
            "updated_at": datetime.datetime.now().isoformat()
        })
        
        # Also update the original task if it exists
        if original_task_id and original_task_id in tasks:
            tasks[original_task_id].update({
                "status": "analyzing",
                "progress": 40,
                "message": "Analyzing content",
                "updated_at": datetime.datetime.now().isoformat()
            })
            
        logging.info("Starting content analysis to find interesting segments")
        
        # Analyze the content to find interesting segments
        try:
            segments = await analyze_content(transcript)
            if not segments:
                logging.warning("Content analysis found no interesting segments, using default segments")
                # Create a default segment if none found (1 minute from the beginning)
                segments = [{
                    "start_time": 0,
                    "end_time": 60,
                    "title": "Automatic Clip",
                    "description": "Automatically generated clip"
                }]
            logging.info(f"Content analysis completed, found {len(segments)} interesting segments")
        except Exception as e:
            logging.error(f"Content analysis failed: {str(e)}")
            raise
        
        # Update task status
        tasks[task_id].update({
            "status": "processing",
            "progress": 60,
            "message": "Processing video clips",
            "updated_at": datetime.datetime.now().isoformat()
        })
        
        # Also update the original task if it exists
        if original_task_id and original_task_id in tasks:
            tasks[original_task_id].update({
                "status": "processing",
                "progress": 60,
                "message": "Processing video clips",
                "updated_at": datetime.datetime.now().isoformat()
            })
            
        logging.info("Starting video processing to create clips")
        
        # Create output directory for this video
        clips_dir = output_dir / video_id
        clips_dir.mkdir(exist_ok=True)
        
        # Process video clips using the improved pipeline
        try:
            clips = await process_video(file_path, transcript, segments)
            logging.info(f"Video processing completed, created {len(clips)} clips")
            
            # If no clips were created, create a simple clip
            if not clips:
                logging.warning("No clips were created by the video processing pipeline. Creating a simple clip.")
                
                # Create a simple clip using basic FFmpeg command
                simple_clip_id = "simple_clip"
                simple_clip_path = str(clips_dir / f"{simple_clip_id}.mp4")
                
                # Use a simple command without face tracking
                try:
                    subprocess.run([
                        'ffmpeg', '-y',
                        '-ss', '0',
                        '-i', file_path,
                        '-t', '60',
                        '-c:v', 'libx264',
                        '-c:a', 'aac',
                        simple_clip_path
                    ], check=True)
                    
                    # Add a simple clip to the list
                    clips = [{
                        'id': simple_clip_id,
                        'start_time': 0,
                        'end_time': 60,
                        'title': "Simple Clip",
                        'description': "Automatically generated simple clip",
                        'path': simple_clip_path,
                        'url': f"/outputs/{video_id}/{os.path.basename(simple_clip_path)}"
                    }]
                    logging.info("Created a simple clip as fallback")
                except Exception as simple_clip_error:
                    logging.error(f"Failed to create simple clip: {str(simple_clip_error)}")
                    # Continue with empty clips list if this fails too
        except Exception as e:
            logging.error(f"Video processing failed: {str(e)}")
            # Continue with empty clips list
            clips = []
        
        # Generate thumbnails for each clip
        for i, clip in enumerate(clips):
            # Update progress
            progress_increment = 30 / max(len(clips), 1)
            progress = 60 + (i * progress_increment)
            
            tasks[task_id].update({
                "progress": progress,
                "message": f"Processing clip {i+1}/{len(clips)}",
                "updated_at": datetime.datetime.now().isoformat()
            })
            
            # Also update the original task if it exists
            if original_task_id and original_task_id in tasks:
                tasks[original_task_id].update({
                    "progress": progress,
                    "message": f"Processing clip {i+1}/{len(clips)}",
                    "updated_at": datetime.datetime.now().isoformat()
                })
            
            # Generate thumbnail for this clip
            clip_path = clip.get('path')
            if clip_path and os.path.exists(clip_path):
                thumbnail_filename = f"{clip.get('id')}_thumbnail.jpg"
                # Use absolute path for thumbnail
                clips_dir = output_dir / video_id
                clips_dir.mkdir(exist_ok=True)
                thumbnail_path = os.path.abspath(str(clips_dir / thumbnail_filename))
                
                # Generate thumbnail at 1/3 of the clip duration
                clip_duration = clip.get('end_time', 0) - clip.get('start_time', 0)
                thumbnail_timestamp = min(clip_duration / 3, clip_duration - 0.5) if clip_duration > 1.5 else 0
                
                try:
                    # Generate thumbnail
                    logging.info(f"Generating thumbnail for clip {clip.get('id')} at path {thumbnail_path}")
                    generated_path = await generate_thumbnail(clip_path, thumbnail_path, thumbnail_timestamp)
                    
                    # Verify the thumbnail exists and has content
                    if generated_path and os.path.exists(thumbnail_path) and os.path.getsize(thumbnail_path) > 0:
                        # Add thumbnail URL to clip data
                        clips[i]['thumbnail_path'] = thumbnail_path
                        clips[i]['thumbnail_url'] = f"/outputs/{video_id}/{thumbnail_filename}"
                        logging.info(f"Successfully generated thumbnail at {thumbnail_path}")
                    else:
                        logging.warning(f"Thumbnail generation returned success but file doesn't exist or is empty: {thumbnail_path}")
                        # Use a default thumbnail URL
                        clips[i]['thumbnail_url'] = "/static/default_thumbnail.jpg"
                except Exception as thumb_error:
                    logging.error(f"Error generating thumbnail: {str(thumb_error)}")
                    # Use a default thumbnail URL
                    clips[i]['thumbnail_url'] = "/static/default_thumbnail.jpg"
            else:
                logging.warning(f"Clip file doesn't exist or is invalid: {clip_path}")
                clips[i]['thumbnail_url'] = "/static/default_thumbnail.jpg"
        
        # Save metadata even if clips list is empty
        metadata = {
            "video_id": video_id,
            "clips": clips
        }
        metadata_path = clips_dir / "metadata.json"
        with open(metadata_path, "w") as f:
            json.dump(metadata, f)
        logging.info(f"Saved metadata to {metadata_path}")
        
        # Update task status
        tasks[task_id].update({
            "status": "completed",
            "progress": 100,
            "message": "Processing completed",
            "clips": clips,
            "updated_at": datetime.datetime.now().isoformat()
        })
        logging.info(f"Task {task_id} completed successfully with {len(clips)} clips")
        
        # If this was started from another task, update that task too
        if original_task_id and original_task_id in tasks:
            tasks[original_task_id].update({
                "status": "completed",
                "progress": 100,
                "message": "Processing completed",
                "clips": clips,
                "updated_at": datetime.datetime.now().isoformat()
            })
            logging.info(f"Original task {original_task_id} also updated to completed status")
        
    except Exception as e:
        # Update task status on error
        tasks[task_id] = {
            "status": "error",
            "progress": 0,
            "message": f"Error: {str(e)}",
            "updated_at": datetime.datetime.now().isoformat()
        }
        logging.error(f"Error processing task {task_id}: {str(e)}", exc_info=True)
        import traceback
        logging.error(traceback.format_exc())
        
        # If this was started from another task, update that task too
        if original_task_id and original_task_id in tasks:
            tasks[original_task_id].update({
                "status": "error",
                "progress": 0,
                "message": f"Error: {str(e)}",
                "updated_at": datetime.datetime.now().isoformat()
            })

async def generate_clip_task(task_id: str, video_id: str, video_path: str, 
                           start_time: float, end_time: float, title: Optional[str]):
    try:
        global whisper_model
        logging.info(f"Starting manual clip generation for task {task_id}, video {video_id}")
        logging.info(f"Clip parameters: start_time={start_time}, end_time={end_time}, title={title or 'Manual Clip'}")
        
        # Update task status
        tasks[task_id]["status"] = "processing"
        tasks[task_id]["message"] = "Processing clip"
        tasks[task_id]["progress"] = 20
        
        # Create output directory for this video
        clips_dir = output_dir / video_id
        clips_dir.mkdir(exist_ok=True)
        
        # Generate a unique ID for this clip
        clip_id = f"manual_clip_{uuid.uuid4().hex[:8]}"
        
        # Create a manual segment
        manual_segment = {
            "start_time": start_time,
            "end_time": end_time,
            "title": title or "Manual Clip",
            "description": "Manually created clip"
        }
        
        # For manual clips, we don't need the full transcription pipeline
        # We can create a minimal transcript structure
        minimal_transcript = {
            "text": "",
            "segments": []
        }
        
        # Process the video clip using the improved pipeline
        logging.info(f"Processing manual clip using video_path={video_path}")
        clips = await process_video(video_path, minimal_transcript, [manual_segment])
        
        if not clips or len(clips) == 0:
            logging.error("Failed to generate clip: process_video returned empty clips list")
            raise Exception("Failed to generate clip")
            
        clip = clips[0]  # Get the first (and only) clip
        logging.info(f"Manual clip generated successfully: {clip.get('path')}")
        
        # Generate thumbnail for this clip
        clip_path = clip.get('path')
        if clip_path and os.path.exists(clip_path):
            thumbnail_filename = f"{clip.get('id')}_thumbnail.jpg"
            # Use absolute path for thumbnail and ensure directory exists
            clips_dir = output_dir / video_id
            clips_dir.mkdir(exist_ok=True)
            thumbnail_path = os.path.abspath(str(clips_dir / thumbnail_filename))
            
            # Generate thumbnail at middle of the clip but ensure it's within valid range
            clip_duration = end_time - start_time
            thumbnail_timestamp = min(clip_duration / 2, clip_duration - 0.5) if clip_duration > 1.0 else 0
            
            try:
                # Generate the thumbnail
                logging.info(f"Generating thumbnail for clip {clip.get('id')} at path {thumbnail_path}")
                generated_path = await generate_thumbnail(clip_path, thumbnail_path, thumbnail_timestamp)
                
                # Verify the thumbnail exists and has content
                if generated_path and os.path.exists(thumbnail_path) and os.path.getsize(thumbnail_path) > 0:
                    # Add thumbnail URL to clip data
                    clip['thumbnail_path'] = thumbnail_path
                    clip['thumbnail_url'] = f"/outputs/{video_id}/{thumbnail_filename}"
                    logging.info(f"Successfully generated thumbnail at {thumbnail_path}")
                else:
                    logging.warning(f"Thumbnail generation returned success but file doesn't exist or is empty: {thumbnail_path}")
                    # Use a default thumbnail URL
                    clip['thumbnail_url'] = "/static/default_thumbnail.jpg"
            except Exception as thumb_error:
                logging.error(f"Error generating thumbnail: {str(thumb_error)}")
                # Use a default thumbnail URL
                clip['thumbnail_url'] = "/static/default_thumbnail.jpg"
        else:
            logging.warning(f"Clip file doesn't exist or is invalid: {clip_path}")
            clip['thumbnail_url'] = "/static/default_thumbnail.jpg"
        
        # Update task status
        tasks[task_id]["status"] = "completed"
        tasks[task_id]["message"] = "Clip generated successfully"
        tasks[task_id]["progress"] = 100
        tasks[task_id]["clip"] = clip  # Use the clip data directly from process_video
        logging.info(f"Task {task_id} completed successfully with clip ID {clip.get('id')}")
        
    except Exception as e:
        # Update task status on error
        tasks[task_id]["status"] = "error"
        tasks[task_id]["message"] = f"Error: {str(e)}"
        logging.error(f"Error processing task {task_id}: {str(e)}", exc_info=True)
        import traceback
        logging.error(traceback.format_exc())

@app.get("/debug/tasks")
async def get_all_tasks():
    """Debug endpoint to get all task statuses"""
    try:
        # Return a list of all tasks with their statuses
        task_list = []
        for task_id, task_data in tasks.items():
            task_list.append({
                "task_id": task_id,
                "status": task_data.get("status", "unknown"),
                "progress": task_data.get("progress", 0),
                "message": task_data.get("message", ""),
                "process_task_id": task_data.get("process_task_id", None),
                "video_id": task_data.get("video_id", None),
                "created_at": task_data.get("created_at", None),
                "updated_at": task_data.get("updated_at", None)
            })
        
        return {
            "task_count": len(task_list),
            "tasks": task_list
        }
    except Exception as e:
        logging.error(f"Error getting task list: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error getting task list: {str(e)}")

@app.get("/processing-status/{video_id}")
async def get_processing_status(video_id: str):
    """Get the processing status for a video"""
    try:
        # Find all tasks related to this video ID
        related_tasks = []
        for task_id, task_data in tasks.items():
            if task_data.get("video_id") == video_id:
                related_tasks.append({
                    "task_id": task_id,
                    "status": task_data.get("status", "unknown"),
                    "progress": task_data.get("progress", 0),
                    "message": task_data.get("message", ""),
                    "process_task_id": task_data.get("process_task_id", None),
                    "created_at": task_data.get("created_at", None),
                    "updated_at": task_data.get("updated_at", None)
                })
        
        if not related_tasks:
            raise HTTPException(status_code=404, detail="No tasks found for this video ID")
        
        # Sort tasks by created_at (newest first)
        related_tasks.sort(key=lambda x: x.get("created_at", ""), reverse=True)
        
        # Get the most recent task
        latest_task = related_tasks[0]
        
        # If the latest task has a process_task_id, get that task's status
        process_task_id = latest_task.get("process_task_id")
        if process_task_id and process_task_id in tasks:
            process_task = tasks[process_task_id]
            return {
                "video_id": video_id,
                "original_task_id": latest_task["task_id"],
                "process_task_id": process_task_id,
                "status": process_task.get("status", "unknown"),
                "progress": process_task.get("progress", 0),
                "message": process_task.get("message", ""),
                "has_processing_started": True
            }
        
        # If no process_task_id or the process task doesn't exist, return the original task status
        return {
            "video_id": video_id,
            "original_task_id": latest_task["task_id"],
            "process_task_id": process_task_id,
            "status": latest_task["status"],
            "progress": latest_task["progress"],
            "message": latest_task["message"],
            "has_processing_started": latest_task["status"] in ["processing_started", "processing", "transcribing", "analyzing", "completed"]
        }
    except Exception as e:
        logging.error(f"Error getting processing status: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error getting processing status: {str(e)}")

# Run the application
if __name__ == "__main__":
    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)
