import asyncio
import os
from pathlib import Path
from utils.sieve_downloader import download_youtube_video_sieve

async def test_sieve_downloader():
    # Test URL
    url = "https://www.youtube.com/watch?v=VLwXDJPOG3w"
    
    # Create test output directory
    output_dir = Path("test_output")
    output_dir.mkdir(exist_ok=True)
    
    print(f"Downloading video from {url}...")
    
    # Download the video
    file_path, title, video_info = await download_youtube_video_sieve(url, output_dir)
    
    if file_path and title:
        print(f"Download successful!")
        print(f"File path: {file_path}")
        print(f"Title: {title}")
        print(f"Video info: {video_info}")
    else:
        print("Download failed.")

if __name__ == "__main__":
    asyncio.run(test_sieve_downloader()) 