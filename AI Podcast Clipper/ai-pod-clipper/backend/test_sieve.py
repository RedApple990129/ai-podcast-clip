import sieve
from config import settings

# Set Sieve API key
sieve.api_key = settings.SIEVE_API_KEY

url = "https://www.youtube.com/watch?v=VLwXDJPOG3w"
download_type = "video"
resolution = "highest-available"
include_audio = True
start_time = 0
end_time = -1
include_metadata = False
metadata_fields = []
include_subtitles = False
subtitle_languages = []
video_format = "mp4"
audio_format = "mp3"
subtitle_format = "vtt"

youtube_downloader = sieve.function.get("sieve/youtube-downloader")
output = youtube_downloader.run(
    url = url,
    download_type = download_type,
    resolution = resolution,
    include_audio = include_audio,
    start_time = start_time,
    end_time = end_time,
    include_metadata = include_metadata,
    metadata_fields = metadata_fields,
    include_subtitles = include_subtitles,
    subtitle_languages = subtitle_languages,
    video_format = video_format,
    audio_format = audio_format,
    subtitle_format = subtitle_format
)
for output_object in output:
    print(output_object)

    file_path = output_object.path
    print(f"Downloaded file path: {file_path}")