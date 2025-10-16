import asyncio
import os
import sys
from pathlib import Path

# Add the parent directory to sys.path to import modules
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from services.video_processing import convert_to_vertical

# Configuration
TEST_VIDEO_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'test_data', 'test_video.mp4')

# Create test_data directory if it doesn't exist
test_data_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'test_data')
os.makedirs(test_data_dir, exist_ok=True)

def test_video_conversion():
    """
    Test only the video conversion functionality with a simplified approach.
    This allows for faster debugging of the FFmpeg filter issues.
    """
    print(f"\n{'='*50}")
    print(f"TESTING VIDEO CONVERSION WITH FILE: {TEST_VIDEO_PATH}")
    print(f"{'='*50}\n")
    
    # Check if test file exists
    if not os.path.exists(TEST_VIDEO_PATH):
        print(f"\nERROR: Test video file not found at {TEST_VIDEO_PATH}")
        print("Please place a test video file at this location or update the TEST_VIDEO_PATH variable.")
        return
    
    try:
        # Create output directory
        output_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'test_output')
        os.makedirs(output_dir, exist_ok=True)
        
        # Output path for the converted video
        output_path = os.path.join(output_dir, 'test_vertical.mp4')
        
        print("\n1. Converting video to vertical format...")
        # Call the convert_to_vertical function with empty face tracking data
        # This will use the simplified center crop approach
        convert_to_vertical(TEST_VIDEO_PATH, output_path, [])
        
        print("\n2. Conversion completed successfully!")
        print(f"   Output file: {output_path}")
        
        print(f"\n{'='*50}")
        print(f"VIDEO CONVERSION TEST COMPLETED SUCCESSFULLY")
        print(f"{'='*50}\n")
        
    except Exception as e:
        print(f"\nERROR: {str(e)}")
        import traceback
        print(f"Traceback: {traceback.format_exc()}")

if __name__ == "__main__":
    # Run the test
    test_video_conversion()