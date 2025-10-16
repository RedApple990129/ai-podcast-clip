import os
import json
from typing import Dict, List, Any, Optional
from openai import AsyncOpenAI

# Import configuration
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import settings

# Set OpenAI API key
aclient = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)

async def analyze_content(transcript: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Analyze transcript to identify engaging segments.
    
    Args:
        transcript: Transcript from Whisper with segments and timestamps
        
    Returns:
        List of engaging segments with start and end times
    """
    try:
        # Extract the full text and segments
        full_text = transcript.get('text', '')
        segments = transcript.get('segments', [])

        if not segments:
            raise ValueError("No transcript segments found")

        # Prepare segments with timestamps for analysis
        formatted_segments = []
        for segment in segments:
            formatted_segments.append({
                'text': segment.get('text', ''),
                'start': segment.get('start', 0),
                'end': segment.get('end', 0)
            })

        # Use OpenAI to identify engaging segments
        engaging_segments = await identify_engaging_segments(formatted_segments)

        return engaging_segments

    except Exception as e:
        print(f"Error in content analysis: {str(e)}")
        raise

async def identify_engaging_segments(segments: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Use OpenAI to identify engaging segments in the transcript.
    
    Args:
        segments: List of transcript segments with timestamps
        
    Returns:
        List of engaging segments with start and end times
    """
    # Combine segments into a single text with timestamps
    transcript_text = ""
    for i, segment in enumerate(segments):
        transcript_text += f"[{segment['start']:.2f} - {segment['end']:.2f}] {segment['text']}\n"

    # Create prompt for OpenAI
    prompt = f"""
    You are an AI assistant that identifies engaging segments in podcast transcripts.
    Below is a transcript with timestamps in the format [start_time - end_time] text.
    
    Your task is to identify {settings.MAX_CLIPS_PER_EPISODE} segments that would make engaging social media clips.
    Look for segments that are:
    1. Funny or contain laughter
    2. Emotionally charged or passionate
    3. Thought-provoking or insightful
    4. Controversial or present unique perspectives
    5. Contain interesting stories or anecdotes
    
    Prioritize segments that are at least {settings.PREFERRED_CLIP_DURATION} seconds long.
    If no segments of that length are found, you may select segments that are at least {settings.MIN_CLIP_DURATION} seconds long.
    
    For each segment, provide:
    1. Start time (in seconds)
    2. End time (in seconds)
    3. A brief title that captures the essence of the segment
    4. A short description of why this segment is engaging
    
    Respond in JSON format with an array of segments.
    
    Transcript:\n{transcript_text}
    """

    print('-------------------------------\n', transcript_text)

    # Call OpenAI API
    response = await aclient.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": "You are an AI assistant that analyzes podcast transcripts to find engaging segments for social media clips."},
            {"role": "user", "content": prompt}
        ],
        temperature=0.7,
        max_tokens=2000,
        n=1,
        stop=None
    )

    # Extract and parse the response
    try:
        content = response.choices[0].message.content.strip()

        # Find JSON in the response
        json_start = content.find('[')
        json_end = content.rfind(']') + 1

        if json_start >= 0 and json_end > json_start:
            json_str = content[json_start:json_end]
            segments = json.loads(json_str)
        else:
            # Try to parse the entire response as JSON
            segments = json.loads(content)

        # Validate and format segments
        valid_segments = []
        for segment in segments:
            if isinstance(segment, dict) and 'start_time' in segment and 'end_time' in segment:
                # Ensure minimum duration
                duration = segment['end_time'] - segment['start_time']
                if duration >= settings.MIN_CLIP_DURATION:
                    valid_segments.append({
                        'start_time': segment['start_time'],
                        'end_time': segment['end_time'],
                        'title': segment.get('title', 'Engaging Clip'),
                        'description': segment.get('description', '')
                    })

        return valid_segments

    except Exception as e:
        print(f"Error parsing OpenAI response: {str(e)}")
        print(f"Response content: {response.choices[0].message.content if response.choices else 'No content'}")
        # Return empty list on error
        return []

async def generate_clip_title(segment_text: str) -> str:
    """Generate a catchy title for a clip using OpenAI.
    
    Args:
        segment_text: Text content of the segment
        
    Returns:
        Generated title
    """
    prompt = f"""
    Create a short, catchy title (maximum 50 characters) for a social media clip based on this transcript segment:
    
    "{segment_text}"
    
    The title should be attention-grabbing and relevant to the content.
    """

    try:
        response = await aclient.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "You are an AI assistant that creates catchy titles for social media clips."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.8,
            max_tokens=60,
            n=1,
            stop=None
        )

        title = response.choices[0].message.content.strip()
        # Remove quotes if present
        title = title.strip('"').strip("'")

        return title

    except Exception as e:
        print(f"Error generating title: {str(e)}")
        return "Engaging Clip"