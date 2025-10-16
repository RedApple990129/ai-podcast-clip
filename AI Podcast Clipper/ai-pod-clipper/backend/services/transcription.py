import os
import tempfile
import subprocess
import time
from pathlib import Path
import whisper
from typing import Dict, List, Any, Optional

# Import configuration
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import settings

# Initialize Whisper model
model = None

def load_model(model_size="base"):
    """Load the Whisper model."""
    global model
    if model is None:
        import torch
        try:
            # Check if CUDA is available and use GPU if possible
            device = "cuda" if torch.cuda.is_available() else "cpu"
            print(f"[INFO] Loading Whisper model on device: {device}")
            if device == "cuda":
                print(f"[INFO] Using GPU: {torch.cuda.get_device_name(0)}")
                # Set torch to use the highest precision available for better accuracy
                torch.set_float32_matmul_precision('high')
                
                # Try to load model on GPU
                try:
                    model = whisper.load_model(model_size, device=device)
                    # Test if model works with a simple operation to catch early GPU issues
                    dummy_input = torch.zeros((1, 80, 3000), device=device)
                    model.encoder(dummy_input)
                    print("[INFO] Successfully loaded and tested model on GPU")
                except Exception as e:
                    print(f"[WARNING] Error loading model on GPU: {str(e)}. Falling back to CPU.")
                    device = "cpu"
                    model = whisper.load_model(model_size, device=device)
            else:
                model = whisper.load_model(model_size, device=device)
        except Exception as e:
            print(f"[WARNING] Error during model loading: {str(e)}. Using default settings.")
        model = whisper.load_model(model_size)
    return model

async def transcribe_audio(video_path: str, model_size: str = "base") -> Dict[str, Any]:
    """Transcribe audio from a video file using Whisper.
    
    Args:
        video_path: Path to the video file
        model_size: Whisper model size (tiny, base, small, medium, large)
        
    Returns:
        Dictionary containing the transcript and segments with timestamps
    """
    print(f"Starting transcription for: {video_path} with model size: {model_size}")
    try:
        # Check if FFmpeg is available before proceeding
        if not is_ffmpeg_available():
            error_msg = (
                "FFmpeg is not installed or not in the system PATH. "
                "FFmpeg is required for audio extraction and transcription. "
                "Please install FFmpeg and make sure it's in your system PATH."
            )
            print(error_msg)
            raise RuntimeError(error_msg)
        
        # Load the model
        print(f"Loading Whisper model: {model_size}")
        model = load_model(model_size)
        print(f"Model loaded successfully")
        
        # Extract audio from video if needed
        try:
            audio_path = extract_audio(video_path)
            print(f"Audio extraction complete. Audio path: {audio_path}")
            
            # Verify the audio file exists and has content
            if not os.path.exists(audio_path):
                raise FileNotFoundError(f"Audio file not found after extraction: {audio_path}")
                
            file_size = os.path.getsize(audio_path)
            print(f"Audio file size: {file_size} bytes")
            if file_size == 0:
                raise ValueError(f"Audio file is empty (0 bytes): {audio_path}")
            
            # Transcribe the audio with GPU acceleration
            print(f"Starting transcription of audio file")
            
            # First try with basic options (no word timestamps) to avoid Triton errors
            try:
                # Use GPU-optimized settings for transcription but without word timestamps
                transcribe_options = {
                    "task": "transcribe",
                    "verbose": True,
                    "fp16": True  # Enable half-precision for faster GPU processing
                }
                
                result = model.transcribe(audio_path, **transcribe_options)
                print(f"Transcription complete. Result contains {len(result.get('segments', []))} segments")
            except AttributeError as e:
                if "Cannot set attribute 'src' directly" in str(e):
                    print("GPU acceleration with Triton encountered an error. Falling back to CPU for transcription.")
                    # Fall back to CPU for transcription
                    import torch
                    with torch.device('cpu'):
                        result = model.transcribe(audio_path, fp16=False)
                    print(f"CPU transcription complete. Result contains {len(result.get('segments', []))} segments")
                else:
                    raise
            
            # Clean up temporary audio file if it was created
            if audio_path != video_path and os.path.exists(audio_path):
                print(f"Cleaning up temporary audio file: {audio_path}")
                os.remove(audio_path)
            
            return result
        except (FileNotFoundError, ValueError) as e:
            print(f"Audio file error: {str(e)}")
            raise
        except Exception as e:
            print(f"Error during audio extraction or transcription: {str(e)}")
            import traceback
            print(f"Traceback: {traceback.format_exc()}")
            raise
    
    except RuntimeError as e:
        # Specific handling for FFmpeg-related errors
        print(f"FFmpeg RuntimeError: {str(e)}")
        raise
    except Exception as e:
        print(f"Error in transcription: {str(e)}")
        import traceback
        print(f"Traceback: {traceback.format_exc()}")
        raise

def is_ffmpeg_available() -> bool:
    """Check if FFmpeg is available in the system.
    
    Returns:
        bool: True if FFmpeg is available, False otherwise
    """
    print("\n[DEBUG] Checking if FFmpeg is available...")
    try:
        print("[DEBUG] Attempting to run 'ffmpeg -version'...")
        result = subprocess.run(['ffmpeg', '-version'], 
                               capture_output=True, 
                               check=False)
        success = result.returncode == 0
        if success:
            print(f"[DEBUG] FFmpeg found in PATH. Version: {result.stdout.decode().splitlines()[0] if result.stdout else 'Unknown'}")
        else:
            print(f"[DEBUG] FFmpeg command failed with return code: {result.returncode}")
            if result.stderr:
                print(f"[DEBUG] Error output: {result.stderr.decode()}")
        return success
    except FileNotFoundError:
        print("[DEBUG] FFmpeg not found in PATH. Checking common installation locations...")
        # Try to find ffmpeg in common installation locations
        common_locations = [
            # Windows common locations
            "C:\\Program Files\\ffmpeg\\bin\\ffmpeg.exe",
            "C:\\Program Files (x86)\\ffmpeg\\bin\\ffmpeg.exe",
            # Add more common locations as needed
        ]
        
        print(f"[DEBUG] Checking these locations: {common_locations}")
        for location in common_locations:
            print(f"[DEBUG] Checking location: {location}")
            if os.path.isfile(location):
                print(f"[DEBUG] FFmpeg found at {location}, but it's not in your system PATH.")
                print("Please add the containing directory to your system PATH.")
                return False
        
        print("[DEBUG] FFmpeg not found in any common locations")
        return False
    except Exception as e:
        print(f"[DEBUG] Unexpected error checking for FFmpeg: {str(e)}")
        return False

def extract_audio(video_path: str) -> str:
    """Extract audio from video file if needed.
    
    Args:
        video_path: Path to the video file
        
    Returns:
        Path to the audio file
    """
    print(f"\n[DEBUG] extract_audio: Processing video file: {video_path}")
    
    # Check if the file is already an audio file
    if video_path.lower().endswith(('.mp3', '.wav', '.flac', '.aac')):
        print(f"[DEBUG] File is already an audio file: {video_path}")
        return video_path
    
    # Check if the file exists
    if not os.path.exists(video_path):
        print(f"[DEBUG] ERROR: Video file does not exist: {video_path}")
        raise FileNotFoundError(f"Video file not found: {video_path}")
    
    print(f"[DEBUG] Video file exists and is of size: {os.path.getsize(video_path)} bytes")
    
    # Check if FFmpeg is available
    if not is_ffmpeg_available():
        error_msg = (
            "FFmpeg is not installed or not in the system PATH. "
            "FFmpeg is required for audio extraction. "
            "Please install FFmpeg and make sure it's in your system PATH:\n"
            "- Windows: https://ffmpeg.org/download.html#build-windows\n"
            "- macOS: brew install ffmpeg\n"
            "- Linux: apt-get install ffmpeg or yum install ffmpeg"
        )
        print(error_msg)
        raise RuntimeError(error_msg)
    
    # Create a temporary file for the audio
    try:
        # Create uploads directory if it doesn't exist
        uploads_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "uploads")
        os.makedirs(uploads_dir, exist_ok=True)
        
        # Use a fixed path in the uploads directory with a unique filename
        audio_filename = f"audio_{os.path.basename(video_path)}_{int(time.time())}.mp3"
        audio_path = os.path.join(uploads_dir, audio_filename)
        print(f"[DEBUG] Created audio file path: {audio_path}")
    except Exception as e:
        print(f"[DEBUG] Error creating audio path: {str(e)}")
        # Fallback to using temporary file
        temp_file = tempfile.NamedTemporaryFile(suffix='.mp3', delete=False)
        temp_file.close()
        audio_path = temp_file.name
        print(f"[DEBUG] Fallback to temporary file: {audio_path}")
    
    
    # Use FFmpeg to extract audio
    try:
        # Ensure paths are properly quoted for Windows
        video_path_str = str(video_path)
        audio_path_str = str(audio_path)
        
        ffmpeg_cmd = [
            'ffmpeg', '-i', video_path_str, 
            '-q:a', '0', '-map', 'a', 
            '-vn', audio_path_str
        ]
        print(f"[DEBUG] Running FFmpeg command: {' '.join(ffmpeg_cmd)}")
        
        # Add more debug info about the paths
        print(f"[DEBUG] Video path exists: {os.path.exists(video_path_str)}")
        print(f"[DEBUG] Audio directory exists: {os.path.exists(os.path.dirname(audio_path_str))}")
        print(f"[DEBUG] Audio directory is writable: {os.access(os.path.dirname(audio_path_str), os.W_OK)}")
        
        result = subprocess.run(ffmpeg_cmd, check=True, capture_output=True, text=True)
        
        print(f"[DEBUG] FFmpeg extraction successful. Audio file size: {os.path.getsize(audio_path) if os.path.exists(audio_path) else 'unknown'} bytes")
        return audio_path
    
    except subprocess.CalledProcessError as e:
        print(f"[DEBUG] FFmpeg process error (code {e.returncode}):")
        print(f"[DEBUG] Command: {e.cmd}")
        print(f"[DEBUG] Error output: {e.stderr.decode() if e.stderr else 'No error output'}")
        print(f"[DEBUG] Standard output: {e.stdout.decode() if e.stdout else 'No standard output'}")
        # If extraction fails, try to use the original file
        return video_path
    except Exception as e:
        print(f"[DEBUG] Unexpected error during audio extraction: {str(e)}")
        print(f"[DEBUG] Error type: {type(e).__name__}")
        return video_path

async def get_word_timestamps(transcript: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Extract word-level timestamps from the transcript.
    
    Args:
        transcript: Transcript from Whisper
        
    Returns:
        List of words with timestamps
    """
    words = []
    
    for segment in transcript.get('segments', []):
        for word in segment.get('words', []):
            words.append({
                'text': word.get('text', ''),
                'start': word.get('start', 0),
                'end': word.get('end', 0)
            })
    
    return words

if __name__ == "__main__":
    import asyncio
    
    async def main():
        print("\n[DEBUG] Starting main function")
        try:
            # Check FFmpeg availability first
            print("[DEBUG] Checking FFmpeg availability in main...")
            if not is_ffmpeg_available():
                print("\nERROR: FFmpeg is not installed or not in the system PATH.")
                print("FFmpeg is required for audio extraction and transcription.")
                print("\nPlease install FFmpeg and make sure it's in your system PATH:")
                print("- Windows: https://ffmpeg.org/download.html#build-windows")
                print("- macOS: brew install ffmpeg")
                print("- Linux: apt-get install ffmpeg or yum install ffmpeg")
                return
            
            print("[DEBUG] FFmpeg is available, proceeding with transcription")
            video_path = '../uploads/1.mp4'
            print(f"[DEBUG] Attempting to transcribe: {video_path}")
            print(f"[DEBUG] Absolute path: {os.path.abspath(video_path)}")
                
            result = await transcribe_audio(video_path)
            print("[DEBUG] Transcription completed successfully")
            print(result)
        except RuntimeError as e:
            if "FFmpeg" in str(e):
                print("[DEBUG] FFmpeg-related RuntimeError caught in main:")
                print(f"[DEBUG] {str(e)}")
                # FFmpeg-related error already handled in the function
                pass
            else:
                print(f"[DEBUG] Runtime error: {str(e)}")
        except Exception as e:
            print(f"[DEBUG] Unexpected error in main: {str(e)}")
            print(f"[DEBUG] Error type: {type(e).__name__}")
            import traceback
            print(f"[DEBUG] Traceback: {traceback.format_exc()}")
    
    asyncio.run(main())