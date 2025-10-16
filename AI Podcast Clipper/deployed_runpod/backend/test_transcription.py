import asyncio
import os
import sys
from pathlib import Path

# Add the parent directory to sys.path to import modules
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from services.transcription import transcribe_audio, load_model
from services.content_analysis import analyze_content
from services.video_processing import process_video

# Configuration
TEST_VIDEO_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'test_data', 'test_video.mp4')

# Create test_data directory if it doesn't exist
test_data_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'test_data')
os.makedirs(test_data_dir, exist_ok=True)

async def test_transcription_pipeline():
    """
    Test the transcription pipeline with a constant file path.
    This allows for faster development without waiting for file uploads.
    """
    print(f"\n{'='*50}")
    print(f"STARTING TRANSCRIPTION TEST WITH FILE: {TEST_VIDEO_PATH}")
    print(f"{'='*50}\n")
    
    # Check if test file exists
    if not os.path.exists(TEST_VIDEO_PATH):
        print(f"\nERROR: Test video file not found at {TEST_VIDEO_PATH}")
        print("Please place a test video file at this location or update the TEST_VIDEO_PATH variable.")
        return
    
    try:
        # 1. Load the model in advance (optional)
        print("\n1. Pre-loading Whisper model...")
        model = load_model(model_size="base")
        print("   Model loaded successfully.")
        
        # 2. Transcribe the audio
        print("\n2. Transcribing audio...")
        transcript = await transcribe_audio(TEST_VIDEO_PATH, model_size="base")
        print("   Transcription completed successfully.")
        print(f"   Transcript length: {len(transcript.get('text', ''))} characters")
        print(f"   Number of segments: {len(transcript.get('segments', []))}")
        
        # 3. Analyze content to find interesting segments
        print("\n3. Analyzing content for interesting segments...")
        segments = await analyze_content(transcript)
        print(f"   Found {len(segments)} interesting segments")
        
        # 4. Display segments
        print("\n4. Interesting segments found:")
        for i, segment in enumerate(segments):
            print(f"   Segment {i+1}:")
            print(f"     Start time: {segment['start_time']:.2f}s")
            print(f"     End time: {segment['end_time']:.2f}s")
            print(f"     Title: {segment.get('title', 'No title')}")
            print(f"     Description: {segment.get('description', 'No description')}")
            print()
        
        # 5. Process video clips
        print("\n5. Processing video clips...")
        clips = await process_video(TEST_VIDEO_PATH, transcript, segments)
        print(f"   Processed {len(clips)} video clips")
        
        # 6. Display clip information
        print("\n6. Clip information:")
        for i, clip in enumerate(clips):
            print(f"   Clip {i+1}:")
            print(f"     ID: {clip.get('id', 'No ID')}")
            print(f"     Title: {clip.get('title', 'No title')}")
            print(f"     Path: {clip.get('path', 'No path')}")
            print(f"     URL: {clip.get('url', 'No URL')}")
            print()
        
        print(f"\n{'='*50}")
        print(f"TRANSCRIPTION TEST COMPLETED SUCCESSFULLY")
        print(f"{'='*50}\n")
        
    except Exception as e:
        print(f"\nERROR: {str(e)}")
        import traceback
        print(f"Traceback: {traceback.format_exc()}")

def print_instructions():
    """
    Print instructions for using the test script.
    """
    print(f"\n{'='*50}")
    print("TRANSCRIPTION TEST SCRIPT INSTRUCTIONS")
    print(f"{'='*50}")
    print(f"\n1. Place a test video file at: {TEST_VIDEO_PATH}")
    print("   Or update the TEST_VIDEO_PATH variable in this script.")
    print("\n2. Run this script to test the transcription pipeline:")
    print("   python test_transcription.py")
    print("\n3. The script will:")
    print("   - Load the Whisper model")
    print("   - Transcribe the audio from the test video")
    print("   - Analyze the content for interesting segments")
    print("   - Process video clips for each segment")
    print("   - Display the results")
    print("\n4. Uncomment the video processing section in the script")
    print("   if you want to test clip generation as well.")
    print(f"\n{'='*50}\n")

if __name__ == "__main__":
    # Print instructions
    print_instructions()
    
    # Run the test
    asyncio.run(test_transcription_pipeline())