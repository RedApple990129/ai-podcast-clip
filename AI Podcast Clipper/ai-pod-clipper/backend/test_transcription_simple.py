import asyncio
import os
import sys
from pathlib import Path

# Add the parent directory to sys.path to import modules
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from services.transcription import transcribe_audio, load_model

# Configuration
TEST_VIDEO_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'test_data', 'test_video.mp4')

# Create test_data directory if it doesn't exist
test_data_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'test_data')
os.makedirs(test_data_dir, exist_ok=True)

async def test_transcription_only():
    """
    Simplified test that only runs the transcription part.
    This is the fastest way to test and debug the transcription service.
    """
    print(f"\n{'='*50}")
    print(f"STARTING SIMPLE TRANSCRIPTION TEST WITH FILE: {TEST_VIDEO_PATH}")
    print(f"{'='*50}\n")
    
    # Check if test file exists
    if not os.path.exists(TEST_VIDEO_PATH):
        print(f"\nERROR: Test video file not found at {TEST_VIDEO_PATH}")
        print("Please place a test video file at this location or update the TEST_VIDEO_PATH variable.")
        return
    
    try:
        # 1. Transcribe the audio
        print("\n1. Transcribing audio...")
        transcript = await transcribe_audio(TEST_VIDEO_PATH, model_size="base")
        print("   Transcription completed successfully.")
        
        # 2. Display transcript information
        print("\n2. Transcript information:")
        print(f"   Full text length: {len(transcript.get('text', ''))} characters")
        print(f"   Number of segments: {len(transcript.get('segments', []))}")
        
        # 3. Display the first few segments
        print("\n3. First few transcript segments:")
        for i, segment in enumerate(transcript.get('segments', [])[:5]):
            print(f"   Segment {i+1}:")
            print(f"     Start time: {segment.get('start', 0):.2f}s")
            print(f"     End time: {segment.get('end', 0):.2f}s")
            print(f"     Text: {segment.get('text', '')}")
            print()
        
        print(f"\n{'='*50}")
        print(f"SIMPLE TRANSCRIPTION TEST COMPLETED SUCCESSFULLY")
        print(f"{'='*50}\n")
        
    except Exception as e:
        print(f"\nERROR: {str(e)}")
        import traceback
        print(f"Traceback: {traceback.format_exc()}")

if __name__ == "__main__":
    # Print instructions
    print(f"\nRunning simplified transcription test on: {TEST_VIDEO_PATH}")
    print("This test only runs the transcription service without content analysis or video processing.")
    print("To use a different test file, update the TEST_VIDEO_PATH variable in this script.\n")
    
    # Run the test
    asyncio.run(test_transcription_only())